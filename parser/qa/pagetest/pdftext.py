"""Read a milon PDF at the character level: lines (body columns, headings, footnote area), Latin-digit
tokens, superscript footnote marks and footnote labels. Independent of milonpage's own bookkeeping.

Geometry (milon.tex): paper 20.7cm x 10.7in, text 2.3cm from left and right, header above y=70pt.
"""
import re
from dataclasses import dataclass, field
from typing import List, Optional

import pymupdf

HEADER_Y = 70.0  # running header and page number are above this
TEXT_X0, TEXT_X1 = 65.2, 521.6  # text block (2.3cm margins on a 20.7cm page)
MIDDLE_X = (TEXT_X0 + TEXT_X1) / 2  # right column (read first) is x > MIDDLE_X
MARK_MAX_SIZE = 7.5  # footnote marks in the text are ~6pt; the smallest body text (\mytiny) is 8pt
HEADING_MIN_SIZE = 12.0  # letter headings are \large (14.4pt); body text is at most 11pt
DIGIT_GAP = 0.8  # digits closer than this belong to one number
RULE_MIN_Y = HEADER_Y + 10  # the footnote rule can be high up: a page of footnotes has a few body lines


@dataclass
class Ch:
    c: str
    x0: float
    x1: float
    y0: float
    y1: float
    base: float
    size: float


@dataclass
class Line:
    page: int  # 1-based
    area: str  # "B" body column, "H" heading, "F" footnote area
    col: str  # "R"/"L" for body, "" otherwise
    base: float
    seg: int = 0  # body: number of headings above it on the page (0 = before the first heading)
    chars: List[Ch] = field(default_factory=list)  # visual order, left to right
    marks: List[Ch] = field(default_factory=list)  # superscript digits attached to this line

    @property
    def visual(self) -> str:
        """The characters of the line, marks included, left to right, without spaces."""
        return "".join(c.c for c in sorted(self.chars + self.marks, key=lambda c: c.x0) if not c.c.isspace())

    def positions(self) -> List[float]:
        cs = [c for c in sorted(self.chars + self.marks, key=lambda c: c.x0) if not c.c.isspace()]
        return [c.x0 - cs[0].x0 for c in cs] if cs else []

    def clusters(self, chars=None):
        """Runs of digits, as (text, x0, x1), left to right."""
        out = []
        for c in sorted(chars if chars is not None else self.chars, key=lambda c: c.x0):
            if not c.c.isdigit():
                continue
            if out and c.x0 - out[-1][2] < DIGIT_GAP and abs(c.base - out[-1][3]) < 1:
                t, a, _, b = out[-1]
                out[-1] = (t + c.c, a, c.x1, b)
            else:
                out.append((c.c, c.x0, c.x1, c.base))
        return [(t, a, b) for t, a, b, _ in out]

    def tokens(self):
        """6-digit numbers in reading order (right to left), as (number, x0, x1); also any digit run longer
        than 6 (two tokens printed glued together - an error)."""
        toks, bad = [], []
        for t, a, b in self.clusters():
            if len(t) == 6:
                toks.append((int(t), a, b))
            elif len(t) > 6:
                bad.append(t)
        toks.sort(key=lambda t: -t[1])
        return toks, bad

    def mark_clusters(self):
        return self.clusters(self.marks)


@dataclass
class Page:
    number: int
    rule_y: Optional[float]
    lines: List[Line]
    headings: List[Line]

    def body(self):
        return [ln for ln in self.lines if ln.area in "BH"]

    def foot(self):
        return [ln for ln in self.lines if ln.area == "F"]


def _rule_y(pg) -> Optional[float]:
    """The footnote rule: a horizontal line/thin rectangle in the lower part of the text block."""
    ys = []
    for dr in pg.get_drawings():
        for it in dr["items"]:
            if it[0] == "l":
                p, q = it[1], it[2]
                if abs(p.y - q.y) < 0.5 and p.y > RULE_MIN_Y and abs(q.x - p.x) > 30 \
                        and min(p.x, q.x) > TEXT_X0 - 5 and max(p.x, q.x) < TEXT_X1 + 5:
                    ys.append(p.y)
            elif it[0] == "re":
                r = it[1]
                if r.height < 1.5 and r.width > 30 and r.y0 > RULE_MIN_Y and r.x0 > TEXT_X0 - 5 \
                        and r.x1 < TEXT_X1 + 5:
                    ys.append((r.y0 + r.y1) / 2)
    return min(ys) if ys else None


