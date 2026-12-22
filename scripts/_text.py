"""EPUB, Markdown and plain text -> blocks."""
from __future__ import annotations
import posixpath, re, urllib.parse
from pathlib import Path
from _mathml import mathml_to_latex

MATH_ENV = re.compile(r"^\s*\\begin\{(equation|align|gather|multline|eqnarray)\*?\}")


def _inline(el) -> str:
    out = ""
    for c in el.children:
        n = (getattr(c, "name", None) or "").split(":")[-1].lower()
        if not n:
            out += str(c)
        elif n == "math":
            out += f"${mathml_to_latex(c)}$"
        elif n == "sup":
            out += f"^{{{_inline(c)}}}"
        elif n == "sub":
            out += f"_{{{_inline(c)}}}"
        elif n == "img":
            out += f"[image: {c.get('alt') or ''}]"
        elif n == "br":
            out += " "
        elif n not in ("script", "style"):
            out += _inline(c)
    return re.sub(r"\s+", " ", out) if out.strip() else " "


def epub_blocks(path: Path, img_dir: Path):
    """Return (blocks, toc) with toc = [(level, title, block index)]."""
    from bs4 import BeautifulSoup
    from ebooklib import epub, ITEM_DOCUMENT
    book = epub.read_epub(str(path), options={"ignore_ncx": False})
    blocks, where = [], {}
    nfig = 0

    def image(el, base):
        nonlocal nfig
        href = posixpath.normpath(posixpath.join(posixpath.dirname(base), urllib.parse.unquote(el.get("src") or "")))
        item = book.get_item_with_href(href)
        if item is None:
            return None
        nfig += 1
        img_dir.mkdir(parents=True, exist_ok=True)
        name = f"fig{nfig:03d}{Path(href).suffix.lower()}"
        (img_dir / name).write_bytes(item.get_content())
        return name

    def mark(el, f):
        if el.get("id"):
            where.setdefault(f"{f}#{el['id']}", len(blocks))

    def walk(el, f):
        for c in el.children:
            n = (getattr(c, "name", None) or "").split(":")[-1].lower()
            if not n:
                if str(c).strip():
                    blocks.append({"type": "text", "text": " ".join(str(c).split())})
                continue
            mark(c, f)
            for d in c.find_all(id=True):
                if n in ("p", "h1", "h2", "h3", "h4", "h5", "h6"):
                    mark(d, f)
            if re.fullmatch(r"h[1-6]", n):
                blocks.append({"type": "heading", "level": int(n[1]), "text": _inline(c).strip()})
            elif n == "math":
                blocks.append({"type": "equation", "latex": mathml_to_latex(c), "label": None})
            elif n == "p":
                maths = c.find_all(lambda t: t.name.split(":")[-1].lower() == "math")
                rest = _inline(c)
                for m in maths:
                    rest = rest.replace(f"${mathml_to_latex(m)}$", "", 1)
                if maths and not re.search(r"[A-Za-z]{2}", rest):
                    for m in maths:
                        blocks.append({"type": "equation", "latex": mathml_to_latex(m), "label": None})
                elif c.find("img") and not c.get_text(strip=True):
                    for im in c.find_all("img"):
                        blocks.append({"type": "figure", "image": image(im, f), "caption": im.get("alt") or "", "text": ""})
                elif rest.strip() or maths:
                    blocks.append({"type": "text", "text": _inline(c).strip()})
            elif n == "figure":
                cap = c.find("figcaption")
                for im in c.find_all("img"):
                    blocks.append({"type": "figure", "image": image(im, f),
                                   "caption": _inline(cap).strip() if cap else im.get("alt") or "", "text": ""})
            elif n == "img":
                blocks.append({"type": "figure", "image": image(c, f), "caption": c.get("alt") or "", "text": ""})
            elif n == "pre":
                blocks.append({"type": "code", "text": c.get_text()})
            elif n in ("ul", "ol"):
                blocks.append({"type": "text", "text": "\n".join("- " + _inline(li).strip() for li in c.find_all("li", recursive=False))})
            elif n in ("table", "blockquote", "dl"):
                blocks.append({"type": "text", "text": _inline(c).strip()})
            elif n in ("nav", "script", "style", "head"):
                continue
            else:
                walk(c, f)

    for idref, _ in book.spine:
        item = book.get_item_with_id(idref)
        if item is None or item.get_type() != ITEM_DOCUMENT or isinstance(item, epub.EpubNav):
            continue
        f = item.get_name()
        where[f] = len(blocks)
        body = BeautifulSoup(item.get_content(), "lxml-xml").find("body")
        if body:
            walk(body, f)

    toc = []

    def flat(entries, lvl):
        for e in entries:
            node, kids = e if isinstance(e, tuple) else (e, [])
            href = urllib.parse.unquote(getattr(node, "href", "") or "")
            idx = where.get(href, where.get(href.split("#")[0]))
            if idx is None and kids:
                idx = -1
            if idx is not None:
                toc.append([lvl, (node.title or "").strip(), idx])
            flat(kids, lvl + 1)

    flat(book.toc, 1)
    for i in range(len(toc) - 2, -1, -1):  # a grouping entry with no link starts where its first child does
        if toc[i][2] == -1:
            toc[i][2] = toc[i + 1][2]
    meta = book.get_metadata("DC", "title")
    return blocks, [tuple(t) for t in toc if t[2] >= 0], (meta[0][0] if meta else path.stem)


