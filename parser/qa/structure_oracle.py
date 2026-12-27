"""Word-as-oracle for the structure of the text: the line breaks and the blank lines between entries.

The Rav's notes: 'אמורה להתחיל כאן שורה חדשה', 'אמור היה להיות רווח ביניהם', 'אמור להיות כאן רווח'. A blank
line between entries carries meaning (a different sense), so every one must be kept. In the book a DOCX
paragraph starts a new line, and an empty DOCX paragraph becomes the gap between entries (\\paragraphs,
4.47pt). This aligns the DOCX words with the PDF words (qa/word_oracle.py) and checks both ways:

    break-missing   the DOCX starts a new line (a paragraph, or a line break inside one) at a word that the
                    book runs on in the middle of a line
    break-extra     the book ends a line short (a paragraph's end) before a word the DOCX runs on
    gap-missing     the DOCX has a blank line before a paragraph, the book no gap (after a centered ◊ the book
                    prints the ◊'s own 2mm instead of the blank line, by design)
    gap-extra       the book has a gap between entries before a line, the DOCX no blank line
    widow           the last line of a DOCX line (a paragraph's, or the one before a line break in it) alone at the
                    top of a column, its other lines in the column before. Rav (rejects1 p8): 'עדיף לו זנבות קצרים
                    שכאלה - לא יעברו מעמוד לעמוד'. His answer to question 12 (17/11/2026): 'תמיד בראש הטור השמאלי
                    בלבד, ורק בשורה של ארבע מילים לפחות' - atop the left column, its other lines in the right one
                    of the same page, a line of four words or more (as printed, a source's counted) is allowed and
                    counted apart; any other is a finding.
    club            the first line of a DOCX line (each is a TeX paragraph: texer's new_line is \\par) alone at the
                    foot of the left column of a left-hand page (odd \\c@page, from milon.lay), its other lines on
                    the next page. The Rav's answer to question 5 (16/11/2026): 'אסור רק בתחתית עמוד שמאלי, שבו
                    הקורא צריך להפוך דף... אבל בתחתית עמוד ימני או טור ימני - מותר'. Where milon.lay says it could
                    not be helped (club = 1: the column holds nothing else) it is accepted and counted apart.
                    Needs milon.lay next to the PDF (the page's side); skipped without it.
(Until Nov 2026 also "headword-inline": 11pt bold on a word that doesn't open its DOCX line. The Rav decided on
16/11/2026 that such phrases print 11pt bold as in Word; the size of every word against Word is qa/word_oracle.py.)
And in the footnotes (one full-width block under the rule; every note opens a line, and so does every
paragraph of a note, footer.py):
    fn-break-missing a note's paragraph starts at a word that the book runs on in the middle of a line. Rav
                    (rejects3 p31, inside a note): 'אמורה להתחיל כאן שורה חדשה'.
    fn-break-extra  a footnote line ends short before a word the DOCX runs on

    uv run python qa/structure_oracle.py [--docx NAME] [--pdf tex/milon.pdf] [--percent N] [--show N]

Exit code 1 on any finding. Only what can be seen is checked: a line at the top of a column or after a
heading shows no gap, and a paragraph that ends on a full line shows no break (the book has no indent).
"""
import argparse
import collections
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
import parse  # noqa: E402,F401  (the parser's modules as it loads them; until 26/11/2026 it also put a 2015 python-docx on sys.path)
import docx  # noqa: E402
import hyperlinks  # noqa: E402
import word_pages  # noqa: E402

import pdfmodel  # noqa: E402
from pdfmodel import COL_X0  # noqa: E402
from rules import MEUYAN_SPACE, read_lay  # noqa: E402
from word_oracle import NIKUD, WORD, align  # noqa: E402

ENTRY_GAP = 16.0      # baseline distance: lines 14pt (+0.74pt stretch at most), entries 18.47pt (-0.4 shrink)
WIDOW_WORDS = 4      # the Rav's answer 12: a DOCX line's last line may open the left column with this many words
SHORT = 12.0         # a line whose end is this far from the column's left edge ended short


# ---------------------------------------------------------------- DOCX side
@dataclass
class DTok:
    word: str
    para: int
    line_start: bool = False   # first word of a paragraph, or the first after a line break inside one
    blank_before: bool = False  # an empty paragraph (or an empty line) since the previous word


