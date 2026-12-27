"""Reads the sources index (מפתח מקורות) from the old typesetter's PDF (the Rav's round 15, ledger 15.2).

The Rav has the index only as this PDF (pages שעה–תכו of the 6th edition, PrimoPDF); the user chose (27/12/2026)
that we rebuild it: its lines are read here into rows, kept as a table (sources_index.py), and the book sets it.

What the PDF holds:
- Hebrew in visual order: a line's characters right to left by their x are the text's logical order, but a run of
  digits or Latin letters reads left to right, and a bracket is the mirror of its glyph; a space is a gap or a
  space character.
- The titles and the column labels in an old 8-bit font: each character's code, read as Mac Roman, is the byte of
  the letter in ISO-8859-8 (Á → מ).
- Every data line names its whole reference; a value equal to the line above's (and all the reference columns
  before it) is drawn white: hidden.
- Per page: the running header (number, "מפתח מקורות") above y 80 and the thumb tab's white text in the margin.

read(path) -> [Line]: every line of every page, its cells (text, right edge, left edge, visible), its kind:
"title" (14.9pt: the index's name, a part: תורה, נביאים...), "book" (12.9pt: a book or a source's name), "labels"
(the column labels), "row" (data).
"""
import re
import sys
from dataclasses import dataclass, field
from typing import List

import pymupdf

GAP_SPACE = 2.2        # a gap between two characters wider than this is a space
GAP_CELL = 9.0         # ... wider than this parts two cells
MIRROR = str.maketrans("()[]{}<>", ")(][}{><")
LTR = re.compile(r"[0-9A-Za-z]+(?:[.,:/־\-][0-9A-Za-z]+)*")
TOP = 80               # the running header above
MARGIN = (75, 545)     # the thumb tab outside (its white text "מפתח מקורות" reaches x 562; the table ends at 532)


@dataclass
class Cell:
    text: str
    right: float
    left: float
    visible: bool
    size: float
    bold: bool = False      # set in the old 8-bit fonts: the titles, the books' names, the column labels


@dataclass
class Line:
    page: int
    y: float
    kind: str
    cells: List[Cell] = field(default_factory=list)

    def text(self) -> str:
        return " | ".join(c.text for c in self.cells)


# The vowel points' font (FA2o00): its codes as read in context ("אֹמֶר", "חֵן", "צָפוּן", "שַׂר", "הֶקְדֵּשׁ",
# "לְךָ דֻמִיָּה", "נִיחֹחִי"); its spaces are only the glyphs' advance
POINTS = {"¤": "\u05b6", "¥": "\u05b5", "¦": "\u05b4", "§": "\u05b0", "¨": "\u05b8", "©": "\u05b7", "ª": "\u05bb",
          "Ÿ": "\u05b9"}
POINT_FONT = "FA2o00"
HOLAM = "\u05b9"       # drawn at its letter's top left: on the next letter's border
PRIVATE = {"\ue803": "ךָ"}  # the body font's private glyphs: a final kaf with its qamats ("לְךָ דֻמִיָּה")


