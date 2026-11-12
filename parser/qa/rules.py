"""Layout rules distilled from Rav Kalner's review comments (tex.golden.short/rejects*.pdf).

Each rule is general (applies to every page), not a check of one specific word.
"""
import re
from dataclasses import dataclass
from typing import List

from pdfmodel import COL_X0, COL_X1, HEB, LEADING, Line, Page, Span

XREF = re.compile(r"^\s*(ע״ע|ע\"ע|ע׳|ע')\s")


@dataclass
class Finding:
    rule: str
    page: int
    bbox: tuple
    message: str
    text: str = ""


def _union(spans: List[Span]) -> tuple:
    return (min(s.bbox[0] for s in spans), min(s.bbox[1] for s in spans),
            max(s.bbox[2] for s in spans), max(s.bbox[3] for s in spans))


def headword_size(pages: List[Page]) -> List[Finding]:
    """A bold term opening a paragraph is an entry headword -> must be headword size (11pt, \\ערך/\\תערך).
    Rav: 'צ"ל גדול במספר כמו כותרת ראשית' (חושך, חכמת ישראל, טבע); Oct 2025: רצי"ה headwords like regular."""
    out = []
    for p in pages:
        for ln in p.lines:
            if not ln.para_start:
                continue
            cs = ln.content_spans()
            if not cs or not cs[0].bold or XREF.match(cs[0].text):
                continue
            if round(cs[0].size) < 11:
                out.append(Finding("headword-size", p.number, cs[0].bbox,
                                   f"paragraph-opening headword is {cs[0].size:.0f}pt ({cs[0].role()}), expected 11pt",
                                   cs[0].text))
    return out


def subheading_size(pages: List[Page]) -> List[Finding]:
    """A bold term inside a paragraph (sub-headword) must be the size of the definition text around it.
    Rav: 'כותרת המשנה אמורה להיות בגודל הטקסט של ההגדרה - רק מודגשת' (האור הנשגב, האידיאליות הנשמתית)."""
    out = []
    for p in pages:
        for ln in p.lines:
            spans = [s for s in ln.content_spans() if not s.is_source]
            for i, s in enumerate(spans):
                if not s.bold or (i == 0 and ln.para_start):
                    continue
                neigh = [t for t in spans[max(0, i - 2):i + 3] if not t.bold and t.family == s.family]
                if neigh and all(round(t.size) != round(s.size) for t in neigh):
                    ref = max(round(t.size) for t in neigh)
                    if round(s.size) != ref:
                        out.append(Finding("subheading-size", p.number, s.bbox,
                                           f"bold sub-headword {s.size:.0f}pt next to {ref}pt definition text", s.text))
    return out


def xref_not_bold(pages: List[Page]) -> List[Finding]:
    """Cross references (ע"ע ..., ע' במדור ...) are plain text. Rav: 'לא אמור להיות מודגש'."""
    out = []
    for p in pages:
        for ln in p.lines:
            for s in ln.content_spans():
                if XREF.match(s.text) and s.bold:
                    out.append(Finding("xref-bold", p.number, s.bbox, "cross reference is bold", s.text))
    return out


def source_smaller(pages: List[Page]) -> List[Finding]:
    """A source [..] is one size smaller than the definition it follows.
    Rav: 'המקור צריך להיות בגופן הקטן במספר א' מן טקסט ההגדרה'."""
    out = []
    for p in pages:
        for ln in p.lines:
            prev_def = None
            for s in ln.spans:
                if s.is_mark or len(HEB.findall(s.text)) < 2:
                    continue  # bracket/punctuation fragments carry no size information
                if s.is_source and prev_def is not None and s.family == prev_def.family:
                    if round(s.size) >= round(prev_def.size):
                        out.append(Finding("source-size", p.number, s.bbox,
                                           f"source {s.size:.0f}pt is not smaller than its definition {prev_def.size:.0f}pt",
                                           s.text))
                elif not s.bold and not s.is_source:
                    prev_def = s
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


ALL_RULES = [headword_size, subheading_size, xref_not_bold, source_smaller, footnote_same_page,
             column_balance, white_hole, spacing, makaf_runs, meuyan_centered]


def run_all(pages: List[Page]) -> List[Finding]:
    out = []
    for rule in ALL_RULES:
        out.extend(rule(pages))
    return sorted(out, key=lambda f: (f.page, f.rule))
