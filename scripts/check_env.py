#!/usr/bin/env python3
"""Check every dependency by using it, and choose one narration voice for the project.

  check_env.py                     report only
  check_env.py --project PROJECT   also resolve tts.provider 'auto' and store it in explainer.json
  check_env.py --get-voice         install the natural offline voice (Kokoro, about 350 MB, once per machine)
  check_env.py --install           pip install missing Python packages into this interpreter, then re-check
"""
from __future__ import annotations
import argparse, hashlib, importlib, importlib.metadata as md, os, platform, shutil, subprocess, sys, tempfile, urllib.request
from pathlib import Path
from _common import SKILL_DIR, load, save

OS = platform.system()
SYS = {
    "Linux": "sudo apt-get install -y ffmpeg espeak-ng pkg-config libcairo2-dev libpango1.0-dev texlive-latex-extra texlive-fonts-extra texlive-science dvisvgm cm-super",
    "Darwin": "brew install ffmpeg pkg-config cairo pango && brew install --cask mactex-no-gui",
    "Windows": "choco install ffmpeg miktex   (or: winget install Gyan.FFmpeg MiKTeX.MiKTeX)",
}
rows, bad = [], []


def row(name, ok, info="", required=True):
    rows.append(("ok  " if ok else "FAIL" if required else "warn", name, info))
    if not ok and required:
        bad.append(name)
    return ok


def run(cmd, **kw):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120, **kw)
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)


def python_packages():
    row("Python >= 3.11", sys.version_info >= (3, 11), f"{platform.python_version()} at {sys.executable}")
    missing = []
    for mod, dist, spec in [("manim", "manim", "manim>=0.18"), ("manim_voiceover", "manim-voiceover", "manim-voiceover[gtts]>=0.3.7"),
                            ("gtts", "gTTS", "gtts"), ("pymupdf", "pymupdf", "pymupdf"), ("pymupdf4llm", "pymupdf4llm", "pymupdf4llm"),
                            ("ebooklib", "ebooklib", "ebooklib"), ("bs4", "beautifulsoup4", "beautifulsoup4"), ("lxml", "lxml", "lxml")]:
        ok, out = run([sys.executable, "-W", "ignore", "-c", f"import {mod}"])
        try:
            ver = md.version(dist)
        except md.PackageNotFoundError:
            ver = "not installed"
        row(dist, ok, ver if ok or ver == "not installed" else f"{ver}, but import fails: {out.splitlines()[-1] if out else ''}")
        if not ok:
            missing.append(spec)
    for name, code in [("Cairo", "import cairo; print(cairo.cairo_version_string())"), ("Pango", "import manimpango; print(manimpango.pango_version())")]:
        ok, out = run([sys.executable, "-c", code])
        row(name, ok, out.splitlines()[-1][:120] if out else "")
    return missing


def tools():
    for t in ("ffmpeg", "ffprobe"):
        ok, out = run([t, "-version"])
        row(t, ok, out.splitlines()[0][:70] if ok else "not on PATH")


def latex():
    have = [t for t in ("latex", "dvisvgm") if shutil.which(t)]
    if len(have) < 2:
        return row("LaTeX", False, f"missing {', '.join({'latex', 'dvisvgm'} - set(have))}")
    tex = (r"\documentclass[preview]{standalone}\usepackage[english]{babel}\usepackage{amsmath,amssymb,xcolor,bm}\begin{document}"
           r"$\textcolor[HTML]{58C4DD}{\hat{x}}=\frac{\bm{a}}{b}$\end{document}")
    with tempfile.TemporaryDirectory() as d:
        Path(d, "t.tex").write_text(tex)
        ok, out = run(["latex", "-interaction=nonstopmode", "-halt-on-error", "t.tex"], cwd=d)
        if ok:
            ok, out = run(["dvisvgm", "t.dvi", "-n", "-o", "t.svg"], cwd=d)
        err = next((l for l in out.splitlines() if l.startswith("!")), out[-150:])
        row("LaTeX", ok, "test equation compiled to SVG" if ok else err)


VOICE_DIR = Path(os.environ.get("EXPLAINER_VOICES") or Path.home() / ".cache" / "paper-to-manim")
VOICE_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
VOICE_FILES = {"kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
               "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"}


def pip_install(specs):
    pip = [sys.executable, "-m", "pip", "install"]
    if not run([sys.executable, "-m", "pip", "--version"])[0] and shutil.which("uv"):
        pip = ["uv", "pip", "install", "--python", sys.executable]
    subprocess.run(pip + specs, check=False)
    importlib.invalidate_caches()


def get_voice():
    pip_install(["kokoro-onnx", "soundfile"])
    VOICE_DIR.mkdir(parents=True, exist_ok=True)
    sha = lambda f: hashlib.file_digest(open(f, "rb"), "sha256").hexdigest()
    for name, want in VOICE_FILES.items():
        f, part = VOICE_DIR / name, VOICE_DIR / (name + ".part")
        if f.exists() and sha(f) == want:
            continue
        print(f"downloading {name} ...", flush=True)
        try:
            urllib.request.urlretrieve(VOICE_URL + name, part)
        except OSError as e:
            print(f"could not download {name}: {e}\nDownload it by hand from {VOICE_URL}{name} into {VOICE_DIR}")
            return
        if sha(part) != want:
            part.unlink()
            print(f"{name}: checksum mismatch, discarded")
            return
        part.replace(f)


