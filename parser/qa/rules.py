"""Layout rules distilled from Rav Kalner's review comments (tex.golden.short/rejects*.pdf), checked on the PDF
alone. For the look of the words (size, bold, font) see qa/word_oracle.py; for line breaks and the gaps
between entries against the DOCX, qa/structure_oracle.py.

    uv run python qa/rules.py [tex | tex/milon.pdf] [--all]

Each rule is general (applies to every page), not a check of one specific word. A finding that milonpage.sty
reports itself in milon.lay (next to the PDF) is accepted, with the package's reason: a short page, the end
of a section, a footnote longer than a page, a left column that no cut can make shorter (the Rav's open
questions), a part set at its natural height whose left column ends lines above the right one (the most even
cut the lines and the widow rule allow; matched to its part of the page by the lay rows' order). The rest are
failures: exit code 1. --all lists the accepted ones too.
"""
import collections
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

sys.path.insert(0, str(Path(__file__).parent))
from pdfmodel import COL_X0, COL_X1, LEADING, Page, Span  # noqa: E402

XREF = re.compile(r"^\s*(ע״ע|ע\"ע|ע׳|ע')\s")
MEUYAN_SPACE = 5.69   # \מעויןמרכזי: \vspace{2mm} after a centered ◊ line (milon.tex)
FULL_BOTTOM = 719.4   # the last baseline of a full page without footnotes
# how far above the page bottom a full page's columns may end: none without footnotes; with footnotes the
# band above the footnote rule varies with the page (14-28pt on the full pages of the book, Nov 2026)
HOLE_NO_NOTES, HOLE_NOTES = 2.0, 30.0


@dataclass
class Finding:
    rule: str
    page: int
    bbox: tuple
    message: str
    text: str = ""
    part: Optional[int] = None   # which part of the page (between full-width headings) that has lines
    also: tuple = ()             # more boxes of the fault's place, besides bbox


def body_pages(pages: List[Page]) -> List[Page]:
    return [p for p in pages if p.body]


def xref_not_bold(pages: List[Page]) -> List[Finding]:
    """Cross references (ע"ע ..., ע' במדור ...) are plain text. Rav: 'לא אמור להיות מודגש'."""
    out = []
    for p in body_pages(pages):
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


DIAMOND_LINE = {"◊", "♦", " "}   # a separator line: ◊, or the black ♦ (DOCX of 2/12/2026)


def note_number_period(pages: List[Page]) -> List[Finding]:
    """A footnote's number is printed without a period, as its mark in the text ("1" not "1."). The Rav's answer 35
    (2/12/2026, ledger 8.6): "כך." for the number without it, and of his round-7 mark on it: "סתם טעות שלי".
    The number sits at the right edge of the footnote block (footnote_number), right of the notes' text (which ends at
    x 504.6): a period there, by its position (a span's text is in visual order, and joins a note's own last period
    to its number: ".13"), is the number's."""
    out = []
    for p in pages:
        for s in p.footnote_spans:
            if footnote_number(s) is None:
                continue
            line = [t for t in p.footnote_spans if abs(t.baseline - s.baseline) < 1]
            if any(c == "." and x0 > 505 for t in line for c, x0, _ in t.chars):
                out.append(Finding("note-number-period", p.number, s.bbox, "a footnote's number with a period",
                                   s.text.strip()[-6:]))
    return out


def footnote_same_page(pages: List[Page]) -> List[Finding]:
    """A footnote is printed on the page of its mark. Rav: 'ההערה שייכת לעמ' הבא'.
    Numbering restarts with each section, and a mark can re-mention an earlier footnote (\\footnotemark[n]):
    a mark is blamed for a footnote on another page (multicol pushed some notes to the next page, and printed
    others before their mark, Rav's rejects3 p30) only when that page has no mark of that number."""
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
                other = [q for q in (p.number + 1, p.number + 2, p.number - 1) if n in marks.get(q, {})]
                where = f" (its mark is on page {other[0]})" if other else ""
                out.append(Finding("footnote-page", p.number, s.bbox, f"footnote {n} printed without its mark{where}",
                                   str(n)))
        for n, s in marks[p.number].items():
            if n in notes[p.number]:
                continue
            orphan = lambda q: n in notes.get(q, {}) and n not in marks.get(q, {})  # noqa: E731
            if any(orphan(q) for q in (p.number + 1, p.number + 2)):
                out.append(Finding("footnote-page", p.number, s.bbox, f"mark {n}: footnote text pushed to a later page",
                                   str(n)))
            elif orphan(p.number - 1):
                out.append(Finding("footnote-page", p.number, s.bbox,
                                   f"mark {n}: footnote text printed on the page before", str(n)))
    return out