def docx_tokens(docx_path: str, percent: int) -> List[DTok]:
    document = docx.Document(docx_path)
    hyperlinks.unwrap_document(document)  # (paragraph.runs skips the runs of a hyperlink)
    paragraphs = document.paragraphs
    limit = (len(paragraphs) * percent) // 100 + 1
    grid = word_pages.grid_list_paragraphs(document)    # a list on Word's grid prints no empty paragraph
    out: List[DTok] = []
    blank = False
    for idx, p in enumerate(paragraphs[:limit + 1]):
        # a makaf joins two words: the PDF side (pdfmodel.line_words) parts them at it, and so does this side
        # (NIKUD's range holds the makaf, U+05BE)
        text = NIKUD.sub("", "".join(r.text for r in p.runs).replace("־", " "))
        if not text.strip():
            blank = blank or idx not in grid
            continue
        start = True
        for k, line in enumerate(text.split("\n")):
            if not line.strip():
                # an empty line: two line breaks, or one at the start or the end of the paragraph (Word
                # shows "\nאבר" as a blank line and then אבר)
                blank = True
                continue
            words = WORD.findall(line)
            if not words and ("◊" in line or "♦" in line):
                # a ◊ alone on its line (a separator, printed centered): a token of its own on both sides, so
                # that a blank line before it and one after it are told apart (the black ♦, DOCX of 2/12/2026,
                # is the same token)
                words = ["◊"]
            for w in words:
                out.append(DTok(w, idx, start, blank and start))
                start = blank = False
            if k < text.count("\n"):
                start = True   # a line break: the next word opens a line
    return out


# ---------------------------------------------------------------- PDF side
@dataclass
class PLine:
    page: int
    col: str
    seg: int
    baseline: float
    x0: float
    text: str
    gap: Optional[float] = None   # the effective baseline distance from the line above (None: column top)
    prev: Optional["PLine"] = None
    toks: List[int] = field(default_factory=list)
    top: bool = False             # the first line of its column in this part of the page (not after a heading)
    nwords: int = 0               # its words as printed (pdfmodel.printed_words: "[עפ"י" is one)

    @property
    def ended_short(self) -> bool:
        # (the footnotes, col "F", span both columns: their lines end at the left column's edge)
        return self.x0 > COL_X0["L" if self.col == "F" else self.col] + SHORT

    @property
    def meuyan(self) -> bool:
        t = self.text.strip()
        return bool(t) and set(t) <= {"◊", "♦", " "}


@dataclass
class PTok:
    word: str
    line: PLine


def in_column(h, col: str) -> bool:
    """A heading (a span) that lies in the column."""
    right = (h.bbox[0] + h.bbox[2]) / 2 > pdfmodel.MIDDLE_X
    return right == (col == "R")


def pdf_lines(pdf_path: str):
    """Body lines in reading order (segments between full-width headings; in each, the right column then the
    left one), and their word tokens."""
    lines: List[PLine] = []
    toks: List[PTok] = []
    for page in pdfmodel.load(pdf_path):
        if not page.body:
            continue
        for seg, (top, bottom) in enumerate(page.segments()):
            for col in ("R", "L"):
                prev, first = None, True
                for ln in page.column(col):
                    if not top < ln.baseline <= bottom:
                        continue
                    if prev is not None and any(prev.baseline < h.bbox[3] < ln.baseline and in_column(h, col)
                                                for h in page.headings):
                        prev = None   # a heading inside the column (a big letter): the line after it opens a part
                    pl = PLine(page.number, col, seg, ln.baseline, ln.x0, ln.text, prev=prev, top=first,
                               nwords=pdfmodel.printed_words(ln))
                    first = False
                    if prev is not None:
                        pl.gap = ln.baseline - prev.baseline
                    for w in (["◊"] if pl.meuyan else pdfmodel.line_words(ln)):
                        pl.toks.append(len(toks))
                        toks.append(PTok(w, pl))
                    lines.append(pl)
                    prev = pl
    return lines, toks


def word_line_above(ln: PLine):
    """(the nearest line above with words, whether an entry gap lies between): None when the column top or a
    heading comes first, so that nothing can be seen. A centered ◊ line is followed by 2mm of its own
    (\\מעויןמרכזי): the gap after it is an entry gap only beyond that."""
    gap, cur = False, ln
    while cur.prev is not None:
        gap = gap or cur.gap > ENTRY_GAP + (MEUYAN_SPACE if cur.prev.meuyan else 0)
        cur = cur.prev
        if cur.toks:
            return cur, gap
    return None, gap


# ---------------------------------------------------------------- the checks
@dataclass
class Finding:
    kind: str
    page: int
    col: str
    baseline: float
    para: int
    words: str