def candidates():
    offline = {"Darwin": ["say"], "Windows": ["sapi"]}.get(OS, [])
    return ["kokoro", "gtts", *offline, "espeak"]


def probe(provider, cfg):
    """Synthesize one word for real. Cloud providers are only checked for a key, so nothing is billed."""
    keys = {"openai": "OPENAI_API_KEY", "azure": "AZURE_SUBSCRIPTION_KEY", "elevenlabs": "ELEVEN_API_KEY"}
    if provider in keys:
        return bool(os.environ.get(keys[provider])), f"key {keys[provider]} " + ("found (not test-called)" if os.environ.get(keys[provider]) else "is not set")
    if provider == "silent":
        return True, "no speech, timing only"
    if provider == "kokoro" and not all((VOICE_DIR / f).exists() for f in VOICE_FILES):
        return False, "not installed (run check_env.py --get-voice)"
    with tempfile.TemporaryDirectory() as d:
        out = Path(d, "a.mp3" if provider == "gtts" else "a.aiff" if provider == "say" else "a.wav")
        if provider == "gtts":
            cmd = [sys.executable, "-c", "import sys; from gtts import gTTS; gTTS('ready', lang=sys.argv[1], tld=sys.argv[2], timeout=15).save(sys.argv[3])", cfg.get("lang") or "en", cfg.get("tld") or "com", str(out)]
        elif provider == "kokoro":
            cmd = [sys.executable, "-c", "import sys, soundfile; from kokoro_onnx import Kokoro; a, r = Kokoro(sys.argv[1], sys.argv[2]).create('ready', voice=sys.argv[3]); soundfile.write(sys.argv[4], a, r)",
                   *[str(VOICE_DIR / f) for f in VOICE_FILES], cfg.get("voice") or "af_heart", str(out)]
        elif provider == "espeak":
            cmd = [shutil.which("espeak-ng") or shutil.which("espeak") or "espeak-ng", "-w", str(out), "ready"]
        elif provider == "say":
            cmd = ["say", "-o", str(out), "ready"]
        elif provider == "piper":
            cmd = [sys.executable, "-m", "piper", "-m", cfg.get("voice") or "", "-f", str(out), "--", "ready"]
        elif provider == "sapi":
            cmd = [sys.executable, "-c", "import sys, pyttsx3; e = pyttsx3.init(); e.save_to_file('ready', sys.argv[1]); e.runAndWait()", str(out)]
        else:
            return False, "unknown provider"
        ok, msg = run(cmd)
        if ok and out.exists() and out.stat().st_size > 200:
            return True, "test word synthesized"
        return False, (msg.splitlines() or ["no audio produced"])[-1][:160]


def tts(project):
    path = Path(project) / "explainer.json" if project else SKILL_DIR / "assets" / "explainer.json"
    conf = load(path)
    t = conf["tts"]
    chosen = None
    if t["provider"] != "auto":
        ok, msg = probe(t["provider"], t)
        row(f"TTS: {t['provider']}", ok, msg)
        chosen = t["provider"] if ok else None
    elif t.get("resolved"):
        ok, msg = probe(t["resolved"], t)
        row(f"TTS: {t['resolved']} (already chosen for this project)", ok, msg)
        chosen = t["resolved"]
    else:
        tried = []
        for c in candidates():
            ok, msg = probe(c, t)
            tried.append(f"{c}: {msg}")
            if ok:
                chosen = c
                break
        row(f"TTS: {chosen or 'none available'}", bool(chosen), "; ".join(tried))
    if project and chosen:
        t["resolved"] = chosen
        save(path, conf)
    if chosen == "espeak":
        print("NOTE: espeak sounds robotic and is for drafts only. Run --get-voice, set tts.resolved to \"kokoro\", and do not deliver a video with this voice unless the user agrees.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--project")
    ap.add_argument("--get-voice", action="store_true")
    ap.add_argument("--install", action="store_true")
    a = ap.parse_args()
    if a.get_voice:
        get_voice()
    missing = python_packages()
    if missing and a.install:
        pip_install(missing)
        rows.clear(); bad.clear()
        missing = python_packages()
    tools(); latex(); tts(a.project)
    w = max(len(n) for _, n, _ in rows)
    for s, n, i in rows:
        print(f"[{s}] {n:<{w}}  {i}")
    if missing:
        print(f"\nPython packages:  {sys.executable} -m pip install " + " ".join(f'"{m}"' for m in missing) + "   (or re-run with --install)")
    if set(bad) & {"Cairo", "Pango", "ffmpeg", "ffprobe", "LaTeX"} or any(b.startswith("TTS") for b in bad):
        print(f"System packages:  {SYS.get(OS, SYS['Linux'])}")
    print("\n" + ("NOT READY: " + ", ".join(bad) if bad else "READY"))
    sys.exit(1 if bad else 0)
