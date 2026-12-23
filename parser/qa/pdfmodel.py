"""Read a milon PDF back into a layout model: pages -> columns -> lines -> spans, plus footnote area.

The model knows only what is visible in the PDF (positions, fonts, sizes, weight), so the rules built
on it check what the reader (the Rav) actually sees, independent of how the parser typed things.
"""
import re
import unicodedata
from dataclasses import dataclass, field
from typing import List, Optional

import pymupdf

# Geometry of input_tex/milon.tex: 20.7cm x 10.7in page, left/right margins 2.3cm, columnsep 1.5pc.
HEADER_RULE_Y = 70.0  # header line is drawn at y~63; body text starts below it
MIDDLE_X = 293.4  # page center; right column (read first, RTL) is x > MIDDLE_X
COL_X0 = {"R": 302.0, "L": 65.0}  # left edge of each column's text
COL_X1 = {"R": 522.0, "L": 285.0}  # right edge (where Hebrew lines start)
LEADING = 14.0  # all body sizes use 14pt leading (\mynormalsize etc.)
FOOTNOTE_MARK_SIZE = 6.0

HEB = re.compile(r"[א-ת]")


@dataclass
class Span:
    text: str
    font: str
    size: float
    bold: bool
    bbox: tuple  # x0, y0, x1, y1
    baseline: float
    # (char, x0, x1) of its characters: a span's text is in the order of the PDF's content stream, which for
    # right-to-left text can join non-adjacent characters (a ◊ at a line's start with the line's last words)
    chars: list = field(default_factory=list, repr=False)

    @property
    def family(self) -> str:
        return "Miriam" if "Miriam" in self.font else ("Times" if "Times" in self.font else self.font)

    @property
    def is_mark(self) -> bool:  # superscript footnote mark
        return abs(self.size - FOOTNOTE_MARK_SIZE) < 0.6 and re.fullmatch(r"[\d ]+", self.text.strip()) is not None

    @property
    def is_source(self) -> bool:  # citations are always in [...] (PDF text may show mirrored brackets)
        return "[" in self.text or "]" in self.text

    def role(self) -> str:
        """Best-effort inverse of texer.latex_type: map the visual style back to the TeX command."""
        s, b, fam = round(self.size), self.bold, self.family
        if fam == "Times":
            table = {(11, True): "ערך", (10, True): "משנה/הגדרהמודגשת", (10, False): "הגדרה",
                     (9, False): "מקור/צהגדרה", (9, True): "צמשנה/צהגדרהמודגשת", (8, False): "צמקור",
                     (6, False): "סימן-הערה"}
            return table.get((s, b), f"Times{s}{'b' if b else ''}")
        if fam == "Miriam":
            table = {(11, True): "תערך", (9, False): "תהגדרה", (9, True): "תמשנה/תהגדרהמודגשת", (8, False): "תמקור"}
            return table.get((s, b), f"Miriam{s}{'b' if b else ''}")
        return f"{fam}{s}"


@dataclass
class Line:
    col: str  # "R" / "L"
    spans: List[Span]
    baseline: float
    x0: float
    x1: float
    para_start: bool = False
    gap_before: Optional[float] = None  # baseline distance from previous line in the column

    @property
    def text(self) -> str:
        return "".join(s.text for s in self.spans)

    def content_spans(self) -> List[Span]:
        """Spans that carry letters (skip ◊, quotes, dashes, marks)."""
        return [s for s in self.spans if HEB.search(s.text) and not s.is_mark]


