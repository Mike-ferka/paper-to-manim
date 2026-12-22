"""PDF -> blocks. Layout classes come from pymupdf4llm; order, equations and scripts are handled here because
text extraction alone loses sub/superscripts and can interleave two-column pages."""
from __future__ import annotations
import contextlib, io, os, re
from pathlib import Path
from statistics import median

MATHFONT = re.compile(r"CMMI|CMSY|CMEX|CMBSY|MSBM|MSAM|EUFM|RSFS|LMMath|Math|STIX.*(It|Sym)|Symbol|MT(MI|SY|EX)|NewTXMI|txsy", re.I)
LABEL = re.compile(r"\((\d+(?:\.\d+)*[a-z]?|[A-Z]\.\d+)\)\s*$")
CAPTION = re.compile(r"^\W*(fig(?:ure)?|table)\.?\s*[\dIVX]+", re.I)
DROP = {"page-header", "page-footer"}


def _spans(page, bbox=None):
    import pymupdf
    clip = pymupdf.Rect(bbox) + (-1, -1, 1, 1) if bbox else None
    out = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            for s in l["spans"]:
                if not s["text"].strip():
                    continue
                x0, y0, x1, y1 = s["bbox"]
                if clip and not clip.contains(pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)):
                    continue
                out.append(s)
    return out


def _is_ocr(spans):
    return bool(spans) and all("glyphless" in s["font"].lower() for s in spans)


OCR_ROMAN = re.compile(r"^\W*([IVXl1|]{1,5})\s*[.,]\s+(?=[A-Z][a-z])")
OCR_NAMED = re.compile(r"^\W*(Abstract|References|Appendix\s+[\w|]+)\b", re.I)


def ocr_heading(txt):
    """Section titles in OCR text, repairing numerals such as 'Il.' and 'lll.'. Returns the clean title or None."""
    if len(txt) > 90 or txt.rstrip().endswith((".", ",", ";")):
        return None
    if m := OCR_ROMAN.match(txt):
        return re.sub(r"[l1|]", "I", m[1]) + ". " + txt[m.end():].strip()
    return txt.strip() if OCR_NAMED.match(txt) and len(txt.split()) < 12 else None


def _ocr_split(page, boxes):
    """Layout models often swallow a scanned heading into the paragraph below it. Cut such boxes at the heading line."""
    lines = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            if _is_ocr(l["spans"]):
                lines.append((l["bbox"], " ".join(s["text"].strip() for s in l["spans"]).strip()))
    heads = []
    for bb, t in lines:
        if not ocr_heading(t):
            continue
        h = bb[3] - bb[1]
        for nb, nt in lines:  # a title that wraps onto a short second line
            if 0 < nb[1] - bb[1] < 2 * h and abs(nb[0] - bb[0]) < h and len(nt.split()) <= 5 and nt[:1].isupper() and nt[-1:].isalpha():
                bb = (min(bb[0], nb[0]), bb[1], max(bb[2], nb[2]), nb[3])
        heads.append(bb)
    for hb in heads:
        out, mid = [], ((hb[0] + hb[2]) / 2, (hb[1] + hb[3]) / 2)
        for c, b in boxes:
            if c in ("text", "section-header", "list-item") and b[0] - 5 <= mid[0] <= b[2] + 5 and b[1] - 2 <= mid[1] <= b[3] + 2:
                out += [(c, p) for p in ((b[0], b[1], b[2], hb[1]), (b[0], hb[3], b[2], b[3])) if p[3] - p[1] > 5]
            else:
                out.append((c, b))
        boxes = out + [("section-header", hb)]
    return boxes


def _is_math(s):
    return bool(MATHFONT.search(s["font"]))


