"""Volume 2's opening pages: its title page and its contents (the Rav's answer 32, 2/12/2026, ledger 8.1-8.2: "שלחתי
את הקבצים בוורד  בעיקרון זה צריך להיות זהה לצורת  ההדפסה הקודמת"; the old print: the title page, a blank page, the
contents with page numbers, a blank page, then פסוקים).

Read from input_dict/שער לכרך ב.docx (gitignored: the book's text), two pages parted by a page break: the title page
(every paragraph centered, at Word's sizes) and the contents ("– name" lines). texer passes both to milon.tex's
\\milonvolumefront. A contents line gets the number of its section's title page (\\milonpageof{key}: milon.tex's
\\milonsecmark writes it to milon.aux as the title is typeset; key = the title's first word's letters); a line
whose section is not in the book (מפתח מקורות, until its PDF comes) has none.

The DOCX's font for the title page is Monotype Hadassah, not installed here: printed in the book's titles' font
(\\hebrewfonthadassah, Hadassah Friedlaender) until the Rav says (questions file 8, D7).
"""
import os
import re

import docx
from docx.oxml.ns import qn

from format_classifier import StyleResolver

PATH = os.path.join("input_dict", "שער לכרך ב.docx")
LET = re.compile(r"[^א-ת]")


def key(title: str) -> str:
    """A section's key: the letters of its title's first word (a contents line's and a chapter's: the contents name
    a section with its subtitle, "אותיות, הוראת האותיות...", the chapter's title is "אותיות"). The .aux's last
    definition wins, so a volume-2 section's key is its own even where a volume-1 title opens with the same word."""
    words = [w for w in title.replace("–", " ").split() if LET.sub("", w)]
    return LET.sub("", words[0]) if words else ""


def tex_escape(s: str) -> str:
    return s.replace('"', "״").replace("'", "׳")


def _pages(path):
    document = docx.Document(path)
    res = StyleResolver(document)
    pages, cur = [], []
    for p in document.paragraphs:
        runs = [(r.text, res.format(r, p)) for r in p.runs]
        cur.append((p, runs))
        if any(b.get(qn("w:type")) == "page" for b in p._p.iter(qn("w:br"))):
            pages.append(cur)
            cur = []
    pages.append(cur)
    return pages


def title_page(paras) -> str:
    """Each paragraph centered, its runs at Word's sizes and weight, line breaks kept, an empty paragraph a line of
    white."""
    out = ["\\begin{center}\\hebrewfonthadassah"]
    # the lines: a paragraph's runs cut at Word's line breaks, each piece (text, size, bold)
    lines = []
    for p, runs in paras:
        cur = []
        for t, (_, size, bold) in runs:
            for k, piece in enumerate(t.split("\n")):
                if k:
                    lines.append(cur)
                    cur = []
                cur.append((piece, size, bold))
        lines.append(cur)
    for line in lines:
        size = max((s for t, s, _ in line if t.strip()), default=None)
        if size is None:
            # an empty line: white of its own size (Word's line of the line break's font)
            h = max((s for _, s, _ in line), default=10) * 1.2
            out.append("\\vspace{%gpt}" % h)
            continue
        text = ""
        for t, s, bold in line:
            if not text:
                t = t.lstrip()
            if not t:
                continue
            piece = "{\\fontsize{%g}{%g}\\selectfont %s}" % (s, size * 1.2, tex_escape(t))
            text += "\\textbf{%s}" % piece if bold else piece
        out.append("{\\fontsize{%g}{%g}\\selectfont %s\\par}" % (size, size * 1.2, text.strip()))
    out.append("\\end{center}")
    return "\n".join(out)


def contents_page(paras) -> str:
    """The contents: a "– name" line with a dot leader and its section's page; any other line (כרך שני, התוכן:,
    מדורים:, נספחות:) as Word has it, bold where Word's is."""
    out = []
    for p, runs in paras:
        text = "".join(t for t, _ in runs)
        if not text.strip():
            out.append("\\vspace{0.5\\baselineskip}")
            continue
        size = max(s for t, (_, s, _) in runs if t.strip())
        for line in text.split("\n"):
            line = line.strip()
            if not line:
                continue
            if line.startswith(("–", "-")):
                name = tex_escape(line.lstrip("–-").strip())
                out.append("\\milonconline{%s}{%s}" % (name, key(line)))
            else:
                bold = any(b for t, (_, _, b) in runs if line.split()[0] in t)
                cmd = "\\textbf{%s}" if bold else "%s"
                out.append("{\\fontsize{%g}{%g}\\selectfont %s\\par}" % (size, size * 1.6, cmd % tex_escape(line)))
    return "\n".join(out)


SECTION_COMMANDS = ("mytitle", "mychapter", "mymotochapter", "myintrochapter", "mypartchapter", "mypartsubsection")


def _arg(s: str, i: int, open_: str, close: str):
    """(the text of the group opening at s[i] == open_, the index after it), braces nested."""
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c in "{[" and (c == open_ or c == "{"):
            depth += 1
        elif c in "}]" and (c == close or c == "}"):
            depth -= 1
            if depth == 0:
                return s[i + 1:j], j + 1
        j += 1
    return s[i + 1:], len(s)


def add_keys(tex: str) -> str:
    """\\milonnextkey{key} before every section's command (its title's first word), for the contents' page numbers:
    the command's title then writes its page to milon.aux (\\milonsecmark)."""
    out, pos = [], 0
    pat = re.compile(r"\\(%s)(?=[\[{])" % "|".join(SECTION_COMMANDS))
    for m in pat.finditer(tex):
        i = m.end()
        if tex[i] == "[":
            _, i = _arg(tex, i, "[", "]")
        if i >= len(tex) or tex[i] != "{":
            continue
        title, _ = _arg(tex, i, "{", "}")
        title = re.sub(r"\\[A-Za-z@]+|\\\\|[{}]", " ", title)
        k = key(title)
        if k:
            out.append(tex[pos:m.start()] + "\\milonnextkey{%s}" % k)
            pos = m.start()
    out.append(tex[pos:])
    return "".join(out)


def front(path=PATH):
    """(the title page's TeX, the contents page's TeX), or None without the DOCX."""
    if not os.path.exists(path):
        return None
    pages = _pages(path)
    return title_page(pages[0]), contents_page(pages[1] if len(pages) > 1 else [])