@dataclass
class Page:
    number: int  # 1-based
    lines: List[Line] = field(default_factory=list)  # body lines, both columns, top to bottom
    # a page of the two-column body has the header rule; chapter pages, the motto pages (one centered block)
    # and the title pages do not, and the column rules don't apply to them
    body: bool = False
    footnote_rule_y: Optional[float] = None
    footnote_spans: List[Span] = field(default_factory=list)
    headings: List[Span] = field(default_factory=list)  # anything bigger than 11pt in the body

    def column(self, col: str) -> List[Line]:
        return [ln for ln in self.lines if ln.col == col]

    def segments(self) -> List[tuple]:
        """(top, bottom) of the parts of the page between full-width headings (a chapter or a letter title
        across both columns): each part is read right column first, then left. A heading inside one column
        (a big letter in section אותיות) does not cut the page. A heading cuts it when it reaches into the gutter
        between the columns: a centered letter title can be narrower than the gutter (ו, 4pt wide at 291.4-295.4;
        until Nov 2026 it had to reach 2pt past the middle on both sides, missed it, and the checks read the
        columns of such a page whole, the text below the title before the left column's text above it)."""
        cuts = sorted(h.bbox[1] for h in self.headings if h.bbox[0] < COL_X0["R"] - 1 and h.bbox[2] > COL_X1["L"] + 1)
        bounds = [-1.0] + cuts + [1e9]
        return list(zip(bounds, bounds[1:]))

    def body_bottom(self) -> float:
        return self.footnote_rule_y - 20 if self.footnote_rule_y else 760.0


def _bold_spans(page) -> List[pymupdf.Rect]:
    """Detect AutoFakeBold (Miriam): xdvipdfmx draws the text filled (texttrace type 0) and then once
    more as a stroke (type 1) at the same position (its box can be off by a point from the span's)."""
    return [pymupdf.Rect(t["bbox"]) for t in page.get_texttrace() if t["type"] == 1]


def _split_by_stroke(chars, strokes):
    """Group a span's characters into consecutive (bold, chars) runs: a character is bold when the
    centre of its box lies inside a stroke (fake-bold copy)."""
    out = []
    for c in chars:
        x0, y0, x1, y1 = c["bbox"]
        p = pymupdf.Point((x0 + x1) / 2, (y0 + y1) / 2)
        bold = any(p in st for st in strokes)
        if out and out[-1][0] == bold:
            out[-1][1].append(c)
        else:
            out.append((bold, [c]))
    return out


def _stroked(bbox, strokes) -> bool:
    r = pymupdf.Rect(bbox)
    return any((r & st).get_area() > 0.5 * r.get_area() for st in strokes if r.intersects(st))


def _split_marks(chars) -> str:
    """Digits of one superscript span, with a space wherever they don't touch. TeX prints no space
    character, and pymupdf infers one only from a wide enough gap, so two marks printed close together
    (\\footnotemark[22] \\footnote[27]) can come out as one span "2722". The digits of one number touch."""
    out = chars[0]["c"]
    for a, b in zip(chars, chars[1:]):
        if b["bbox"][0] - a["bbox"][2] > 0.3:
            out += " "
        out += b["c"]
    return out


def _xs(chars) -> list:
    return [(c["c"], c["bbox"][0], c["bbox"][2]) for c in chars]


def line_words(line: "Line", letters=re.compile(r"[א-ת]"), spans: bool = False) -> list:
    """The Hebrew words of a line in reading order (right to left), from the positions of its characters:
    a word ends at a character that is not a letter, or at a gap between two letters. A pointed letter can
    be one presentation-form character (U+FB2B שׂ): its letter is taken, without the points.
    spans=True: (word, the span of its first letter) pairs."""
    chars = []
    for s in line.spans:
        if s.is_mark:
            continue
        for c, x0, x1 in s.chars:
            c = "".join(ch for ch in unicodedata.normalize("NFKD", c) if letters.match(ch))
            if c:
                chars.append((c, x0, x1, s))
    chars.sort(key=lambda c: -(c[1] + c[2]))
    words, prev = [], None
    for c, x0, x1, s in chars:
        if prev is not None and prev[1] - x1 < 1.2:
            words[-1][0] += c
        else:
            words.append([c, s])
        prev = (c, x0, x1)
    return [(w, s) for w, s in words] if spans else [w for w, _ in words]


