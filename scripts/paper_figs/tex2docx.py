#!/usr/bin/env python3
"""Convert the restricted-LaTeX journal draft (paper/ojcoms_draft_v1/main.tex) to Word.

Only the constructs used in main.tex are supported: title/author/thanks, abstract, keywords,
section/subsection, paragraphs with \\textbf/\\emph/inline math, enumerate, equation,
table (tabular with booktabs rules), figure/figure*, thebibliography, biographies.
Inline math is rendered as Unicode with sub/superscript runs (not Word equations).
Usage: python3 tex2docx.py main.tex main.docx
"""
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt

SRC = Path(sys.argv[1])
OUT = Path(sys.argv[2])
FIGDIR = SRC.parent / "figs"
tex = SRC.read_text()
tex = re.sub(r"(?m)(?<!\\)%.*$", "", tex)  # drop comments

ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"]

# ---------- pass 1: numbering of labels and citations ----------
labels, cites = {}, {}
sec = sub = fig = tab = eq = 0
for m in re.finditer(r"\\(section|subsection)\*?\{|\\begin\{(figure\*?|table|equation)\}|\\label\{([^}]+)\}|\\bibitem\{([^}]+)\}", tex):
    kind, env, lab, bib = m.groups()
    if kind == "section" and not tex[m.start():m.end()].startswith("\\section*"):
        sec += 1; sub = 0; last = ROMAN[sec - 1]
    elif kind == "subsection":
        sub += 1; last = f"{ROMAN[sec - 1]}-{chr(64 + sub)}"
    elif env and env.startswith("figure"):
        fig += 1; last = str(fig)
    elif env == "table":
        tab += 1; last = ROMAN[tab - 1]
    elif env == "equation":
        eq += 1; last = str(eq)
    elif lab:
        labels[lab] = last
    elif bib:
        cites[bib] = len(cites) + 1

# ---------- inline text -> runs ----------
SYM = {
    r"\tau": "τ", r"\rho": "ρ", r"\theta": "θ", r"\mathcal{A}": "𝒜", r"\times": "×", r"\neq": "≠",
    r"\setminus": "∖", r"\iff": "⇔", r"\in": "∈", r"\prec": "≺", r"\downarrow": "↓", r"\to": "→",
    r"\leq": "≤", r"\geq": "≥", r"\pm": "±", r"\quad": "  ", r"\,": " ", r"\ ": " ", r"\%": "%",
    r"\&": "&", r"\min": "min", r"\max": "max", r"\{": "\x01", r"\}": "\x02", r"\operatorname{median}": "median", r"\operatorname{clip}": "clip",
    r"\mathrm{MAD}": "MAD", r"\text{ violated}": " violated", r"\IEEEmembership": "",
    "``": "\u201c", "''": "\u201d", "---": "—", "--": "–", "~": "\u00a0",
    r'{\"a}': "ä", r'{\"u}': "ü", r"{\~n}": "ñ", r"{\'o}": "ó",
}


def strip_braces(s):
    return s.replace("{", "").replace("}", "").replace("\x01", "{").replace("\x02", "}")


def math_runs(m, base):
    """Inline math -> runs; _x / ^x become sub/superscript."""
    m = re.sub(r"\\frac\{(.*?)\}\{(.*?)\}", r"(\1)/(\2)", m)
    m = re.sub(r"\\bigl|\\bigr", "", m).replace("-", "\u2212")
    m = re.sub(r"\\(mathrm|text|operatorname)\{([^{}]*)\}", r"\2", m)
    for k, v in sorted(SYM.items(), key=lambda kv: -len(kv[0])):
        m = m.replace(k, v)
    runs, i = [], 0
    while i < len(m):
        c = m[i]
        if c in "_^":
            i += 1
            if i < len(m) and m[i] == "{":
                j, d = i, 0
                while True:
                    d += m[j] == "{"; d -= m[j] == "}"
                    if d == 0:
                        break
                    j += 1
                arg, i = m[i + 1:j], j + 1
            else:
                arg, i = m[i], i + 1
            runs.append(dict(base, text=strip_braces(arg), sub=c == "_", sup=c == "^"))
        else:
            j = i
            while j < len(m) and m[j] not in "_^":
                j += 1
            runs.append(dict(base, text=strip_braces(m[i:j]).replace("\\", ""), italic=base.get("italic", False)))
            i = j
    return runs


def resolve(s):
    s = re.sub(r"\\cite\{([^}]+)\}", lambda m: "[" + ", ".join(str(cites.get(k.strip(), "?")) for k in m.group(1).split(",")) + "]", s)
    s = re.sub(r"Section~\\ref\{([^}]+)\}", lambda m: "Section\u00a0" + labels.get(m.group(1), "?"), s)
    s = re.sub(r"\\ref\{([^}]+)\}", lambda m: labels.get(m.group(1), "?"), s)
    s = re.sub(r"\\label\{[^}]*\}", "", s)
    s = s.replace("\\IEEEPARstart{T}{he}", "The").replace("\\MakeLowercase", "")
    s = re.sub(r"\\textit\{", r"\\emph{", s)
    return s


