"""MathML -> LaTeX. Uses an embedded TeX annotation when present, else converts the tree."""
from __future__ import annotations
import unicodedata

_OPS = {"−": "-", "⋅": r"\cdot ", "×": r"\times ", "±": r"\pm ", "≤": r"\le ", "≥": r"\ge ", "≠": r"\ne ",
        "≈": r"\approx ", "∼": r"\sim ", "∝": r"\propto ", "∈": r"\in ", "→": r"\to ", "⇒": r"\Rightarrow ",
        "∞": r"\infty ", "∂": r"\partial ", "∇": r"\nabla ", "∑": r"\sum ", "∏": r"\prod ", "∫": r"\int ",
        "…": r"\ldots ", "⋯": r"\cdots ", "∥": r"\|", "⊤": r"\top ", "∘": r"\circ ", "⊙": r"\odot ", "⊗": r"\otimes ",
        "′": "'", "\u2061": "", "\u2062": "", "\u2063": "", "{": r"\{", "}": r"\}", "%": r"\%", "&": r"\&"}
_GREEK = dict(zip("αβγδεζηθικλμνξπρστυφχψωΓΔΘΛΞΠΣΥΦΨΩϵϕ",
    "alpha beta gamma delta varepsilon zeta eta theta iota kappa lambda mu nu xi pi rho sigma tau upsilon varphi chi psi omega "
    "Gamma Delta Theta Lambda Xi Pi Sigma Upsilon Phi Psi Omega epsilon phi".split()))
_ACC = {"^": "hat", "ˆ": "hat", "̂": "hat", "‾": "bar", "¯": "bar", "ˉ": "bar", "~": "tilde", "˜": "tilde",
        "→": "vec", "⃗": "vec", "˙": "dot", "¨": "ddot"}


def _name(el):
    return (el.name or "").split(":")[-1].lower()


def _kids(el):
    return [c for c in el.children if getattr(c, "name", None)]


def _alnum(c):
    """Unicode math letters (U+1D400 block, and letterlike such as the real-number R) to LaTeX."""
    name = unicodedata.name(c, "")
    if "DOUBLE-STRUCK" in name or "MATHEMATICAL" in name and unicodedata.normalize("NFKC", c) != c:
        base = unicodedata.normalize("NFKC", c)
        base = "\\" + _GREEK[base] + " " if base in _GREEK else base
        wrap = "mathbb" if "DOUBLE-STRUCK" in name else "mathcal" if "SCRIPT" in name else "mathfrak" if "FRAKTUR" in name else "mathbf" if "BOLD" in name else ""
        return f"\\{wrap}{{{base}}}" if wrap else base
    return c


def _tok(s):
    return "".join("\\" + _GREEK[c] + " " if c in _GREEK else _OPS[c] if c in _OPS else _alnum(c) for c in s)


def mathml_to_latex(math) -> str:
    for a in math.find_all(lambda t: _name(t) == "annotation"):
        if "tex" in (a.get("encoding") or "").lower() and a.get_text(strip=True):
            return a.get_text().strip()
    alt = math.get("alttext")
    if alt and ("\\" in alt or "^" in alt or "_" in alt):
        return alt.strip()
    return " ".join(_conv(math).split())


def _conv(el) -> str:
    n, k = _name(el), _kids(el)
    c = [_conv(x) for x in k] if n not in ("mi", "mn", "mo", "mtext", "annotation") else []
    txt = el.get_text().strip()
    if n in ("annotation", "annotation-xml"):
        return ""
    if n == "mi":
        if len(txt) > 1 and txt.isalpha() and txt.isascii():
            std = {"sin", "cos", "tan", "log", "ln", "exp", "max", "min", "det", "lim", "arg", "sup", "inf"}
            return f"\\{txt} " if txt in std else f"\\operatorname{{{txt}}}"
        v = el.get("mathvariant", "")
        t = _tok(txt)
        return f"\\mathbf{{{t}}}" if v.startswith("bold") else f"\\mathbb{{{t}}}" if v == "double-struck" else t
    if n in ("mn", "mo"):
        return _tok(txt)
    if n == "mtext":
        return f"\\text{{{el.get_text()}}}" if txt else " "
    if n == "mspace":
        return r"\, "
    if n == "mfrac" and len(c) == 2:
        return f"\\frac{{{c[0]}}}{{{c[1]}}}"
    if n == "msqrt":
        return f"\\sqrt{{{''.join(c)}}}"
    if n == "mroot" and len(c) == 2:
        return f"\\sqrt[{c[1]}]{{{c[0]}}}"
    if n in ("msub", "munder") and len(c) == 2:
        return f"{_base(c[0])}_{{{c[1]}}}"
    if n == "msup" and len(c) == 2:
        return f"{_base(c[0])}^{{{c[1]}}}"
    if n in ("msubsup", "munderover") and len(c) == 3:
        return f"{_base(c[0])}_{{{c[1]}}}^{{{c[2]}}}"
    if n == "mover" and len(c) == 2:
        acc = _ACC.get(k[1].get_text().strip())
        return f"\\{acc}{{{c[0]}}}" if acc else f"\\overset{{{c[1]}}}{{{c[0]}}}"
    if n == "mtable":
        rows = [" & ".join(_conv(d) for d in _kids(r)) for r in k]
        return r"\begin{matrix}" + r" \\ ".join(rows) + r"\end{matrix}"
    if n == "mfenced":
        return el.get("open", "(") + ", ".join(c) + el.get("close", ")")
    return "".join(c)


def _base(s):
    s = s.strip()
    return s if len(s) == 1 or (s.startswith("\\") and s[1:].isalpha()) else f"{{{s}}}"
