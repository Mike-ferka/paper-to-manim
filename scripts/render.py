#!/usr/bin/env python3
"""Final export: one MP4 per scene, one stitched MP4 per chapter (or per paper), a transcript, and editable source.

  render.py PROJECT --units 4 | 1-3 | all [--scene s01_name] [--quality 720p|1080p|1440p|2160p] [--fps 30]
            [--force]          render scenes that have not passed the gates (for hand edits)
            [--allow-missing]  stitch without scenes that failed, and say which are missing

Safe to stop and re-run: finished scenes are skipped. Use --scene to render one at a time under a short time limit.
"""
from __future__ import annotations
import argparse, ast, shutil, subprocess, sys
from pathlib import Path
from _common import clean, die, file_hash, load, parse_selection, project, save, scene_files, slugify
from gates import find_video, manim_error, probe, run_manim, scene_hash, spoken_blocks

SIZE = {"480p": (854, 480), "720p": (1280, 720), "1080p": (1920, 1080), "1440p": (2560, 1440), "2160p": (3840, 2160)}


def narration(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    const = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    return [clean(t) if t else "[narration built at run time]" for _, t, _ in spoken_blocks(tree, const)]


def stitch(files: list[Path], out: Path):
    sig = lambda f: str([{k: v for k, v in s.items() if k != "duration"} for _, s in sorted(probe(f)[1].items())])
    total = sum(probe(f)[0] for f in files)
    out.unlink(missing_ok=True)
    if len({sig(f) for f in files}) == 1:
        lst = out.with_suffix(".txt.tmp")
        lst.write_text("".join("file '" + f.as_posix().replace("'", "'\\''") + "'\n" for f in files), encoding="utf-8")
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        lst.unlink()
        if r.returncode == 0 and abs(probe(out)[0] - total) < 0.5 + 0.1 * len(files):
            return probe(out)[0]
    s = probe(files[0])[1]["video"]  # different sizes, rates or codecs: re-encode to match the first scene
    w, h, fps = s["width"], s["height"], s["r_frame_rate"]
    f = "".join(f"[{i}:v]scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:-1:-1,setsar=1,fps={fps},format=yuv420p[v{i}];"
                f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo[a{i}];" for i in range(len(files)))
    f += "".join(f"[v{i}][a{i}]" for i in range(len(files))) + f"concat=n={len(files)}:v=1:a=1[v][a]"
    cmd = ["ffmpeg", "-y", "-loglevel", "error"] + [x for q in files for x in ("-i", str(q))] + \
          ["-filter_complex", f, "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "18", "-c:a", "aac", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        die(f"stitching failed: {r.stderr.strip()[-800:]}", 1)
    return probe(out)[0]


def source_name(p, u, f):
    """Paper sections share one source folder, so their scene files get the section prefix."""
    return f"{u['id'].split('-')[0]}_{f.name}" if p["kind"] == "paper" else f.name


def clock(s):
    return f"{int(s) // 60}:{int(s) % 60:02d}"


def main(a):
    root, p = project(a.project)
    cfg = load(root / "explainer.json")
    q, fps = a.quality or cfg["video"]["quality"], a.fps or cfg["video"]["fps"]
    if q not in SIZE:
        die(f"quality must be one of {', '.join(SIZE)}")
    w, h = SIZE[q]
    units = parse_selection(a.units, p["units"])
    problems, done = [], []  # done: (unit, scene, mp4, source)
    for u in units:
        out = root / "output" / u["id"]
        out.mkdir(parents=True, exist_ok=True)
        for s, f in scene_files(root, u):
            if a.scene and s["id"] != a.scene:
                continue
            b = root / "build" / u["id"] / s["id"]
            tag = scene_hash(root, f) + file_hash(root / "theme.py", root / "explainer.json") + f"{q}{fps}"
            mp4 = out / f"{s['id']}.mp4"
            if mp4.exists() and load(b / "final.json", {}).get("tag") == tag:
                print(f"{s['id']}: up to date")
                done.append((u, s, mp4, f)); continue
            if not a.force and (not f.exists() or load(b / "state.json", {}).get("passed") != scene_hash(root, f)):
                problems.append(f"{u['id']}/{s['id']}: has not passed the gates in its current form")
                print(f"{s['id']}: SKIPPED, not gated"); continue
            media = root / "build" / u["id"] / "final"
            code, log = run_manim(root, f, s["class_name"], ["-r", f"{w},{h}", "--fps", str(fps)], timeout=4 * 3600, media=media.relative_to(root))
            b.mkdir(parents=True, exist_ok=True)
            (b / "final.log").write_text(log, encoding="utf-8")
            vid = find_video(media, f.stem, s["class_name"])
            if code or vid is None:
                problems.append(f"{u['id']}/{s['id']}: final render failed: {manim_error(log, f)}")
                print(f"{s['id']}: FAILED"); continue
            shutil.copy2(vid, mp4)
            if vid.with_suffix(".srt").exists():
                shutil.copy2(vid.with_suffix(".srt"), mp4.with_suffix(".srt"))
            shutil.rmtree(vid.parent / "partial_movie_files" / s["class_name"], ignore_errors=True)
            dur, st = probe(mp4)
            if "audio" not in st:
                problems.append(f"{u['id']}/{s['id']}: rendered without audio")
            save(b / "final.json", {"tag": tag, "seconds": dur})
            print(f"{s['id']}: {clock(dur)} {q}{fps} -> {mp4.relative_to(root)}")
            done.append((u, s, mp4, f))
    if a.scene:
        print("Single scene only; run again without --scene to stitch.")
    else:
        groups = [("paper", p["title"], root / "output", done)] if p["kind"] == "paper" else \
                 [(u["id"], u["title"], root / "output" / u["id"], [d for d in done if d[0] is u]) for u in units]
        for name, title, out, ds in groups:
            planned = sum(len(scene_files(root, u)) for u in (units if name == "paper" else [x for x in units if x["id"] == name]))
            if not ds or (len(ds) < planned and not a.allow_missing):
                problems.append(f"{name}: not stitched, {planned - len(ds)} of {planned} scene(s) missing")
                continue
            if len(ds) < planned:
                problems.append(f"{name}: stitched WITHOUT {planned - len(ds)} scene(s)")
            if name == "paper":
                name = slugify(title)
            dur = stitch([d[2] for d in ds], out / f"{name}.mp4")
            t, txt = 0.0, [title, "=" * len(title), ""]
            src = out / "source"
            src.mkdir(exist_ok=True)
            for u, s, mp4, f in ds:
                txt += [f"[{clock(t)}] {s['title']}", "", " ".join(narration(f)), ""]
                t += probe(mp4)[0]
                shutil.copy2(f, src / source_name(p, u, f))
            (out / f"{name}_transcript.txt").write_text("\n".join(txt), encoding="utf-8")
            for f in ("video_kit.py", "theme.py", "shared.py", "explainer.json"):
                shutil.copy2(root / f, src / f)
            cmds = "\n".join(f"  manim -qh --disable_caching {source_name(p, d[0], d[3])} {d[1]['class_name']}" for d in ds)
            (src / "README.txt").write_text(f"Edit any scene, then render it from this folder:\n{cmds}\n\n"
                                            "Needs manim, manim-voiceover, LaTeX and ffmpeg, and for the default voice kokoro-onnx plus its model files (check_env.py --get-voice). The voice is set in explainer.json, colors in theme.py.\n", encoding="utf-8")
            print(f"\n{title}: {clock(dur)}, {len(ds)} scene(s) -> {(out / (name + '.mp4')).relative_to(root)}")
    for x in problems:
        print("PROBLEM:", x)
    return 1 if problems else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("--units", required=True); ap.add_argument("--scene")
    ap.add_argument("--quality"); ap.add_argument("--fps", type=int)
    ap.add_argument("--force", action="store_true"); ap.add_argument("--allow-missing", action="store_true")
    sys.exit(main(ap.parse_args()))