def _legacy(ch: str) -> str:
    if ord(ch) < 0x20:
        return "נ"      # its byte, 0xF0 (Mac Roman's Apple logo), comes out of the PDF as a control (\r, \x10)
    try:
        return ch.encode("mac_roman").decode("iso8859_8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return ch


def _logical(chars) -> str:
    """Characters in visual order (right to left) with their gaps -> the text in logical order."""
    out, last = [], None
    for x1, x0, ch in chars:
        if last is not None and last - x1 > GAP_SPACE and ch != " " and (out and out[-1] != " "):
            out.append(" ")
        out.append(ch)
        last = x0
    text = "".join(out).translate(MIRROR)
    text = LTR.sub(lambda m: m.group(0)[::-1], text)
    return re.sub(r"\s+", " ", text).strip()


def read(path: str, pages=None, margin=MARGIN) -> List[Line]:
    """pages: the 1-based pages to read (all when None); a line's page is its page in the PDF. margin: the x range
    of the text (his PDF's by default; qa/sources_check.py reads ours, whose text starts 10pt further left)."""
    lines = []
    with pymupdf.open(path) as doc:
        for n, page in enumerate(doc):
            if pages is not None and n + 1 not in pages:
                continue
            rows, points = {}, []
            for b in page.get_text("rawdict")["blocks"]:
                for ln in b.get("lines", ()):
                    for s in ln["spans"]:
                        legacy = "F62o00" not in s["font"] and not any("\u0590" <= c["c"] <= "\u05ff"
                                                                       for c in s["chars"])
                        for c in s["chars"]:
                            y = round(c["origin"][1], 0)
                            x0, x1 = c["bbox"][0], c["bbox"][2]
                            if y < TOP or x1 < margin[0] or x1 > margin[1]:
                                continue
                            if POINT_FONT in s["font"]:
                                if c["c"] in POINTS:
                                    points.append((c["origin"][1], (x0 + x1) / 2, POINTS[c["c"]]))
                                continue
                            ch = _legacy(c["c"]) if legacy else PRIVATE.get(c["c"], c["c"])
                            if "\ue000" <= ch <= "\uf8ff":
                                raise ValueError(f"page {n + 1}: an unknown private glyph {hex(ord(ch))}")
                            rows.setdefault(y, []).append((x1, x0, ch, s["color"] == 0xFFFFFF, s["size"], legacy,
                                                           s["font"]))
            for py, px, mark in points:     # a point after the letter under its centre, on the nearest line
                near = [y for y in rows if abs(y - py) < 4]
                hits = [c for y in near for c in rows[y] if c[1] - 0.3 <= px <= c[0] + 0.3 and c[2].strip()]
                if not hits:
                    raise ValueError(f"page {n + 1}: a vowel point at x {px:.1f}, y {py:.1f} on no letter")
                if mark == HOLAM:   # the letter whose left edge is nearest the dot
                    hits = [c for y in near for c in rows[y] if c[1] - 1.5 <= px <= c[0] and c[2].strip()] or hits
                    letter = min(hits, key=lambda c: abs(c[1] - px))
                else:
                    letter = min(hits, key=lambda c: abs((c[0] + c[1]) / 2 - px))
                y = next(y for y in near if letter in rows[y])
                rows[y].append((letter[0] - 0.001, letter[1], mark) + letter[3:])
            for y in sorted(rows):
                chars = sorted(rows[y], key=lambda c: -c[0])
                cells, cur = [], []
                for c in chars:
                    if cur and (cur[-1][1] - c[0] > GAP_CELL or cur[-1][3] != c[3]
                                or abs(cur[-1][4] - c[4]) > 1     # a book's name, then its first row
                                or (cur[-1][6] != c[6] and cur[-1][1] - c[0] > 1)):   # another font past a gap: "ספר" | "פרשה"
                        cells.append(cur)
                        cur = []
                    cur.append(c)
                if cur:
                    cells.append(cur)
                cs = []
                for cell in cells:
                    text = _logical([(c[0], c[1], c[2]) for c in cell])
                    if text:
                        cs.append(Cell(text, round(cell[0][0], 1), round(cell[-1][1], 1), not cell[0][3],
                                       round(max(c[4] for c in cell), 1), cell[0][5]))
                if not cs:
                    continue
                size = cs[0].size       # the line's first cell: a title, a book's name, or a row's
                kind = "title" if size > 14 else "book" if size > 12 else "row"
                if any(c.text == "ערך" for c in cs) and any(c.text.startswith("מדור") for c in cs):
                    kind = "labels"
                lines.append(Line(n + 1, y, kind, cs))
    return lines


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    for ln in read(sys.argv[1]):
        if len(sys.argv) < 3 or ln.kind != "row":
            print(ln.page, ln.y, ln.kind, " | ".join(f"{c.right:.0f}{'' if c.visible else '~'} {c.text}"
                                                     for c in ln.cells))
