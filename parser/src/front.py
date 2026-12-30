"""The book's front matter (פתיחה.doc: title page, dedication, approbations, prefaces, abbreviations lists) as pages
for webber.py.

The dictionary's classifier is tuned for the dictionary (headwords, sources, sizes of its own), and chokes on this
document (sizes it has no row for, empty paragraphs), so this is a simpler reader: every paragraph's text, bold runs
bold, Miriam runs light and runs a point or more under the paragraph's text small (since 30/12/2026: the signs page
shows each look it explains), footnotes, nothing else. A line break inside a paragraph (w:cr) is a line break; in a
list section it opens an entry only where the next line opens an item (_opens_item).

The document is cut into sections by front_sections.csv (start of the section's first paragraph -> title, short
name, keep/skip, lines). A new version of the front matter needs a new .doc -> .docx (qa/doc2docx.py) and, when its
headings changed, a look at that file: parse_front() lists the paragraphs it skipped and warns of a row that
matched nothing.

Pages have the shape parse.py gives, plus "front": True and "short". Types used: heading_section, definition_normal/_small/_light,
bold_definition_normal/_small/_light, footnote, new_line. Returns (pages, skipped paragraph texts).
"""
import collections
import csv
import itertools
import logging
import os
import re
from dataclasses import dataclass, field

import bidi  # noqa: E402
import docx  # noqa: E402  (python-docx from PyPI; page breaks read as parse.py does, hyperlinks.unwrap_document)
import docx_fork_ludoo  # noqa: E402
import footer  # noqa: E402
import hyperlinks  # noqa: E402
from format_classifier import StyleResolver  # noqa: E402

logger = logging.getLogger(__name__)

SECTIONS_CSV = "front_sections.csv"
SOURCES_NAME = "מפתח מקורות"   # the sources index's contents line (milon.tex's \milonsources marks its page)
PATH = os.path.join("input_dict", "פתיחה.docx")

# the editor's page markers, "(עמ' 2 )", "(עמ' 4" (the old print's page, a note to himself): a bracketed עמ' and a
# number (digits, or letters with or without quote marks), alone on its line; either bracket may be missing, not
# both ("עמ' 2 )": פתיחה of 28/12/2026)
_MARKER = re.compile(r"^(?:\(\s*עמ['׳]\s*[\dא-ת\"״'׳]+\s*\)?|עמ['׳]\s*[\dא-ת\"״'׳]+\s*\))$")


def page_marker(text: str) -> bool:
    """A line that is only an editor's page marker (not printed on a title page: volume2.py)."""
    return bool(_MARKER.match(re.sub("[⁦-⁩]", "", text).strip()))   # bidi.py's marks aside


# ------------------------------------------------------------------ the printed front (docs/plan-front-matter.md)
# The Rav, 3/12/2026 (ledger 10.6, Q49): the front pages "כמו בהדפסה הקודמת"; the user, 4/12: no photos of the old
# print ("תסתדר בלי"): the front prints by פתיחה's Word pages, for his marks.

WORD_PDF = os.path.join("input_dict", "פתיחה.pdf")   # Word's own PDF of PATH (gitignored), the oracle of its pages
# the Rav's own PDF of PATH, saved in his Word (request 63, 23/12/2026; gitignored): his Word lays the lines and pages
# out otherwise than Word here (a line break ending a paragraph adds no line in his, ledger 13.4-13.6), so his is the
# oracle when present (as index_pdf.RAV_PDF; a warning when the DOCX is newer)
RAV_PDF = os.path.join("input_dict", "פתיחה.rav.pdf")


def oracle_pdf() -> str:
    """The PDF that says where Word's lines and pages are: the Rav's when present, else Word's export here."""
    return RAV_PDF if os.path.exists(RAV_PDF) else WORD_PDF
_LET = re.compile(r"[^א-ת]")
_MARKS = re.compile("[⁦-⁩]")                 # bidi.py's isolation marks
# a list line aligned with spaces instead of tabs: "<abbreviation>   -   <title>" (two spaces or more each side)
_SPACED = re.compile(r"^(.*?\S)\s{2,}([-–])\s{2,}(\S.*)$")


@dataclass
class FPara:
    """A paragraph of the front (or the piece of one between page breaks): its pieces (text with bidi.py's marks,
    size, bold, font), a line break as ("\\n", 0, False, ""), a tab as ("\\t", 0, False, ""), a footnote mark as
    ("", 0, False, "", n) with Word's number."""
    pieces: list
    align: str = "j"            # c centre, r start (right), l end (left), j justified (Word's "both")
    indent: float = 0.0         # the start indent (Word's w:left in a Hebrew paragraph: the right side), every line, pt
    before: float = 0.0         # Word's spacing before / after, pt
    after: float = 0.0
    index: int = -1             # the DOCX paragraph
    cut: bool = False           # the paragraph goes on on the next Word page: its last line runs the full width
    end: float = 0.0            # the end indent (w:right: the left side), every line, pt
    first: float = 0.0          # the first line's own move inward from the start indent (w:firstLine - w:hanging), pt
    margins: tuple = (0.0, 0.0, 0.0)  # its Word section's start (right) and end (left) margins, its paper width, pt
    line: tuple = (False, 1.0)  # Word's line spacing: (True, pt) exact, (False, n) n single lines (LINE_GAP)
    mark: float = 10.0          # its paragraph mark's size: an empty paragraph's line
    section_end: bool = False   # it holds a section break
    opened: object = None       # the empty piece a page break left before it (Word shows its line atop the page)
    border: object = None       # its bottom border (w:pBdr/w:bottom): (the line's width, its space below the text), pt

    def pitch(self, size=None) -> float:
        """Word's distance between its lines, pt."""
        import word_pages
        exact, v = self.line
        return round(v if exact else v * word_pages.LINE_GAP * (size or (self.mark if self.empty else self.size)), 3)

    def blank(self) -> float:
        """An empty paragraph's height in Word: a line for it and one for each line break in it, and its spacing
        before and after (the Rav's DOCX of 24/12/2026, page 8: two 9.5pt empty paragraphs with 3pt after; until then
        the spacing was left out, ledger 14.4)."""
        return round(self.pitch() * (self.text.count("\n") + 1) + self.before + self.after, 3)

    @property
    def start_at(self) -> float:
        """Where Word starts its lines: from the paper's start edge, pt (the section's margin and the indent)."""
        return self.margins[0] + self.indent

    @property
    def end_at(self) -> float:
        return self.margins[1] + self.end

    @property
    def text(self) -> str:
        return "".join(p[0] for p in self.pieces)

    @property
    def size(self) -> float:
        return max((p[1] for p in self.pieces if _LET.sub("", p[0])), default=10.0)

    @property
    def empty(self) -> bool:
        return not _MARKS.sub("", self.text).strip() and not any(len(p) > 4 for p in self.pieces)


@dataclass
class FGroup:
    """Front pages from one new page to the next: kind blank / placed / contents / tabs / running."""
    kind: str
    paras: list = field(default_factory=list)
    tops: list = field(default_factory=list)       # placed: each lettered line's top, a fraction of Word's text area
    notes: dict = field(default_factory=dict)       # Word's footnote number -> its items (footer.analyze_footnote)
    page: int = 0                                   # its Word page (1: the title page)
    # Word's top margin's share of its two (top / (top + bottom)): our text area's white is shared so (ledger 13.3)
    area: tuple = ()
    # the short horizontal rules on Word's page (-1: no PDF to say): a paragraph's border prints only where Word's
    # page has one (the Rav's Word draws none under his bordered empty paragraphs on page 8, round 13, ledger 13.2)
    rules: int = -1


def _align(p) -> str:
    import word_pages
    a = str(word_pages._pformat(p, "alignment") or "")
    if "CENTER" in a:
        return "c"
    if "JUSTIFY" in a or "DISTRIBUTE" in a:
        return "j"
    # Word reads w:jc "right" as the paragraph's end in either direction, "left" as its start (round 11, ledger 11.13:
    # the body's end-aligned lines, word_pages.end_lines). Until 11/12/2026 the front had them the other way round: the
    # approbations' signatures ("right": at the left in Word's PDF) printed at the right
    if "RIGHT" in a or "END" in a:
        return "l"
    return "r"


def _line(p) -> tuple:
    """Word's line spacing of a paragraph, its own or its style's: (True, pt) exact (or at least: the front's are all
    above their lines' height), (False, n) a multiple of a single line. Until 13/12/2026 not read: every line at 1.2 of
    its size, where Word sets the front's running text at an exact 16pt and one approbation at 1.15."""
    pf, st = p.paragraph_format, p.style
    value = pf.line_spacing
    while value is None and st is not None:
        value, st = st.paragraph_format.line_spacing, st.base_style
    return (True, value.pt) if hasattr(value, "pt") else (False, float(value or 1.0))


def _border(p):
    """A paragraph's bottom border, its own or its style's: (the line's width, its space below the text), pt; None.
    (23/12/2026, ledger 12.9: the Rav's rule above his "*" note, two empty paragraphs bordered so.)"""
    from docx.oxml.ns import qn
    ppr, st = p._p.find(qn("w:pPr")), p.style
    while True:
        b = ppr.find(qn("w:pBdr") + "/" + qn("w:bottom")) if ppr is not None else None
        if b is not None:
            if b.get(qn("w:val")) in (None, "nil", "none"):
                return None
            return int(b.get(qn("w:sz"), "4")) / 8, float(b.get(qn("w:space"), "0"))
        if st is None:
            return None
        ppr, st = st.element.find(qn("w:pPr")), st.base_style


