#!/usr/bin/env python3
"""Prove the gates work on this machine: one good scene must pass, each planted fault must be caught by the right gate.

  selftest.py [--keep]     takes a few minutes; uses a silent voice, needs no network
"""
from __future__ import annotations
import contextlib, io, re, shutil, sys, tempfile
from pathlib import Path
from _common import load, save
import gates, ingest, render
import argparse

GOOD = '''from manim import *
from theme import COLORS, SYMBOLS
from video_kit import *
import shared


class Demo(ExplainerMixin, VoiceoverScene):
    def construct(self):
        with self.voiceover(text="A rate tells us how fast something grows.") as tracker:
            rate = eq("[[rate]] = 2", size=72)
            self.play(Write(rate), run_time=tracker.duration)
        with self.voiceover(text="Double the rate <bookmark mark='A'/> and the growth doubles too.") as tracker:
            self.wait_until_bookmark("A")
            self.play(rate.animate.scale(1.5), run_time=1)
        self.clear_stage()
'''
W = "            self.play(Write(rate), run_time=tracker.duration)"
CASES = [  # name, old text, new text, gate that must fail, text that must appear in the report
    ("syntax error", "as tracker:\n            rate", "as tracker\n            rate", "1 syntax", "line 9"),
    ("forbidden import", "import shared", "import shared, os", "1 syntax", "'os' is not allowed"),
    ("file access through numpy", W, W + '\n            np.fromfile("x")', "1 syntax", "reaches files"),
    ("old 3b1b API", "Write(rate)", "ShowCreation(rate)", "1 syntax", "use Create"),
    ("text off screen", W, W + "\n            self.play(rate.animate.shift(RIGHT * 7))", "2 layout", "past the right edge"),
    ("overlapping text", W, W + '\n            self.play(Write(txt("overlap")))', "2 layout", "overlaps"),
    ("runtime exception", W, W + "\n            1 / 0", "2 layout", "ZeroDivisionError"),
    ("undefined LaTeX", '= 2"', r'= \\nosuchmacro"', "2 layout", "not defined"),
    ("missing LaTeX package", "    def construct(self):\n", '    def construct(self):\n        TEX.add_to_preamble(r"\\usepackage{nosuchpkg}")\n', "2 layout", "nosuchpkg.sty is missing"),
    ("unknown symbol", "[[rate]]", "[[speed]]", "2 layout", "not in the glossary"),
    ("LaTeX in narration", "how fast something", "how $x$ something", "3 narration", "LaTeX or markup"),
    ("speech with no action", W, "            pass", "3 narration", "nothing happens while it is spoken"),
    ("silent action", "        self.clear_stage()", "        self.play(Indicate(rate))\n        self.clear_stage()", "3 narration", "no explanation"),
    ("two sentences, one action", "how fast something grows.", "how fast. Things grow.", "3 narration", "2 sentences but 1"),
    ("unknown bookmark", 'bookmark("A")', 'bookmark("B")', "3 narration", "bookmark 'B'"),
]


def main(keep):
    tmp = Path(tempfile.mkdtemp(prefix="explainer_selftest_"))
    (tmp / "doc.md").write_text("# Growth\n\nA rate matters because it sets the pace of change.\n\n# Decay\n\nThe reverse also happens in many systems.\n")
    root = tmp / "p"
    quiet = io.StringIO()
    with contextlib.redirect_stdout(quiet):
        ingest.cmd_init(argparse.Namespace(file=str(tmp / "doc.md"), project=str(root), kind="book", title=None))
        cfg = load(root / "explainer.json")
        cfg["tts"]["resolved"] = "silent"
        save(root / "explainer.json", cfg)
        import glossary
        glossary.merge(root, [{"id": "rate", "latex": "r", "spoken": "the rate", "meaning": "speed of growth", "unit": "ch01-growth"}])
    u = load(root / "project.json")["units"][0]
    scene = {"id": "s01_demo", "class_name": "Demo", "title": "Demo", "concept": "c", "duration_reason": "self-test", "beats": []}
    save(root / "units" / u["id"] / "storyboard.json", {"scenes": [scene, scene | {"id": "s02_demo"}]})
    d = root / "units" / u["id"] / "scenes"
    d.mkdir(parents=True)
    f = d / "s01_demo.py"
    (d / "s02_demo.py").write_text(GOOD)
    bad = 0

    def attempt(src, reset=True):
        f.write_text(src)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = gates.check(root, u, scene, f, cfg, reset)
        return code, out.getvalue()

    def report(name, ok, detail=""):
        nonlocal bad
        bad += not ok
        print(f"[{'ok  ' if ok else 'FAIL'}] {name}" + ("" if ok else f"\n{detail}"), flush=True)

    code, out = attempt(GOOD)
    report("good scene passes all four gates", code == 0, out)
    for name, a, b, gate, needle in CASES:
        assert a in GOOD, name
        code, out = attempt(GOOD.replace(a, b, 1))
        report(f"{name} -> gate {gate}", code == 1 and f"gate {gate}: FAIL" in out and needle in out, out)
    broken = GOOD.replace("grows.", "grows", 1).replace("Write(rate)", "ShowCreation(rate)")
    codes = [attempt(broken + f"# try {i}\n", reset=i == 0)[0] for i in range(6)]
    report("stops after five retries and writes FAILED.md", codes == [1] * 5 + [3] and (root / "build" / u["id"] / "s01_demo" / "FAILED.md").exists(), str(codes))
    attempt(broken)
    for _ in range(2):
        attempt(broken, reset=False)
    report("re-running unchanged code uses no retry", load(root / "build" / u["id"] / "s01_demo" / "state.json")["failures"] == 1)
    attempt(GOOD)
    ns = argparse.Namespace(project=str(root), units="1", scene=None, quality="480p", fps=15, force=False, allow_missing=False)
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = render.main(ns)
    report("refuses to export a scene that was not gated", code == 1 and "has not passed the gates" in out.getvalue(), out.getvalue())
    ns.force = True
    with contextlib.redirect_stdout(io.StringIO()) as out:
        code = render.main(ns)
    o = root / "output" / u["id"]
    want = ["s01_demo.mp4", "s02_demo.mp4", f"{u['id']}.mp4", f"{u['id']}_transcript.txt", "source/s01_demo.py", "source/video_kit.py"]
    report("exports scenes, stitched chapter, transcript and source", code == 0 and all((o / w).exists() for w in want), out.getvalue())
    print(f"\n{'SELF-TEST PASSED' if not bad else f'{bad} CHECK(S) FAILED'}")
    if keep or bad:
        print("files kept in", tmp)
    else:
        shutil.rmtree(tmp, ignore_errors=True)
    return bool(bad)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--keep", action="store_true")
    sys.exit(main(ap.parse_args().keep))
