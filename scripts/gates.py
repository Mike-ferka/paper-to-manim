#!/usr/bin/env python3
"""Stage 5. Four gates per scene, with a retry budget.

  gates.py PROJECT --unit ID [--scene s01_name] [--reset]

  1 syntax     ast parse, allowed imports, class shape, outdated API names
  2 layout     fast silent dry run that measures every text and equation after every animation
  3 narration  one short spoken sentence per animated beat, transcript-safe, right length
  4 render     480p render with the real voice, stream check, contact sheet

Exit codes: 0 all passed | 1 a gate failed, fix and re-run | 3 retry budget used up, stop and report
"""
from __future__ import annotations
import argparse, ast, json, os, re, shutil, subprocess, sys, time
from pathlib import Path
from _common import BOOKMARK, clean, die, file_hash, load, narration_issues, parse_selection, project, save, scene_files, sentences, speech_seconds

MAX_RETRIES = 5
ALLOWED = {"manim", "manim_voiceover", "numpy", "math", "random", "itertools", "functools", "collections", "typing", "dataclasses",
           "__future__", "scipy", "theme", "video_kit", "shared"}
BANNED_CALLS = {"eval", "exec", "compile", "open", "__import__", "input", "globals", "breakpoint"}
# numpy and manim can touch the disk; scene code is written by a model from someone else's document, so refuse those calls.
FILE_ATTRS = {"load", "loadtxt", "genfromtxt", "fromfile", "tofile", "savetxt", "savez", "savez_compressed", "memmap", "DataSource",
              "ctypeslib", "f2py", "open_memmap", "environ", "system", "popen", "subprocess", "sys", "os", "read_text", "write_text", "read_bytes", "write_bytes"}
OLD_API = {"ShowCreation": "Create", "TextMobject": "Text or Tex", "TexMobject": "MathTex", "TexText": "Tex", "OldTex": "MathTex",
           "FadeInFromDown": "FadeIn(m, shift=UP)", "FadeInFrom": "FadeIn(m, shift=...)", "FadeOutAndShift": "FadeOut(m, shift=...)",
           "FadeInFromLarge": "FadeIn(m, scale=...)", "GraphScene": "Axes", "ShowPassingFlashAround": "Circumscribe", "CircleIndicate": "Indicate or Circumscribe",
           "ShowCreationThenDestruction": "ShowPassingFlash", "WiggleOutThenIn": "Wiggle", "DrawBorderThenFill2": "DrawBorderThenFill", "InteractiveScene": "VoiceoverScene"}
OLD_METHODS = {"get_graph": "plot", "get_parametric_curve": "plot_parametric_curve", "set_camera_orientation_to": "set_camera_orientation",
               "fix_in_frame": "add_fixed_in_frame_mobjects", "embed": "nothing; remove it"}


# --------------------------------------------------------------- gate 1
def gate_syntax(src: str, path: Path, scene: dict, root: Path):
    E, W = [], []
    try:
        tree = ast.parse(src, filename=str(path))
    except SyntaxError as e:
        line = (src.splitlines() + [""])[(e.lineno or 1) - 1]
        return [f"line {e.lineno}: {e.msg}\n    {line.strip()}"], W, None
    for n in ast.walk(tree):
        ln = getattr(n, "lineno", 0)
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            mods = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""]
            for m in mods:
                if m.split(".")[0] not in ALLOWED:
                    E.append(f"line {ln}: import of '{m}' is not allowed in a scene. Scenes may use: {', '.join(sorted(ALLOWED - {'__future__'}))}")
        elif isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in BANNED_CALLS:
            E.append(f"line {ln}: {n.func.id}() is not allowed in a scene")
        elif isinstance(n, ast.Attribute):
            if n.attr.startswith("__") and n.attr != "__init__":
                E.append(f"line {ln}: access to {n.attr} is not allowed in a scene")
            elif n.attr in FILE_ATTRS:
                E.append(f"line {ln}: .{n.attr} reaches files or the system, which a scene may not do")
            elif n.attr in OLD_METHODS:
                E.append(f"line {ln}: .{n.attr}() is not in current Manim Community; use {OLD_METHODS[n.attr]}")
        elif isinstance(n, ast.Name) and n.id in OLD_API:
            E.append(f"line {ln}: {n.id} is not in Manim Community; use {OLD_API[n.id]}")
    cls = next((n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == scene["class_name"]), None)
    if cls is None:
        return E + [f"class {scene['class_name']} not found (storyboard.json names it)"], W, None
    bases = [ast.unparse(b) for b in cls.bases]
    if "VoiceoverScene" not in bases or bases[:1] != ["ExplainerMixin"]:
        E.append(f"class {cls.name} must be declared as {cls.name}(ExplainerMixin, VoiceoverScene); found ({', '.join(bases)})")
    if not any(isinstance(f, ast.FunctionDef) and f.name == "construct" for f in cls.body):
        E.append(f"class {cls.name} has no construct() method")
    colored = {e["latex"]: e["id"] for e in load(root / "glossary.json")["entries"] if e.get("color") and e.get("latex")}
    for n in ast.walk(cls):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in ("MathTex", "Tex", "eq"):
            for s in (a.value for a in n.args if isinstance(a, ast.Constant) and isinstance(a.value, str)):
                bare = re.sub(r"\[\[\w+\]\]", " ", s)
                for tex, i in colored.items():
                    if re.search(r"(?<![A-Za-z\\{_])" + re.escape(tex) + r"(?![A-Za-z_^])", bare):
                        W.append(f"line {n.lineno}: '{tex}' is written directly; use eq(\"[[{i}]]\") so it keeps its book-wide color")
    return E, W, cls


