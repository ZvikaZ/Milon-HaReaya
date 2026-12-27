"""Word's pages, read from the DOCX, and the layout rules the book takes from them (texer; qa/title_pages.py and
qa/page_breaks.py check the PDF against the same rules).

The parser reads Word's page breaks as line breaks (hyperlinks.unwrap_document) and the book makes its own pages.
But where Word's pages say something about the book's structure, the Rav wants it kept (round 7, 26/11/2026,
`review/rav-ledger.md` 7.3, 7.7, 7.8, 7.10). Rules, for the whole book (no list of places):
    chapter  a Word title page (every paragraph 13pt or more, one of 20pt or more with more than one letter) is a
             title page in the book: a heading printed mid-page that is one becomes a chapter opening
             (\\mypartchapter). 7.8: "צריך להיות בעמוד בפני עצמו כמו בפתיחת המודרים האחרים".
    back     the Word page right after a title page, when it holds no entry (no paragraph opens with a headword, 11pt
             bold; nothing 13pt or more; at most NOTE_WORDS words) and only short lines (LINE_WORDS: a credit, a
             list; not an introduction's running text, WPage.is_back), prints alone on the title page's back.
             7.3: "בעמוד הבא נשמטה השורה המצוייה בוורד" (the credit line after בעלי חיים's title page);
             7.7: "כל זה צריך להיות בעמוד בפני עצמו. (להעלות אותו לעמוד הקודם)" (the appendices' contents).
    newpage  where Word changes the number of columns (a continuous section break between sections of different
             column counts: the list of the entries' names in two columns, in a one-column DOCX), the text after
             the change opens a page. 7.10: "זה צריך לרדת למטה ומכאן להתחיל עמוד בפני עצמו חדש".
    backline a back page's line at Word's place: its height and start indent as fractions of Word's text area, or
             centered, read from the DOCX (back_layouts: empty lines, line spacing, w:ind, w:jc; confirmed within a
             line against Word's own PDF, Dec 2026). 8.20: "לעמד את זה בשליש האחרון של העמוד"; 8.22: "להסיט את כל זה
             יותר למרכז הרוחב של העמוד". A line with no start indent and no alignment of its own is centered (9.10,
             the credit of בעלי חיים: "אמור להיות באמצע הרוחב של העמוד").
    intro / intro1 / introlong / introend  a section's introduction (introductions()): its text up to Word's first
             page break. Up to INTRO_PAGE_WORDS words on the title page's back (intro), in one column when up to
             INTRO_COLUMN_WORDS words and no footnote (intro1; 9.8: "בעמודה אחת באמצע העמוד"); longer under
             "<title>, הגדרות מבוא" (introlong); the entries after it open a page (introend).
    colheading  the first line of a Word section with more columns than the one before it (the list of the entries'
             names, "שמות הערכים:") prints above both columns, which start level under it, and is the running
             header of its pages up to the next newpage (column_headings). 8.23, 8.24.
A short line under a part's title (7.14) is texer's rule (texer.UNDER_WORDS): Word has no sign of it.
"""
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

import hyperlinks
from format_classifier import StyleResolver

MARK = ""     # put in the text where Word's page break was (a private-use character: no word, and XML allows it)
LET = re.compile(r"[^א-ת]")
TITLE_SIZE = 20     # Word: a chapter's title 26pt, a part's 22-30pt (a letter's title, one letter, is left out)
HEADING_SIZE = 13   # Word: a subtitle 16-18pt; the body 7-12pt
NOTE_WORDS = 150    # a page of notes, not of entries
LINE_WORDS = 15     # a short line (a credit, a list's item), not running text
# an introduction of up to this many words fits one page of the book (two columns of 10pt hold about 700; the book's
# one-page introductions have 59-291 words, the longer ones 648-2962, Dec 2026). qa/title_pages.py checks that a
# short one is printed on one page.
INTRO_PAGE_WORDS = 450
# a one-page introduction of up to this many words (and no footnote) prints in one column, a block in the page's
# middle; a longer one in two balanced columns. The Rav, 3/12/2026 (ledger 9.8), on מוות ועניינו (104 words) and
# מקומות וארצות (59): "לעמד במרכז העמוד בעמודה אחת", "בעמודה אחת באמצע העמוד", as the old print's photos; and
# 26/11 (8.13) on מדרגות (291): "לעמד את הגדרות המבוא בשני טורים". 200 words take about a third of the page in one
# column; the book's one-page introductions have 59-121 words, and 291.
INTRO_COLUMN_WORDS = 200