def runs_of(s, base=None):
    base = base or dict(bold=False, italic=False, sub=False, sup=False)
    s = resolve(s)
    out, i = [], 0
    while i < len(s):
        if s.startswith("$", i):
            j = s.index("$", i + 1)
            out += math_runs(s[i + 1:j], base)
            i = j + 1
            continue
        m = re.match(r"\\(textbf|emph)\{", s[i:])
        if m:
            j, d = i + len(m.group(0)) - 1, 0
            while True:
                d += s[j] == "{"; d -= s[j] == "}"
                if d == 0:
                    break
                j += 1
            inner = s[i + len(m.group(0)):j]
            nb = dict(base, **({"bold": True} if m.group(1) == "textbf" else {"italic": not base["italic"]}))
            out += runs_of(inner, nb)
            i = j + 1
            continue
        j = i
        while j < len(s) and s[j] != "$" and not re.match(r"\\(textbf|emph)\{", s[j:]):
            j += 1
        t = s[i:j]
        for k, v in sorted(SYM.items(), key=lambda kv: -len(kv[0])):
            t = t.replace(k, v)
        t = re.sub(r"\\(url)\{([^}]*)\}", r"\2", t)
        t = re.sub(r"\\[a-zA-Z]+\*?", "", t).replace("{", "").replace("}", "").replace("\\", "")
        out.append(dict(base, text=t))
        i = j
    return out


def add_runs(p, s, size=None, base=None):
    for r in runs_of(s, base):
        if not r["text"]:
            continue
        run = p.add_run(re.sub(r"\s+", " ", r["text"]))
        run.bold, run.italic = r["bold"], r["italic"]
        run.font.subscript, run.font.superscript = r["sub"], r["sup"]
        if size:
            run.font.size = Pt(size)
    return p


# ---------- document setup ----------
doc = Document()
st = doc.styles["Normal"]
st.font.name = "Times New Roman"
st.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
st.font.size = Pt(10)
st.paragraph_format.space_after = Pt(2)
for s in doc.sections:
    s.left_margin = s.right_margin = Inches(0.7)
    s.top_margin = s.bottom_margin = Inches(0.75)


def set_cols(section, n):
    cols = section._sectPr.xpath("./w:cols")
    c = cols[0] if cols else OxmlElement("w:cols")
    if not cols:
        section._sectPr.append(c)
    c.set(qn("w:num"), str(n))
    c.set(qn("w:space"), "360")


def para(text="", align=None, size=None, bold=False, italic=False, indent=True):
    p = doc.add_paragraph()
    if align:
        p.alignment = align
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if indent and not align:
        p.paragraph_format.first_line_indent = Pt(10)
    add_runs(p, text, size, dict(bold=bold, italic=italic, sub=False, sup=False))
    return p


def block(name, s=tex):
    m = re.search(r"\\begin\{" + re.escape(name) + r"\}(.*?)\\end\{" + re.escape(name) + r"\}", s, re.S)
    return m.group(1) if m else ""


def balanced(s, start):
    d, j = 0, start
    while True:
        d += s[j] == "{"; d -= s[j] == "}"
        if d == 0:
            return s[start + 1:j], j + 1
        j += 1


# ---------- front matter (single column) ----------
title, _ = balanced(tex, tex.index("\\title{") + 6)
para(title, WD_ALIGN_PARAGRAPH.CENTER, 20)
auth, _ = balanced(tex, tex.index("\\author{") + 7)
thanks = []
while "\\thanks{" in auth:
    k = auth.index("\\thanks{")
    t, e = balanced(auth, k + 7)
    thanks.append(t)
    auth = auth[:k] + auth[e:]
auth = re.sub(r"\\IEEEmembership\{([^}]*)\}", r" \1", auth).replace("\\\\", " ")
para(auth.replace("and~", "and "), WD_ALIGN_PARAGRAPH.CENTER, 11)
para("[Author block placeholder: names, IEEE memberships and affiliations to be completed.]", WD_ALIGN_PARAGRAPH.CENTER, 9, italic=True)
p = para("Abstract—", size=9, bold=True, indent=False)
add_runs(p, block("abstract").strip(), 9, dict(bold=True, italic=False, sub=False, sup=False))
p = para("Index Terms—", size=9, bold=True, indent=False)
p.runs[0].italic = True
add_runs(p, block("IEEEkeywords").strip(), 9, dict(bold=True, italic=False, sub=False, sup=False))

body_sec = doc.add_section(WD_SECTION.CONTINUOUS)
set_cols(body_sec, 2)

# ---------- body ----------
body = tex[tex.index("\\IEEEpeerreviewmaketitle"):tex.index("\\begin{thebibliography}")]
body = body.replace("\\IEEEpeerreviewmaketitle", "")
sec_i = sub_i = 0
fig_i = tab_i = eq_i = 0
pos = 0
tokens = re.compile(r"\\section\*?\{|\\subsection\{|\\begin\{(enumerate|figure\*?|table|equation)\}")


def flush_paragraphs(chunk):
    for ptxt in re.split(r"\n\s*\n", chunk):
        ptxt = " ".join(ptxt.split())
        if ptxt:
            para(ptxt)