def column_parts(p: Page):
    """(part, right column's lines, left column's lines) of each part of the page between full-width headings
    (a section can end in the middle of a page), for the parts that have lines. Each such part is one
    multicols environment, one row of milon.lay."""
    k = 0
    for top, bottom in p.segments():
        r = [ln for ln in p.column("R") if top < ln.baseline <= bottom]
        l = [ln for ln in p.column("L") if top < ln.baseline <= bottom]
        if r or l:
            yield k, r, l
            k += 1


def column_ends(p: Page):
    """(part, right column's last line, left column's last line) of each part of the page (column_parts)."""
    for k, r, l in column_parts(p):
        yield k, (r[-1] if r else None), (l[-1] if l else None)


def column_balance(pages: List[Page]) -> List[Finding]:
    """Where two columns end together (end of section/letter), the right column must not be shorter.
    Rav: 'במקום כזה רצוי שהעמודות תהיינה שוות, ואם אי אפשר, מ"מ צריכה העמודה הימנית להיות הארוכה מן
    העמודה השמאלית'."""
    out = []
    for p in body_pages(pages):
        for k, r, l in column_parts(p):
            if not r or not l:
                continue
            rb, lb = r[-1].baseline, l[-1].baseline
            if lb > rb + LEADING / 2:
                # the place of the fault: the two column ends, and the left column's first line (the line that
                # belongs at the foot of the right column)
                first = (COL_X0["L"], l[0].baseline - 10, COL_X1["L"], l[0].baseline + 2)
                out.append(Finding("column-balance", p.number, (COL_X0["L"], rb - 10, COL_X1["R"], lb),
                                   f"left column ends {lb - rb:.0f}pt below the right one", "", k, (first,)))
    return out


def white_hole(pages: List[Page]) -> List[Finding]:
    """The left column ends with the right one, or one line above it at most: else an empty block is left
    at its foot. Rav (rejects p55): 'הורדו שתי השורות לעמוד הבא. ונוצר כאן "חור לבן"... או שתעבור שורה מן
    העמודה הקודמת לעמודה הזאת, ויווצרו שתי עמודות באורך שווה'."""
    out = []
    for p in body_pages(pages):
        for k, r, l in column_ends(p):
            if r is None:
                continue
            # an empty left column: one line in the right one is the most a balanced part leaves
            lb = l.baseline if l is not None else r.baseline - 1.5 * LEADING
            if r.baseline - lb > 1.5 * LEADING:
                out.append(Finding("white-hole", p.number, (COL_X0["L"], lb - 10, COL_X1["L"], r.baseline),
                                   f"left column ends {r.baseline - lb:.0f}pt above the right one", "", k))
    return out


def page_hole(pages: List[Page]) -> List[Finding]:
    """The columns reach the page bottom: the footnote rule, or the last line of a full page. Rav (rejects p55):
    'ונוצר כאן "חור לבן"' - two lines moved to the next page left an empty block above the footnotes."""
    out = []
    for p in body_pages(pages):
        if not p.lines:
            continue
        bottom = max(ln.baseline for ln in p.lines)
        if p.footnote_rule_y:
            room, limit, floor = p.footnote_rule_y - bottom, HOLE_NOTES, p.footnote_rule_y
        else:
            room, limit, floor = FULL_BOTTOM - bottom, HOLE_NO_NOTES, FULL_BOTTOM
        if room > limit:
            out.append(Finding("page-hole", p.number, (COL_X0["L"], bottom, COL_X1["R"], floor),
                               f"the columns end {room:.0f}pt above the page bottom", ""))
    return out


def spacing(pages: List[Page]) -> List[Finding]:
    """Vertical space between entries is uniform; stretched (or squeezed) gaps look wrong.
    Rav: 'הרווח שנוצר כאן מופרז', 'המרווחים כאן דחוקים'. Nominal: 14pt leading, +4.47pt between entries
    (\\paragraphs), + 2mm after a centered ◊."""
    out = []
    for p in body_pages(pages):
        # a list on Word's grid (texer's \milonlistpitch: Word's exact line spacing, the names list's 12pt; the Rav's
        # PDF of it, round 15, ledger 15.5): every gap on the page a whole number of one pitch under the leading
        gaps = [ln.gap_before for col in ("R", "L") for ln in p.column(col) if ln.gap_before is not None]
        pitch = min(gaps, default=LEADING)
        if pitch < LEADING - 1.5 and pitch > 8 and \
                all(abs(g / pitch - round(g / pitch)) * pitch < .5 for g in gaps):
            continue
        for col in ("R", "L"):
            prev = None
            other = p.column("L" if col == "R" else "R")
            first = p.column(col)[:1]
            for ln in p.column(col):
                g = ln.gap_before
                after_meuyan = prev is not None and prev.text.strip() and set(prev.text.strip()) <= DIAMOND_LINE
                # a line above both columns: its column's first line, the other column starting level with the line
                # after it (texer's \miloncolheading, Word's two-column list under its heading: the Rav, 2/12/2026,
                # ledger 8.23, "שיראה כמו בוורד": Word's two blank lines under it)
                over_both = prev is not None and first and prev is first[0] and other and \
                    abs(min(x.baseline for x in other) - ln.baseline) < 1
                prev = ln
                if g is None or over_both:
                    continue
                limit = LEADING + 4.3 + 6 + (MEUYAN_SPACE if after_meuyan else 0)
                if g > limit and not any(ln.baseline - 40 < h.bbox[3] < ln.baseline for h in p.headings):
                    out.append(Finding("spacing-excess", p.number, (ln.x0, ln.baseline - g, ln.x1, ln.baseline),
                                       f"gap of {g:.1f}pt before line (nominal {LEADING}/{LEADING + 4.3:.0f})", ln.text[:30]))
                elif g < LEADING - 1.5:
                    out.append(Finding("spacing-squeezed", p.number, (ln.x0, ln.baseline - g, ln.x1, ln.baseline),
                                       f"gap of {g:.1f}pt before line (< {LEADING} leading)", ln.text[:30]))
    return out