def md_blocks(text: str, src_dir: Path | None = None, img_dir: Path | None = None) -> list[dict]:
    text = re.sub(r"\A---\n.*?\n(?:---|\.\.\.)\n", "", text.replace("\r\n", "\n"), flags=re.S)
    lines, blocks, para, i = text.split("\n"), [], [], 0

    def flush():
        if para:
            blocks.append({"type": "text", "text": "\n".join(para).strip()})
            para.clear()

    def equation(tex):
        m = re.search(r"\\tag\{([^}]*)\}", tex)
        blocks.append({"type": "equation", "latex": re.sub(r"\\tag\{[^}]*\}|\\label\{[^}]*\}", "", tex).strip(),
                       "label": m[1] if m else None})

    while i < len(lines):
        ln, s = lines[i], lines[i].strip()
        fence = re.match(r"(```+|~~~+)", s)
        opener = "$$" if s.startswith("$$") else r"\[" if s.startswith(r"\[") else None
        if fence:
            flush()
            j = i + 1
            while j < len(lines) and not lines[j].strip().startswith(fence[1]):
                j += 1
            blocks.append({"type": "code", "text": "\n".join(lines[i + 1:j])})
            i = j
        elif opener:
            flush()
            close, buf = ("$$" if opener == "$$" else r"\]"), s[2:]
            while close not in buf and i + 1 < len(lines):
                i += 1
                buf += "\n" + lines[i]
            tex, _, tail = buf.partition(close)
            equation(tex)
            if re.search(r"\w{2}", tail):
                para.append(tail.strip())
        elif MATH_ENV.match(ln):
            flush()
            env, buf = MATH_ENV.match(ln)[1], [ln]
            while not re.search(rf"\\end\{{{env}\*?\}}", lines[i]) and i + 1 < len(lines):
                i += 1
                buf.append(lines[i])
            body = re.sub(rf"\\(begin|end)\{{{env}\*?\}}", "", "\n".join(buf)).strip()
            equation(rf"\begin{{aligned}}{body}\end{{aligned}}" if "&" in body or r"\\" in body else body)
        elif m := re.match(r"(#{1,6})\s+(.*?)\s*#*\s*(\{[^}]*\})?$", ln):
            flush()
            blocks.append({"type": "heading", "level": len(m[1]), "text": m[2].strip()})
        elif s and i + 1 < len(lines) and not para and re.fullmatch(r"(=+|-{3,})", lines[i + 1].strip()):
            blocks.append({"type": "heading", "level": 1 if lines[i + 1].strip()[0] == "=" else 2, "text": s})
            i += 1
        elif m := re.fullmatch(r"!\[(.*?)\]\((\S+?)(?:\s+\".*\")?\)(\{.*\})?", s):
            flush()
            name = None
            f = (src_dir / m[2]) if src_dir and "://" not in m[2] else None
            if f and f.is_file() and img_dir:
                img_dir.mkdir(parents=True, exist_ok=True)
                (img_dir / f.name).write_bytes(f.read_bytes())
                name = f.name
            blocks.append({"type": "figure", "image": name, "caption": m[1], "text": ""})
        elif not s:
            flush()
        else:
            para.append(ln)
        i += 1
    flush()
    return blocks


def txt_blocks(text: str) -> list[dict]:
    """Plain text: a heading is a short standalone line that is a 'Chapter N', numbered, or ALL-CAPS title."""
    blocks = []
    for chunk in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        c = chunk.strip()
        if not c:
            continue
        first, _, rest = c.partition("\n")
        first, level = first.strip(), None
        if re.match(r"(chapter|part)\s+([\divxlc]+|[a-z]+)\b", first, re.I) and len(first) < 90:
            level = 1
            if rest and len(rest) < 90 and "\n" not in rest and re.fullmatch(r"chapter\s+\S+[.:]?", first, re.I):
                first, rest = f"{first.rstrip('.:')}: {rest.strip()}", ""
        elif (m := re.match(r"(\d+(?:\.\d+)*)\.?\s+[A-Z]", first)) and len(first) < 90 and not first.endswith("."):
            level = m[1].count(".") + 1
        elif len(first) < 70 and re.search(r"[A-Z]{3}", first) and first == first.upper():
            level = 1
        elif first.lower().rstrip(":") in ("abstract", "introduction", "conclusion", "references"):
            level = 1
        if level:
            blocks.append({"type": "heading", "level": level, "text": first})
            c = rest.strip()
        if c:
            blocks += md_blocks(c) if "$$" in c else [{"type": "text", "text": c}]
    return blocks
