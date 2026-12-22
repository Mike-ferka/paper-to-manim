#!/usr/bin/env python3
"""Stage 1. Detect paper vs book, list units, and extract chosen units.

  ingest.py init FILE PROJECT [--kind paper|book]   detect and list (cheap, even for a long book)
  ingest.py list PROJECT                            show the units again
  ingest.py extract PROJECT --units 4 | 1-3,5 | all write section.md, equations.json and figures/ per unit
  ingest.py page PROJECT N                          render PDF page N to PNG for a closer look
"""
from __future__ import annotations
import argparse, re, shutil
from pathlib import Path
from _common import ASSETS, die, load, parse_selection, project, save, slugify

SKIP = re.compile(r"^\W*(\d+\W+|[A-Z]\W+)?(references?|bibliography|works cited|further reading|acknowledge?ments?|index|(table of )?contents|"
                  r"list of (figures|tables|symbols)|preface|foreword|dedication|copyright.*|title page|cover|about the authors?|"
                  r"also by.*|colophon|funding|conflicts? of interest|author contributions?|data availability.*|epigraph|glossary)\W*$", re.I)
APPX = re.compile(r"^\W*appendix|^supplement", re.I)
KNOWN = re.compile(r"^\W*(abstract|introduction|background|related work|preliminaries|methods?|methodology|experiments?|results|"
                   r"discussion|conclusions?|references|appendix)\b", re.I)
ROMAN = re.compile(r"^[IVX]+\.\s")


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", re.sub(r"^\s*(chapter\s+\S+|[\dA-Z]+(\.\d+)*)[.:)]?\s+", "", s, flags=re.I).lower())


def heading_levels(blocks, toc_titles=None):
    """Give PDF headings a level from the outline, numbering, or font size."""
    sizes = sorted({round(b["size"]) for b in blocks if b["type"] == "heading" and "size" in b}, reverse=True)
    roman = any(b["type"] == "heading" and ROMAN.match(b["text"]) for b in blocks)
    for b in blocks:
        if b["type"] != "heading" or "level" in b:
            continue
        t = b["text"]
        if toc_titles and norm(t) in toc_titles:
            b["level"] = toc_titles[norm(t)]
        elif m := re.match(r"(\d+(?:\.\d+)*)\.?\s", t):
            b["level"] = m[1].count(".") + 1
        elif ROMAN.match(t) or KNOWN.match(t) or SKIP.match(t):
            b["level"] = 1
        elif re.match(r"[A-H]\.\s", t):
            b["level"] = 2 if roman else 1
        else:
            b["level"] = min(sizes.index(round(b["size"])) + 1, 3) + (1 if toc_titles else 0)
            b["unnumbered"] = True


def title_of(raw):
    return re.sub(r"\s+", " ", raw).strip(" .:")


def split_level(headings):
    """Shallowest heading level that really divides the document (skips a lone title and 'Part' groupings)."""
    for lvl in sorted({h["level"] for h in headings}):
        hs = [h for h in headings if h["level"] == lvl]
        real = [h for h in hs if not SKIP.match(h["text"])]
        if real and all(re.match(r"part\b", h["text"], re.I) for h in real):
            continue
        if len(real) >= 2:
            return lvl
    return min((h["level"] for h in headings), default=1)


def units_from_blocks(blocks, kind):
    heads = [(i, b) for i, b in enumerate(blocks) if b["type"] == "heading"]
    if not heads:
        return [make_unit("Full text", 1, kind, start=0, end=len(blocks))]
    lvl = split_level([b for _, b in heads])
    cuts = [(i, b) for i, b in heads if b["level"] == lvl]
    if kind == "paper":  # an unnumbered title/author line before the abstract is not a section
        numbered = sum(1 for _, b in cuts if re.match(r"\d|[IVX]+\.", b["text"]))
        if numbered >= 2:
            cuts = [(i, b) for i, b in cuts if re.match(r"\d|[IVX]+\.|[A-H]\.\s", b["text"]) or KNOWN.match(b["text"]) or SKIP.match(b["text"])]
    units, n = [], 0
    for k, (i, b) in enumerate(cuts):
        end = cuts[k + 1][0] if k + 1 < len(cuts) else len(blocks)
        n = add_unit(units, b["text"], n, kind, start=i, end=end)
    return units