@dataclass
class WPara:
    text: str
    size: float          # its biggest lettered run
    headword: bool       # opens with an 11pt bold run (an entry's headword)
    index: int = -1      # the DOCX paragraph
    notes: bool = False  # it holds a footnote's mark


@dataclass
class WPage:
    paras: List[WPara] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join(p.text for p in self.paras)

    @property
    def is_title(self) -> bool:
        return bool(self.paras) and all(p.size >= HEADING_SIZE for p in self.paras) and any(
            p.size >= TITLE_SIZE and len(LET.sub("", p.text)) > 1 for p in self.paras)

    @property
    def is_note(self) -> bool:
        return bool(self.paras) and all(p.size < HEADING_SIZE and not p.headword for p in self.paras) and \
            len(self.text.split()) <= NOTE_WORDS

    @property
    def is_back(self) -> bool:
        """A page of notes of short lines (a credit, a list), not running text: the book prints it alone on the title
        page's back. An introduction (running text, alone after its title page in Word too: מספרים, השגחה) stays at
        the head of the body: on the back, its lines would run the page's whole width, and the Rav saw it so in
        round 7 without a mark; whether it should have a page of its own is a question for him (ledger 7.15)."""
        return self.is_note and all(len(ln.split()) <= LINE_WORDS
                                    for p in self.paras for ln in p.text.split("\n"))


def _cols(sect) -> int:
    c = sect.find(qn("w:cols")) if sect is not None else None
    return int(c.get(qn("w:num")) or 1) if c is not None else 1


def mark_breaks(document) -> Dict[int, str]:
    """Before hyperlinks.unwrap_document makes the page breaks line breaks: a MARK after each, in its run. Returns
    {paragraph index: kind} of the section breaks that start a new page (the break is after that paragraph)."""
    for br in document.element.body.iter(qn("w:br")):
        if br.get(qn("w:type")) in ("page", "column"):
            t = OxmlElement("w:t")
            t.text = MARK
            br.addnext(t)
    sections = {}
    for i, p in enumerate(document.paragraphs):
        sect = p._p.find(qn("w:pPr") + "/" + qn("w:sectPr"))
        if sect is not None:
            t = sect.find(qn("w:type"))
            kind = t.get(qn("w:val")) if t is not None else "nextPage"
            if kind != "continuous":
                sections[i] = "section " + kind
    return sections


def column_changes(document) -> Set[int]:
    """The paragraphs that end a section at a continuous break where the number of columns changes."""
    ends = [(i, p._p.find(qn("w:pPr") + "/" + qn("w:sectPr"))) for i, p in enumerate(document.paragraphs)]
    ends = [(i, s) for i, s in ends if s is not None]
    cols = [_cols(s) for _, s in ends] + [_cols(document.element.body.find(qn("w:sectPr")))]
    out = set()
    for k, (i, s) in enumerate(ends):
        t = s.find(qn("w:type"))
        if t is not None and t.get(qn("w:val")) == "continuous" and cols[k] != cols[k + 1]:
            out.add(i)
    return out


def column_headings(document) -> List[str]:
    """The first line of every Word section with more columns than the section before it, when it is a short line
    (LINE_WORDS) that is no entry (no "-" after its first words): the list's heading ("שמות הערכים:", the appendices'
    first part). The Rav, 2/12/2026 (ledger 8.23: "להנמיך לגובה השורה המקבילה בעמודה הימנית שיראה כמו בוורד"; 8.24:
    "רק כאן צ"ל: שמות הערכים"): the heading above both columns, which start level under it, and the running header of
    the section's pages."""
    return [line for line, _ in column_lists(document)]


def _exact_pitch(paragraph) -> Optional[float]:
    """A paragraph's exact line spacing in pt (w:spacing w:lineRule="exact"), or None."""
    sp = paragraph._p.find(qn("w:pPr") + "/" + qn("w:spacing"))
    if sp is None or sp.get(qn("w:lineRule")) != "exact" or not sp.get(qn("w:line")):
        return None
    return int(sp.get(qn("w:line"))) / 20