# --------------------------------------------------------------- gate 3
def _is_self(call, name=None):
    return isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute) and isinstance(call.func.value, ast.Name) \
        and call.func.value.id == "self" and (name is None or call.func.attr == name)


def _exit_only(call):
    def out(a):
        if isinstance(a, ast.Starred):
            return isinstance(a.value, (ast.ListComp, ast.GeneratorExp)) and out(a.value.elt)
        return isinstance(a, ast.Call) and isinstance(a.func, ast.Name) and a.func.id in ("FadeOut", "Uncreate", "Unwrite", "ShrinkToCenter")
    return bool(call.args) and all(out(a) for a in call.args)


def spoken_blocks(tree_or_cls, constants=None):
    """[(line, raw text or None, with-node)] in source order."""
    out = []
    for n in ast.walk(tree_or_cls):
        if isinstance(n, ast.With):
            for it in n.items:
                c = it.context_expr
                if _is_self(c, "voiceover"):
                    arg = next((k.value for k in c.keywords if k.arg == "text"), c.args[0] if c.args else None)
                    if isinstance(arg, ast.Name) and arg.id in (constants or {}):
                        arg = constants[arg.id]
                    out.append((n.lineno, arg.value if isinstance(arg, ast.Constant) and isinstance(arg.value, str) else None, n))
    return sorted(out, key=lambda x: x[0])