def makaf_runs(pages: List[Page]) -> List[Finding]:
    """No runs of hyphens/makafs. Rav: 'יותר מידי קו-קוים'."""
    out = []
    for p in body_pages(pages):
        for ln in p.lines:
            for s in ln.spans:
                if re.search(r"[־-]{2,}", s.text):
                    out.append(Finding("makaf-run", p.number, s.bbox, "run of hyphens/makafs", s.text))
    return out


def meuyan_centered(pages: List[Page]) -> List[Finding]:
    """A line made only of ◊ is centered in its column. Rav: 'אמור להיות במרכז העמודה, ולא בצד'. A note's mark on
    it too (round 7, 26/11/2026, "◊◊" with a note before יראת שמים: "אמור להיות במרכז השורה ולא בצד"; until then
    the mark made it a line of text, and this rule skipped it). A line of black diamonds "♦♦" too (the DOCX of
    2/12/2026, three in the appendices: the Rav's round-7 notes 7.11-7.13, ledger 8.18)."""
    out = []
    for p in body_pages(pages):
        for ln in p.lines:
            t = "".join(s.text for s in ln.spans if not s.is_mark).strip()
            if t and set(t) <= DIAMOND_LINE:
                mid = (ln.x0 + ln.x1) / 2
                cmid = (COL_X0[ln.col] + COL_X1[ln.col]) / 2
                if abs(mid - cmid) > 6:
                    out.append(Finding("meuyan-center", p.number, (ln.x0, ln.baseline - 10, ln.x1, ln.baseline),
                                       f"◊ line is {mid - cmid:+.0f}pt off the column center", t))
    return out


# Font size/weight is not checked here: qa/word_oracle.py compares every word's look with Word itself, which
# is exact. (Size rules on the PDF alone - headword 11pt, sub-headword = text size, source one size down -
# could not tell a sub-entry from a headword and gave hundreds of false findings; removed Nov 2026.)
# (11pt bold in mid-paragraph prints as in Word, the Rav's answer of 16/11/2026: qa/word_oracle.py checks it)


RIGHT_ONLY_LINES = 3   # milonpage's \milonrightonly, 45pt balanced: three lines a column


def right_only(pages: List[Page]) -> List[Finding]:
    """The end of a section or letter alone on its page, three lines a column at most: all in the right column.
    The Rav's answer 31 (26/11/2026, "כך ננהג. א."), and round 7 (the same day, on the end of letter ל, "לשון
    יונית"): "להעביר לעמודה הימנית. ולהשאיר את השמאלית ריקה". A page of one part with no heading on it, whose
    columns hold at most three lines each and whose left column holds any: a finding (milon.lay accepts it when
    the page is not the end of a section, kind E)."""
    out = []
    for p in body_pages(pages):
        parts = list(column_parts(p))
        if len(parts) != 1 or p.headings:
            continue
        _, r, l = parts[0]
        if l and len(r) <= RIGHT_ONLY_LINES and len(l) <= RIGHT_ONLY_LINES:
            out.append(Finding("right-only", p.number, (COL_X0["L"], l[0].baseline - 10, COL_X1["L"], l[-1].baseline),
                               f"the end of a section in two columns ({len(r)} + {len(l)} lines): all in the right "
                               f"one", l[0].text, 0))
    return out


ALL_RULES = [xref_not_bold, note_number_period, footnote_same_page, column_balance, white_hole, page_hole, spacing, makaf_runs,
             meuyan_centered, right_only]


def run_all(pages: List[Page]) -> List[Finding]:
    out = []
    for rule in ALL_RULES:
        out.extend(rule(pages))
    return sorted(out, key=lambda f: (f.page, f.rule))


