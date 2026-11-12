"""Layout rules distilled from Rav Kalner's review comments (tex.golden.short/rejects*.pdf).
For the look of the words (size, bold, font) see qa/word_oracle.py.

Each rule is general (applies to every page), not a check of one specific word.
"""
import re
from dataclasses import dataclass
from typing import List

from pdfmodel import COL_X0, COL_X1, LEADING, Page, Span

XREF = re.compile(r"^\s*(ע״ע|ע\"ע|ע׳|ע')\s")


@dataclass
class Finding:
    rule: str
    page: int
    bbox: tuple
    message: str
    text: str = ""




def xref_not_bold(pages: List[Page]) -> List[Finding]:
    """Cross references (ע"ע ..., ע' במדור ...) are plain text. Rav: 'לא אמור להיות מודגש'."""
    out = []
    for p in pages:
        for ln in p.lines:
            for s in ln.content_spans():
                if XREF.match(s.text) and s.bold:
                    out.append(Finding("xref-bold", p.number, s.bbox, "cross reference is bold", s.text))
    return out




def footnote_number(s: Span):
    """The number opening a footnote: it sits at the right edge of the footnote block. Alone in its span,
    or - for a short footnote - glued to the text, at the end of the extracted (visual-order) string."""
    if s.bbox[2] < COL_X1["R"] - 3:
        return None
    m = re.fullmatch(r"\.?(\d+)\.?", s.text.strip()) or re.search(r"(\d+)\s*$", s.text)
    return int(m.group(1)) if m else None


def footnote_same_page(pages: List[Page]) -> List[Finding]:
    """A footnote is printed on the page of its mark. Rav: 'ההערה שייכת לעמ' הבא'."""
    out = []
    notes = {}  # page -> {n: span}
    marks = {}
    for p in pages:
        notes[p.number] = {}
        for s in p.footnote_spans:
            n = footnote_number(s)
            if n is not None:
                notes[p.number][n] = s
        marks[p.number] = {int(n): s for ln in p.lines for s in ln.spans if s.is_mark for n in s.text.split()}
    for p in pages:
        for n, s in notes[p.number].items():
            if n not in marks[p.number]:
                later = [q for q in (p.number + 1, p.number + 2) if n in marks.get(q, {})]
                where = f" (its mark is on page {later[0]})" if later else ""
                out.append(Finding("footnote-page", p.number, s.bbox, f"footnote {n} printed without its mark{where}",
                                   str(n)))
        for n, s in marks[p.number].items():
            if n not in notes[p.number] and any(n in notes.get(q, {}) for q in (p.number + 1, p.number + 2)):
                out.append(Finding("footnote-page", p.number, s.bbox, f"mark {n}: footnote text pushed to a later page",
                                   str(n)))
    return out


def column_balance(pages: List[Page]) -> List[Finding]:
    """Where two columns end together (end of section/letter), the right column must not be shorter.
    Rav: 'צריכה העמודה הימנית להיות הארוכה מן העמודה השמאלית'."""
    out = []
    for p in pages:
        r, l = p.column("R"), p.column("L")
        if not r or not l:
            continue
        rb, lb = r[-1].baseline, l[-1].baseline
        if lb > rb + LEADING / 2:
            out.append(Finding("column-balance", p.number, (COL_X0["L"], rb, COL_X1["L"], lb),
                               f"left column ends {lb - rb:.0f}pt below the right one", ""))
    return out


def white_hole(pages: List[Page]) -> List[Finding]:
    """No large empty block at the bottom of a column while the other column (or the next page) continues.
    Rav: 'נוצר כאן חור לבן' — prefer moving a line over leaving a hole."""
    out = []
    for p in pages:
        r, l = p.column("R"), p.column("L")
        if not r or not l:
            continue
        rb, lb = r[-1].baseline, l[-1].baseline
        bottom = max(rb, lb)
        if p.footnote_rule_y is None and bottom < 600:
            continue  # short page = end of a section, judged by column_balance
        if rb < bottom - 2.5 * LEADING:
            out.append(Finding("white-hole", p.number, (COL_X0["R"], rb, COL_X1["R"], bottom),
                               f"right column stops {bottom - rb:.0f}pt above the left one", ""))
    return out


def spacing(pages: List[Page]) -> List[Finding]:
    """Vertical space between entries is uniform; stretched (or squeezed) gaps look wrong.
    Rav: 'הרווח שנוצר כאן מופרז', 'המרווחים כאן דחוקים'. Nominal: 14pt leading, +1ex (~4.3pt) between entries."""
    out = []
    for p in pages:
        for col in ("R", "L"):
            for ln in p.column(col):
                g = ln.gap_before
                if g is None:
                    continue
                if g > LEADING + 4.3 + 6 and not any(ln.baseline - 40 < h.bbox[3] < ln.baseline for h in p.headings):
                    out.append(Finding("spacing-excess", p.number, (ln.x0, ln.baseline - g, ln.x1, ln.baseline),
                                       f"gap of {g:.1f}pt before line (nominal {LEADING}/{LEADING + 4.3:.0f})", ln.text[:30]))
                elif g < LEADING - 1.5:
                    out.append(Finding("spacing-squeezed", p.number, (ln.x0, ln.baseline - g, ln.x1, ln.baseline),
                                       f"gap of {g:.1f}pt before line (< {LEADING} leading)", ln.text[:30]))
    return out


def makaf_runs(pages: List[Page]) -> List[Finding]:
    """No runs of hyphens/makafs. Rav: 'יותר מידי קו-קוים'."""
    out = []
    for p in pages:
        for ln in p.lines:
            for s in ln.spans:
                if re.search(r"[־-]{2,}", s.text):
                    out.append(Finding("makaf-run", p.number, s.bbox, "run of hyphens/makafs", s.text))
    return out


def meuyan_centered(pages: List[Page]) -> List[Finding]:
    """A line made only of ◊ is centered in its column. Rav: 'אמור להיות במרכז העמודה, ולא בצד'."""
    out = []
    for p in pages:
        for ln in p.lines:
            t = ln.text.strip()
            if t and set(t) <= {"◊", " "}:
                mid = (ln.x0 + ln.x1) / 2
                cmid = (COL_X0[ln.col] + COL_X1[ln.col]) / 2
                if abs(mid - cmid) > 6:
                    out.append(Finding("meuyan-center", p.number, (ln.x0, ln.baseline - 10, ln.x1, ln.baseline),
                                       f"◊ line is {mid - cmid:+.0f}pt off the column center", t))
    return out


# Font size/weight is not checked here: qa/word_oracle.py compares every word's look with Word itself, which
# is exact. (Size rules on the PDF alone - headword 11pt, sub-headword = text size, source one size down -
# could not tell a sub-entry from a headword and gave hundreds of false findings; removed Nov 2026.)
ALL_RULES = [xref_not_bold, footnote_same_page, column_balance, white_hole, spacing, makaf_runs, meuyan_centered]


def run_all(pages: List[Page]) -> List[Finding]:
    out = []
    for rule in ALL_RULES:
        out.extend(rule(pages))
    return sorted(out, key=lambda f: (f.page, f.rule))