def column_lists(document) -> List[tuple]:
    """(heading, pitch) of every list column_headings() finds: pitch = the exact line spacing most of the section's
    paragraphs have in Word (the names list: 12pt), None when most have none. The Rav's own PDF of the list (round
    15, ledger 15.5): every line on that grid, both columns level."""
    paras = document.paragraphs
    ends = [i for i, p in enumerate(paras) if p._p.find(qn("w:pPr") + "/" + qn("w:sectPr")) is not None]
    sects = [paras[i]._p.find(qn("w:pPr") + "/" + qn("w:sectPr")) for i in ends]
    sects.append(document.element.body.find(qn("w:sectPr")))
    starts = [0] + [i + 1 for i in ends]
    out = []
    for k in range(1, len(starts)):
        if _cols(sects[k]) <= _cols(sects[k - 1]):
            continue
        end = ends[k] if k < len(ends) else len(paras)
        first = next((paras[j].text.replace(MARK, "").strip() for j in range(starts[k], end)
                      if LET.sub("", paras[j].text)), "")
        line = next((ln for ln in first.split("\n") if LET.sub("", ln)), "")
        if line and len(line.split()) <= LINE_WORDS and not re.search(r"\s[-–]\s", line):
            pitches = Counter(_exact_pitch(paras[j]) for j in range(starts[k], end))
            pitch = pitches.most_common(1)[0][0] if pitches else None
            out.append((line.strip(), pitch))
    return out


HEAD_LINES = 3      # texer's COLHEAD_LINES: the most lines it sets above a list's columns


def grid_list_paragraphs(document) -> set:
    """The indices (in document.paragraphs) of the paragraphs of every list column_lists() gives an exact pitch:
    the book prints none of their empty paragraphs (milon.tex's \\milon@listgrid; the Rav's PDF of the list, round
    15: they only fill Word's column), so a check reads no gap there."""
    paras = document.paragraphs
    ends = [i for i, p in enumerate(paras) if p._p.find(qn("w:pPr") + "/" + qn("w:sectPr")) is not None]
    sects = [paras[i]._p.find(qn("w:pPr") + "/" + qn("w:sectPr")) for i in ends]
    sects.append(document.element.body.find(qn("w:sectPr")))
    starts = [0] + [i + 1 for i in ends]
    lists = {line for line, pitch in column_lists(document) if pitch}
    out = set()
    for k in range(1, len(starts)):
        if _cols(sects[k]) <= _cols(sects[k - 1]):
            continue
        end = ends[k] if k < len(ends) else len(paras)
        first = next((paras[j].text.replace(MARK, "").strip() for j in range(starts[k], end)
                      if LET.sub("", paras[j].text)), "")
        if next((ln.strip() for ln in first.split("\n") if LET.sub("", ln)), "") in lists:
            # from the list's first line on: the empty paragraph under the heading (texer's COLHEAD) prints
            # its line of white
            lead = next((j for j in range(starts[k], end) if LET.sub("", paras[j].text)), starts[k])
            blank = next((j for j in range(lead, end) if not paras[j].text.strip()), end)
            first_line = next((j for j in range(blank, end) if paras[j].text.strip()), end)
            out |= set(range(first_line, end + 1))
    return out


def list_head_lines(document) -> List[List[str]]:
    """For each list of column_lists(), in its order: Word's lines above the columns: its first lettered paragraph's
    lines and the paragraphs after it up to the first empty one (at most HEAD_LINES; the heading "שמות הערכים:" and
    the legend under it, the Rav's PDF of the list, round 15, ledger 15.5). texer sets the same lines there."""
    paras = document.paragraphs
    ends = [i for i, p in enumerate(paras) if p._p.find(qn("w:pPr") + "/" + qn("w:sectPr")) is not None]
    sects = [paras[i]._p.find(qn("w:pPr") + "/" + qn("w:sectPr")) for i in ends]
    sects.append(document.element.body.find(qn("w:sectPr")))
    starts = [0] + [i + 1 for i in ends]
    heads = {line for line, _ in column_lists(document)}
    out = []
    for k in range(1, len(starts)):
        if _cols(sects[k]) <= _cols(sects[k - 1]):
            continue
        end = ends[k] if k < len(ends) else len(paras)
        j = next((j for j in range(starts[k], end) if LET.sub("", paras[j].text)), end)
        lines = []
        while j < end and LET.sub("", paras[j].text) and len(lines) < HEAD_LINES:
            lines += [ln.strip() for ln in paras[j].text.replace(MARK, "").split("\n") if LET.sub("", ln)]
            j += 1
        if lines and lines[0] in heads:
            out.append(lines[:HEAD_LINES])
    return out