def printed_words(line: "Line", gap: float = 1.2, counted=re.compile(r"[א-תA-Za-z0-9]")) -> int:
    """The words of a line as TeX prints them, footnote marks aside: runs of characters parted by a space
    (a gap wider than `gap`; a space is 1.7pt at the least), holding a letter or a digit ("[עפ"י פ"א קעז]." is
    three, a lone dash none), as src/widowmarks.py counts the words of a paragraph's last line."""
    chars = sorted(((unicodedata.normalize("NFKD", c), x0, x1) for s in line.spans if not s.is_mark
                    for c, x0, x1 in s.chars if not c.isspace()), key=lambda c: c[1])
    words, x_end = [], None
    for c, x0, x1 in chars:
        if x_end is None or x0 - x_end > gap:
            words.append("")
        words[-1] += c
        x_end = x1 if x_end is None or x0 - x_end > gap else max(x_end, x1)
    return sum(1 for w in words if counted.search(w))


def load(path: str, front: bool = False) -> List[Page]:
    """The PDF's pages; without the pages printed from other DOCXs than the book's (front=False: volume 1's front,
    פתיחה, and volume 2's opening pages, pages.Book.front_pages(): the book's checks read the body; since 4/12/2026,
    docs/plan-front-matter.md, the front holds pages of running text, lists and LaTeX's own footnotes)."""
    doc = pymupdf.open(path)
    skip = set()
    if not front:
        import os
        import sys
        sys.path.insert(0, os.path.dirname(__file__))
        import pages as pages_mod
        skip = pages_mod.Book(path).front_pages()
    pages = []
    for pg in doc:
        if pg.number + 1 in skip:
            continue
        page = Page(number=pg.number + 1)
        # footnote rule: the horizontal line under the header rule. It can be high on the page: a page whose
        # footnotes are long (milonpage.sty puts every footnote on its mark's page) or one long footnote.
        for dr in pg.get_drawings():
            # the book's rules are stroked in black; a reviewer's highlights and boxes (in the annotated
            # rounds) are colored, and some are filled shapes with horizontal edges
            if dr.get("type") != "s" or max(dr.get("color") or (1,)) > 0.2:
                continue
            for it in dr["items"]:
                if it[0] != "l" or abs(it[1].y - it[2].y) >= 0.5:
                    continue
                # short rule = new footnotes; full-width rule = footnote continued from the previous page
                if it[1].y > HEADER_RULE_Y and abs(it[2].x - it[1].x) > 50:
                    page.footnote_rule_y = it[1].y
                elif abs(it[2].x - it[1].x) > 300:
                    page.body = True
        if not page.body:
            # a body page without the header rule: a page printing a part's or sub-section's heading (since the
            # Rav's round 12, ledger 12.1, its header holds the page number alone): a number atop it and text in
            # both columns (an introduction's or a title page has no number)
            words = pg.get_text("words")
            numbered = any(w[3] < HEADER_RULE_Y for w in words)
            inside = [w for w in words if w[1] > HEADER_RULE_Y and w[3] < pg.rect.height - 60]
            right = sum(1 for w in inside if w[0] >= COL_X0["R"] - 2 and w[2] <= COL_X1["R"] + 2)
            left = sum(1 for w in inside if w[0] >= COL_X0["L"] - 2 and w[2] <= COL_X1["L"] + 2)
            page.body = numbered and right > 20 and left > 20
        fake_bold = _bold_spans(pg)
        raw: List[Span] = []
        seen = set()
        for b in pg.get_text("rawdict")["blocks"]:
            for ln in b.get("lines", []):
                for s in ln["spans"]:
                    text = "".join(c["c"] for c in s["chars"])
                    if not text.strip():
                        continue
                    bbox = tuple(s["bbox"])
                    dup = (text, round(bbox[0]), round(bbox[1]))
                    if dup in seen:  # the stroke copy of fake-bold text
                        continue
                    seen.add(dup)
                    if "Miriam" not in s["font"]:
                        if abs(s["size"] - FOOTNOTE_MARK_SIZE) < 0.6 and text.strip().isdigit():
                            text = _split_marks(s["chars"])
                        raw.append(Span(text, s["font"], s["size"], "Bold" in s["font"], bbox, s["origin"][1],
                                        _xs(s["chars"])))
                        continue
                    # fake bold is a render mode, so one span can hold a bold phrase and the regular text
                    # after it: split the span into runs of stroked / unstroked characters
                    for bold, chars in _split_by_stroke(s["chars"], fake_bold):
                        cb = (min(c["bbox"][0] for c in chars), bbox[1], max(c["bbox"][2] for c in chars), bbox[3])
                        raw.append(Span("".join(c["c"] for c in chars), s["font"], s["size"], bold, cb,
                                        s["origin"][1], _xs(chars)))
        for sp in raw:
            x0, y0, x1, y1 = sp.bbox
            if y1 < HEADER_RULE_Y or x1 < COL_X0["L"] - 5 or x0 > COL_X1["R"] + 5:
                continue  # running header, page number, thumbs
            if page.footnote_rule_y and y0 > page.footnote_rule_y:
                page.footnote_spans.append(sp)
                continue
            if sp.size > 11.5 and "Stam" not in sp.font:
                page.headings.append(sp)
                continue
            # (a Stam letter, 14pt: the first letter of a headword in section אותיות, \stamletter: part of its
            # line, which it joins by its baseline)
            col = "R" if (x0 + x1) / 2 > MIDDLE_X else "L"
            # group into lines by column + baseline (marks sit higher: attach to nearest line later)
            target = None
            for line in page.lines:
                if line.col == col and abs(line.baseline - sp.baseline) < (5 if sp.is_mark else 2):
                    target = line
                    break
            if target is None:
                target = Line(col, [], sp.baseline, x0, x1)
                page.lines.append(target)
            target.spans.append(sp)
            target.x0, target.x1 = min(target.x0, x0), max(target.x1, x1)
        # a line made only of superscript marks belongs to the text line just below it
        for line in [ln for ln in page.lines if all(s.is_mark for s in ln.spans)]:
            below = [ln for ln in page.lines if ln.col == line.col and ln is not line
                     and 0 < ln.baseline - line.baseline < 8]
            if below:
                below[0].spans.extend(line.spans)
                page.lines.remove(line)
        # a line across the page (it crosses the 17pt gutter: its two halves a word space apart, or one span over
        # the gutter) is no column's line: it goes with the headings, which cut the page into parts (the line
        # centered under a part's title, the Rav's round 7, 7.14; a page in one column, a title page's back, 7.3/7.7)
        across = set()
        for r in [ln for ln in page.lines if ln.col == "R"]:
            for l in [ln for ln in page.lines if ln.col == "L" and abs(ln.baseline - r.baseline) < 2]:
                if r.x0 - l.x1 < 10:
                    across.update((id(r), id(l)))
        for ln in page.lines:
            if ln.x0 < COL_X1["L"] - 2 and ln.x1 > COL_X0["R"] + 2:
                across.add(id(ln))
        for ln in [ln for ln in page.lines if id(ln) in across]:
            page.headings.extend(ln.spans)
            page.lines.remove(ln)
        for line in page.lines:
            line.spans.sort(key=lambda s: -s.bbox[2])  # RTL reading order: rightmost first
        page.lines.sort(key=lambda ln: (ln.col != "R", ln.baseline))
        _mark_paragraph_starts(page)
        pages.append(page)
    return pages


def _mark_paragraph_starts(page: Page) -> None:
    """A line starts a paragraph if the previous line in its column ended short (ragged last line of a
    justified paragraph), or there is extra vertical space before it, or it is first in the column."""
    heading_ys = [h.bbox[3] for h in page.headings]
    for col in ("R", "L"):
        prev = None
        for line in page.column(col):
            if prev is None:
                line.para_start = True
            else:
                line.gap_before = line.baseline - prev.baseline
                ended_short = prev.x0 > COL_X0[col] + 12
                extra_space = line.gap_before > LEADING + 2.5
                after_heading = any(prev.baseline < hy < line.baseline for hy in heading_ys)
                line.para_start = ended_short or extra_space or after_heading
            prev = line
