"""Shared helpers: project paths, JSON IO, unit selection, narration rules."""
from __future__ import annotations
import hashlib, json, re, sys, unicodedata
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
ASSETS = SKILL_DIR / "assets"


def die(msg: str, code: int = 2):
    print(f"ERROR: {msg}", file=sys.stderr)
    raise SystemExit(code)


def load(path, default=None):
    path = Path(path)
    if not path.exists():
        if default is not None:
            return default
        die(f"{path} does not exist")
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        die(f"{path} is not valid JSON: {e}")


def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def slugify(text: str, n: int = 40) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:n].strip("-") or "untitled"


def project(path) -> tuple[Path, dict]:
    root = Path(path).resolve()
    return root, load(root / "project.json")


def parse_selection(spec: str, units: list[dict]) -> list[dict]:
    """'4', '1-3,5', 'all', or a unit id -> units in document order."""
    if spec.strip().lower() == "all":
        return [u for u in units if not u.get("skip")]
    wanted = set()
    for part in (p.strip() for p in spec.split(",") if p.strip()):
        m = re.fullmatch(r"(\d+)(?:-(\d+))?", part)
        if m:
            lo, hi = int(m[1]), int(m[2] or m[1])
            hits = {u["id"] for u in units if u.get("number") and lo <= u["number"] <= hi}
        else:
            hits = {u["id"] for u in units if u["id"] == part}
        if not hits:
            die(f"'{part}' matches nothing. Available: " +
                ", ".join(f"{u.get('number') or '-'}={u['id']}" for u in units))
        wanted |= hits
    return [u for u in units if u["id"] in wanted]


def file_hash(*paths) -> str:
    h = hashlib.sha256()
    for p in paths:
        p = Path(p)
        h.update(p.read_bytes() if p.exists() else b"-")
    return h.hexdigest()[:16]


def scene_files(root: Path, unit: dict) -> list[tuple[dict, Path]]:
    """(storyboard scene, python file) pairs in storyboard order."""
    sb = load(root / "units" / unit["id"] / "storyboard.json")
    return [(s, root / "units" / unit["id"] / "scenes" / f"{s['id']}.py") for s in sb["scenes"]]


# ------------------------------------------------------------ narration rules
BOOKMARK = re.compile(r"<bookmark\s+mark\s*=\s*['\"](\w+)['\"]\s*/>")
_ABBR = re.compile(r"\b(?:e\.g|i\.e|vs|Dr|Prof|Mr|Ms|Mrs|St|approx)\.", re.I)
MAX_WORDS, WARN_WORDS = 32, 26

_HARD = [
    (r"\$|\\[a-zA-Z(\[]|[_^{}]", "contains LaTeX or markup; write it the way a person would say it"),
    (r"[=<>≤≥≈∑∫∂∇√×·±→∞]", "contains a math symbol; say it in words ('equals', 'is less than')"),
    (r"[\u0370-\u03ff]", "contains a Greek letter; spell the name ('lambda')"),
    (r"\[\d+(?:\s*[,–-]\s*\d+)*\]|\bet al\b|\(\w[\w\s.&]*,?\s*\d{4}\)", "contains a citation"),
    (r"https?://|www\.", "contains a URL"),
    (r"\b(?:Eq(?:uation)?|Fig(?:ure)?|Table|Section|Sec)\.?\s*\(?\d", "points at a numbered item the viewer cannot see; describe it"),
    (r"\b(?:TODO|TBD|FIXME)\b", "contains a placeholder"),
    (r"^\s*[-*•#]", "starts like a bullet or heading, not a spoken sentence"),
]
_SOFT = [
    (r"\b(?:in this (?:video|section|chapter|paper),? we|let'?s (?:dive|delve)|without further ado|it is (?:important|worth) (?:to note|noting))\b", "is filler; start with the idea"),
    (r"\b(?:utili[sz]e|aforementioned|henceforth|wherein|thereby|whilst|heretofore)\b", "uses written-paper wording; say it plainly"),
    (r";", "uses a semicolon; split it into two beats"),
    (r"\b\w{18,}\b", "has a very long word that text-to-speech may stumble on"),
]


def clean(text: str) -> str:
    return " ".join(BOOKMARK.sub(" ", text).split())


def sentences(text: str) -> list[str]:
    t = _ABBR.sub(lambda m: m[0].replace(".", "\u0001"), clean(text))
    t = re.sub(r"(?<=\d)\.(?=\d)", "\u0001", t)
    return [s.replace("\u0001", ".").strip() for s in re.findall(r"[^.!?]+[.!?]*[\"')\]]*", t) if re.search(r"\w", s)]


def narration_issues(text: str) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one spoken block."""
    t = clean(text)
    errs = [m for rx, m in _HARD if re.search(rx, t, re.I if "Eq" in rx or "et al" in rx else 0)]
    warns = [m for rx, m in _SOFT if re.search(rx, t, re.I)]
    n = len(t.split())
    if n == 0:
        errs.append("is empty")
    elif n > MAX_WORDS:
        errs.append(f"is {n} words long (limit {MAX_WORDS}); split it into two beats")
    elif n > WARN_WORDS:
        warns.append(f"is {n} words long; under {WARN_WORDS} is easier to follow")
    if n and not re.search(r"[.!?][\"')]?$", t):
        warns.append("has no closing punctuation, so speech will not pause naturally")
    return errs, warns


def speech_seconds(text: str, wpm: float = 150.0) -> float:
    t = clean(text)
    return len(t.split()) * 60.0 / wpm + 0.25 * len(re.findall(r"[,.!?:]", t))