def club_lines(dt: List[DTok], lines: List[PLine], d_of: dict, lay: dict):
    """(line, dt index, accepted) for every DOCX line's first line that ends the left column of a left-hand page
    while the DOCX line goes on, on a later page. lay: rules.read_lay (pageno = \\c@page, club)."""
    last: dict = {}
    for n, ln in enumerate(lines):
        last[(ln.page, ln.col)] = n     # reading order: the last part of the page comes last
    out = []
    for (page, col), n in last.items():
        rows = lay.get(page)
        if col != "L" or not rows or rows[-1]["pageno"] % 2 == 0:
            continue
        ln = lines[n]
        if not ln.toks or ln.toks[0] not in d_of or ln.toks[-1] not in d_of or ln.meuyan:
            continue
        if n + 1 >= len(lines) or lines[n + 1].page == page:
            continue     # the column's foot is not the page's (a later part of the page follows)
        i, k = d_of[ln.toks[0]], d_of[ln.toks[-1]]
        if not dt[i].line_start or k + 1 >= len(dt) or dt[k + 1].line_start:
            continue     # not a DOCX line's first line, or the line ends here
        out.append((ln, i, rows[-1]["club"]))
    return out


def check(dt: List[DTok], lines: List[PLine], pt: List[PTok], lay: Optional[dict] = None,
          clubs_ok: Optional[list] = None, widows_ok: Optional[list] = None) -> List[Finding]:
    """The findings; lay (rules.read_lay of the PDF's milon.lay) adds the club check (None: skipped), and the
    clubs milon.lay accepts go to clubs_ok (their lines), the widows the Rav allows (question 12) to widows_ok."""
    pairs = align(dt, pt)
    d_of = {j: i for i, j in pairs}
    p_of = {i: j for i, j in pairs}
    out = []

    def find(kind, i, j):
        ln = pt[j].line
        words = " ".join(t.word for t in dt[i:i + 6])
        out.append(Finding(kind, ln.page, ln.col, ln.baseline, dt[i].para, words))

    # from the DOCX: every line start and blank line
    for i, d in enumerate(dt):
        if not d.line_start or i not in p_of:
            continue
        j = p_of[i]
        ln = pt[j].line
        if ln.toks[0] != j:
            find("break-missing", i, j)
            continue
        above, gap = word_line_above(ln)
        # (after a centered ◊ the book prints its 2mm and no blank line: analyze_and_fix drops the line breaks
        # of a ◊ paragraph, so the DOCX's blank after a ◊ separator is that 2mm, ~symmetric with the 4.47pt
        # gap before it)
        after_meuyan = ln.prev is not None and ln.prev.meuyan
        if above is not None and d.blank_before and not gap and not after_meuyan:
            find("gap-missing", i, j)
    # from the PDF: every short line end and entry gap
    for ln in lines:
        if not ln.toks or ln.toks[0] not in d_of:
            continue
        i = d_of[ln.toks[0]]
        above, gap = word_line_above(ln)
        if above is None:
            continue
        if above.ended_short and not above.meuyan and not dt[i].line_start:
            find("break-extra", i, ln.toks[0])
        if gap and not dt[i].blank_before:
            find("gap-extra", i, ln.toks[0])
    # widows: a column's first line that continues a DOCX line and ends it: the DOCX opens a line after its
    # last word, and the next line of the column (if any) is that line (not a line with no words, like "445].").
    # The Rav's answer 12 (17/11/2026): allowed atop the left column, its other lines in the right one of the
    # same page, when it has four words or more (widows_ok)
    for n, ln in enumerate(lines):
        if not ln.top or not ln.toks or ln.toks[0] not in d_of or ln.toks[-1] not in d_of:
            continue
        i, k = d_of[ln.toks[0]], d_of[ln.toks[-1]]
        if dt[i].line_start or dt[i].word == "◊":
            continue
        if not (k + 1 == len(dt) or dt[k + 1].line_start):
            continue
        nxt = lines[n + 1] if n + 1 < len(lines) else None
        if nxt is not None and (nxt.page, nxt.col, nxt.seg) == (ln.page, ln.col, ln.seg) and (
                not nxt.toks or d_of.get(nxt.toks[0]) != k + 1):
            continue
        before = lines[n - 1] if n > 0 else None
        if (ln.col == "L" and ln.nwords >= WIDOW_WORDS and before is not None
                and (before.page, before.col, before.seg) == (ln.page, "R", ln.seg)):
            if widows_ok is not None:
                widows_ok.append(ln)
            continue
        find("widow", i, ln.toks[0])
    # clubs at the foot of a left-hand page (the Rav's question 5); those the package could not avoid aside
    if lay is not None:
        for ln, i, ok in club_lines(dt, lines, d_of, lay):
            if not ok:
                find("club", i, ln.toks[0])
            elif clubs_ok is not None:
                clubs_ok.append(ln)
    return sorted(out, key=lambda f: (f.page, f.col != "R", f.baseline))