def gate_narration(cls, scene, cfg):
    E, W = [], []
    methods = {f.name: f for f in ast.walk(cls) if isinstance(f, ast.FunctionDef) and f.name != "construct"}

    def helper(c):
        """Name of the scene's own method or local function that this call runs, if any."""
        if _is_self(c) and c.func.attr in methods:
            return c.func.attr
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id in methods:
            return c.func.id

    def plays(node, seen=frozenset()):
        n = 0
        for c in ast.walk(node):
            if _is_self(c, "play"):
                n += not _exit_only(c)
            elif (h := helper(c)) and h not in seen:
                n += plays(methods[h], seen | {h})
        return n

    blocks = spoken_blocks(cls)
    if not blocks:
        return ["the scene has no self.voiceover(...) block"], W
    covered, total = set(), 0.0
    for ln, text, node in blocks:
        covered |= {id(c) for c in ast.walk(node)}
        if text is None:
            E.append(f"line {ln}: voiceover text must be a plain string, not an f-string or expression, so the transcript matches the audio")
            continue
        errs, warns = narration_issues(text)
        short = clean(text)[:50]
        E += [f"line {ln}: narration \"{short}...\" {m}" for m in errs]
        W += [f"line {ln}: narration \"{short}...\" {m}" for m in warns]
        ns, na = len(sentences(text)), plays(node)
        if na == 0:
            E.append(f"line {ln}: \"{short}...\" has no self.play(...) inside its block, so nothing happens while it is spoken")
        elif ns > na:
            E.append(f"line {ln}: {ns} sentences but {na} animation(s); give every sentence its own voiceover block and action")
        elif na > ns + 3:
            W.append(f"line {ln}: {na} animations for one sentence; consider splitting it")
        marks = set(BOOKMARK.findall(text))
        waits = {c.args[0].value for c in ast.walk(node) if _is_self(c, "wait_until_bookmark") and c.args and isinstance(c.args[0], ast.Constant)}
        for m in waits - marks:
            E.append(f"line {ln}: waits for bookmark '{m}', which is not in the text")
        for m in marks - waits:
            W.append(f"line {ln}: bookmark '{m}' is never waited for")
        total += speech_seconds(text, cfg["timing"]["words_per_minute"])
    inside_helpers = set()
    for name, f in methods.items():  # helpers count as covered when every call to them is inside a voiceover
        calls = [c for c in ast.walk(cls) if helper(c) == name]
        if calls and all(id(c) in covered for c in calls):
            inside_helpers |= {id(c) for c in ast.walk(f)}
    for c in ast.walk(cls):
        if id(c) in covered or id(c) in inside_helpers:
            continue
        if _is_self(c, "play") and not _exit_only(c):
            E.append(f"line {c.lineno}: self.play(...) outside any voiceover block: something moves with no explanation. Only fade-outs may be silent.")
        elif _is_self(c, "add") and c.args:
            E.append(f"line {c.lineno}: self.add(...) outside a voiceover block: an object appears with no explanation")
    E += duration_issue(total, scene, cfg, "estimated")
    want = [clean(b["say"]) for b in scene.get("beats", [])]
    got = [clean(t or "") for _, t, _ in blocks]
    if want != got:
        i = next((i for i, (x, y) in enumerate(zip(want, got)) if x != y), min(len(want), len(got)))
        W.append(f"narration differs from storyboard.json from beat {i + 1} on ({len(want)} planned, {len(got)} in code); update whichever is out of date")
    return E, W


def duration_issue(secs, scene, cfg, kind):
    lo, hi, wpm = cfg["timing"]["min_seconds"], cfg["timing"]["max_seconds"], cfg["timing"]["words_per_minute"]
    slack = 0.1 if kind == "estimated" else 0.0
    if scene.get("duration_reason") or lo * (1 - slack) <= secs <= hi * (1 + slack):
        return []
    diff = lo - secs if secs < lo else secs - hi
    return [f"{kind} length is {secs:.0f}s; it must be {lo}-{hi}s. {'Add' if secs < lo else 'Cut'} about {diff * wpm / 60:.0f} words"
            + ("" if secs < lo else ", or split the scene in two")]