def _mark_size(resolver, p) -> float:
    """The paragraph mark's size as Word shows it (its w:pPr/w:rPr, else the styles'): an empty paragraph's line."""
    from types import SimpleNamespace
    from docx.oxml.ns import qn
    mark = SimpleNamespace(_r=SimpleNamespace(rPr=p._p.find(qn("w:pPr") + "/" + qn("w:rPr"))))
    return resolver.resolve(mark, p, "size") or 10.0


def _section_margins(document) -> list:
    """Each paragraph's Word section's (start, end) page margins and paper width, pt: a Hebrew section's right and
    left margins (w:pgMar), w:pgSz's width. A
    section ends at the paragraph holding its w:sectPr; the body's own w:sectPr is the last one's. One Word page may
    hold two sections (the approbations: 90 and 106.25 at the right), and Word starts the lines of each from its own."""
    from docx.oxml.ns import qn

    def of(sect):
        mar = sect.find(qn("w:pgMar")) if sect is not None else None
        size = sect.find(qn("w:pgSz")) if sect is not None else None
        width = int(size.get(qn("w:w"), 0)) / 20 if size is not None else 0.0
        if mar is None:
            return 0.0, 0.0, width
        return int(mar.get(qn("w:right"), 0)) / 20, int(mar.get(qn("w:left"), 0)) / 20, width
    last = of(document.element.body.find(qn("w:sectPr")))
    out, open_ = [], 0
    for p in document.paragraphs:
        out.append(None)
        sect = p._p.find(qn("w:pPr") + "/" + qn("w:sectPr"))
        if sect is not None:
            m = of(sect)
            out[open_:] = [m] * (len(out) - open_)
            open_ = len(out)
    out[open_:] = [last] * (len(out) - open_)
    return out


def _segments(path):
    """The DOCX's paragraphs cut at page breaks: [(FPara, after_break)], and the footnotes {Word's number: items}.
    after_break: the piece opens after a page break or a section break that is not continuous."""
    import word_pages
    from docx.oxml.ns import qn
    document, sections, _ = word_pages.read(path)
    notes_doc = docx_fork_ludoo.Document(path)
    hyperlinks.unwrap_ludoo(notes_doc)
    resolver = StyleResolver(document)
    directions = bidi.Directions(document.styles.element)
    out, notes, number = [], {}, 0
    broken = False
    margins = _section_margins(document)
    for i, (p, np_) in enumerate(zip(document.paragraphs, notes_doc.paragraphs)):
        ind_el = p._p.find(qn("w:pPr") + "/" + qn("w:ind"))
        # an RTL paragraph's start (right) indent is Word's w:left, its end (left) indent w:right, every line; w:firstLine
        # / w:hanging move the first line alone (as Word's PDF shows: the approbations' w:left -383 puts every line
        # 19pt out, the אקדמות's w:left 651 starts every line 32.6pt in from the right margin; word_pages.back_layouts
        # reads w:left so too). Until 11/12/2026 w:left moved the first line only, and w:right, w:firstLine, w:hanging
        # were not read: the approbations' first lines stuck out 18pt (the user's screenshot)
        def twips(*names):
            if ind_el is None:
                return 0.0
            v = next((ind_el.get(qn(n)) for n in names if ind_el.get(qn(n)) is not None), None)
            return int(v) / 20 if v else 0.0
        before, after = word_pages._pformat(p, "space_before"), word_pages._pformat(p, "space_after")
        cur = FPara([], _align(p), twips("w:left", "w:start"), before.pt if before is not None else 0.0,
                    after.pt if after is not None else 0.0, i, end=twips("w:right", "w:end"),
                    first=twips("w:firstLine") - twips("w:hanging"), margins=margins[i], line=_line(p),
                    mark=_mark_size(resolver, p),
                    section_end=p._p.find(qn("w:pPr") + "/" + qn("w:sectPr")) is not None, border=_border(p))
        # each run's text with bidi.py's marks (a stretch Word prints left to right), as the body's (parse.py)
        texts = bidi.isolate_paragraph(directions, p, p.runs)
        for r, nr, rt in zip(p.runs, np_.runs, texts):
            font, size, bold = resolver.format(r, p)
            for part in re.split("(" + word_pages.MARK + "|\n|\t)", rt):
                if part == word_pages.MARK:
                    out.append((cur, broken))
                    broken = True
                    cur = FPara([], cur.align, cur.indent, 0.0, cur.after, i, end=cur.end, margins=cur.margins,
                                line=cur.line, mark=cur.mark, section_end=cur.section_end, border=cur.border)
                elif part in ("\n", "\t"):
                    cur.pieces.append((part, 0, False, ""))
                elif part:
                    cur.pieces.append((part, size, bold, font or ""))
            try:
                refs = nr.footnote_references or []
            except Exception:
                refs = []
            for note in refs:
                number += 1                 # Word's numbering: continuous (no restart in פתיחה's settings)
                notes[number] = footer.analyze_footnote(notes_doc.footnotes_part.notes[note.id + 1], resolver,
                                                        directions)
                cur.pieces.append(("", 0, False, "", number))
        out.append((cur, broken))
        broken = i in sections
    # a break that ends its paragraph leaves an empty piece after it: its flag goes to the next segment
    kept, carry = [], None
    for p, b in out:
        _balance(p)
        if b and not p.pieces:
            carry = p
            continue
        if carry is not None:
            p.opened = carry
        kept.append((p, b or carry is not None))
        carry = None
    return kept, notes


def _final_breaks(paras, rows) -> None:
    """A line break that ends a paragraph holding letters (w:cr before its mark) adds an empty line only where Word's
    page shows one (rows: Word's rows on the page, (top, letters), top to bottom). The Rav's PDF of פתיחה (round 13,
    ledger 13.4-13.6: "לבטל את שורת הרווח", "לבטל שורת רווח אחת ולהשאיר אחת"): his Word adds none after five justified
    paragraphs where Word here adds one, and both add one after others (a list's items, a verse before a
    signature); no property of the paragraph tells them apart, so Word's page does, as it does the lines. The empty
    lines seen between the paragraph's last row and the next lettered paragraph's first, in its pitch, against those
    of the empty paragraphs between them: none more, the break goes (_drop_final_break). Its last row on the page:
    left as it is."""
    stream = [a for a, p in enumerate(paras) for pc in p.pieces if len(pc) < 5 for ch in pc[0] if _LET.sub("", ch)]
    first, last, pos = {}, {}, 0
    for r, (_, letters) in enumerate(rows):
        if pos >= len(stream):
            break
        for a in stream[pos:pos + len(letters)]:
            first.setdefault(a, r)
            last[a] = r
        pos += len(letters)
    for a, p in enumerate(paras):
        if a not in last or not _ends_in_break(p):
            continue
        b = next((k for k in range(a + 1, len(paras)) if k in first), None)
        if b is None or first[b] != last[a] + 1:
            continue
        empties = sum(paras[k].text.count("\n") + 1 for k in range(a + 1, b)
                      if paras[k].empty and not paras[k].section_end)
        gap = rows[first[b]][0] - rows[last[a]][0] - p.after - paras[b].before
        seen = round(gap / p.pitch()) - 1
        if seen <= empties:
            _drop_final_break(p)


def _word_white(paras, rows) -> list:
    """The empty paragraphs between two lettered paragraphs that Word's page shows no line for, taken out (rows as
    _final_breaks'): the white seen between the first one's last row and the next one's first, less the next one's
    line (its pitch) and the spacing between them, against the empty paragraphs' lines; while it falls short by at
    least three quarters of one's line, the one whose line is nearest the shortfall goes. Only white Word's page
    lacks: none is added. The Rav's PDF of פתיחה, round 13 (ledger 13.4): four empty paragraphs between page 8's text
    and its "*" note (16, 16, 16, 12pt), his Word one line fewer. Returns the paragraphs kept."""
    stream = [a for a, p in enumerate(paras) for pc in p.pieces if len(pc) < 5 for ch in pc[0] if _LET.sub("", ch)]
    first, last, pos = {}, {}, 0
    for r, (_, letters) in enumerate(rows):
        if pos >= len(stream):
            break
        for a in stream[pos:pos + len(letters)]:
            first.setdefault(a, r)
            last[a] = r
        pos += len(letters)
    drop = set()
    for a, p in enumerate(paras):
        if a not in last:
            continue
        b = next((k for k in range(a + 1, len(paras)) if k in first), None)
        if b is None or first[b] != last[a] + 1:
            continue
        empties = [k for k in range(a + 1, b) if paras[k].empty and not paras[k].section_end]
        if not empties:
            continue
        own = p.pitch() if _ends_in_break(p) else 0.0      # (a kept final line break's empty line)
        seen = rows[first[b]][0] - rows[last[a]][0] - paras[b].pitch() - p.after - paras[b].before - own
        lines = {k: paras[k].blank() for k in empties}
        short = sum(lines.values()) - seen
        while lines and short >= 0.75 * min(lines.values()):
            k = min(lines, key=lambda k: abs(lines[k] - short))
            drop.add(k)
            short -= lines.pop(k)
    return [p for k, p in enumerate(paras) if k not in drop]