def read(docx_path: str):
    """(the document with MARKs and hyperlinks unwrapped, its new-page section breaks, its column changes)."""
    document = docx.Document(docx_path)
    sections = mark_breaks(document)
    changes = column_changes(document)
    hyperlinks.unwrap_document(document)
    return document, sections, changes


def word_pages(document, sections: Dict[int, str]) -> List[WPage]:
    res = StyleResolver(document)
    pages = [WPage()]
    for idx, p in enumerate(document.paragraphs):
        notes = next(p._p.iter(qn("w:footnoteReference")), None) is not None
        pieces = [[]]                      # the runs' (text, size, bold) before and after each page break
        for r in p.runs:
            _, size, bold = res.format(r, p)
            for k, part in enumerate(r.text.split(MARK)):
                if k:
                    pieces.append([])
                pieces[-1].append((part, size, bold))
        for k, runs in enumerate(pieces):
            if k:
                pages.append(WPage())
            text = "".join(t for t, _, _ in runs).strip()
            if LET.sub("", text):
                lettered = [(t, s, b) for t, s, b in runs if LET.sub("", t)]
                pages[-1].paras.append(WPara(text, max(s for _, s, _ in lettered),
                                             lettered[0][2] and abs(lettered[0][1] - 11) < 0.6, idx, notes))
        if idx in sections:
            pages.append(WPage())
    return [pg for pg in pages if pg.paras]


@dataclass
class Intro:
    title: str              # the section's title, as Word has it
    paras: List[WPara]      # its paragraphs
    after: str              # the first paragraph after it (on the page after its page break)

    @property
    def words(self) -> int:
        return sum(len(p.text.split()) for p in self.paras)

    @property
    def short(self) -> bool:
        """It fits one page of the book: on the title page's back (texer)."""
        return self.words <= INTRO_PAGE_WORDS

    @property
    def one_column(self) -> bool:
        """A short one printed in one column in the page's middle (INTRO_COLUMN_WORDS; a footnote would leave the
        column's block for the page's foot: two columns then)."""
        return self.short and self.words <= INTRO_COLUMN_WORDS and not any(p.notes for p in self.paras)


def introductions(pages: List[WPage]) -> List[Intro]:
    """Every section's introduction, read from Word's pages. A section runs from a Word title page to the next one.
    Its introduction is its text up to its first Word page break, when the section goes on after that break: Word
    gives the introduction its own page(s), and the entries open a new one. Not an introduction: a page of short lines
    right after the title page (WPage.is_back: a credit, a contents page; the introduction is looked for after it), a
    first page that opens with a letter's heading (the letters' pages), a page with no running text (no paragraph
    of more than LINE_WORDS words: a list), and a first page longer than all the section's pages after it (a whole
    part, the appendices' first, ends at that break: an introduction opens a longer body). A motto section's first
    page is found too: texer leaves it to the motto's own page (sections_info.csv Moto?). The Rav, 2/12/2026 (ledger 8.7, 8.8, 8.13, 8.15, 8.16): an
    introduction's pages are its own."""
    out = []
    titles = [k for k, wp in enumerate(pages) if wp.is_title] + [len(pages)]
    for t, nxt in zip(titles, titles[1:]):
        body = list(range(t + 1, nxt))
        if body and pages[body[0]].is_back:
            body = body[1:]
        if len(body) < 2:
            continue
        first = pages[body[0]]
        p0 = first.paras[0]
        if len(LET.sub("", p0.text)) == 1 or p0.size >= HEADING_SIZE:
            continue
        if not any(len(p.text.split()) > LINE_WORDS for p in first.paras):
            continue
        if len(first.text.split()) >= sum(len(pages[k].text.split()) for k in body[1:]):
            continue  # it opens the section's body, which is the longer: a whole part ends at that break instead
        title = " ".join(p.text for p in pages[t].paras if p.size >= TITLE_SIZE)
        out.append(Intro(title, first.paras, pages[body[1]].paras[0].text))
    return out