# --------------------------------------------------------------- running manim
def run_manim(root: Path, path: Path, cls: str, args, env=None, timeout=1800, media="build/media"):
    e = os.environ | {"PYTHONPATH": str(root), "COLUMNS": "240", "NO_COLOR": "1", "TERM": "dumb", "PYTHONWARNINGS": "ignore",
                      "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1"} | (env or {})
    cmd = [sys.executable, "-m", "manim", "render", "--disable_caching", "--progress_bar", "none", "--no_latex_cleanup",
           "--media_dir", str(root / media), *args, str(path), cls]
    try:
        r = subprocess.run(cmd, cwd=root, env=e, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + "\n" + r.stderr
    except subprocess.TimeoutExpired as x:
        dec = lambda b: b.decode("utf-8", "replace") if isinstance(b, bytes) else (b or "")
        return 124, dec(x.stdout) + dec(x.stderr) + f"\nTimeoutError: no result after {timeout}s. Look for an endless updater or loop."


HINTS = [
    (r"File [`']([\w\-]+\.(?:sty|cls|def|fd))' not found", "ENVIRONMENT: LaTeX file {0} is missing. Install it (tlmgr install, or the texlive-latex-extra / texlive-science package), or rewrite the equation without it."),
    (r"Undefined control sequence", "The LaTeX uses a command that is not defined. Fix the command, or add its package with TEX.add_to_preamble()."),
    (r"Missing \$ inserted|Missing \{|Extra \}|Double (?:sub|super)script", "The LaTeX is malformed. With eq('a', 'b') each part must be valid by itself, so do not split inside a fraction or braces."),
    (r"is not in the glossary", "Use an existing glossary id, or add the symbol with glossary.py merge."),
    (r"gTTSError|Failed to connect|TTS command failed|No voice chosen|401|quota", "ENVIRONMENT: narration failed, not the scene. Run check_env.py --project PROJECT; re-running unchanged code does not use a retry."),
    (r"NotImplementedError", "A beat from the skeleton has not been written yet."),
    (r"latex.*not found|dvisvgm.*not found|No such file or directory: '(?:latex|dvisvgm|ffmpeg)'", "ENVIRONMENT: a system tool is missing. Run check_env.py."),
    (r"unexpected keyword argument", "That argument does not exist in the installed Manim version. Check the class signature: python -c \"import manim, inspect; print(inspect.signature(manim.NAME.__init__))\""),
]


def manim_error(log: str, path: Path) -> str:
    lines = [l.rstrip() for l in log.splitlines()]
    out = []
    here = [re.search(rf"{re.escape(path.name)}:(\d+)", l) or re.search(rf"{re.escape(path.name)}\D+line (\d+)", l) for l in lines]
    nums = [int(m[1]) for m in here if m]
    if nums:
        src = path.read_text(encoding="utf-8").splitlines()
        n = nums[-1]
        if 0 < n <= len(src):
            out.append(f"at {path.name} line {n}: {src[n - 1].strip()}")
    exc = [i for i, l in enumerate(lines) if re.match(r"\s*(?:[\w.]+\.)?(?:\w*(?:Error|Exception|Interrupt|Exit)|AssertionError)\b\s*:?", l)]
    if exc:
        out += [l.strip() for l in lines[exc[-1]:exc[-1] + 6] if l.strip()]
    tex = [l.strip(" │") for l in lines if re.search(r"LaTeX (?:compilation )?error|^\s*! |Undefined control|not found\.|^\s*l\.\d+", l)]
    out += [l for l in dict.fromkeys(tex) if l not in out][:8]
    if not out:
        out = [l for l in lines if l.strip()][-12:]
    for rx, hint in HINTS:
        m = re.search(rx, log)
        if m:
            out.append("hint: " + hint.format(*m.groups()))
            break
    return "\n    ".join(out)


# --------------------------------------------------------------- gates 2 and 4
def gate_layout(root, path, scene, out):
    audit = out / "audit_layout.json"
    audit.unlink(missing_ok=True)
    code, log = run_manim(root, path, scene["class_name"], ["--dry_run", "-r", "426,240", "--fps", "4"],
                          {"EXPLAINER_AUDIT": str(audit), "EXPLAINER_TTS": "silent"}, timeout=900, media=f"build/{out.parent.name}/layout")  # own cache per unit, so units can be gated in parallel
    (out / "layout.log").write_text(log, encoding="utf-8")
    a = load(audit, {"errors": [], "warnings": [], "finished": False})
    E = list(a["errors"])
    if code or not a["finished"]:
        E.insert(0, "the scene crashed before layout could be checked fully:\n    " + manim_error(log, path))
    return E, a["warnings"]


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,channels,duration:format=duration",
                        "-of", "json", str(path)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr.strip())
    j = json.loads(r.stdout)
    s = {x["codec_type"]: x for x in j["streams"]}
    return float(j["format"]["duration"]), s


def find_video(media: Path, stem: str, cls: str):
    hits = [f for f in media.glob(f"videos/{stem}/*/{cls}.mp4")]
    return max(hits, key=lambda f: f.stat().st_mtime) if hits else None


def gate_render(root, path, scene, out, cfg):
    audit = out / "audit_render.json"
    audit.unlink(missing_ok=True)
    code, log = run_manim(root, path, scene["class_name"], ["-r", "854,480", "--fps", "15"], {"EXPLAINER_AUDIT": str(audit)}, media=f"build/{out.parent.name}/preview")
    (out / "render.log").write_text(log, encoding="utf-8")
    if code:
        return ["test render failed:\n    " + manim_error(log, path) + f"\n    full log: {out / 'render.log'}"], []
    vid = find_video(root / "build" / out.parent.name / "preview", path.stem, scene["class_name"])
    if vid is None:
        return ["test render finished but wrote no MP4"], []
    dur, st = probe(vid)
    E, W = [], [w for w in load(audit, {"warnings": []})["warnings"] if "silence" in w or "picture is still" in w]
    if "audio" not in st:
        E.append("the MP4 has no audio stream")
    E += duration_issue(dur, scene, cfg, "rendered")
    shutil.copy2(vid, out / "preview.mp4")
    n = 12  # contact sheet: one frame from the middle of each twelfth
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(vid), "-vf", f"fps={n / dur:.6f},scale=480:-1,tile=3x4:padding=6:color=gray",
                    "-frames:v", "1", str(out / "contact.png")], check=False)
    return E, W