def _ends_in_break(p) -> bool:
    k = len(p.pieces)
    while k and len(p.pieces[k - 1]) < 5 and not _MARKS.sub("", p.pieces[k - 1][0]).strip(" ") and \
            p.pieces[k - 1][0] != "\n":
        k -= 1
    return bool(k) and p.pieces[k - 1][0] == "\n" and bool(_LET.sub("", p.text))


def _drop_final_break(p):
    """The line break that ends a paragraph holding letters (spaces and bidi.py's marks after it aside) taken out;
    an empty paragraph's line breaks stay (one line each, \\milonfrontskip). _final_breaks decides."""
    if not _LET.sub("", p.text):
        return
    k = len(p.pieces)
    while k and len(p.pieces[k - 1]) < 5 and not _MARKS.sub("", p.pieces[k - 1][0]).strip(" ") and \
            p.pieces[k - 1][0] != "\n":
        k -= 1
    if k and p.pieces[k - 1][0] == "\n":
        del p.pieces[k - 1]


def _balance(p):
    """bidi.py's marks paired within a segment: a page break inside an isolated stretch leaves an LRI on one side
    and its PDI on the other; both go."""
    depth, drop = 0, set()
    opens = []
    for k, pc in enumerate(p.pieces):
        for j, ch in enumerate(pc[0]):
            if ch == bidi.LRI:
                opens.append((k, j))
            elif ch == bidi.PDI:
                if opens:
                    opens.pop()
                else:
                    drop.add((k, j))
    drop |= set(opens)
    if not drop:
        return
    p.pieces = [(("".join(ch for j, ch in enumerate(pc[0]) if (k, j) not in drop),) + tuple(pc[1:]))
                for k, pc in enumerate(p.pieces)]
    p.pieces = [pc for pc in p.pieces if pc[0] or len(pc) > 4 or pc[0] in ("\n", "\t")]


def _top_blanks(pdf_path) -> list:
    """Each page of Word's PDF: how many empty lines it shows above its first printed row (Word writes an empty
    paragraph's line as a row of spaces); a row without letters, a "*" atop the page, is printed: the empty lines
    under it are its page's own (24/12/2026, ledger 14.4; until then counted to the first lettered row)."""
    import pymupdf
    out = []
    with pymupdf.open(pdf_path) as doc:
        for page in doc:
            rows = {}
            for b in page.get_text("dict")["blocks"]:
                for ln in b.get("lines", []):
                    spans = [s for s in ln["spans"] if s["color"] != 0xFFFFFF]
                    if spans:
                        base = round(max(s["origin"][1] for s in spans))
                        key = next((k for k in rows if abs(k - base) < 2), base)
                        rows[key] = rows.get(key, "") + "".join(s["text"] for s in spans)
            first = min((y for y, t in rows.items() if t.strip() and y > 60 and not _marker_row(t)), default=None)
            out.append(0 if first is None else sum(1 for y, t in rows.items() if y < first and not t.strip() and
                                                    y > 60))
    return out


def _break_after(pcs, b, c):
    """Where a line ending at letter c of piece b breaks: the space after its word (its punctuation and quote marks
    stay on the line, and so does a token without letters after it, "..." or a dash, as Word keeps them), as (piece,
    index); None where the paragraph ends or breaks there itself."""
    chars = [(k, j, ch) for k, pc in enumerate(pcs) if len(pc) < 5 for j, ch in enumerate(pc[0])]
    i = next(n for n, (k, j, _) in enumerate(chars) if (k, j) == (b, c)) + 1
    cut = None
    while True:
        while i < len(chars) and chars[i][2] not in " \n\t":
            i += 1
        if i == len(chars) or chars[i][2] != " ":
            return None
        cut = chars[i][:2]
        while i < len(chars) and chars[i][2] == " ":
            i += 1
        if i == len(chars) or chars[i][2] in "\n\t":
            return None
        end = i
        while end < len(chars) and chars[end][2] not in " \n\t":
            end += 1
        if any(_LET.sub("", ch) for _, _, ch in chars[i:end]):
            return cut
        i = end


def _mark_breaks(paras, rows) -> bool:
    """Word's own line breaks in a page's paragraphs (13/12/2026: until then TeX chose them, and 37% of the front's
    lines held other words than Word's): rows = the letters of each of Word's rows on the page, top to bottom (its
    notes' rows after the text's, left over). Each row's letters are the paragraphs' next ones (as a multiset: a PDF
    row's characters come in any order); the space after a row's last word becomes BREAK, unless the paragraph ends
    or breaks there itself. False, and nothing changed, when a row doesn't match."""
    stream = [(a, b, c) for a, p in enumerate(paras) for b, pc in enumerate(p.pieces) if len(pc) < 5
              for c, ch in enumerate(pc[0]) if _LET.sub("", ch)]
    pos, cuts = 0, []
    for row in rows:
        if pos >= len(stream):
            break
        if not row:             # (a ◊ or a * between two parts: no letters)
            continue
        part = stream[pos:pos + len(row)]
        if len(part) < len(row) or sorted(paras[a].pieces[b][0][c] for a, b, c in part) != sorted(row):
            return False
        pos += len(row)
        a, b, c = part[-1]
        cut = _break_after(paras[a].pieces, b, c)
        if cut:
            cuts.append((a,) + cut)
    for a, b, c in cuts:
        pc = paras[a].pieces[b]
        paras[a].pieces[b] = (pc[0][:c] + BREAK + pc[0][c + 1:],) + tuple(pc[1:])
    return True


def _lead_paras(pieces, i, blanks) -> list:
    """The empty paragraphs that make up the `blanks` lines above piece i (each its line breaks and one), less the
    empty lines piece i opens with itself: those before it, back to a page break (the lines before a break are the
    page before's), and the empty piece the break left (FPara.opened)."""
    own = len(pieces[i][0].text) - len(pieces[i][0].text.lstrip("\n")) if i < len(pieces) else 0
    need, k, out = blanks - own, i, []
    while need > 0:
        if pieces[k][1] or k == 0 or not pieces[k - 1][0].empty:
            opened = pieces[k][0].opened
            if pieces[k][1] and opened is not None:
                out.insert(0, opened)
            break
        k -= 1
        out.insert(0, pieces[k][0])
        need -= pieces[k][0].text.count("\n") + 1
    return out


def _short_rules(pdf_path, n) -> int:
    """How many short horizontal rules page n (0-based) of Word's PDF draws (a border, a notes' separator)."""
    import pymupdf
    with pymupdf.open(pdf_path) as doc:
        if n >= doc.page_count:
            return -1
        page = doc[n]
        return sum(1 for d in page.get_drawings()
                   if d["rect"].height < 2 and 30 < d["rect"].width < page.rect.width * 0.8)


def _pdf_pages(pdf_path):
    """Each page of Word's PDF: the letters of its text in reading order (white text left out: the editor's
    markers), "" for a blank page."""
    import pymupdf
    out = []
    with pymupdf.open(pdf_path) as doc:
        for page in doc:
            lines = []
            for b in page.get_text("dict")["blocks"]:
                for ln in b.get("lines", []):
                    spans = [s for s in ln["spans"] if s["color"] != 0xFFFFFF]
                    t = "".join(s["text"] for s in spans)
                    if t.strip():
                        # a line's place: its baseline less its size (its box's top rises with vowel points and
                        # quote marks: until 5/12/2026 the dedication's lines with them sat higher, unevenly spaced)
                        base = max(s["origin"][1] for s in spans)
                        y = base - max(s["size"] for s in spans)
                        lines.append((round(base), -ln["bbox"][2], y, t))
            lines.sort()
            # one row per printed line (Word's spans of one line may come as several PDF lines), by its baseline: a
            # line of two sizes (the dedication's name, 14pt and 12pt; the DOCX of 6/12/2026) is one row, at its
            # largest size's place
            rows = []
            for base, _, y, t in lines:
                if rows and abs(rows[-1][3] - base) < 2:
                    rows[-1] = (min(rows[-1][0], y), rows[-1][1] + _LET.sub("", t), rows[-1][2] + t, rows[-1][3])
                else:
                    rows.append((y, _LET.sub("", t), t, base))
            # the editor's markers left out (the DOCX of 6/12/2026 prints "(עמ' 5)" in black: the dedication's
            # page had a row more than its lines, and its lines were stacked one under the other)
            # (a PDF row's characters come in any order: by its letters, עמ' and a number, and a bracket)
            out.append([(y, t) for y, t, raw, _ in rows if not _marker_row(raw)])
    return out


def _marker_row(raw) -> bool:
    """A PDF row that is the editor's page marker, "(עמ' 5)" (its characters in any order)."""
    return bool(re.fullmatch("עמ[א-ת]{0,3}", _LET.sub("", raw)) and "(" in raw and len(raw.strip()) <= 12)


