#!/usr/bin/env python3
"""Compare autopilot runs.   bench_report.py RUNS_DIR OUT_DIR

RUNS_DIR holds one project folder per model. Writes report.md, and blind.html: the same work with model names hidden,
so a person can judge the videos before looking at key.txt.
"""
from __future__ import annotations
import html, json, random, shutil, sys
from pathlib import Path


def stats(r):
    sc = r["scenes"]
    out = sum(c["out"] for c in r["calls"] if c["model"] == r["model"])
    first_review = [next((x for x in s["reviews"] if isinstance(x, list)), None) for s in sc]
    return {
        "planned": len(sc),
        "passed": sum(s["passed"] for s in sc),
        "first": sum(bool(s["gate_runs"]) and not s["gate_runs"][0] for s in sc),
        "runs": sum(len(s["gate_runs"]) for s in sc) / max(1, len(sc)),
        "plans": sum(u["plan_attempts"] for u in r["units"]) / max(1, len(r["units"])),
        "serious": sum(p.get("severity") == "serious" for v in first_review if v for p in v),
        "left": sum(p.get("severity") == "serious" for s in sc if s["reviews"] and isinstance(s["reviews"][-1], list) for p in s["reviews"][-1]),
        "usd": r["usd"], "min": r["seconds"] / 60, "tokens": out,
    }


def main(runs, out):
    runs, out = Path(runs), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    R = [(p.parent, json.loads(p.read_text())) for p in sorted(runs.glob("**/autopilot.json"))]
    if not R:
        raise SystemExit(f"no autopilot.json under {runs}")
    md = ["# Model comparison", "", "| Model | Scenes passed | Passed first time | Gate runs per scene | Plan attempts | Serious visual problems: first / final | Cost | Cost per passed scene | Minutes |",
          "|---|---|---|---|---|---|---|---|---|"]
    for _, r in R:
        s = stats(r)
        md.append(f"| {r['model']} | {s['passed']}/{s['planned']} | {s['first']}/{s['planned']} | {s['runs']:.1f} | {s['plans']:.1f} | {s['serious']} / {s['left']} | "
                  f"${s['usd']:.2f} | {'$%.2f' % (s['usd'] / s['passed']) if s['passed'] else '-'} | {s['min']:.0f} |")
    md += ["", f"Equations were read and frames reviewed by `{R[0][1]['vision_model']}` in every run, so only the writer differs. Cost includes that model.",
           "", "The numbers show reliability and cost. Only watching the videos shows whether the explanations are good: open `blind.html` first.", ""]
    for _, r in R:
        md += [f"## {r['model']}", ""] + ([f"Stopped early: {r['stopped']}", ""] if r["stopped"] else [])
        for u in r["units"]:
            if not u["plan_ok"]:
                md.append(f"- `{u['id']}`: no valid storyboard after {u['plan_attempts']} attempts")
        for s in r["scenes"]:
            path = " -> ".join("+".join(g) if g else "pass" for g in s["gate_runs"])
            md.append(f"- `{s['id']}` {s['title']}: {path}")
            for x in (s["reviews"][-1] if s["reviews"] and isinstance(s["reviews"][-1], list) else []):
                md.append(f"  - {x.get('severity')}, beat {x.get('beat')}: {x.get('problem')}")
        md.append("")
    (out / "report.md").write_text("\n".join(md), encoding="utf-8")

    order = R[:]
    random.shuffle(order)
    key, cards = [], []
    for letter, (root, r) in zip("ABCDEFGH", order):
        key.append(f"{letter} = {r['model']}")
        d = out / letter
        d.mkdir(exist_ok=True)
        body = []
        for s in r["scenes"]:
            unit, sid = s["id"].split("/")
            vid, sheet = root / "output" / unit / f"{sid}.mp4", root / "build" / unit / sid / "beats.png"
            n = len(body) + 1
            body.append(f"<h3>{html.escape(s['title'])}{'' if s['passed'] else ' (did not pass)'}</h3>")
            if vid.exists():
                shutil.copy2(vid, d / f"{n}.mp4")
                body[-1] += f"<video controls preload=metadata src='{letter}/{n}.mp4'></video>"
            if sheet.exists():
                shutil.copy2(sheet, d / f"{n}.png")
                body[-1] += f"<details><summary>Frame after each sentence</summary><img src='{letter}/{n}.png' alt='frames'></details>"
        cards.append(f"<section><h2>Model {letter}</h2>{''.join(body) or '<p>No scenes.</p>'}</section>")
    (out / "key.txt").write_text("\n".join(key) + "\n", encoding="utf-8")
    (out / "blind.html").write_text("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Blind comparison</title>"
        "<style>body{font:16px/1.5 system-ui;max-width:960px;margin:2rem auto;padding:0 1rem;background:#fff;color:#1b1f24}video,img{width:100%;border-radius:6px}"
        "section{border-top:2px solid #ccc;margin-top:2rem}</style><h1>Blind comparison</h1><p>Judge each set, then open key.txt to see which model made it. "
        "Ask: is the math right, does each picture match its sentence, and would you learn from it?</p>" + "".join(cards), encoding="utf-8")
    print((out / "report.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main(*sys.argv[1:3])