# --------------------------------------------------------------- driver
def scene_hash(root, path):
    return file_hash(path, root / "shared.py", root / "video_kit.py")


def check(root, u, scene, path, cfg, reset=False):
    out = root / "build" / u["id"] / scene["id"]
    out.mkdir(parents=True, exist_ok=True)
    sf = out / "state.json"
    st = load(sf, {"failures": 0, "history": []})
    if reset:
        st = {"failures": 0, "history": []}
    if not path.exists():
        die(f"{path} is missing; run plan.py scaffold, then write the scene")
    h = scene_hash(root, path)
    if st.get("passed") == h:
        print(f"[{scene['id']}] already passed, unchanged")
        return 0
    if st["failures"] > MAX_RETRIES:
        print(f"[{scene['id']}] retry budget already used up; see {out / 'FAILED.md'}. Use --reset only if the user wants another round.")
        return 3
    repeat = st.get("last_failed") == h
    src = path.read_text(encoding="utf-8")
    results, warns, failed = [], [], None
    t0 = time.time()
    E, W, cls = gate_syntax(src, path, scene, root)
    steps = [("1 syntax", lambda: (E, W)), ("2 layout", lambda: gate_layout(root, path, scene, out)),
             ("3 narration", lambda: gate_narration(cls, scene, cfg)), ("4 render", lambda: gate_render(root, path, scene, out, cfg))]
    for name, fn in steps:
        e, w = fn()
        warns += [f"[{name}] {x}" for x in w]
        results.append((name, e))
        print(f"[{scene['id']}] gate {name}: {'FAIL' if e else 'pass'}")
        # Gates 2 and 3 are independent, so report both at once; nothing else can run on broken code.
        if e and (name[0] in "14" or name[0] == "3"):
            break
        if name[0] == "3" and any(x[1] for x in results):
            break
    errors = [(n, x) for n, e in results for x in e]
    for x in warns:
        print(f"  warning {x}")
    if not errors:
        st |= {"passed": h, "last_failed": None}
        save(sf, st)
        print(f"[{scene['id']}] ALL GATES PASSED in {time.time() - t0:.0f}s. Look at {out / 'contact.png'} before the final render.")
        return 0
    if not repeat:
        st["failures"] += 1
    st["last_failed"], st["passed"] = h, None
    st["history"].append({"failure": st["failures"], "errors": [f"[{n}] {x}" for n, x in errors]})
    save(sf, st)
    text = "\n".join(f"  [gate {n}] {x}" for n, x in errors)
    if st["failures"] > MAX_RETRIES:
        rep = [f"# {scene['id']} failed after {MAX_RETRIES} retries", "", f"File: {path}", ""]
        for i, x in enumerate(st["history"], 1):
            rep += [f"## Attempt {i}", *[f"- {e}" for e in x["errors"]], ""]
        (out / "FAILED.md").write_text("\n".join(rep), encoding="utf-8")
        print(f"\n=== STOP: {scene['id']} still fails after {MAX_RETRIES} retries ===\n{text}\nReport this to the user with {out / 'FAILED.md'}. Continue with the other scenes.")
        return 3
    print(f"\n=== REPAIR REQUEST for {path} (retry {st['failures']} of {MAX_RETRIES}) ===\n{text}\n"
          + ("Source is unchanged since the last failure, so no retry was used.\n" if repeat else "")
          + "Fix the causes above in the scene file, keep everything else as it is, then run the same command again.")
    return 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project"); ap.add_argument("--unit", required=True); ap.add_argument("--scene"); ap.add_argument("--reset", action="store_true")
    a = ap.parse_args()
    root, p = project(a.project)
    cfg = load(root / "explainer.json")
    codes = []
    for u in parse_selection(a.unit, p["units"]):
        pairs = [x for x in scene_files(root, u) if not a.scene or x[0]["id"] == a.scene]
        if not pairs:
            die(f"no scene {a.scene or ''} in {u['id']}")
        for s, f in pairs:
            codes.append(check(root, u, s, f, cfg, a.reset))
    sys.exit(1 if 1 in codes else 3 if 3 in codes else 0)