def after_changes(document, changes: Set[int]) -> List[Tuple[int, str]]:
    """(index, text) of the first lettered paragraph after each column change."""
    out = []
    paras = document.paragraphs
    for i in sorted(changes):
        nxt = next(((j, paras[j].text.replace(MARK, "").strip()) for j in range(i + 1, len(paras))
                    if LET.sub("", paras[j].text)), None)
        if nxt:
            out.append(nxt)
    return out


LINE_GAP = 1.15     # Word's single line: the font's size times this (Times New Roman's ascent, descent and gap)


@dataclass
class WLine:
    text: str
    top: float           # from the text area's top, a fraction of its height
    indent: float        # the start (right) indent, a fraction of the text area's width
    centered: bool
    size: float = 10.0   # Word's size: the line's largest run (the Rav, 3/12/2026, ledger 10.16: "התוכן:" 12pt)
    bold: bool = False   # its lettered runs bold (page_lines)
    font: str = ""       # its largest lettered run's font (page_lines)


def _line_height(p, size: float) -> float:
    pf, st = p.paragraph_format, p.style
    rule, value = pf.line_spacing_rule, pf.line_spacing
    while value is None and st is not None:
        rule, value, st = st.paragraph_format.line_spacing_rule, st.paragraph_format.line_spacing, st.base_style
    single = size * LINE_GAP
    if value is None:
        return single
    if hasattr(value, "pt"):                       # exactly / at least, in pt
        return value.pt if "EXACT" in str(rule) else max(value.pt, single)
    return single * value                          # a multiple of a single line


def _pformat(p, attr):
    v, st = getattr(p.paragraph_format, attr), p.style
    while v is None and st is not None:
        v, st = getattr(st.paragraph_format, attr), st.base_style
    return v


def _area(sect) -> Tuple[float, float]:
    """(the text area's height, its width) in pt, from a section's page size and margins."""
    sz, mar = sect.find(qn("w:pgSz")), sect.find(qn("w:pgMar"))

    def tw(el, name, default):
        v = el.get(qn(name)) if el is not None else None
        return int(v) / 20 if v is not None else default
    h = tw(sz, "w:h", 792) - tw(mar, "w:top", 72) - tw(mar, "w:bottom", 72)
    w = tw(sz, "w:w", 612) - tw(mar, "w:left", 90) - tw(mar, "w:right", 90) - tw(mar, "w:gutter", 0)
    return h, w


