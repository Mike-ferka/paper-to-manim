"""Runtime for generated scenes: narration, glossary-colored math, safe layout, and the audit used by the gates.

Scenes declare:   class S01Fusion(ExplainerMixin, VoiceoverScene): ...
For 3D:           class S02Bowl(ExplainerMixin, VoiceoverScene, ThreeDScene): ...
"""
from __future__ import annotations

import atexit
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import numpy as np
from manim import *
from manim.mobject.text.numbers import DecimalNumber
from manim.mobject.text.tex_mobject import SingleStringMathTex
from manim_voiceover import VoiceoverScene
from manim_voiceover.helper import remove_bookmarks
from manim_voiceover.services import base as _speech_base
from manim_voiceover.services.base import SpeechService

from theme import COLORS, SYMBOLS

HERE = Path(__file__).resolve().parent
CONFIG = json.loads((HERE / "explainer.json").read_text(encoding="utf-8"))
MUTED = "#8B98A5"
INK = "#F2F4F6"

TEX = TexTemplate()
TEX.add_to_preamble(r"\usepackage{xcolor}\usepackage{bm}")

__all__ = ["ExplainerMixin", "VoiceoverScene", "COLORS", "SYMBOLS", "MUTED", "INK", "TEX", "eq", "txt", "safe_box"]


# ---------------------------------------------------------------- speech
def _run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        raise RuntimeError(f"TTS command failed ({cmd[0]}): {(r.stderr or r.stdout).strip()[-600:]}")


def _ffmpeg_tempo(src, dst, tempo):
    """Replaces manim-voiceover's sox call, which fails where sox was built without MP3 support."""
    _run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter:a", f"atempo={tempo}", "-b:a", "128k", str(dst)])


_speech_base.adjust_speed = _ffmpeg_tempo


VOICE_DIR = Path(os.environ.get("EXPLAINER_VOICES") or Path.home() / ".cache" / "paper-to-manim")
_kokoro = None
KOKORO_PACE, BREATH = 0.85, 0.6  # its natural 185 words a minute is too fast to follow with moving pictures


def kokoro_wav(text, voice, speed, lang, out):
    """Neural speech with a short breath after each sentence and an even level from clip to clip."""
    global _kokoro
    import soundfile
    if _kokoro is None:
        from kokoro_onnx import Kokoro
        _kokoro = Kokoro(str(VOICE_DIR / "kokoro-v1.0.onnx"), str(VOICE_DIR / "voices-v1.0.bin"))
    audio, rate = _kokoro.create(text, voice=voice, speed=KOKORO_PACE * speed, lang=lang)
    loud = audio[np.abs(audio) > 0.01]
    if len(loud):
        audio = audio * min(0.13 / np.sqrt(np.mean(loud**2)), 0.89 / np.abs(audio).max())
    soundfile.write(str(out), np.concatenate([audio, np.zeros(int(BREATH * rate), dtype=audio.dtype)]), rate)


