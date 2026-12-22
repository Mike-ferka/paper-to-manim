#!/usr/bin/env python3
"""Stages 2-4 helpers.

  plan.py lint PROJECT --unit ID       check concepts.json and storyboard.json before any code is written
  plan.py scaffold PROJECT --unit ID   write one Python skeleton per scene from the storyboard (never overwrites)
"""
from __future__ import annotations
import argparse, re, sys
from _common import die, load, narration_issues, parse_selection, project, sentences, speech_seconds

MOTION = {"geometry", "derivation", "state-transition", "cause-effect", "process", "comparison"}


def lint(root, p, u, cfg):
    d = root / "units" / u["id"]
    E, W = [], []
    con, sb = load(d / "concepts.json"), load(d / "storyboard.json")
    eqs = {e["id"]: e for e in load(d / "equations.json", [])}
    gloss = {e["id"] for e in load(root / "glossary.json")["entries"]}
    cs = con.get("concepts", [])
    ids = {c.get("id") for c in cs}
    if not 2 <= len(cs) <= 4 and not con.get("count_reason"):
        E.append(f"concepts.json: {len(cs)} concepts; choose 2 to 4, or add \"count_reason\" (for example, a very short section)")
    for c in cs:
        n = f"concept {c.get('id')}"
        if c.get("motion_type") not in MOTION:
            E.append(f"{n}: motion_type must be one of {', '.join(sorted(MOTION))}")
        if len(c.get("why_motion", "").split()) < 6:
            E.append(f"{n}: why_motion must say what moves and what that shows")
        for q in c.get("equations", []):
            if q not in eqs:
                E.append(f"{n}: unknown equation {q}")
            elif not eqs[q]["latex"].strip():
                E.append(f"{n}: {q} has no LaTeX yet; open {eqs[q]['image']}, transcribe it into equations.json and set needs_transcription to false")
            elif eqs[q].get("needs_transcription"):
                E.append(f"{n}: {q} is still marked needs_transcription; compare it with {eqs[q]['image']} and set it to false")
        for g in c.get("glossary", []):
            if g not in gloss:
                E.append(f"{n}: glossary id '{g}' is not defined; run glossary.py merge first")
    scenes = sb.get("scenes", [])
    if not scenes:
        E.append("storyboard.json has no scenes")
    seen, used = set(), set()
    t = cfg["timing"]
    for s in scenes:
        sid = s.get("id", "?")
        if not re.fullmatch(r"s\d\d_[a-z0-9_]+", sid):
            E.append(f"{sid}: scene id must look like s01_short_name")
        if sid in seen:
            E.append(f"{sid}: duplicate id")
        seen.add(sid)
        if not re.fullmatch(r"[A-Z]\w+", s.get("class_name", "")):
            E.append(f"{sid}: class_name must be CamelCase")
        if s.get("concept") not in ids:
            E.append(f"{sid}: concept '{s.get('concept')}' is not in concepts.json")
        used.add(s.get("concept"))
        beats = s.get("beats", [])
        secs = sum(speech_seconds(b.get("say", ""), t["words_per_minute"]) for b in beats)
        lo, hi = round(t["min_seconds"] * 1.1), t["max_seconds"]  # real voices often read a little faster than the estimate
        if not lo <= secs <= hi:
            msg = f"{sid}: about {secs:.0f}s of narration; plan for {lo}-{hi}s" + (f" (add about {(lo - secs) * t['words_per_minute'] / 60:.0f} words)" if secs < lo else "")
            (W if s.get("duration_reason") else E).append(msg + ("" if s.get("duration_reason") else " (or add \"duration_reason\")"))
        live: dict[str, int] = {}
        crowded = (0, 0)
        for i, b in enumerate(beats, 1):
            n = f"{sid} beat {i}"
            errs, warns = narration_issues(b.get("say", ""))
            E += [f"{n}: narration {m}" for m in errs]
            W += [f"{n}: narration {m}" for m in warns]
            if len(sentences(b.get("say", ""))) > 1:
                E.append(f"{n}: has {len(sentences(b['say']))} sentences; use one sentence per beat so each has its own action")
            if len(b.get("action", "").split()) < 3:
                E.append(f"{n}: 'action' must describe what moves on screen")
            for o in b.get("exit", []):
                if o not in live:
                    E.append(f"{n}: '{o}' leaves but was never on screen")
                live.pop(o, None)
            for o in b.get("uses", []):
                if o not in live and o not in b.get("enter", []):
                    E.append(f"{n}: uses '{o}', which is not on screen")
                elif o in live:
                    live[o] = i
            for o in b.get("enter", []):
                if o in live:
                    E.append(f"{n}: '{o}' enters but is already on screen")
                live[o] = i
            if not (b.get("enter") or b.get("exit") or b.get("uses")):
                E.append(f"{n}: nothing enters, leaves or is used, so the sentence has no visual")
            for o, last in live.items():
                if i - last == 5 and o not in s.get("persistent", []):
                    W.append(f"{n}: '{o}' has not been used for 5 beats; exit it or list it under 'persistent'")
            crowded = max(crowded, (len(live), i))
        if crowded[0] > 7:
            W.append(f"{sid} beat {crowded[1]}: {crowded[0]} objects on screen; more than 7 is hard to follow")
        print(f"  {sid}: {len(beats)} beats, about {secs:.0f}s")
    for c in ids - used:
        W.append(f"concept '{c}' has no scene")
    return E, W


SKELETON = '''"""{title}

Unit: {unit}. Generated from storyboard.json; safe to edit by hand.
"""
from manim import *

from theme import COLORS, SYMBOLS
from video_kit import *
import shared


class {cls}({bases}):
    def construct(self):
{body}
'''


def scaffold(root, u):
    d = root / "units" / u["id"]
    (d / "scenes").mkdir(exist_ok=True)
    for s in load(d / "storyboard.json")["scenes"]:
        f = d / "scenes" / f"{s['id']}.py"
        if f.exists():
            print(f"  keep {f.name} (already exists)")
            continue
        body = []
        for i, b in enumerate(s["beats"], 1):
            body += [f"        # Beat {i}: {b['action']}"]
            for k in ("enter", "uses", "exit"):
                if b.get(k):
                    body.append(f"        #   {k}: {', '.join(b[k])}")
            body += [f"        with self.voiceover(text={b['say']!r}) as tracker:",
                     f"            raise NotImplementedError('beat {i}')", ""]
        bases = "ExplainerMixin, VoiceoverScene" + "".join(f", {x}" for x in s.get("extra_bases", []))
        f.write_text(SKELETON.format(title=s["title"], unit=u["id"], cls=s["class_name"], bases=bases, body="\n".join(body).rstrip()), encoding="utf-8")
        print(f"  wrote {f.relative_to(root)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["lint", "scaffold"])
    ap.add_argument("project")
    ap.add_argument("--unit", required=True)
    a = ap.parse_args()
    root, p = project(a.project)
    failed = False
    for u in parse_selection(a.unit, p["units"]):
        print(u["id"])
        E, W = lint(root, p, u, load(root / "explainer.json"))
        for w in W:
            print("  warning:", w)
        for e in E:
            print("  ERROR:", e)
        if E:
            failed = True
        elif a.cmd == "scaffold":
            scaffold(root, u)
        print(f"  {'FAILED' if E else 'ok'}: {len(E)} error(s), {len(W)} warning(s)")
    sys.exit(failed)