# ---------------------------------------------------------------- footnotes
def footnote_docx_tokens(docx_path: str) -> List[DTok]:
    """The words of the DOCX footnotes; line_start on the first word of each paragraph of a note (footer.py
    prints a note's paragraphs on lines of their own) and after a line break inside one. para = the note's
    index in footnotes_part.notes."""
    import docx_fork_ludoo
    out: List[DTok] = []
    notes_doc = docx_fork_ludoo.Document(docx_path)
    hyperlinks.unwrap_ludoo(notes_doc)  # (paragraph.runs skips the runs of a hyperlink)
    for k, note in enumerate(notes_doc.footnotes_part.notes):
        for p in note.paragraphs:
            text = NIKUD.sub("", "".join(r.text for r in p.runs).replace("־", " "))
            start = True
            for n, line in enumerate(text.split("\n")):
                start = start or n > 0
                for w in WORD.findall(line):
                    out.append(DTok(w, k, start))
                    start = False
    return out


def footnote_pdf_lines(pdf_path: str):
    """The footnote lines of every page (the spans under the footnote rule, by baseline), and their words."""
    lines: List[PLine] = []
    toks: List[PTok] = []
    for page in pdfmodel.load(pdf_path):
        rows: dict = {}
        for s in page.footnote_spans:
            key = next((b for b in rows if abs(b - s.baseline) < 2), s.baseline)
            rows.setdefault(key, []).append(s)
        prev = None
        for b in sorted(rows):
            ss = rows[b]
            ln = pdfmodel.Line("F", ss, b, min(s.bbox[0] for s in ss), max(s.bbox[2] for s in ss))
            pl = PLine(page.number, "F", 0, b, ln.x0, ln.text, prev=prev, top=prev is None)
            if prev is not None:
                pl.gap = b - prev.baseline
            for w, _ in pdfmodel.line_words(ln, spans=True):
                pl.toks.append(len(toks))
                toks.append(PTok(w, pl))
            lines.append(pl)
            prev = pl
    return lines, toks


def check_footnotes(dt: List[DTok], lines: List[PLine], pt: List[PTok]) -> List[Finding]:
    """fn-break-missing / fn-break-extra (see the module's doc). A note continued from the page before has no
    line above it on its page: nothing to see there."""
    pairs = align(dt, pt)
    d_of = {j: i for i, j in pairs}
    p_of = {i: j for i, j in pairs}
    out = []

    def find(kind, i, j):
        ln = pt[j].line
        out.append(Finding(kind, ln.page, ln.col, ln.baseline, dt[i].para, " ".join(t.word for t in dt[i:i + 6])))

    for i, d in enumerate(dt):
        if d.line_start and i in p_of and pt[p_of[i]].line.toks[0] != p_of[i]:
            find("fn-break-missing", i, p_of[i])
    for ln in lines:
        if ln.prev is None or not ln.toks or ln.toks[0] not in d_of:
            continue
        i = d_of[ln.toks[0]]
        if ln.prev.ended_short and not dt[i].line_start:
            find("fn-break-extra", i, ln.toks[0])
    return sorted(out, key=lambda f: (f.page, f.baseline))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default="tex/milon.pdf")
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--show", type=int, default=60, help="how many findings to list")
    args = ap.parse_args(argv)
    docx_path = os.path.join("input_dict", args.docx)
    dt = docx_tokens(docx_path, args.percent)
    lines, pt = pdf_lines(args.pdf)
    fdt = footnote_docx_tokens(docx_path)
    flines, fpt = footnote_pdf_lines(args.pdf)
    lay_path = Path(args.pdf).with_suffix(".lay")
    lay = read_lay(lay_path) if lay_path.exists() else None
    ok: list = []
    wok: list = []
    found = check(dt, lines, pt, lay, ok, wok) + check_footnotes(fdt, flines, fpt)
    kinds = collections.Counter(f.kind for f in found)
    if lay is None:
        print(f"(no {lay_path}: the club check of the Rav's question 5 is skipped)")
    elif ok:
        print(f"  club accepted (milon.lay club = 1: the left column holds nothing else): "
              f"{len(ok)}, pages {sorted({ln.page for ln in ok})}")
    if wok:
        print(f"  widow allowed (question 12: atop the left column, {WIDOW_WORDS} words or more): {len(wok)}")
    for f in found[:args.show]:
        where = f"note {f.para:<6}" if f.col == "F" else f"docx para {f.para:<6}"
        print(f"  {f.kind:16s} page {f.page:<4} {f.col} y{f.baseline:5.0f}  {where} {f.words}")
    print(f"{args.pdf}: DOCX words {len(dt)}, PDF words {len(pt)}; footnotes: DOCX words {len(fdt)}, PDF words "
          f"{len(fpt)}; {len(found)} findings {dict(kinds)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