class LocalSpeech(SpeechService):
    """Offline voices: kokoro (neural, the default), piper (neural, needs a downloaded voice), espeak (espeak-ng), say (macOS), sapi (Windows), silent."""

    def __init__(self, engine, voice=None, wpm=150, rate=1.0, **kw):
        self.engine, self.voice, self.wpm, self.rate = engine, voice, wpm, rate
        super().__init__(**kw)

    def generate_from_text(self, text, cache_dir=None, path=None, **kwargs):
        cache = Path(cache_dir or self.cache_dir)
        spoken = remove_bookmarks(text)
        data = {"input_text": spoken, "service": self.engine, "config": {"voice": self.voice or "", "wpm": self.wpm, "rate": self.rate}}
        hit = self.get_cached_result(data, cache)
        if hit and (cache / hit["original_audio"]).exists():
            return hit | {"input_text": text}
        name = path or self.get_audio_basename(data) + ".mp3"
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / ("a.aiff" if self.engine == "say" else "a.wav")
            if self.engine == "kokoro":
                voice = self.voice or "af_heart"
                kokoro_wav(spoken, voice, self.rate, "en-gb" if voice[0] == "b" else "en-us", wav)
            elif self.engine == "piper":
                _run([sys.executable, "-m", "piper", "-m", self.voice, "-f", str(wav), "--", spoken])
            elif self.engine == "espeak":
                exe = shutil.which("espeak-ng") or shutil.which("espeak")
                if not exe:
                    raise RuntimeError("espeak-ng is not installed")
                _run([exe, "-v", self.voice or "en-us", "-s", str(self.wpm), "-g", "3", "-w", str(wav), "--", spoken])
            elif self.engine == "say":
                _run(["say", *(["-v", self.voice] if self.voice else []), "-r", str(self.wpm), "-o", str(wav), "--", spoken])
            elif self.engine == "sapi":
                import pyttsx3
                eng = pyttsx3.init()
                eng.setProperty("rate", self.wpm)
                eng.save_to_file(spoken, str(wav))
                eng.runAndWait()
            src = ["-i", str(wav)]
            if self.engine == "silent":
                secs = len(spoken.split()) * 60 / self.wpm + 0.25 * len(re.findall(r"[,.!?:]", spoken))
                src = ["-f", "lavfi", "-t", f"{max(secs, 0.5):.2f}", "-i", "anullsrc=r=44100:cl=mono"]
            _run(["ffmpeg", "-y", "-loglevel", "error", *src, "-ar", "44100", "-ac", "1", "-b:a", "128k", str(cache / name)])
        return {"input_text": text, "input_data": data, "original_audio": str(name)}


def make_speech_service() -> SpeechService:
    """Build the provider named in explainer.json. 'auto' is resolved once by check_env.py so the voice never changes mid-book."""
    t = CONFIG["tts"]
    provider = os.environ.get("EXPLAINER_TTS") or t.get("resolved") or t["provider"]
    voice, speed = t.get("voice"), float(t.get("speed") or 1.0)
    if provider == "auto":
        raise RuntimeError("No voice chosen yet. Run: python scripts/check_env.py --project PROJECT")
    # One cache per voice: gTTS keys its cache on text alone, so a new accent would replay old audio.
    tag = hashlib.sha256(json.dumps([provider, voice, t.get("lang"), t.get("tld"), t.get("model")]).encode()).hexdigest()[:8]
    cache = Path(config.media_dir) / "voiceovers" / f"{provider}-{tag}"
    cache.mkdir(parents=True, exist_ok=True)
    common = {"cache_dir": str(cache), "global_speed": speed}
    if provider == "kokoro":  # changes pace while speaking, which sounds better than stretching the audio
        svc = LocalSpeech(provider, voice, rate=speed, cache_dir=str(cache))
    elif provider in ("piper", "espeak", "say", "sapi", "silent"):
        if provider == "piper" and not voice:
            raise RuntimeError("piper needs tts.voice set to a voice name or .onnx path in explainer.json")
        svc = LocalSpeech(provider, voice, wpm=int(CONFIG["timing"]["words_per_minute"]), **common)
    elif provider == "gtts":
        from manim_voiceover.services.gtts import GTTSService
        svc = GTTSService(lang=t.get("lang") or "en", tld=t.get("tld") or "com", **common)
    elif provider == "openai":
        from manim_voiceover.services.openai import OpenAIService
        svc = OpenAIService(voice=voice or "alloy", **({"model": t["model"]} if t.get("model") else {}), **common)
    elif provider == "azure":
        from manim_voiceover.services.azure import AzureService
        svc = AzureService(voice=voice or "en-US-AriaNeural", **common)
    elif provider == "elevenlabs":
        from manim_voiceover.services.elevenlabs import ElevenLabsService
        svc = ElevenLabsService(voice_name=voice, **({"model": t["model"]} if t.get("model") else {}), **common)
    else:
        raise RuntimeError(f"Unknown TTS provider {provider!r}")

    # Most providers return no word timings, and then wait_until_bookmark() raises. An empty list makes
    # manim-voiceover estimate them from text length, which is close enough within one sentence.
    inner = svc._wrap_generate_from_text

    def with_timings(text, **kw):
        d = inner(text, **kw)
        d.setdefault("word_boundaries", [])
        return d
    svc._wrap_generate_from_text = with_timings
    return svc