def back_layouts(document, sections: Dict[int, str], pages: List[WPage]) -> Dict[int, List[WLine]]:
    """{the first DOCX paragraph of a back page (WPage.is_back after a title page): its lines as Word lays them}:
    each lettered line's top and start indent as fractions of Word's text area, read from the DOCX (empty lines, line
    spacing, spacing before/after, w:ind, w:jc; a line with neither an indent nor an alignment of its own is centred,
    ledger 9.10). The Rav, 2/12/2026 (ledger 8.20, 8.22): a back keeps Word's layout,
    "לעמד את זה בשליש האחרון של העמוד", "להסיט את כל זה יותר למרכז הרוחב של העמוד", "להוריד את ההערה הזו לתחתית
    העמוד". Our page is not Word's (margins, line heights): the places are fractions of the text area."""
    res = StyleResolver(document)
    paras = document.paragraphs
    sects = [(i, p._p.find(qn("w:pPr") + "/" + qn("w:sectPr"))) for i, p in enumerate(paras)]
    sects = [(i, s) for i, s in sects if s is not None] + [(len(paras), document.element.body.find(qn("w:sectPr")))]
    out = {}
    for k, wp in enumerate(pages):
        if not (wp.is_back and k and pages[k - 1].is_title):
            continue
        first, last = wp.paras[0].index, wp.paras[-1].index
        # the page starts after the title page's page break (a MARK in the runs of its last paragraph or of an empty
        # one after it) or, after a section break, at the next paragraph; it ends at the next page break
        j = pages[k - 1].paras[-1].index
        while j < first and MARK not in paras[j].text and j not in sections:
            j += 1
        begun = MARK not in paras[j].text
        if begun:
            j += 1
        height, width = _area(next(s for i, s in sects if i >= first))
        y, lines = 0.0, []
        ended = False
        while j < len(paras) and j <= last and not ended:
            p = paras[j]
            # the lines: the runs cut at line breaks; a MARK (a page break) starts the back or ends it
            pieces = [[]]
            for r in p.runs:
                _, size, _ = res.format(r, p)
                for part in re.split("(\n|" + MARK + ")", r.text):
                    if part in ("\n", MARK):
                        pieces.append([part])
                    elif part:
                        pieces[-1].append((part, size))
            ind_el = p._p.find(qn("w:pPr") + "/" + qn("w:ind"))
            v = ind_el.get(qn("w:left")) or ind_el.get(qn("w:start")) if ind_el is not None else None
            start_ind = int(v) / 20 if v else 0.0       # an RTL paragraph's start (right) indent
            # centred: Word's alignment says so, or the paragraph has no indent and no alignment of its own (the Rav,
            # 3/12/2026, ledger 9.10, on the credit of בעלי חיים, which Word starts at the margin: "אמור להיות באמצע
            # הרוחב של העמוד"; the appendices' lines keep the indent he gave them, 8.22)
            align = _pformat(p, "alignment")
            centered = "CENTER" in str(align) or (align is None and not start_ind)
            before, after = _pformat(p, "space_before"), _pformat(p, "space_after")
            if begun and before is not None and lines:
                y += before.pt
            for piece in pieces:
                if piece and piece[0] == MARK:
                    if begun:
                        ended = True
                        break
                    begun = True
                if not begun:
                    continue
                runs = [x for x in piece if x not in ("\n", MARK)]
                size = max((s for _, s in runs), default=10.0)
                text = "".join(t for t, _ in runs).strip()
                if LET.sub("", text):
                    lettered = max((s for t, s in runs if LET.sub("", t)), default=size)
                    lines.append(WLine(text, y / height, start_ind / width, centered, lettered))
                y += _line_height(p, size)
            if begun and after is not None:
                y += after.pt
            j += 1
        out[first] = lines
    return out


def page_lines(document, page: int = 0, skip=None) -> List[WLine]:
    """The lettered lines of a Word page (the page-th of the document's pages, cut at page breaks) at Word's places,
    as back_layouts reads a back: each line's top as a fraction of the text area (from the empty lines, line spacing,
    spacing before/after), its size, weight and font. For a title page (volume2.py; the Rav, 3/12/2026, ledger 10.2:
    "העמוד הזה צריך להיות זהה בצורתו לעמוד השער בכרך א"). skip(text) → True leaves a line out (and its height in).
    A page ends at a page break, a section break that is not continuous, or when its lines fill the text area (פתיחה's
    title page has no break: Word's next page starts where the page is full; a picture's height is not counted, nor
    the pages before the page-th one: use it for the first pages)."""
    res = StyleResolver(document)
    paras = document.paragraphs
    body = document.element.body
    sect = next((p._p.find(qn("w:pPr") + "/" + qn("w:sectPr")) for p in paras
                 if p._p.find(qn("w:pPr") + "/" + qn("w:sectPr")) is not None), body.find(qn("w:sectPr")))
    height, width = _area(sect)
    y, lines, n = 0.0, [], 0
    for p in paras:
        if n > page:
            break
        ind_el = p._p.find(qn("w:pPr") + "/" + qn("w:ind"))
        v = ind_el.get(qn("w:left")) or ind_el.get(qn("w:start")) if ind_el is not None else None
        start_ind = int(v) / 20 if v else 0.0
        align = _pformat(p, "alignment")
        centered = "CENTER" in str(align) or (align is None and not start_ind)
        before, after = _pformat(p, "space_before"), _pformat(p, "space_after")
        if n == page and before is not None and lines:
            y += before.pt
        pieces = [[]]
        for r in p.runs:
            font, size, bold = res.format(r, p)
            for part in re.split("(\n|" + MARK + "|\f)", r.text):
                if part in ("\n", MARK, "\f"):
                    pieces.append([part])
                elif part:
                    pieces[-1].append((part, size, bold, font))
            if any(b.get(qn("w:type")) == "page" for b in r._r.iter(qn("w:br"))) and MARK not in r.text:
                pieces.append([MARK])
        for piece in pieces:
            if piece and piece[0] in (MARK, "\f"):
                n += 1
                if n > page:
                    break
                y = 0.0                 # the page starts after the break
                continue
            if y >= height:             # the page is full: the next one (a picture's height is not counted)
                n += 1
                y = 0.0
                if n > page:
                    break
            if n != page:
                continue
            runs = [x for x in piece if x not in ("\n",)]
            size = max((x[1] for x in runs), default=10.0)
            text = "".join(x[0] for x in runs).strip()
            if LET.sub("", text) and not (skip and skip(text)):
                lettered = [x for x in runs if LET.sub("", x[0])]
                big = max(lettered, key=lambda x: x[1])
                lines.append(WLine(text, y / height, start_ind / width, centered, big[1],
                                   all(x[2] for x in lettered), big[3]))
            y += _line_height(p, size)
        if n == page and after is not None:
            y += after.pt
        # a section break that is not continuous ends the page too
        sp = p._p.find(qn("w:pPr") + "/" + qn("w:sectPr"))
        if sp is not None:
            kind = sp.find(qn("w:type"))
            if kind is None or kind.get(qn("w:val")) != "continuous":
                n += 1
                y = 0.0
    return lines