def add_table(src):
    global tab_i
    tab_i += 1
    cap = re.search(r"\\caption\{(.*?)\}\n", src).group(1)
    c = para(f"TABLE {ROMAN[tab_i - 1]}", WD_ALIGN_PARAGRAPH.CENTER, 8)
    c.paragraph_format.keep_with_next = True
    para(cap.upper(), WD_ALIGN_PARAGRAPH.CENTER, 8).paragraph_format.keep_with_next = True
    tab = block("tabular", src)
    tab = re.sub(r"^\{[^\n]*?\}\s*\n", "", tab.lstrip(), count=1) if tab.lstrip().startswith("{") else tab
    note = None
    rows = []
    for line in tab.split("\\\\"):
        line = re.sub(r"\\(toprule|midrule|bottomrule)", "", line).strip()
        if not line:
            continue
        mm = re.match(r"\\multicolumn\{\d+\}\{[^}]*\}\{(.*)\}$", line, re.S)
        if mm and "&" not in line:
            note = mm.group(1)
            continue
        cells = [x.strip() for x in line.split("&")]
        cells = [re.sub(r"\\multicolumn\{(\d+)\}\{[^}]*\}\{(.*?)\}", r"\2", x) for x in cells]
        rows.append(cells)
    ncol = max(len(r) for r in rows)
    t = doc.add_table(rows=len(rows), cols=ncol)
    t.style = "Table Grid"
    for i, r in enumerate(rows):
        for j, x in enumerate(r):
            cp = t.cell(i, j).paragraphs[0]
            add_runs(cp, x, 8, dict(bold=i == 0, italic=False, sub=False, sup=False))
    if note:
        para(note.replace("\\scriptsize", ""), size=7, indent=False)


def add_figure(src, wide):
    global fig_i
    fig_i += 1
    f = re.search(r"\\includegraphics\[[^]]*\]\{([^}]+)\}", src).group(1)
    path = FIGDIR / (f + ".png")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(str(path), width=Inches(3.4))
    cap, _ = balanced(src, src.index("\\caption{") + 8)
    c = para(f"Fig. {fig_i}. ", size=8, indent=False)
    add_runs(c, cap, 8)


while True:
    m = tokens.search(body, pos)
    flush_paragraphs(body[pos:m.start() if m else len(body)])
    if not m:
        break
    tok = m.group(0)
    if tok.startswith("\\section"):
        arg, pos = balanced(body, m.end() - 1)
        if tok.startswith("\\section*"):
            h = para(arg.upper(), WD_ALIGN_PARAGRAPH.CENTER, 10)
        else:
            sec_i += 1; sub_i = 0
            h = para(f"{ROMAN[sec_i - 1]}. {arg.upper()}", WD_ALIGN_PARAGRAPH.CENTER, 10)
        h.paragraph_format.space_before = Pt(8)
        h.paragraph_format.keep_with_next = True
    elif tok.startswith("\\subsection"):
        arg, pos = balanced(body, m.end() - 1)
        sub_i += 1
        h = para(f"{chr(64 + sub_i)}. {arg}", size=10, italic=True, indent=False)
        h.paragraph_format.keep_with_next = True
    else:
        env = m.group(1)
        end = body.index("\\end{" + env + "}", m.end())
        src = body[m.end():end]
        pos = end + len("\\end{" + env + "}")
        if env == "enumerate":
            for k, item in enumerate([x for x in src.split("\\item") if x.strip()], 1):
                p = para(f"{k}) " + " ".join(item.split()), indent=False)
                p.paragraph_format.left_indent = Pt(12)
        elif env == "equation":
            eq_i += 1
            p = para(" ".join(src.split()).join("$$"), WD_ALIGN_PARAGRAPH.CENTER)
            p.add_run(f"\t({eq_i})")
        elif env == "table":
            add_table(src)
        else:
            add_figure(src, env.endswith("*"))

# ---------- references and biographies ----------
h = para("REFERENCES", WD_ALIGN_PARAGRAPH.CENTER, 10)
h.paragraph_format.space_before = Pt(8)
bib = block("thebibliography")
for k, item in enumerate(re.split(r"\\bibitem\{[^}]+\}", bib)[1:], 1):
    p = para(f"[{k}] " + " ".join(item.split()), size=8, indent=False)
    p.paragraph_format.left_indent = Pt(14)
    p.paragraph_format.first_line_indent = Pt(-14)
for m in re.finditer(r"\\begin\{IEEEbiographynophoto\}\{([^}]*)\}(.*?)\\end\{IEEEbiographynophoto\}", tex, re.S):
    p = para("", size=8)
    r = p.add_run(m.group(1) + " ")
    r.bold = True
    r.font.size = Pt(8)
    add_runs(p, " ".join(m.group(2).split()), 8)

doc.save(OUT)
print("wrote", OUT, "| sections", sec_i, "figures", fig_i, "tables", tab_i, "equations", eq_i, "refs", len(cites))
missing = [k for k in re.findall(r"\\cite\{([^}]+)\}", tex) for k in k.split(",") if k.strip() not in cites]
print("unresolved cites:", missing or "none")