def make_unit(title, number, kind, **pos):
    pre = "ch" if kind == "book" else "s"
    clean = re.sub(r"^\s*(chapter\s+\S+|\d+|[IVX]+\.)\s*[.:)\-–—]?\s*", "", title, flags=re.I) or title
    uid = f"{pre}{number:02d}-{slugify(clean)}" if number else f"x-{slugify(clean)}"
    return {"id": uid, "number": number, "title": title_of(title), "skip": number is None} | pos


def add_unit(units, title, n, kind, **pos):
    if SKIP.match(title) or re.match(r"part\b", title, re.I):
        units.append(make_unit(title, None, kind, **pos))
        return n
    m = re.match(r"\s*(?:chapter\s+)?(\d+)\b(?!\.\d)", title, re.I)  # keep the book's own number when it prints one
    taken = {u["number"] for u in units}
    own = int(m[1]) if m else None
    if r := re.match(r"([IVX]+)\.\s", title):  # IEEE-style numerals
        vals = [dict(I=1, V=5, X=10)[c] for c in r[1]]
        own = sum(-v if v < max(vals[i:]) else v for i, v in enumerate(vals))
    n = own if own and own not in taken else n + 1
    if m is None and re.match(r"\W*abstract", title, re.I):
        n, num = n - 1, 0
        u = make_unit(title, None, kind, **pos)
        u["skip"] = True
        units.append(u)
        return n
    units.append(make_unit(title, n, kind, **pos))
    return n


def renumber(units, title, blocks):
    """Title pages and empty entries often sit in the contents list; they must not count as chapter 1."""
    shift = 0
    for u in units:
        if u["number"] is None:
            continue
        body = 99 if blocks is None else sum(len(b.get("text", "").split()) + 25 * (b["type"] == "equation")
                                             for b in blocks[u["start"]:u["end"]] if b["type"] != "heading")
        printed = re.match(r"\s*(?:chapter\s+)?\d+\b", u["title"], re.I)
        if not printed and (norm(u["title"]) == norm(title) or body < 5):
            u["number"], u["skip"], u["id"] = None, True, "x-" + u["id"].split("-", 1)[1]
            shift += 1
        elif shift and not printed:
            u["number"] -= shift
            u["id"] = f"{re.match('[a-z]+', u['id'])[0]}{u['number']:02d}-" + u["id"].split("-", 1)[1]


def detect(kind_arg, *, ext, pages=0, words=0, heads=(), first_text=""):
    if kind_arg:
        return kind_arg, 1.0, ["set by --kind"]
    score, why = 0, []
    chap = sum(1 for h in heads if re.match(r"\W*chapter\s+\S+", h, re.I))
    if chap >= 2: score += 3; why.append(f"{chap} 'Chapter N' headings")
    if ext == ".epub": score += 2; why.append("EPUB")
    if pages > 80: score += 2; why.append(f"{pages} pages")
    elif 0 < pages <= 40 and chap < 2: score -= 1; why.append(f"{pages} pages")
    if words > 40000: score += 2; why.append(f"{words} words")
    if any(re.match(r"\W*abstract\b", h, re.I) for h in heads) or re.search(r"\babstract\b", first_text[:4000], re.I):
        score -= 3; why.append("has an abstract")
    if any(re.match(r"\W*(preface|foreword|contents|part\s+[ivx\d]+)", h, re.I) for h in heads):
        score += 2; why.append("has book front matter")
    if any(re.match(r"\W*(\d+\W+)?(related work|methods?|experiments?|results)\b", h, re.I) for h in heads):
        score -= 1; why.append("has paper-style sections")
    kind = "book" if score > 0 else "paper"
    return kind, min(1.0, 0.4 + 0.2 * abs(score)), why


def is_scan(page):
    """A page-sized image with little text over it. Download stamps count as text, so 'has text' proves nothing."""
    area = abs(page.rect)
    big = any(abs(type(page.rect)(i["bbox"]) & page.rect) > 0.7 * area for i in page.get_image_info())
    return big and len(page.get_text().split()) < 60


def ocr(doc, scanned, path):
    """Replace scanned pages with searchable copies made by Tesseract."""
    import pymupdf
    out = pymupdf.open()
    for p in doc:
        if p.number in scanned:
            try:
                data = p.get_pixmap(dpi=300).pdfocr_tobytes(language="eng")
            except Exception as e:
                die(f"this PDF is scanned and OCR failed ({e}). Install Tesseract and set TESSDATA_PREFIX to its tessdata folder.")
            out.insert_pdf(pymupdf.open("pdf", data))
        else:
            out.insert_pdf(doc, from_page=p.number, to_page=p.number)
    doc.close()
    out.save(str(path) + ".tmp", deflate=True)
    Path(str(path) + ".tmp").replace(path)
    return pymupdf.open(path)