def text_of(page, bbox) -> str:
    """Rebuild text, restoring sub/superscripts as _{ } and ^{ } and wrapping math-font runs in $...$."""
    spans = _spans(page, bbox)
    if not spans:
        return ""
    if _is_ocr(spans):  # glyph sizes and baselines are noise in OCR, so no script or math guessing
        t = ""
        for s in spans:
            w = s["text"].strip()
            t = t[:-1] + w if t.endswith("-") and w[:1].islower() else (t + " " + w).strip()
        return re.sub(r"\s+", " ", t)
    body = median([s["size"] for s in spans for _ in s["text"]])
    rows: list[dict] = []
    big = [s for s in spans if s["size"] >= 0.82 * body]
    for s in sorted(big, key=lambda s: (s["origin"][1], s["bbox"][0])):
        row = next((r for r in rows if abs(r["y"] - s["origin"][1]) < 0.35 * body), None)
        if row is None:
            row = {"y": s["origin"][1], "items": []}
            rows.append(row)
        row["items"].append((s["bbox"][0], "", s))
    for s in spans:
        if s["size"] >= 0.82 * body:
            continue
        if not rows:
            rows.append({"y": s["origin"][1], "items": []})
        row = min(rows, key=lambda r: abs(r["y"] - 0.15 * body - s["origin"][1]))
        row["items"].append((s["bbox"][0], "^" if s["origin"][1] < row["y"] - 0.5 else "_", s))
    lines = []
    for r in sorted(rows, key=lambda r: r["y"]):
        out, math, script, prev_x = "", False, "", None
        for x, kind, s in sorted(r["items"], key=lambda i: i[0]):
            t = s["text"]
            m = _is_math(s) or bool(kind)
            gap = prev_x is not None and x - prev_x > 0.18 * body
            if script and kind != script:
                out, script = out + "}", ""
            if m and not math:
                out += (" " if gap and not out.endswith(" ") else "") + "$"
            elif math and not m:
                out = out.rstrip() + "$" + (" " if gap or t.startswith(" ") else "")
            elif gap and not kind and not out.endswith(" "):
                out += " "
            if kind and script != kind:
                out += kind + "{"
                script = kind
            out += t.strip() if kind else t
            math, prev_x = m, s["bbox"][2]
        lines.append((out + ("}" if script else "") + ("$" if math else "")).strip())
    text = ""
    for ln in lines:
        if text.endswith("-") and ln[:1].islower():
            text = text[:-1] + ln
        else:
            text += ("\n" if text else "") + ln
    text = re.sub(r"\$(\s*)([^$]*?)(\s*)\$", r"\1$\2$\3", re.sub(r"\s+", " ", text))
    joined = None
    while joined != text:  # "$x$ = (1$ - y$)" -> one math run
        joined, text = text, re.sub(r"\$([^$]*)\$([\d\s=()\[\]+\-/|<>]{1,8})\$([^$]*)\$", r"$\1\2\3$", text)
    return re.sub(r"\s+", " ", text).strip()


def _gutter(page):
    """x position between two columns, or None for a one-column page."""
    w, mid = page.rect.width, page.rect.width / 2
    L = R = X = 0
    left_edge, right_edge = [], []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            x0, _, x1, _ = l["bbox"]
            if x1 - x0 < 0.15 * w:
                continue
            if x1 <= mid + 6:
                L += 1; left_edge.append(x1)
            elif x0 >= mid - 6:
                R += 1; right_edge.append(x0)
            else:
                X += 1
    if L >= 4 and R >= 4 and X < 0.4 * (L + R):
        return (max(left_edge) + min(right_edge)) / 2
    return None


def _split_across(page, cls, bbox, g):
    """A layout box that merges unrelated content from both columns is split at the gutter."""
    if g is None or bbox[0] > g - 5 or bbox[2] < g + 5:
        return [(cls, bbox)]
    sp = _spans(page, bbox)
    if any(s["bbox"][0] < g - 2 and s["bbox"][2] > g + 2 for s in sp):
        return [(cls, bbox)]
    left = [s for s in sp if s["bbox"][2] <= g + 2]
    right = [s for s in sp if s["bbox"][0] >= g - 2]
    if not left or not right:
        return [(cls, bbox)]
    out = []
    for part in (left, right):
        bb = (min(s["bbox"][0] for s in part), min(s["bbox"][1] for s in part),
              max(s["bbox"][2] for s in part), max(s["bbox"][3] for s in part))
        out.append((_guess(part, 1e9) if cls in ("formula", "text") else cls, bb))
    return out


def _guess(spans, body):
    n = sum(len(s["text"].strip()) for s in spans) or 1
    math = sum(len(s["text"].strip()) for s in spans if _is_math(s) or re.fullmatch(r"[\d\s=+\-()\[\].,|/]+", s["text"]))
    text = " ".join(s["text"] for s in spans)
    words = len(re.findall(r"[A-Za-z]{4,}", text))
    if math / n > 0.55 and words <= 3:
        return "formula"
    if max(s["size"] for s in spans) > 1.15 * body and len(text) < 120:
        return "section-header"
    return "text"


def _fallback_boxes(page):
    all_sp = _spans(page)
    if not all_sp:
        return []
    body = median([s["size"] for s in all_sp for _ in s["text"]])
    boxes = []
    for b in page.get_text("dict")["blocks"]:
        if b["type"] == 1:
            boxes.append(("picture", b["bbox"]))
            continue
        sp = [s for l in b["lines"] for s in l["spans"] if s["text"].strip()]
        if sp:
            bold = all(s["flags"] & 16 for s in sp) and len(" ".join(s["text"] for s in sp)) < 90
            boxes.append(("section-header" if bold else _guess(sp, body), b["bbox"]))
    return boxes


def _order(boxes, g):
    if g is None:
        return sorted(boxes, key=lambda b: (round(b[1][1] / 4), b[1][0]))
    out, band = [], []

    def flush():
        out.extend(sorted((b for b in band if (b[1][0] + b[1][2]) / 2 < g), key=lambda b: b[1][1]))
        out.extend(sorted((b for b in band if (b[1][0] + b[1][2]) / 2 >= g), key=lambda b: b[1][1]))
        band.clear()

    for b in sorted(boxes, key=lambda b: b[1][1]):
        x0, _, x1, _ = b[1]
        if x0 < g - 10 and x1 > g + 10:
            flush()
            out.append(b)
        else:
            band.append(b)
    flush()
    return out