def _split(p, at):
    """A paragraph cut before its letter number `at` (Word's page starts there): (the part before, marked cut; the
    part after, no indent or spacing before). A cut inside a run cuts the run; a footnote mark stays with its word."""
    n, k = 0, 0
    for k, pc in enumerate(p.pieces):
        letters = len(_LET.sub("", pc[0]))
        if n + letters > at:
            break
        n += letters
    else:
        return p, None
    pc = p.pieces[k]
    j, seen = 0, n
    while j < len(pc[0]) and (seen < at or not _LET.sub("", pc[0][j])):
        seen += bool(_LET.sub("", pc[0][j]))
        j += 1
    # back to the word's start (Word breaks at spaces)
    while j > 0 and not pc[0][j - 1].isspace():
        j -= 1
    head = p.pieces[:k] + ([(pc[0][:j],) + tuple(pc[1:])] if pc[0][:j] else [])
    tail = ([(pc[0][j:].lstrip(),) + tuple(pc[1:])] if pc[0][j:].strip() else []) + p.pieces[k + 1:]
    a = FPara(head, p.align, p.indent, p.before, 0.0, p.index, cut=True, end=p.end, first=p.first, margins=p.margins,
              line=p.line, mark=p.mark)
    # (the rest: the paragraph's indents, its first line is no first line)
    b = FPara(tail, p.align, p.indent, 0.0, p.after, p.index, cut=p.cut, end=p.end, margins=p.margins, line=p.line,
              mark=p.mark, section_end=p.section_end)
    _balance(a)
    _balance(b)
    return a, b


def _starts(segs, pdf_pages, offsets=False):
    """For each page of Word's PDF: (the segment it opens with, whether it opens mid-segment), or None for a blank
    page. Found by its first line's letters, searched forward in the segments' letters. offsets: (segment, its letters
    before the page's start) instead."""
    stream, owner, first = [], [], {}
    for k, (p, _) in enumerate(segs):
        for ch in _LET.sub("", p.text):
            first.setdefault(k, len(stream))
            stream.append(ch)
            owner.append(k)
    text = "".join(stream)
    pos, out = 0, []
    for lines in pdf_pages:
        if not lines:
            out.append(None)
            continue
        # the first lines' letters (a short line, "ב"ה", is found anywhere): 24 letters, fewer when a line's words
        # come in another order (numbers, marks)
        letters = "".join(t for _, t in lines[:4])
        at = -1
        starts = set(first.values())
        for n in (24, 12):
            at = text.find(letters[:n], pos)
            if at >= 0:
                break
        if at < 0 and len(lines) > 1 and lines[0][1]:
            # the first line's letters out of order (Word's PDF of a line mixing directions): the next lines'
            # letters, then back by the first line's length
            rest = "".join(t for _, t in lines[1:5])[:24]
            hit = text.find(rest, pos) if len(rest) >= 12 else -1
            if hit >= 0:
                at = max(pos, hit - len(lines[0][1]))
                # to the start of the segment that holds it, when the first line opens a segment
                k0 = owner[at]
                at = first[k0] if hit - first[k0] <= len(lines[0][1]) + 2 else at
        if at < 0 and len(lines[0][1]) >= 4:
            # the first line alone, opening a paragraph: the lines after it in Word's PDF may be gone from the DOCX
            # (פתיחה of 28/12/2026 dropped "כרך ראשון" under "התוכן:", his PDF of 24/12 still has it)
            hit = text.find(lines[0][1], pos)
            while hit >= 0 and hit not in starts:
                hit = text.find(lines[0][1], hit + 1)
            at = hit
        if at < 0:
            # a short probe is found anywhere: a match that opens a paragraph first
            at = text.find(letters[:6], pos)
            hit = at
            while hit >= 0 and hit not in starts:
                hit = text.find(letters[:6], hit + 1)
            at = hit if hit >= 0 else at
        if at < 0:
            logger.warning("פתיחה: Word's page %d not found in the DOCX (%r)", len(out) + 1, letters[:24])
            out.append(("?", True))
            continue
        k = owner[at]
        mid = at != first[k]
        # lines without letters just before it ("©") open the page with it
        while not mid and k > 0 and not _lettered(segs[k - 1][0]) and not segs[k - 1][0].empty \
                and not segs[k][1]:
            k -= 1
        # rows without letters atop Word's page (a "*" or ◊ between two passages) open it with their paragraphs,
        # across the empty paragraphs between (the Rav's PDF of 24/12/2026, page 14, ledger 14.4: until then the "*"
        # stayed at the foot of the page before)
        marks = next((n for n, (_, t) in enumerate(lines) if t), 0)
        j = k
        while not mid and marks and j > 0 and not segs[j][1]:
            prev = segs[j - 1][0]
            if _lettered(prev):
                break
            j -= 1
            if not prev.empty:
                k, marks = j, marks - 1
        out.append((k, at - first[k] if offsets and mid else 0) if offsets else (k, mid))
        pos = at + 1
    return out


def _lettered(p) -> bool:
    """A paragraph with letters, the editor's page markers aside."""
    return any(_LET.sub("", ln) and not page_marker(ln) for ln in p.text.split("\n"))


def word_pdf(path=PATH, pdf_path=WORD_PDF):
    import index_pdf
    if path == PATH and pdf_path == WORD_PDF:
        return index_pdf.source(path, pdf_path, RAV_PDF)
    return index_pdf.word_pdf(path, pdf_path)


def _kind(paras) -> str:
    import word_pages
    lines = [ln.strip() for p in paras for ln in p.text.split("\n") if _LET.sub("", ln)]
    if not lines:
        return "blank"
    # a list of tab lines first (a contents line has no tab): at least half the lettered lines hold a tab
    tabbed = [ln for p in paras for ln in p.text.split("\n")
              if _LET.sub("", ln) and ("\t" in ln or _SPACED.match(_MARKS.sub("", ln).strip()))]
    if len(tabbed) * 2 >= len(lines) and len(tabbed) >= 4:
        return "tabs"
    # a contents page: a heading line ending in ":" before its "– name" lines, short lines (a name), most of them,
    # and no running paragraph (round 11, a Word page a group: a preface's page listing the sections with dashes,
    # Word's page 12, is running text)
    dashes = [ln for ln in lines if ln[:1] in "-–"]
    if len(dashes) >= 2 and len(dashes) * 5 >= len(lines) * 2 and all(len(ln.split()) <= 12 for ln in dashes) \
            and all(len(ln.split()) <= 20 for ln in lines) \
            and any(ln.endswith(":") for ln in lines[:lines.index(dashes[0])]):
        return "contents"
    # a page of short lines (a credit, a dedication), as WPage.is_back but at any size
    if sum(len(ln.split()) for ln in lines) <= word_pages.NOTE_WORDS and \
            all(len(ln.split()) <= word_pages.LINE_WORDS for ln in lines):
        return "placed"
    return "running"


def print_pages(path=PATH, pdf_path=None):
    """The front after its title page as FGroups, in order (docs/plan-front-matter.md R2, R3). Word's PDF says where
    Word's pages start; without it (no Word here): the explicit breaks only, with a warning."""
    import word_pages
    from docx.oxml.ns import qn
    segs, notes = _segments(path)
    # Word's text area (its last section's page): a placed line's top as a fraction of it
    body = docx.Document(path).element.body
    # the book prints no picture (parse() warns of the main DOCX's too); the DOCX of 3/12/2026 holds one, the
    # yeshiva's logo under the title page's last line, in a paragraph of exact 12pt spacing (a question for the Rav)
    pictures = len(body.findall(".//" + qn("w:drawing"))) + len(body.findall(".//" + qn("w:pict"))) + \
        len(body.findall(".//" + qn("w:object")))
    if pictures:
        logger.warning("פתיחה: %d picture(s) in the DOCX, not printed", pictures)
    sect = body.find(qn("w:sectPr"))
    height, _ = word_pages._area(sect)
    mar = sect.find(qn("w:pgMar"))
    top = int(mar.get(qn("w:top"))) / 20 if mar is not None and mar.get(qn("w:top")) else 72.0
    bottom = int(mar.get(qn("w:bottom"))) / 20 if mar is not None and mar.get(qn("w:bottom")) else 72.0
    area = (top / (top + bottom),) if top + bottom else ()
    pdf_path = pdf_path or word_pdf(path)
    blanks = []
    if pdf_path:
        pdf_pages = _pdf_pages(pdf_path)
        blanks = _top_blanks(pdf_path)
        starts = _starts(segs, pdf_pages, offsets=True)
    else:
        logger.warning("no Word PDF of %s: its pages by its explicit breaks only", path)
        pdf_pages = []
        starts = [(0, 0)] + [(k, 0) for k, (_, b) in enumerate(segs) if b and k]
    # One Word page, one page of the book (the Rav, round 11, 6/12/2026, ledger 11.1: "שלחתי דפי הפתיחה בוורד בצורה
    # שצריכה להשאר בדיוק כך בתוצאה הסופית"; until then a Word page that opened in running text flowed on, and the 16
    # Word pages of 5/12 took 20): a paragraph that goes on on the next Word page is cut where that page starts
    cuts = {}                           # segment -> [(its letters before the cut, Word page)]
    for n, s in enumerate(starts):
        if s is not None and s[0] != "?" and s[1]:
            cuts.setdefault(s[0], []).append((s[1], n))
    pieces, at_start = [], {}           # the segments after the cuts; Word page -> the piece it opens with
    opens = {s[0]: n for n, s in enumerate(starts) if s is not None and s[0] != "?" and not s[1]}
    for k, (p, b) in enumerate(segs):
        if k in opens:
            at_start[opens[k]] = len(pieces)
        done = 0
        for off, n in sorted(cuts.get(k, [])):
            a, p = _split(p, off - done)
            done += len(_LET.sub("", a.text))
            pieces.append((a, b))
            b = False
            at_start[n] = len(pieces)
            if p is None:
                break
        if p is not None:
            pieces.append((p, b))
    for n, s in enumerate(starts):
        if s is not None and s[0] == "?":
            logger.warning("פתיחה: Word's page %d not found: it goes on the page before", n + 1)
    order = sorted(at_start.items(), key=lambda kv: kv[1])
    bounds = {n: (i, order[j + 1][1] if j + 1 < len(order) else len(pieces)) for j, (n, i) in enumerate(order)}
    groups = []
    for n, s in enumerate(starts):
        if s is None:
            groups.append(FGroup("blank", page=n + 1))
            continue
        if n not in bounds:
            continue
        i, end = bounds[n]
        paras = [p for p, _ in pieces[i:end]]
        while paras and paras[-1].empty:
            paras.pop()
        g = FGroup(_kind(paras), paras, page=n + 1, area=area)
        if g.kind in ("running", "tabs") and blanks:
            # the empty lines Word shows above the page's first line (its PDF's rows of spaces): as many of the empty
            # paragraphs before it, a page break's or a full page's (13/12/2026: until then those after a break only,
            # and 8 pages started up to 52pt higher than Word's)
            g.paras = _lead_paras(pieces, i, blanks[n]) + paras
        if g.kind in ("running", "tabs") and pdf_pages:
            if _mark_breaks(g.paras, [t for _, t in pdf_pages[n]]):
                _final_breaks(g.paras, pdf_pages[n])
                g.paras = _word_white(g.paras, pdf_pages[n])
            else:
                logger.warning("פתיחה: Word's page %d: its rows don't match its text; TeX breaks its lines", n + 1)
        g.notes = {num: notes[num] for p in paras for pc in p.pieces if len(pc) > 4 for num in [pc[4]]}
        if pdf_path:
            g.rules = _short_rules(pdf_path, n)
        if g.kind == "placed" and pdf_pages:
            g.tops = [(y - top) / height for y, _ in pdf_pages[n]]
        groups.append(g)
    return groups[1:] if groups and groups[0].kind != "blank" else groups   # the title page: volume1_title