def cmd_init(a):
    src, root = Path(a.file).resolve(), Path(a.project).resolve()
    if not src.is_file():
        die(f"{src} not found")
    ext = src.suffix.lower()
    if ext not in (".pdf", ".epub", ".md", ".markdown", ".txt"):
        die(f"unsupported type {ext}; use PDF, EPUB, Markdown or plain text")
    if (root / "project.json").exists():
        die(f"{root} already holds a project; use a new folder, or 'list' / 'extract' to continue it")
    (root / "source").mkdir(parents=True, exist_ok=True)
    copy = root / "source" / ("document" + ext)
    shutil.copy2(src, copy)
    title, warn = a.title or src.stem, []

    if ext == ".pdf":
        import pymupdf
        doc = pymupdf.open(copy)
        if doc.needs_pass:
            die("the PDF is password protected; ask the user for an unlocked copy")
        title = a.title or (doc.metadata or {}).get("title") or src.stem
        scanned = [p.number for p in doc if is_scan(p)]
        if len(scanned) > 0.5 * len(doc):
            print(f"{len(scanned)} of {len(doc)} pages are scanned images; running OCR ...", flush=True)
            doc = ocr(doc, scanned, copy)
            title = a.title or src.stem
            warn.append("scanned document: the text is OCR and will contain errors, and equations may be missed or split. "
                        "Read the pages themselves (ingest.py page PROJECT N) before relying on any formula or number.")
        sample = "".join(doc[i].get_text() for i in range(min(8, len(doc))))
        if len(sample.strip()) < 100 * min(8, len(doc)):
            warn.append("very little embedded text; check the pages by eye.")
        toc = [tuple(t[:3]) for t in doc.get_toc()]
        toc_source = "PDF outline"
        kind, conf, why = detect(a.kind, ext=ext, pages=len(doc), heads=[t[1] for t in toc], first_text=sample)
        if kind == "book":
            if len(toc) < 2:
                toc, toc_source = scan(doc), "heading fonts (no PDF outline)"
            if not toc:
                die("no chapters found: the PDF has no outline and no recognisable chapter headings. Re-run with --kind paper to split by section headings.")
            lvl = split_level([{"level": l, "text": t} for l, t, _ in toc])
            tops = [t for t in toc if t[0] <= lvl]
            units, n = [], 0
            for i, (l, t, p) in enumerate(tops):
                nxt = tops[i + 1] if i + 1 < len(tops) else None
                n = add_unit(units, t, n, kind, pages=[p, nxt[2] if nxt else len(doc)], next_title=nxt[1] if nxt else None)
            for l, t, p in toc:
                if l == lvl + 1:
                    u = next((u for u in reversed(units) if u["pages"][0] <= p), None)
                    if u:
                        u.setdefault("subheadings", []).append(t)
        else:
            from _pdf import extract
            blocks = extract(doc, range(len(doc)), root / "source" / "crops")
            if title == src.stem:  # no metadata: the title is the largest text on page 1
                sp = [s for b in doc[0].get_text("dict")["blocks"] for l in b.get("lines", []) for s in l["spans"] if s["text"].strip()]
                if sp:
                    top = max(s["size"] for s in sp)
                    big = " ".join(s["text"].strip() for s in sp if s["size"] > (0.75 * top if warn else top - 0.5))[:160]
                    title = big if len(big.split()) > 2 else title
            heading_levels(blocks, {norm(t): l for l, t, _ in toc} if len(toc) >= 3 else None)
            save(root / "source" / "blocks.json", blocks)
            units, toc_source = units_from_blocks(blocks, kind), "section headings"
        save(root / "source" / "toc.json", toc)
        if kind == "paper" and sum(len(b.get("text", "").split()) for b in blocks) < 30 * len(doc):
            warn.append("almost no text was extracted; do not trust this split.")
    else:
        toc, toc_source = [], "heading hierarchy"
        crops = root / "source" / "crops"
        if ext == ".epub":
            from _text import epub_blocks
            blocks, toc, title = epub_blocks(copy, crops)
        else:
            from _text import md_blocks, txt_blocks
            raw = src.read_text(encoding="utf-8", errors="replace")
            if m := re.search(r"\A---\n.*?^title:\s*(.+?)\s*$", raw, re.S | re.M):
                title = m[1].strip("\"'")
            blocks = txt_blocks(raw) if ext == ".txt" else md_blocks(raw, src.parent, crops)
        words = sum(len(b.get("text", "").split()) for b in blocks)
        heads = [b["text"] for b in blocks if b["type"] == "heading"]
        kind, conf, why = detect(a.kind, ext=ext, words=words, heads=heads + [t[1] for t in toc])
        if len(toc) >= 2 and kind == "book":
            toc_source = "EPUB table of contents"
            lvl = split_level([{"level": l, "text": t} for l, t, _ in toc])
            tops, units, n = [t for t in toc if t[0] <= lvl], [], 0
            for i, (l, t, s) in enumerate(tops):
                n = add_unit(units, t, n, kind, start=s, end=tops[i + 1][2] if i + 1 < len(tops) else len(blocks))
        else:
            units = units_from_blocks(blocks, kind)
        save(root / "source" / "blocks.json", blocks)
    if kind == "book" or ext != ".pdf":
        renumber(units, title, None if ext == ".pdf" else blocks)
    ids = {}
    for u in units:  # guarantee unique ids
        ids[u["id"]] = ids.get(u["id"], 0) + 1
        if ids[u["id"]] > 1:
            u["id"] += f"-{ids[u['id']]}"
    save(root / "project.json", {"title": title, "kind": kind, "confidence": round(conf, 2), "evidence": why,
                                 "split_from": toc_source, "source": copy.name, "warnings": warn, "units": units})
    for f in ("video_kit.py", "explainer.json", "shared.py"):
        if not (root / f).exists():
            shutil.copy2(ASSETS / f, root / f)
    import glossary
    glossary.init(root)
    show(root)