# ---------------------------------------------------------------- text and math
def _color_tex(s: str) -> str:
    def sub(m):
        k = m[1]
        if k not in SYMBOLS:
            raise KeyError(f"[[{k}]] is not in the glossary. Known: {', '.join(sorted(SYMBOLS))}")
        return rf"\textcolor[HTML]{{{COLORS[k].lstrip('#')}}}{{{SYMBOLS[k]}}}" if k in COLORS else f"{{{SYMBOLS[k]}}}"
    return re.sub(r"\[\[([a-z][a-z0-9_]*)\]\]", sub, s)


def eq(*parts: str, size: float = 48, **kw) -> MathTex:
    r"""MathTex with glossary symbols in their book-wide color: eq(r"[[gain]] = \frac{[[var1]]}{[[var1]] + [[var2]]}").
    Pass several parts to animate them separately, as with MathTex."""
    kw.setdefault("tex_template", TEX)
    return MathTex(*[_color_tex(p) for p in parts], font_size=size, **kw)


def txt(s: str, size: float = 32, color=INK, **kw) -> Text:
    """On-screen words. Keep to a few; the narration carries the sentences."""
    return Text(s, font_size=size, color=color, **kw)


def safe_box(scene=None):
    """(left, right, bottom, top) that content must stay inside."""
    fr = getattr(getattr(scene, "camera", None), "frame", None)
    cx, cy = (fr.get_center()[:2] if fr is not None else (0, 0))
    w = fr.width if fr is not None else config.frame_width
    h = fr.height if fr is not None else config.frame_height
    k = w / config.frame_width
    mx, my = CONFIG["layout"]["margin_x"] * k, CONFIG["layout"]["margin_y"] * k
    return cx - w / 2 + mx, cx + w / 2 - mx, cy - h / 2 + my, cy + h / 2 - my


# ---------------------------------------------------------------- scene mixin
_TEXTY = (Text, MarkupText, SingleStringMathTex, DecimalNumber)