# ---------------------------------------------------------------- what milonpage.sty reports itself
def read_lay(path: Path) -> Dict[int, List[dict]]:
    """milon.lay: page kind C F h band HR HL firstfn lastfn trials badR badL gbal pageno gap club nosplit rid room. One
    row for each multicols part of a body page that holds lines, in order (a heading in mid-page closes one
    and opens the next). gbal: no cut makes the right column the longer one - 1 it is stretched to end with
    the left one (the Rav's answer to question 4), 2 the left one stays the longer. pageno: \\c@page (odd = a
    left-hand page; rows before Nov 2026: the physical page - 2). club: the left column of a left-hand page
    ends with a paragraph's first line that could not be helped (question 5)."""
    out: Dict[int, List[dict]] = collections.defaultdict(list)
    if path.exists():
        for ln in path.read_text().splitlines():
            f = ln.split()
            if f and f[0].isdigit():
                new = len(f) >= 18
                out[int(f[0])].append(dict(kind=f[1], gbal=len(f) > 13 and f[13] != "0",
                                           pageno=int(f[14]) if new else int(f[0]) - 2,
                                           club=new and f[16] != "0"))
    return dict(out)


KIND_REASON = {"S": "a short page (the stretch limit, or a footnote that must stay with its mark: the Rav's "
                    "questions on stretching and long footnotes)",
               "E": "the end of a section", "F": "a forced page break",
               "X": "nothing more fits (a heading kept with its footnotes)",
               "G": "a footnote longer than a page",
               "D": "a long footnote goes on to the next page (the Rav's answer to question 2), and full columns "
                    "would stretch too much"}
# parts set at their natural height (milonpage.sty's \milon@balance): the columns as even as a cut between
# lines allows, the right one the longer; the widow rule can make it longer by a few lines
NATURAL = ("E", "S", "F", "G", "D")


def lay_row(f: Finding, rows: List[dict], n_parts: Optional[int]) -> Optional[dict]:
    """The milon.lay row of the finding's part of the page: rows and parts match in order when their counts
    agree; otherwise (or for a finding of the whole page) the page's last row."""
    if f.part is not None and n_parts == len(rows):
        return rows[f.part]
    return rows[-1]


def accepted(f: Finding, lay: Dict[int, List[dict]], parts: Dict[int, int] = None) -> Optional[str]:
    """The package's reason for a finding, when milon.lay explains it; else None (a failure).
    parts: page -> how many parts of it hold lines (column_ends), to match the rows to the parts."""
    rows = lay.get(f.page)
    if not rows:
        return None
    row = lay_row(f, rows, (parts or {}).get(f.page))
    if f.rule in ("column-balance", "white-hole"):
        if row["gbal"]:
            # (gbal 1: the right column stretched to end with the left one, 2: beyond \milonmaxbadness)
            return "no cut makes the right column the longer one (the Rav's answer to question 4)"
        if row["kind"] == "G":
            return KIND_REASON["G"]
        if f.rule == "white-hole" and row["kind"] in NATURAL:
            return (f"{KIND_REASON[row['kind']]}: the columns at their natural height, the right one the "
                    f"longer (the most even cut the lines and the widow rule allow)")
    if f.rule == "right-only" and row["kind"] != "E":
        return f"not the end of a section: {KIND_REASON.get(row['kind'], 'kind ' + row['kind'])}"
    if f.rule == "page-hole" and any(r["kind"] in KIND_REASON for r in rows):
        return KIND_REASON[next(r["kind"] for r in reversed(rows) if r["kind"] in KIND_REASON)]
    return None


def main(argv):
    show_all = "--all" in argv
    args = [a for a in argv if not a.startswith("--")]
    target = Path(args[0] if args else "tex")
    pdf = target / "milon.pdf" if target.is_dir() else target
    import pdfmodel
    pages = pdfmodel.load(str(pdf))
    lay = read_lay(pdf.with_suffix(".lay"))
    parts = {p.number: sum(1 for _ in column_ends(p)) for p in body_pages(pages)}
    findings = run_all(pages)
    why = {id(f): accepted(f, lay, parts) for f in findings}
    bad = [f for f in findings if why[id(f)] is None]
    ok = collections.Counter(why[id(f)] for f in findings if why[id(f)])
    for f in bad:
        print(f"  {f.rule:16s} page {f.page:<4} {f.message}  {f.text[:40]}")
    if show_all:
        for f in findings:
            if why[id(f)]:
                print(f"  (accepted) {f.rule:16s} page {f.page:<4} {f.message}: {why[id(f)]}")
    print(f"{pdf}: {len([p for p in pages if p.body])} body pages, {len(bad)} findings"
          + (f" ({'no milon.lay' if not lay else 'milon.lay'}"
             f"{': ' + ', '.join(f'{n} accepted: {r}' for r, n in ok.items()) if ok else ''})"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
