"""The sources index (מפתח מקורות) of the book's end: the Rav's round 15 (27/12/2026, ledger 15.2).

The Rav has it only as the old typesetter's PDF (pages שעה–תכו of the 6th edition's pagination, "העימוד בPDF מתחיל
בעמ' שעה"); the user chose that we rebuild it: sources_pdf.py reads that PDF once into a table kept in
input_dict/מפתח מקורות.tsv (gitignored: the book's text), and the book sets the table page for page as the old
print: every line at its place, every cell right-aligned at its column, a reference repeated from the line above
in white (left out here), as there. A later change of his is a line of the table (a page that then runs over
moves its last lines on: not yet needed).

The table: a comment line, then a line per printed line: page, y (pt from his page's top), kind (title / book /
labels / row, sources_pdf.Line), then five fields per cell: its right edge (pt from his page's left), 1 when
printed (0: white, a repeat of the line above), its size (pt), 1 when bold, its text.

texer writes \\milonsources{pages} after the appendices (tex(): \\milonsrcpage{lines} a page,
\\milonsrcline{depth}{cells} a line at its depth under the text area's top,
\\milonsrccell{distance}{size}{bold 1/0}{text} a cell, its right edge at that distance from the text's right edge).
"""
import logging
import os
from typing import List

import sources_pdf
from sources_pdf import Cell, Line

logger = logging.getLogger(__name__)

TSV = os.path.join("input_dict", "מפתח מקורות.tsv")
RAV_PDF = os.path.join("input_dict", "מפתח מקורות.rav.pdf")
RIGHT = 532.0       # his text's right edge (the titles and the first column end there)
TEXT_HEIGHT = 620.0  # ours (milon.tex's geometry: 10.7in less 3.5cm and 1.8cm), a little under
HEADER = ("# page\ty\tkind\t(right\tprinted\tsize\tbold\ttext)...  the sources index, read from his PDF by "
          "sources_pdf.py")
FIELDS = 5


def write(lines: List[Line], path: str = TSV):
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(HEADER + "\n")
        for ln in lines:
            cells = [f"{c.right:g}\t{int(c.visible)}\t{c.size:g}\t{int(c.bold)}\t{c.text}" for c in ln.cells]
            f.write("\t".join([str(ln.page), f"{ln.y:g}", ln.kind] + cells) + "\n")


def read(path: str = TSV) -> List[Line]:
    out = []
    with open(path, encoding="utf-8") as f:
        for raw in f:
            raw = raw.rstrip("\n")
            if not raw or raw.startswith("#"):
                continue
            parts = raw.split("\t")
            page, y, kind, rest = int(parts[0]), float(parts[1]), parts[2], parts[3:]
            if len(rest) % FIELDS:
                raise ValueError(f"{path}: a line of page {page} at {y:g} has a cell without its {FIELDS} fields")
            ln = Line(page, y, kind)
            for i in range(0, len(rest), FIELDS):
                right, printed, size, bold, text = rest[i:i + FIELDS]
                ln.cells.append(Cell(text, float(right), 0.0, printed == "1", float(size), bold == "1"))
            out.append(ln)
    return out


def ensure() -> bool:
    """The table, made from the Rav's PDF when missing or older than it; False when there is neither."""
    if os.path.exists(RAV_PDF) and (not os.path.exists(TSV) or os.path.getmtime(TSV) < os.path.getmtime(RAV_PDF)):
        if os.path.exists(TSV):
            logger.warning("%s is newer than %s: the table is read again from it (changes made in the table "
                           "are lost; keep a copy)", RAV_PDF, TSV)
        write(sources_pdf.read(RAV_PDF))
    return os.path.exists(TSV)


def _escape(text: str) -> str:
    for a, b in (("\\", "\\textbackslash{}"), ("{", "\\{"), ("}", "\\}"), ("&", "\\&"), ("%", "\\%"),
                 ("$", "\\$"), ("#", "\\#"), ("_", "\\_"), ("~", "\\textasciitilde{}"), ("^", "\\^{}")):
        text = text.replace(a, b)
    return text


def tex(lines: List[Line]) -> str:
    """The pages as TeX: his lines at his depths (the page's first line at the text's top; a page taller than ours
    is pressed together), each printed cell at his distance from the right edge. In bp, the PDF's unit, as his
    coordinates (TeX's pt is 0.4% smaller: a line 400pt down sat 1.5 too high)."""
    out = []
    pages = sorted({ln.page for ln in lines})
    for p in pages:
        ls = [ln for ln in lines if ln.page == p]
        top = ls[0].y
        span = ls[-1].y - top
        scale = min(1.0, (TEXT_HEIGHT - 20) / span) if span else 1.0
        body = []
        for ln in ls:
            cells = "".join(f"\\milonsrccell{{{max(0.0, RIGHT - c.right):.1f}bp}}{{{c.size:g}}}{{{int(c.bold)}}}"
                            f"{{{_escape(c.text)}}}" for c in ln.cells if c.visible)
            if cells:
                body.append(f"\\milonsrcline{{{(ln.y - top) * scale:.1f}bp}}{{{cells}}}")
        out.append("\\milonsrcpage{%\n" + "\n".join(body) + "}\n")
    return f"\\milonsources{{{len(pages)}}}{{%\n" + "".join(out) + "}\n"


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8")
    if not ensure():
        sys.exit(f"neither {TSV} nor {RAV_PDF}")
    ls = read()
    cells = [c for ln in ls for c in ln.cells]
    print(f"{TSV}: {len({ln.page for ln in ls})} pages, {len(ls)} lines, {len(cells)} cells "
          f"({sum(not c.visible for c in cells)} white)")