class ExplainerMixin:
    """Put first in the bases, before VoiceoverScene."""

    def setup(self):
        super().setup()
        self.camera.background_color = CONFIG["video"]["background"]
        self._beat, self._in_beat = 0, False
        self._persist, self._allow, self._seen = set(), set(), {}
        self._keepalive = []
        self._audit = _Audit.start(self)
        self.set_speech_service(make_speech_service())

    # -- layout helpers
    def fit(self, mob, width=None, height=None):
        """Shrink (never enlarge) to the given size, or to the safe area."""
        l, r, b, t = safe_box(self)
        w, h = width or r - l, height or t - b
        if mob.width > w:
            mob.scale(w / mob.width)
        if mob.height > h:
            mob.scale(h / mob.height)
        return mob

    def keep_in(self, mob):
        """Nudge a mobject back inside the safe area."""
        l, r, b, t = safe_box(self)
        dx = max(l - mob.get_left()[0], 0) + min(r - mob.get_right()[0], 0)
        dy = max(b - mob.get_bottom()[1], 0) + min(t - mob.get_top()[1], 0)
        return mob.shift([dx, dy, 0])

    def heading(self, s: str):
        """Small persistent title in the top-left corner. Returns the mobject; play it yourself."""
        m = txt(s, size=26, color=MUTED)
        self.fit(m, width=8).to_corner(UL, buff=0.5)
        return self.persist(m)

    def persist(self, mob):
        """Mark something that is meant to stay up (a title, axes) so the audit does not call it lingering."""
        self._persist.update(id(m) for m in mob.get_family())
        self._keepalive.append(mob)
        return mob

    def allow_overlap(self, a, b):
        """Declare a deliberate text overlap, such as a label sitting on a filled box label."""
        self._keepalive += [a, b]
        self._allow |= {frozenset((id(x), id(y))) for x in a.get_family() for y in b.get_family()}

    def clear_stage(self, *keep, run_time=0.6):
        """Fade out everything except `keep` and persistent items. Call before introducing the next idea."""
        kept = {id(m) for k in keep for m in k.get_family()} | self._persist
        gone = [m for m in self.mobjects if id(m) not in kept and not any(id(f) in kept for f in m.get_family())]
        if gone:
            self.play(*[FadeOut(m) for m in gone], run_time=run_time)

    # -- hooks that feed the audit
    def play(self, *args, **kw):
        for a in args:
            for name in ("mobject", "target_mobject", "focus_mobject"):
                m = getattr(a, name, None)
                if isinstance(m, Mobject):
                    for f in m.get_family():
                        self._seen[id(f)] = self._beat
        r = super().play(*args, **kw)
        if self._audit:
            self._audit.check(self)
        return r

    @contextmanager
    def voiceover(self, text=None, **kw):
        self._beat += 1
        t0 = float(self.renderer.time)
        with super().voiceover(text=text, **kw) as tracker:
            yield tracker
            busy = float(self.renderer.time) - t0
        if self._audit:
            self._audit.beat(self, text, tracker.duration, busy)

    def tear_down(self):
        if self._audit:
            self._audit.data["duration"] = float(self.renderer.time)
            self._audit.data["finished"] = True
        super().tear_down()