# ------------------------------------------------------------------ the front as TeX (milon.tex's \milonfront...)
BREAK = "\x01"     # where Word's line ends inside a paragraph (_mark_breaks): \linebreak
_SPECIAL = {BREAK: r"\linebreak{}", "\\": r"\textbackslash{}", "%": r"\%", "&": r"\&", "#": r"\#", "_": r"\_", "$": r"\$",
            "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


def _esc(s: str) -> str:
    return "".join(_SPECIAL.get(c, c) for c in s)


def _piece(pc, size) -> str:
    """One run's text at its size (when it differs from its paragraph's) and weight."""
    t = _esc(pc[0])
    if not t.strip():
        return t
    # ({} after a command: a space opening the run would go with the command's name)
    if pc[1] and abs(pc[1] - size) > 0.4:
        t = "{\\fontsize{%g}{%g}\\selectfont{}%s}" % (pc[1], pc[1] * 1.4, t)
    if "miriam" in (pc[3] or "").lower():
        t = "{\\hebrewfonttt{}%s}" % t        # (Miriam: the signs page's example of the light font)
    if "hadassah" in (pc[3] or "").lower():
        t = "{\\hebrewfonthadassah{}%s}" % t
    return "\\textbf{%s}" % t if pc[2] else t


def _note(items) -> str:
    out = []
    for it in items:
        if it["style"] == "new_line":
            out.append("\\par ")
        elif it["text"]:
            t = _esc(it["text"])
            out.append("\\textbf{%s}" % t if "sub-subject" in it["style"] and t.strip() else t)
    return "".join(out).strip()


def _line_pieces(p):
    """A paragraph's lines: lists of pieces, cut at its line breaks."""
    lines = [[]]
    for pc in p.pieces:
        if pc[0] == "\n":
            lines.append([])
        else:
            lines[-1].append(pc)
    return lines


SPACE_EM = 0.25         # Times New Roman's space, of its size (Word's spaces that make a layout print so wide)
FILL_SPACES = 5         # a run of this many spaces between words: what follows goes to the line's end


def _spaced(pc, size, start, lead) -> list:
    """A run's text with Word's layout spaces kept (11/12/2026): spaces opening a line (Word keeps them, after a line
    break and at a paragraph's start: its page 15, a signature whose w:ind lies 11pt out and whose five spaces bring it
    back; until 13/12/2026 those were dropped and it stuck out) and a run of two
    or more inside a line (a date at the start, a name at the end of one line) print as wide as Word's, \\hspace*;
    TeX drops the first and squeezes the second to one. start: nothing on the line yet; lead: keep the spaces
    opening it."""
    w = SPACE_EM * (pc[1] or size)
    out = []
    for seg in re.split("( +)", pc[0]):
        if not seg:
            continue
        if seg.startswith(" ") and start:
            if lead:
                out.append("\\hspace*{%gpt}" % round(w * len(seg), 2))
        elif seg.startswith(" ") and len(seg) > 1:
            # (stretching as that many spaces: a justified line Word fills shares its white among its spaces, the
            # run's too; rigid, the run kept its width and the line's few word gaps took it all, 13/12/2026)
            n = len(seg)
            if n >= FILL_SPACES and not start:
                # (and a long run sends what follows to the line's end: the editor's signature after the date, Word's
                # pages 10-17, six lines of 19-61 spaces each at Word's end edge whatever its count; counted, two
                # fell short by 11pt, one run being split over three of Word's runs, 13/12/2026)
                out.append("\\hspace*{%gpt plus 1fill}" % round(w * n, 2))
            else:
                out.append("\\hspace*{%gpt plus %d\\fontdimen3\\font minus %d\\fontdimen4\\font}"
                           % (round(w * n, 2), n, n))
        else:
            out.append(_piece((seg,) + tuple(pc[1:]), size))
        if seg.strip():
            start = False
    return out


def _text(pieces, size, notes, tab=r"\hfill ", spaces=False, lead=False) -> str:
    """A line's TeX. spaces: Word's layout spaces kept (_spaced), and those opening the line too when lead (a line
    after a line break)."""
    # neighbouring runs of one look as one (a pointed word comes letter by letter: "מ" "ִ" "נ" ...; each in its own
    # group, a point is cut from its letter)
    joined = []
    for pc in pieces:
        if joined and len(pc) == 4 and len(joined[-1]) == 4 and pc[0] not in ("\t", "\n") and \
                joined[-1][0] not in ("\t", "\n") and pc[1:] == joined[-1][1:]:
            joined[-1] = (joined[-1][0] + pc[0],) + pc[1:]
        else:
            joined.append(pc)
    out = []
    start = True                # nothing on the line yet
    for pc in joined:
        if len(pc) > 4:
            out.append("\\milonfrontnote{%d}{%s}" % (pc[4], _note(notes.get(pc[4], []))))
        elif pc[0] == "\t":
            out.append(tab)
        elif spaces:
            out += _spaced(pc, size, start, lead)
        else:
            out.append(_piece(pc, size))
        if pc[0].strip() or len(pc) > 4 or pc[0] == "\t":
            start = False
    return "".join(out).strip()


def tex(groups, index_first=None, index_name="מפתח הערכים") -> str:
    """The front after its title page: \\milonfrontbegin, each group from a new page, \\milonfrontend
    (docs/plan-front-matter.md R2-R7)."""
    # page numbers from the contents page on, blank pages none (the Rav, round 11, 7/12/2026, ledger 11.3: "עמוד התוכן
    # הוא הראשון הממוספר וצ"ל: 5  22 הוא דף ריק שאינו ממוספר. ואחריו בעמ' 23 יתחיל מפתח הערכים"): one Word page is
    # one page here, so a page's number is its Word page's
    first = next((g.page for g in groups if g.kind == "contents"), None)
    pages_of = section_pages(groups)
    out = ["\\milonfrontbegin"]
    for g in groups:
        number = g.page if first and g.page >= first and g.kind != "blank" else 0
        out.append("\\milonfrontpage{%d}" % number)
        if g.kind == "blank":
            out.append("\\milonfrontblank")
        elif g.kind == "placed":
            out.append(_placed(g))
        elif g.kind == "contents":
            # (from the running pages' top: the Rav's equal white, round 13, 13.3, is for every page of the front)
            if g.area:
                out.append("\\milonfrontarea{%d}\\milonfronttop" % round(g.area[0] * 10000))
            out.append(_contents(g, index_first, index_name, pages_of))
        else:
            # running text in a box of the page's height, its notes at its foot; a page Word fits and we don't is
            # set smaller to fit (\milonfrontfit; a question for the Rav, plan-round-11 A)
            # at Word's measure and place (11/12/2026): the page's common line start and end as fractions of Word's
            # paper width (\milonfrontfitat, on ours), so its lines break where Word's do; until then the book's text
            # width, up to 40% wider than Word's lines (אקדמות מילין: 324pt in Word, 456 here), the lines broke
            # elsewhere and a narrow paragraph (a verse beside a 168pt indent) ran half its width
            # (a list page from its outermost start: _page_edges)
            s, e = _page_edges(g, tabs=g.kind == "tabs")
            paper = next((p.margins[2] for p in g.paras if len(p.margins) > 2 and p.margins[2]), 0.0)
            # (Word's measure in pt, its white shared as Word's between the start and end sides (14/12/2026: as a
            # fraction of the paper, ours 1.4% narrower, a line Word filled didn't hold its words here, and with
            # Word's own line breaks a page ran over)
            if g.area:
                out.append("\\milonfrontarea{%d}" % round(g.area[0] * 10000))
            if paper:
                out.append("\\milonfrontfitat{%.2f}{%d}{%s}" % (paper - s - e, round(s / (s + e) * 10000),
                                                                 _running(g, tabs=g.kind == "tabs")))
            else:
                out.append("\\milonfrontfit{%s}" % _running(g, tabs=g.kind == "tabs"))
    out.append("\\milonfrontend")
    return "\n".join(out)


def section_pages(groups) -> dict:
    """{a line's letters: the Word page it prints on} for every lettered line of the front: a contents line naming a
    front section shows the page its heading prints on (ledger 11.3)."""
    out = {}
    for g in groups:
        if g.kind == "contents":
            continue                # (its own lines name the sections)
        for p in g.paras:
            for ln in p.text.split("\n"):
                key = _LET.sub("", ln)
                if key and not page_marker(ln):
                    out.setdefault(key, g.page)
    return out


def front_page_of(name, pages_of):
    """The page of the front section a contents line names: a line that starts with the name's letters (a heading
    may go on: "רשימת הקיצורים וביבליוגרפיה של כתבי הראי"ה:"), the shortest such; None."""
    key = _LET.sub("", name)
    hits = [(len(k), page) for k, page in pages_of.items() if key and k.startswith(key)]
    if hits:
        return min(hits)[1]
    # else the closest line, its letters 85% alike (the DOCX of 6/12/2026: the contents' "רשימת הקיצורים
    # וביבליוגרפיה של כתבי הרצי"ה והרד"ך", the heading "...לכתבי הרצי"ה..."; logged for the Rav)
    import difflib
    best = max(((difflib.SequenceMatcher(None, key, k[:len(key) + 4]).ratio(), page, k)
                for k, page in pages_of.items() if key), default=None)
    if best and best[0] >= 0.85:
        logger.warning("פתיחה: the contents' %r is not a heading's text; the closest, on page %d, taken", name, best[1])
        return best[1]
    return None


def _placed(g) -> str:
    """Each line at Word's height (Word's PDF), its start indent and alignment (\\milonfrontplaced)."""
    rows = []
    for p in g.paras:
        for line in _line_pieces(p):
            text = "".join(pc[0] for pc in line if len(pc) < 5)
            if not text.strip() or page_marker(text):
                continue
            size = max((pc[1] for pc in line if pc[1] and pc[0].strip()), default=10.0)
            rows.append("{%s}{%g}{%d}{%s}" % ("%s", size, p.align == "c" or (p.align != "l" and not p.indent),
                                              _text(line, size, g.notes)))
    if len(rows) != len(g.tops):
        logger.warning("פתיחה: a placed page has %d lines, Word's PDF %d: one under the other", len(rows), len(g.tops))
        tops = [None] * len(rows)
    else:
        tops = g.tops
    return "\n".join("\\milonfrontplaced" + (r % ("%.4f" % t if t is not None else "-1")) for r, t in zip(rows, tops))


def _contents(g, index_first, index_name, pages_of=None) -> str:
    """A contents page: "– name" lines with a dot leader and the page of the section they name, other lines at
    Word's size and weight; the index's line with its first printed number (R6)."""
    import volume2
    out = []
    # the lines above the index's name the front's sections (the contents follow the book's order: the front, the
    # index, the body), each with the page its heading prints on (ledger 11.3); below it, the body's sections
    front_part = pages_of is not None
    for p in g.paras:
        if p.empty:
            out.append("\\milonfrontskip{%.2f}" % (p.size * 36 / 35))
            continue
        for line in _line_pieces(p):
            text = re.sub("[⁦-⁩]", "", "".join(pc[0] for pc in line if len(pc) < 5)).strip()
            if not _LET.sub("", text):
                continue
            size = max((pc[1] for pc in line if pc[1] and _LET.sub("", pc[0])), default=10.0)
            bold = all(pc[2] for pc in line if _LET.sub("", pc[0]))
            if text[:1] in "-–":
                name = text.lstrip("-–").strip()
                page = front_page_of(name, pages_of) if front_part else None
                if page:
                    # a front section's line: its page (ledger 11.3)
                    out.append("\\milonfrontconlinenum{%g}{%s}{%d}" % (size, _esc(name), page))
                else:
                    # (a body section, by its name's key; until round 11 contents_key told the front's by the first
                    # lines of its pages, which page by page took a preface's list of the body's sections)
                    key = "" if front_part else volume2.key(name)
                    out.append("\\milonfrontconline{%g}{%s}{%s}" % (size, _esc(name), key))
            elif index_first and volume2.key(text) == volume2.key(index_name) and \
                    _LET.sub("", text) == _LET.sub("", index_name):
                out.append("\\milonfrontconnum{%g}{%d}{%s}{%d}" % (size, bold, _esc(text), index_first))
                front_part = False
            else:
                # a line naming a front section without a dash ("הסכמות"): its page too (ledger 11.3); not a
                # heading ("התוכן:", a volume's name, larger than the lines)
                page = front_page_of(text, pages_of) if front_part and not text.endswith(":") and size <= 12 \
                    else None
                if page:
                    out.append("\\milonfrontconnum{%g}{%d}{%s}{%d}" % (size, bold, _esc(text), page))
                elif not front_part and _LET.sub("", text) == _LET.sub("", SOURCES_NAME):
                    # the sources index at the book's end: its page, as its first page writes it to milon.aux under
                    # its name's key (the Rav, 28/12/2026: "נדע כמובן באיזה עמוד לציין את מדור מפתח המקורות")
                    out.append("\\milonfrontconnum{%g}{%d}{%s}{\\milonpageof{%s}}"
                               % (size, bold, _esc(text), volume2.key(SOURCES_NAME)))
                else:
                    out.append("\\milonfronthead{%g}{%d}{%d}{%s}" % (size, bold, p.align == "c", _esc(text)))
    return "\n".join(out)


def _running(g, tabs=False) -> str:
    """Running text: each paragraph at Word's size, alignment and spacing, its line breaks kept; an empty paragraph a
    line of white; a list's tab lines in two parts at one indent (\\milonfronttab)."""
    out = []
    start0, end0 = _page_edges(g, tabs)
    tab, state = 0.0, None
    if tabs:
        tab, dash = _tab_widths(g)
        if tab:
            out.append("\\setlength{\\milonfronttabwidth}{%gpt}\\setlength{\\milonfrontdashwidth}{%gpt}" % (tab, dash))
    borders = not tabs and g.rules != 0
    for k, p in enumerate(g.paras):
        if borders:
            out += _rule_after(g.paras, k - 1, start0, end0)
        if p.empty:
            # (an empty paragraph that only ends a Word section has no height in Word: the approbations' page)
            if not p.section_end:
                # (a line break in it: one line more; "\n\n\n" between two prefaces is four)
                out.append("\\milonfrontskip{%g}" % p.blank())
            continue
        size = p.size
        if tabs:
            # (Word's alignment, a paragraph aligned to its start has a ragged end; and its own end, from the page's)
            now = "\\milonfrontlist{%d}{%g}" % (p.align == "r", round(p.end_at - end0, 2))
            if now != state:
                out.append(now)
                state = now
            out += _list_lines(p, g.notes, (p.start_at - _list_start(g), tab) if tab else None)
            continue
        body = _join_lines([(line, _text(line, size, g.notes, spaces=True, lead=True))
                            for k, line in enumerate(_line_pieces(p))], p.align in ("j", "J") or p.cut)
        # (J: a paragraph cut at Word's page end: its last line justified to the full width, as Word goes on)
        end = round(p.end_at - end0, 2)
        if "plus 1fill" in body:
            # a long run of spaces sends the signature to the page's common end, not further: Word's six at 126-132pt
            # from the paper's left, the block's edge, though their paragraphs' own end lies 42pt further out
            end = max(end, 0.0)
        out.append("\\milonfrontpar{%s}{%g}{%g}{%g}{%g}{%g}{%g}{%g}{%s}" % (
            "J" if p.cut else p.align, size, p.pitch(), p.before, p.after, round(p.start_at - start0, 2), end, p.first, body))
    if borders:
        out += _rule_after(g.paras, len(g.paras) - 1, start0, end0)
    return "\n".join(out)


COLUMN_MIN = 10.0   # pt: a list's text column at least this far in (a paragraph 0.1pt in is the page's start)


def _list_start(g):
    """Where a list page's lines start, pt from the paper's start edge: the commonest start (by letters) of its
    paragraphs holding tab lines, a hanging one's aside (the signs' "–⇥text" items hang in the column); the outermost
    when none does. Not the outermost always: a heading 7pt further out (the abbreviations' first page) would put the
    list 7pt in."""
    weight = {}
    for p in g.paras:
        if not p.empty and "\t" in p.text and p.first >= 0:
            s = round(p.start_at, 2)
            weight[s] = weight.get(s, 0) + len(_LET.sub("", p.text))
    if weight:
        return max(weight, key=weight.get)
    return min((round(p.start_at, 2) for p in g.paras if not p.empty), default=0.0)


def _tab_widths(g):
    """A list page's text column and dash column, pt, as Word's (11/12/2026): the column is where its wrapped lines
    and continuation paragraphs start (their commonest w:left, or a first line's w:firstLine, beyond the page's start:
    the abbreviations' 78pt, the signs' 73), the dash's the commonest hanging (w:hanging: the dash hangs out of the
    column by it). (0, 0): none to go by (the template's 9.5em, 1.5em). Until then the template's widths: the signs'
    page had its text 22pt further in than Word's."""
    start = _list_start(g)
    cols, hangs = {}, {}
    for p in g.paras:
        if p.empty:
            continue
        n = len(_LET.sub("", p.text))
        # (a first line moved in marks the column; one hanging out marks the dash's place: the signs' 37pt)
        for col in {round(p.start_at - start, 1), round(p.start_at + max(p.first, 0.0) - start, 1)}:
            if col >= COLUMN_MIN:
                cols[col] = cols.get(col, 0) + n
        if -p.first >= COLUMN_MIN:   # (a first line 0.1pt out is no hanging: a dash column 0.1pt wide hid the dashes)
            hangs[round(-p.first, 1)] = hangs.get(round(-p.first, 1), 0) + n
    if not cols:
        return 0.0, 0.0
    tab = max(cols, key=cols.get)
    dash = max(hangs, key=hangs.get) if hangs else min(tab / 2, 18.0)
    return tab, min(dash, tab)


def _rule_after(paras, k, start0, end0) -> list:
    r"""The rule a run of paragraphs sharing one bottom border ends with, as Word draws it (once, under the last of
    them, across their measure): [\milonfrontrule{start}{end}{width}{space}] after paragraph k when it ends such a run,
    else []."""
    if k < 0 or k >= len(paras) or not paras[k].border:
        return []
    p, nxt = paras[k], paras[k + 1] if k + 1 < len(paras) else None
    if nxt is not None and nxt.border == p.border and (nxt.start_at, nxt.end_at) == (p.start_at, p.end_at):
        return []
    return ["\\milonfrontrule{%g}{%g}{%g}{%g}" % (round(p.start_at - start0, 2), round(p.end_at - end0, 2),
                                                 p.border[0], p.border[1])]


def _join_lines(lines, justified) -> str:
    """A paragraph's lines (its pieces, their TeX), joined at Word's line breaks. In a justified paragraph Word
    justifies a line ending in a line break (no doNotExpandShiftReturn in פתיחה's compat): \\linebreak; a line with no
    letters, or in another alignment, ends ragged (\\\\). Until 13/12/2026 all ragged: "...תשנ״א.      יוסף קלנר", a
    signature Word sets at the line's end by stretching its spaces, printed mid-line."""
    out = []
    for k, (pieces, tex) in enumerate(lines):
        out.append(tex)
        if k < len(lines) - 1:
            lettered = _LET.sub("", "".join(pc[0] for pc in pieces if len(pc) < 5))
            # (since 23/12/2026 never stretched: the Rav's Word leaves such a line ragged, ledger 12.2, "במסך שלי בוורד
            # זה לא נראה כך"; a signature after a long run of spaces still reaches the end: its 1fill outweighs \\'s
            # \hfil)
            out.append("\\\\\n")
    return "".join(out)


def _page_edges(g, tabs=False):
    """The page's common start and end of lines (from the paper's edges, pt: the section's margin and Word's w:left,
    w:right): those of the paragraphs holding most of its letters, the text area's edges here. Word's page takes its
    lines up to them (the approbations: w:left -383 on all, 19pt into Word's margin), the book's page to its own text
    area: a paragraph's start and end print as their distance from them, one further out sticks out as in Word (a
    signature 9pt). Not the outermost: a short line's end indent shows nowhere in Word (a date's w:right -846), and
    taken for the edge it narrowed the page's every line by 42pt. With the margins: one Word page may hold two
    sections (the approbations' first, margin 90, no indent, starts where the next one's 106.25 less 19.15 does)."""
    weight = {}
    for p in g.paras:
        if not p.empty:
            n = len(_LET.sub("", p.text))
            s, e = round(p.start_at, 2), round(p.end_at, 2)
            weight[("s", s)] = weight.get(("s", s), 0) + n
            weight[("e", e)] = weight.get(("e", e), 0) + n
    def common(side):
        cands = [(w, -v) for (s, v), w in weight.items() if s == side]
        return -max(cands)[1] if cands else 0.0
    if tabs:
        # a list page: its lines start where its tab lines do (the rest hang in its text column, _tab_widths); the
        # commonest start, the column's on the signs' page, took the column's width out of the page
        return _list_start(g), common("e")
    return common("s"), common("e")


def _plain(pieces) -> str:
    return _MARKS.sub("", "".join(pc[0] for pc in pieces if len(pc) < 5))


def _slice(pieces, a, b=None) -> list:
    """The pieces' characters a to b (bidi's marks and footnote marks not counted, and kept)."""
    out, n = [], 0
    for pc in pieces:
        if len(pc) > 4:
            out.append(pc)
            continue
        keep = ""
        for ch in pc[0]:
            if _MARKS.match(ch):
                keep += ch
                continue
            if n >= a and (b is None or n < b):
                keep += ch
            n += 1
        if keep:
            out.append((keep,) + tuple(pc[1:]))
    return out


def _cells(line, hanging=False) -> list:
    """A list line's parts, pieces each: cut at its tabs (empty ones left out), or around a dash with spaces on both
    sides ("א״ק (א-ד)    -    אורות הקודש"), or, hanging, after a dash and three spaces or more (the signs'
    "–           מלים או אותיות"); one part: a line of its own."""
    if any(pc[0] == "\t" for pc in line):
        parts = [[]]
        for pc in line:
            if pc[0] == "\t":
                parts.append([])
            else:
                parts[-1].append(pc)
        return [x for x in parts if _plain(x).strip() or any(len(pc) > 4 for pc in x)]
    plain = _plain(line)
    m = re.match(r"^\s*[-–](?=\s{3,}\S)", plain) if hanging else None
    if m:
        return [_slice(line, 0, m.end()), _slice(line, m.end())]
    m = re.match(r"^(.*?\S)\s+([-–])\s{2,}(\S.*)$", plain.strip(), re.S)
    if m:
        off = len(plain) - len(plain.lstrip())
        cut = off + m.start(2)
        return [_slice(_text_only(line), off, off + m.end(1)), [(m.group(2), 0, False, "")], _slice(line, cut + 1)]
    return [line]


def _text_only(pieces) -> list:
    return [pc for pc in pieces if len(pc) < 5]


def _dash(parts):
    """(the first part, its dash, the other parts): the list's dash is a part of its own, or ends the first part
    ("[ ]         -"), or opens the second ("פנק׳ (א־ז) ⇥    -         פנקסי"). By the text, not by its TeX: a dash
    in another size than its line's was missed until 14/12/2026 and printed at the page's edge."""
    a, b = _plain(parts[0]), _plain(parts[1])
    if a.strip() in ("-", "–"):
        return [], a.strip(), parts[1:]
    m = re.match(r"^(.*\S)\s+([-–])\s*$", a, re.S)
    if m:
        return _slice(parts[0], 0, m.end(1)), m.group(2), parts[1:]
    if b.strip() in ("-", "–") and len(parts) > 2:
        return parts[0], b.strip(), parts[2:]
    m = re.match(r"^\s*([-–])\s+(?=\S)", b)
    if m:
        return parts[0], m.group(1), [_slice(parts[1], m.end())] + parts[2:]
    return parts[0], "", parts[1:]


def _list_lines(p, notes, column=None):
    """A list's paragraph, line by line (\\milonfronttab{size}{pitch}{first}{dash}{rest}): a line cut at its tabs, or at
    spaces around a dash ("א״ק (א-ד)    -    אורות הקודש"), prints its first part, a dash when one follows it, then
    the rest at the list's one indent; a line without one: a heading line, or (indented, or after the first line) a
    continuation at that indent (\\milonfronttabcont). column: (the paragraph's start from the list's, the text
    column's), pt: a line Word starts in the column is a continuation whatever it holds (the signs' "גדולות
    ומודגשות - ...", w:left at the column: until 11/12/2026 cut at its dash and printed at the page's edge)."""
    out, size, at = [], p.size, (p.size, p.pitch())
    lines = _line_pieces(p)
    for n, line in enumerate(lines):
        plain = _MARKS.sub("", "".join(pc[0] for pc in line if len(pc) < 5)).strip()
        if not plain and not any(len(pc) > 4 for pc in line):
            out.append("\\milonfrontskip{%g}" % at[1])     # (an empty line: until 13/12/2026 dropped)
            continue
        if column and column[0] + (p.first if n == 0 else 0.0) >= column[1] - 4:
            out.append("\\milonfronttabcont{%g}{%g}{%s}" % (*at, _text(line, size, notes)))
            continue
        parts = _cells(line, hanging=p.first < 0 and n == 0)
        if len(parts) == 1 and line[0][0] == "\t":
            # (opening with tabs: in the text column; until 14/12/2026 at the line's start, its tabs \\hfill)
            out.append("\\milonfronttabcont{%g}{%g}{%s}" % (*at, _text(parts[0], size, notes).strip()))
        elif len(parts) > 1:
            first, dash, rest = _dash(parts)
            out.append("\\milonfronttab{%g}{%g}{%s}{%s}{%s}" % (
                *at, _text(first, size, notes).strip(), dash, " ".join(_text(x, size, notes).strip() for x in rest)))
        elif column is None and (p.indent > 0 or n > 0):
            out.append("\\milonfronttabcont{%g}{%g}{%s}" % (*at, _text(line, size, notes)))
        else:
            out.append("\\milonfrontpar{r}{%g}{%g}{0}{0}{%g}{0}{0}{%s}" % (
                *at, round(column[0] + (p.first if n == 0 else 0.0), 2) if column else 0, _text(line, size, notes)))
    if p.after:
        out.append("\\vspace{%gpt}" % p.after)
    return out


def key(text):
    """text as compared with a section's start: no whitespace, no quote marks"""
    return re.sub(r"[\s\"'״׳“”‘’]+", "", text)


def read_sections(path=SECTIONS_CSV):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rows.append(dict(start=key(r["start"]), title=r["title"].strip(), short=r["short"].strip(),
                             skip=r["action"].strip().lower() == "skip", lines=r["lines"].strip().lower() == "yes",
                             used=False))
    return rows


def new_page(row):
    return {"name": row["title"], "short": row["short"], "front": True, "items": [], "appear_in_toc": True,
            "footnotes": {}, "lines": row["lines"], "_first_abs": None}


def parse_front(doc_file_name, sections_csv=SECTIONS_CSV):
    path = os.path.join("input_dict", doc_file_name)
    word_doc = docx.Document(path)
    notes_doc = docx_fork_ludoo.Document(path)
    hyperlinks.unwrap_document(word_doc)
    hyperlinks.unwrap_ludoo(notes_doc)
    resolver = StyleResolver(word_doc)

    rows = read_sections(sections_csv)
    if not rows or rows[0]["start"]:
        raise ValueError("%s: the first row must have an empty start (what precedes the first heading)" % sections_csv)
    rows[0]["used"] = True
    cur, pages, skipped = rows[0], [], []
    page = new_page(cur)
    pages.append((cur, page))

    for paragraph, note_paragraph in zip(word_doc.paragraphs, notes_doc.paragraphs):
        text = paragraph.text
        if not text.strip():
            continue
        k = key(text)
        for row in rows:
            if row["start"] and not row["used"] and k.startswith(row["start"]):
                row["used"] = True
                cur = row
                page = new_page(cur)
                pages.append((cur, page))
                break
        if cur["skip"]:
            skipped.append(text.strip())
            continue
        add_paragraph(page, paragraph, note_paragraph, resolver, notes_doc)

    for row in rows:
        if not row["used"]:
            logger.warning("%s: no paragraph starts with %r (%s)", sections_csv, row["start"], row["title"])
    out = []
    for row, page in pages:
        if row["skip"]:
            continue
        page.pop("_first_abs")
        page.pop("_min_start", None)
        if page.pop("lines"):
            page["items"] = _run_on(page["items"])
        if not page["items"]:
            logger.warning("front matter section %r is empty", row["title"])
            continue
        page["items"].insert(0, ("heading_section", row["title"]))
        out.append(page)
    return out, skipped


def _opens_item(text: str) -> bool:
    """A line of a list section (lines yes) that opens an item of its own: a tab in it ("ע״ע\\t-\\t...", "°\\t-\\t...")
    or a dash opening it ("– הסברות ...") or set off by two spaces or more ("א״ק (א־ד)      -    אורות הקודש"). Any
    other line goes on with the line before it, as the book prints it (\\milonfronttabcont): "גדולות ומודגשות - ..."."""
    return "\t" in text or text.lstrip().startswith(("–", "-", "—")) or bool(re.search(r" {2,}[-–]|[-–] {2,}", text))


def _run_type(resolver, run, paragraph, body_size) -> str:
    """the run's type as Word shows it: bold, and Miriam (_light) or a size a point or more under the paragraph's text
    (_small), two points or more with Miriam (_tiny_light): the signs page shows each kind of text in its own look
    ("באותיות קטנות", 9pt; "באותיות קטנות ודקות", Miriam 8pt; the site draws them as print, 0.9 and 0.8)"""
    font, size, bold = resolver.format(run, paragraph)
    kind = "bold_definition" if bold else "definition"
    if "miriam" in (font or "").lower():
        return kind + ("_tiny_light" if size and body_size and size <= body_size - 2 else "_light")
    if size and body_size and size <= body_size - 1:
        return kind + "_small"
    return kind + "_normal"


def _body_size(resolver, paragraph):
    """the size of most of the paragraph's letters"""
    sizes = collections.Counter()
    for run in paragraph.runs:
        n = len(re.sub(r"\s", "", run.text))
        if n:
            sizes[resolver.format(run, paragraph)[1]] += n
    return sizes.most_common(1)[0][0] if sizes else None


CONTINUATION_IN = 567    # twips (1cm): a list's paragraph whose first line starts this much further in goes on


_SENTENCE_END = re.compile(r"[.:;!?]\W*$")


def _run_on(items) -> list:
    """A list's continuation (a "\\n" add_paragraph left) runs on after a space unless the line before it ends a
    sentence: Word's line there only shaped its page ("בקביעת המונח באותיות" / "גדולות ומודגשות", the user's screenshot
    of 31/12/2026); after a sentence's end it stays a line of its own in the entry ("...תבואנה באותיות קטנות." /
    "באותיות קטנות אלה...")."""
    out = []
    for t, v in items:
        if (t, v) == ("new_line", "\n"):
            back = list(itertools.takewhile(lambda it: it[0] != "new_line", reversed(out)))
            line = "".join(x for tt, x in reversed(back) if tt != "footnote")
            if not _SENTENCE_END.search(line.rstrip()):
                out.append(("definition_normal", " "))
                continue
        out.append((t, v))
    return out


def _first_start(paragraph) -> int:
    """where the paragraph's first line starts, in twips from the start margin (w:left + w:firstLine - w:hanging)"""
    from docx.oxml.ns import qn
    ind = paragraph._p.find(qn("w:pPr") + "/" + qn("w:ind"))
    if ind is None:
        return 0

    def tw(*names):
        v = next((ind.get(qn(n)) for n in names if ind.get(qn(n)) is not None), None)
        return int(v) if v else 0
    return tw("w:left", "w:start") + tw("w:firstLine") - tw("w:hanging")


def add_paragraph(page, paragraph, note_paragraph, resolver, notes_doc):
    items = page["items"]
    lines = page["lines"]
    if lines:
        # a paragraph that opens no item and starts well inside the list's start goes on with the entry before it, as
        # in print (\\milonfronttabcont): "באותיות קטנות אלה תבואנה..." under the sign it explains, "ירושלים, תשד״מ..."
        # under its book (until 30/12/2026 each was an entry of its own on the site: the user's screenshot)
        start = _first_start(paragraph)
        base = page.get("_min_start")
        page["_min_start"] = start if base is None else min(base, start)
        if base is not None and start >= base + CONTINUATION_IN and not _opens_item(next((ln for ln in paragraph.text.split("\n") if ln.strip()), "")) \
                and items and items[-1] == ("new_line", "\n\n"):
            items[-1] = ("new_line", "\n")
    first = len(items)
    body = _body_size(resolver, paragraph)

    def put(typ, text):
        if items and items[-1][0] == typ and typ != "new_line":
            items[-1] = (typ, items[-1][1] + text)
        else:
            items.append((typ, text))

    pending = False      # text of the current line seen (a line break after nothing is dropped)
    for run, note_run in zip(paragraph.runs, note_paragraph.runs):
        typ = _run_type(resolver, run, paragraph, body)
        for k, piece in enumerate(run.text.split("\n")):
            if k:
                if pending:
                    items.append(("new_line", "\n\n" if lines else "\n"))
                    pending = False
            if piece.strip() or (piece and pending):
                put(typ, piece)
                pending = pending or bool(piece.strip())
        try:
            refs = note_run.footnote_references
        except Exception:
            refs = []
        for note in refs or []:
            if page["_first_abs"] is None:
                page["_first_abs"] = note.id
            rel = len(page["footnotes"]) + 1
            page["footnotes"][rel] = {
                "number_relative": rel,
                "number_abs": note.id,
                "content": footer.analyze_footnote(notes_doc.footnotes_part.notes[note.id + 1], resolver),
            }
            items.append(("footnote", str(rel)))
            pending = True
    if items and items[-1][0] == "new_line":
        items.pop()
    if lines:
        # a line that goes on with the one before it stays in its entry (until 30/12/2026 every line was an entry:
        # the site showed "באותיות קטנות אלה תבואנה..." as a sign of its own, the user's screenshot)
        for j in range(first, len(items)):
            if items[j][0] == "new_line":
                line = "".join(v for t, v in itertools.takewhile(lambda it: it[0] != "new_line", items[j + 1:])
                               if t != "footnote")
                if not _opens_item(line):
                    items[j] = ("new_line", "\n")
    items.append(("new_line", "\n\n"))