def load(path: str) -> List[Page]:
    doc = pymupdf.open(path)
    pages = []
    for pg in doc:
        rule = _rule_y(pg)
        chars = []
        seen = set()
        for b in pg.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for s in ln["spans"]:
                    for c in s["chars"]:
                        x0, y0, x1, y1 = c["bbox"]
                        if y1 < HEADER_Y or x1 < TEXT_X0 - 6 or x0 > TEXT_X1 + 6:
                            continue
                        key = (c["c"], round(x0, 1), round(c["origin"][1], 1))
                        if key in seen:  # the stroke copy of fake-bold (Miriam) text
                            continue
                        seen.add(key)
                        chars.append(Ch(c["c"], x0, x1, y0, y1, c["origin"][1], s["size"]))
        lines: List[Line] = []
        heads: List[Line] = []
        marks = []
        for ch in chars:
            if ch.size < MARK_MAX_SIZE and ch.c.isdigit():
                marks.append(ch)
                continue
            if rule is not None and ch.base > rule:
                area, col = "F", ""
            elif ch.size > HEADING_MIN_SIZE:
                area, col = "H", ""
            else:
                area, col = "B", ("R" if (ch.x0 + ch.x1) / 2 > MIDDLE_X else "L")
            target = None
            for line in lines:
                if line.area == area and line.col == col and abs(line.base - ch.base) < 1.5:
                    target = line
                    break
            if target is None:
                target = Line(pg.number + 1, area, col, ch.base)
                lines.append(target)
            target.chars.append(ch)
        # a mark belongs to the nearest line whose baseline is just below (or at) it, in its column/area
        for m in marks:
            area = "F" if rule is not None and m.base > rule else "B"
            col = ("R" if (m.x0 + m.x1) / 2 > MIDDLE_X else "L") if area == "B" else ""
            cands = [ln for ln in lines if ln.area == area and ln.col == col and -1 <= ln.base - m.base < 9]
            if not cands:  # a line of marks only?
                target = Line(pg.number + 1, area, col, m.base)
                lines.append(target)
            else:
                target = min(cands, key=lambda ln: ln.base - m.base)
            target.marks.append(m)
        # a big letter on a body line's baseline, in its column, is part of that line, not a heading: the Guttman
        # Stam initial of an entry in אותיות (\stamletter). As a heading it cut the page into segments by height,
        # and the reading order changed wherever the two columns were cut differently.
        for h in [ln for ln in lines if ln.area == "H"]:
            for ch in list(h.chars):
                col = "R" if (ch.x0 + ch.x1) / 2 > MIDDLE_X else "L"
                body = [ln for ln in lines if ln.area == "B" and ln.col == col and abs(ln.base - ch.base) < 2]
                if body:
                    body[0].chars.append(ch)
                    h.chars.remove(ch)
            if not h.chars:
                lines.remove(h)
        for line in lines:
            line.chars.sort(key=lambda c: c.x0)
        heads = sorted([ln for ln in lines if ln.area == "H"], key=lambda ln: ln.base)
        for line in lines:
            if line.area == "B":
                line.seg = sum(1 for h in heads if h.base < line.base)
            elif line.area == "H":
                line.seg = sum(1 for h in heads if h.base <= line.base)
        lines.sort(key=lambda ln: ({"B": 0, "H": 0, "F": 1}[ln.area], ln.seg, ln.area != "H",
                                   ln.col != "R", ln.base))
        pages.append(Page(pg.number + 1, rule, lines, heads))
    return pages


def label_of(line: Line) -> Optional[int]:
    """A footnote's number printed at the right edge of its first line ("n."), or None."""
    cs = [c for c in line.chars if not c.c.isspace()]
    if not cs:
        return None
    right = max(c.x1 for c in cs)
    if right < TEXT_X1 - 3:
        return None
    cl = line.clusters()
    if not cl:
        return None
    t, a, b = max(cl, key=lambda x: x[2])
    if b < right - 8:  # the rightmost item of the line is not a number (allow the "." beside it)
        return None
    return int(t) if len(t) < 5 else None


HEB = re.compile(r"[א-ת]")