class _Audit:
    """Records layout problems after each animation. Active only when the gates set EXPLAINER_AUDIT."""

    @classmethod
    def start(cls, scene):
        path = os.environ.get("EXPLAINER_AUDIT")
        return cls(Path(path)) if path else None

    def __init__(self, path):
        self.path = path
        self.data = {"finished": False, "duration": 0.0, "beats": [], "errors": [], "warnings": []}
        self._keys = set()
        atexit.register(lambda: path.write_text(json.dumps(self.data, indent=2), encoding="utf-8"))

    def add(self, level, key, msg, scene):
        if key not in self._keys:
            self._keys.add(key)
            self.data[level].append(f"beat {scene._beat}, t={float(scene.renderer.time):.1f}s: {msg}")

    @staticmethod
    def name(m):
        s = getattr(m, "tex_string", None) or getattr(m, "original_text", None) or getattr(m, "text", None)
        if isinstance(m, DecimalNumber):
            s = f"number {m.get_value():g}"
        s = re.sub(r"\\textcolor\[HTML\]\{\w+\}", "", str(s or type(m).__name__))
        return f"{type(m).__name__}({' '.join(s.split())[:60]!r})"

    @staticmethod
    def visible(m):
        return any(p.get_fill_opacity() > 0.02 or (p.get_stroke_opacity() > 0.02 and p.get_stroke_width() > 0)
                   for p in m.family_members_with_points() if isinstance(p, VMobject))

    def units(self, scene):
        texts, shapes = [], []

        def walk(m):
            if isinstance(m, _TEXTY):
                if m.family_members_with_points() and self.visible(m):
                    texts.append(m)
            else:
                if len(m.points) and isinstance(m, VMobject) and self.visible(m):
                    shapes.append(m)
                for s in m.submobjects:
                    walk(s)
        fixed = getattr(scene.camera, "fixed_in_frame_mobjects", None)
        for m in scene.mobjects:
            if fixed is None or m in fixed:  # in 3D only fixed-in-frame items have meaningful 2D bounds
                walk(m)
        uniq = {id(m): m for m in texts}
        return list(uniq.values()), shapes

    def check(self, scene):
        texts, shapes = self.units(scene)
        l, r, b, t = safe_box(scene)
        mx, my = CONFIG["layout"]["margin_x"], CONFIG["layout"]["margin_y"]
        k = (r - l + 2 * mx) / config.frame_width if getattr(scene.camera, "frame", None) is None else scene.camera.frame.width / config.frame_width
        L, R, B, T = l - mx * k, r + mx * k, b - my * k, t + my * k
        boxes = []
        for m in texts:
            x0, y0 = m.get_corner(DL)[:2]
            x1, y1 = m.get_corner(UR)[:2]
            boxes.append((m, x0, y0, x1, y1))
            off = {"left": L - x0, "right": x1 - R, "bottom": B - y0, "top": y1 - T}
            side, d = max(off.items(), key=lambda i: i[1])
            if d > 0.01:
                self.add("errors", ("out", id(m)), f"{self.name(m)} runs {d:.2f} units past the {side} edge of the frame. Use self.fit(), self.keep_in(), or a smaller size.", scene)
                continue
            inner = {"left": l - x0, "right": x1 - r, "bottom": b - y0, "top": y1 - t}
            side, d = max(inner.items(), key=lambda i: i[1])
            if d > 0.05:
                self.add("warnings", ("margin", id(m)), f"{self.name(m)} is {d:.2f} units inside the {side} margin.", scene)
            if (y1 - y0) < 0.13 * k and not isinstance(m, DecimalNumber):
                self.add("warnings", ("tiny", id(m)), f"{self.name(m)} is only {y1 - y0:.2f} units tall and may be unreadable.", scene)
        for i, (a, ax0, ay0, ax1, ay1) in enumerate(boxes):
            for c, bx0, by0, bx1, by1 in boxes[i + 1:]:
                w, h = min(ax1, bx1) - max(ax0, bx0), min(ay1, by1) - max(ay0, by0)
                if w <= 0 or h <= 0 or frozenset((id(a), id(c))) in scene._allow:
                    continue
                share = w * h / max(min((ax1 - ax0) * (ay1 - ay0), (bx1 - bx0) * (by1 - by0)), 1e-9)
                if share > 0.03:
                    lvl = "errors" if share > 0.2 else "warnings"
                    self.add(lvl, ("over", *sorted((id(a), id(c)))), f"{self.name(a)} overlaps {self.name(c)} ({share:.0%} of the smaller one). Move one, or fade the old one out first.", scene)
        for m in shapes:
            if isinstance(m, (NumberPlane, ParametricFunction)) or m.width > 1.5 * config.frame_width:
                continue
            x0, y0 = m.get_corner(DL)[:2]
            x1, y1 = m.get_corner(UR)[:2]
            d = max(L - x0, x1 - R, B - y0, y1 - T)
            if d > 0.05:
                self.add("warnings", ("shape", id(m)), f"a {type(m).__name__} extends {d:.2f} units past the frame.", scene)

    def beat(self, scene, text, speech, busy):
        self.data["beats"].append({"n": scene._beat, "text": remove_bookmarks(text or ""), "speech": round(speech, 2), "animation": round(busy, 2), "end": round(float(scene.renderer.time), 2)})
        if busy - speech > 1.0:
            self.add("warnings", ("silence", scene._beat), f"animations run {busy - speech:.1f}s longer than the sentence, leaving silence. Shorten run_time or add narration.", scene)
        if speech - busy > 4.0:
            self.add("warnings", ("static", scene._beat), f"the picture is still for the last {speech - busy:.1f}s of the sentence. Stretch the animation with run_time=tracker.duration or add motion.", scene)
        for m in self.units(scene)[0]:
            fam = m.get_family()
            if any(id(f) in scene._persist for f in fam):
                continue
            last = max((scene._seen.get(id(f), 0) for f in fam), default=0)
            if last and scene._beat - last >= 5:
                self.add("warnings", ("linger", id(m)), f"{self.name(m)} has been unused for {scene._beat - last} beats. Fade it out, or self.persist() it.", scene)