def scan(doc):
    from _pdf import scan_headings
    return scan_headings(doc)


def show(root):
    _, p = project(root)
    print(f"\n{p['title']}\nDetected: {p['kind'].upper()} (confidence {p['confidence']}; {', '.join(p['evidence']) or 'default'}); split from {p['split_from']}")
    if p["confidence"] < 0.7:
        print("  Low confidence: confirm paper/book with the user, or re-run init with --kind.")
    for w in p["warnings"]:
        print("  WARNING:", w)
    print()
    for u in p["units"]:
        pg = f"  pp. {u['pages'][0]}-{u['pages'][1]}" if u.get("pages") else ""
        done = "  [extracted]" if (Path(root) / "units" / u["id"] / "section.md").exists() else ""
        print(f"  {'  -' if u['skip'] else format(u['number'], '3d')}  {u['title']}{pg}{'  (skipped by default)' if u['skip'] else ''}{done}")
        for s in u.get("subheadings", [])[:8]:
            print(f"         · {s}")


def book_pdf_unit(root, p, u):
    import pymupdf
    from _pdf import extract
    doc = pymupdf.open(root / "source" / p["source"])
    first, last = u["pages"]
    toc = load(root / "source" / "toc.json", [])
    blocks = extract(doc, range(first - 1, last), root / "units" / u["id"] / "figures")
    heading_levels(blocks, {norm(t): l for l, t, _ in toc})

    def find(title, page):
        key = norm(title)
        for i, b in enumerate(blocks):
            if b["page"] == page and b["type"] in ("heading", "text") and key and norm(b["text"])[:len(key) + 12].find(key) >= 0 and len(b["text"]) < len(title) + 40:
                return i
        return None
    s = find(u["title"], first)
    if u.get("next_title"):
        e = find(u["next_title"], last)
        if e is None:  # next chapter starts at the top of that page
            e = next((i for i, b in enumerate(blocks) if b["page"] == last), len(blocks)) if last > first else len(blocks)
        else:
            while e > 0 and blocks[e - 1]["page"] == last and re.match(r"\W*chapter\s+\S+$", blocks[e - 1].get("text", ""), re.I):
                e -= 1
        blocks = blocks[:e]
    return blocks[s or 0:]


def subtopics(blocks, lo=120, hi=900):
    """Group blocks under sub-headings, merge tiny groups, cut very long ones at paragraph breaks."""
    groups, cur = [], []
    wc = lambda bs: sum(len(b.get("text", "").split()) + 25 * (b["type"] == "equation") for b in bs)
    for i, b in enumerate(blocks):
        if b["type"] == "heading" and i > 0 and wc(cur) >= lo:
            groups.append(cur); cur = []
        elif b["type"] == "text" and wc(cur) + len(b["text"].split()) > hi and wc(cur) >= lo:
            groups.append(cur); cur = []
        cur.append(b)
    if cur:
        if groups and wc(cur) < lo:
            groups[-1] += cur
        else:
            groups.append(cur)
    return [(g, wc(g)) for g in groups]