def page_boxes(doc, pages) -> dict[int, list]:
    """{page index: [(class, bbox)]} from pymupdf4llm's layout model, else font heuristics."""
    try:
        sink = io.StringIO()
        with contextlib.redirect_stdout(sink), contextlib.redirect_stderr(sink):
            import pymupdf
            import pymupdf4llm
            with contextlib.suppress(Exception):
                pymupdf.set_messages(path=os.devnull)
            chunks = pymupdf4llm.to_markdown(doc, pages=list(pages), page_chunks=True)
        res = {p: [(b["class"], tuple(b["bbox"])) for b in c.get("page_boxes", [])] for p, c in zip(pages, chunks)}
        return {p: res.get(p) or _fallback_boxes(doc[p]) for p in pages}
    except Exception as e:  # layout model unavailable or incompatible version
        print(f"note: pymupdf4llm layout not used ({type(e).__name__}: {e}); using font heuristics")
        return {p: _fallback_boxes(doc[p]) for p in pages}


def extract(doc, pages, crop_dir: Path, dpi=220) -> list[dict]:
    import pymupdf
    crop_dir.mkdir(parents=True, exist_ok=True)
    blocks: list[dict] = []
    counts = {"eq": 0, "fig": 0}

    def crop(page, bbox, kind):
        counts[kind] += 1
        f = crop_dir / f"{kind}{counts[kind]:03d}.png"
        r = (pymupdf.Rect(bbox) + (-8, -6, 8, 6)) & page.rect
        page.get_pixmap(clip=r, dpi=dpi).save(f)
        return f.name

    for pno, boxes in page_boxes(doc, pages).items():
        page = doc[pno]
        g = _gutter(page)
        boxes = _ocr_split(page, boxes)
        parts = [p for c, bb in boxes if c not in DROP for p in _split_across(page, c, bb, g)]
        for cls, bb in _order(parts, g):
            txt = text_of(page, bb)
            base = {"page": pno + 1}
            if cls not in ("picture", "table", "formula") and _is_ocr(_spans(page, bb)):
                head = ocr_heading(txt)
                cls = "section-header" if head else "text" if cls == "section-header" else cls
                txt = head or txt
            if cls == "picture":
                blocks.append(base | {"type": "figure", "image": crop(page, bb, "fig"), "text": ""})
            elif cls == "table":
                blocks.append(base | {"type": "figure", "image": crop(page, bb, "fig"), "text": "(table) " + txt[:400]})
            elif cls == "formula":
                m = LABEL.search(txt.replace("$", ""))
                blocks.append(base | {"type": "equation", "image": crop(page, bb, "eq"), "raw": txt, "latex": "",
                                      "label": m[1] if m else None})
            elif not txt:
                continue
            elif cls in ("section-header", "title"):
                size = max(s["size"] for s in _spans(page, bb))
                blocks.append(base | {"type": "heading", "text": txt.replace("$", "").strip("* "), "size": size})
            elif cls == "caption" or CAPTION.match(txt):
                fig = next((b for b in reversed(blocks[-4:]) if b["type"] == "figure" and not b.get("caption")), None)
                if fig:
                    fig["caption"] = txt
                else:
                    blocks.append(base | {"type": "text", "text": txt})
            else:
                prev = next((b for b in reversed(blocks) if b["type"] != "figure"), None)
                if prev and prev["type"] == "text" and txt[:1].islower() and not re.search(r"[.!?:]$", prev["text"]):
                    joiner = "" if prev["text"].endswith("-") else " "
                    prev["text"] = prev["text"].rstrip("-") + joiner + txt
                else:
                    blocks.append(base | {"type": "text", "text": txt})
    return blocks


def scan_headings(doc) -> list[tuple[int, str, int]]:
    """Table of contents for a PDF with no outline: 'Chapter N' lines, else the largest repeated heading size."""
    lines, sizes = [], []
    for p in doc:
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                sp = [s for s in l["spans"] if s["text"].strip()]
                if sp:
                    t = " ".join(s["text"].strip() for s in sp)
                    z = round(max(s["size"] for s in sp), 1)
                    lines.append((p.number + 1, t, z))
                    sizes += [z] * len(t)
    if not sizes:
        return []
    body = median(sizes)
    toc = []
    for i, (pg, t, z) in enumerate(lines):
        if z > 1.12 * body and re.match(r"chapter\s+([\divxlc]+|[a-z]+)\b", t, re.I):
            rest = re.sub(r"^chapter\s+\S+\s*[:.\-–—]?\s*", "", t, flags=re.I)
            follow = [x[1] for x in lines[i + 1:i + 4] if x[0] == pg and x[2] > 1.12 * body]
            title = rest or " ".join(follow[:2]) or t
            if not toc or toc[-1][2] != pg:
                toc.append((1, title, pg))
    if len(toc) >= 2:
        return toc
    for z in sorted({z for _, _, z in lines if z > 1.25 * body}, reverse=True):
        hits = {}
        for pg, t, s in lines:
            if s == z and len(t) < 100:
                hits[pg] = (hits[pg] + " " + t) if pg in hits else t
        if len(hits) >= 3:
            return [(1, t, pg) for pg, t in sorted(hits.items())]
    return []