def end_lines(document) -> List[str]:
    """The lettered lines of every body paragraph Word aligns to its end (its own w:jc right/end). Word reads "right"
    as the paragraph's end in either direction: the credit under פסוקים' motto (right to left) prints at the left,
    the two letters' signatures in the appendices (left to right, a slip) at the right. The book is Hebrew: its end
    is the left (the Rav, round 11, 7/12/2026, ledger 11.13, on both signatures: "להזיח לצד השמאלי")."""
    out = []
    for p in document.paragraphs:
        ppr = p._p.pPr
        jc = ppr.find(qn("w:jc")) if ppr is not None else None
        if jc is not None and jc.get(qn("w:val")) in ("right", "end"):
            out += [ln.strip() for ln in p.text.split("\n") if LET.sub("", ln)]
    return out


def layout_rules(docx_path: str) -> List[tuple]:
    """(a paragraph's text, action, why) for every place the rules above apply in the DOCX; a "backline" has its
    WLine fourth, a "colheading" its list's exact line pitch (pt or None)."""
    document, sections, changes = read(docx_path)
    pages = word_pages(document, sections)
    def first_line(text):       # texer's paragraph ends at a line break (parse makes it a new_line)
        return next((ln for ln in text.split("\n") if LET.sub("", ln)), "")

    out = []
    for k, wp in enumerate(pages):
        if not wp.is_title:
            continue
        out.append((wp.text, "chapter", "a Word title page (7.8)"))
        if k + 1 < len(pages) and pages[k + 1].is_back:
            out.append((first_line(pages[k + 1].paras[0].text), "back",
                        "Word's page of notes after a title page (7.3, 7.7)"))
    for _, text in after_changes(document, changes):
        out.append((first_line(text), "newpage", "after Word changes the number of columns (7.10)"))
    for it in introductions(pages):
        out.append((it.title, ("intro1" if it.one_column else "intro") if it.short else "introlong",
                    "a section's introduction (8.7, 8.8, 8.15; one column: 9.8)"))
        out.append((first_line(it.after), "introend", "the entries after an introduction open a page (8.7, 8.13)"))
    for text, pitch in column_lists(document):
        out.append((text, "colheading", "a list's heading over its two columns, its pages' header (8.23, 8.24; "
                    "its lines at Word's exact spacing, 15.5)", pitch))
    for text in end_lines(document):
        out.append((text, "end", "a paragraph Word aligns to its end: flush left (11.13)"))
    for lines in back_layouts(document, sections, pages).values():
        for ln in lines:
            out.append((ln.text, "backline", "a back page's line at Word's place (8.20, 8.22)", ln))
    return out