def cmd_extract(a):
    root, p = project(a.project)
    allb = None if (p["kind"] == "book" and p["source"].endswith(".pdf")) else load(root / "source" / "blocks.json")
    for u in parse_selection(a.units, p["units"]):
        d = root / "units" / u["id"]
        d.mkdir(parents=True, exist_ok=True)
        if (d / "equations.json").exists() and not a.force:
            print(f"{u['id']}: already extracted (use --force to redo; that discards transcribed equations)")
            continue
        if allb is None:
            blocks = book_pdf_unit(root, p, u)
        else:
            blocks = allb[u["start"]:u["end"]]
            for b in blocks:
                if b.get("image"):
                    (d / "figures").mkdir(exist_ok=True)
                    shutil.copy2(root / "source" / "crops" / b["image"], d / "figures" / b["image"])
        md, eqs, subs, ne = [f"# {u['title']}", ""], [], [], 0
        for k, (grp, words) in enumerate(subtopics(blocks), 1):
            head = next((b["text"] for b in grp if b["type"] == "heading" and norm(b["text"]) != norm(u["title"])), u["title"])
            sid = f"t{k}"
            subs.append({"id": sid, "title": title_of(head), "source_words": words})
            md += [f"<!-- subtopic {sid}: {title_of(head)} -->", ""]
            for b in grp:
                pg = f" (p. {b['page']})" if b.get("page") else ""
                if b["type"] == "heading":
                    if norm(b["text"]) != norm(u["title"]):
                        md += ["#" * min(6, max(2, b["level"] + (p["kind"] == "paper"))) + " " + b["text"], ""]
                elif b["type"] == "equation":
                    ne += 1
                    eid = f"eq{ne:02d}"
                    eqs.append({"id": eid, "label": b.get("label"), "latex": b.get("latex", ""),
                                "image": f"figures/{b['image']}" if b.get("image") else None, "raw": b.get("raw"),
                                "page": b.get("page"), "subtopic": sid, "needs_transcription": not b.get("latex")})
                    if b.get("latex"):
                        md += [f"**[{eid}]**", "$$", b["latex"], "$$", ""]
                    else:
                        md += [f"**[{eid}]**{pg} — read `figures/{b['image']}` and transcribe. Unreliable text layer: `{b.get('raw')}`", ""]
                elif b["type"] == "figure":
                    md += [f"**[Figure]**{pg} `figures/{b['image']}`: {b.get('caption') or b.get('text') or 'no caption'}", ""]
                elif b["type"] == "code":
                    md += ["```", b["text"], "```", ""]
                else:
                    md += [b["text"], ""]
        (d / "section.md").write_text("\n".join(md), encoding="utf-8")
        save(d / "equations.json", eqs)
        save(d / "subtopics.json", subs)
        todo = sum(e["needs_transcription"] for e in eqs)
        print(f"{u['id']}: {sum(s['source_words'] for s in subs)} source words, {len(subs)} sub-topic(s), {len(eqs)} equation(s)"
              + (f", {todo} to transcribe from image crops" if todo else ""))


def cmd_page(a):
    root, p = project(a.project)
    if not p["source"].endswith(".pdf"):
        die("page images exist only for PDF sources")
    import pymupdf
    doc = pymupdf.open(root / "source" / p["source"])
    if not 1 <= a.n <= len(doc):
        die(f"page must be 1 to {len(doc)}")
    out = root / "build" / f"page{a.n:04d}.png"
    out.parent.mkdir(exist_ok=True)
    doc[a.n - 1].get_pixmap(dpi=130).save(out)
    print(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("init"); s.add_argument("file"); s.add_argument("project"); s.add_argument("--kind", choices=["paper", "book"]); s.add_argument("--title"); s.set_defaults(f=cmd_init)
    s = sp.add_parser("list"); s.add_argument("project"); s.set_defaults(f=lambda a: show(a.project))
    s = sp.add_parser("extract"); s.add_argument("project"); s.add_argument("--units", required=True); s.add_argument("--force", action="store_true"); s.set_defaults(f=cmd_extract)
    s = sp.add_parser("page"); s.add_argument("project"); s.add_argument("n", type=int); s.set_defaults(f=cmd_page)
    a = ap.parse_args()
    a.f(a)
