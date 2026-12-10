"""The book's front matter (פתיחה.doc: title page, dedication, approbations, prefaces, abbreviations lists) as pages
for webber.py.

The dictionary's classifier is tuned for the dictionary (headwords, sources, sizes of its own), and chokes on this
document (sizes it has no row for, empty paragraphs), so this is a simpler reader: every paragraph's text, bold runs
bold, footnotes, nothing else. A line break inside a paragraph (w:cr) is a line break.

The document is cut into sections by front_sections.csv (start of the section's first paragraph -> title, short
name, keep/skip, lines). A new version of the front matter needs a new .doc -> .docx (qa/doc2docx.py) and, when its
headings changed, a look at that file: parse_front() lists the paragraphs it skipped and warns of a row that
matched nothing.

Pages have the shape parse.py gives, plus "front": True and "short". Types used: heading_section, definition_normal,
bold_definition_normal, footnote, new_line. Returns (pages, skipped paragraph texts).
"""
import csv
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
PATH = os.path.join("input_dict", "פתיחה.docx")

# the editor's page markers, "(עמ' 2 )", "(עמ' 4" (the old print's page, a note to himself): a bracketed עמ' and a
# number (digits, or letters with or without quote marks), alone on its line; the closing bracket may be missing
_MARKER = re.compile(r"^\(\s*עמ['׳]\s*[\dא-ת\"״'׳]+\s*\)?$")


def page_marker(text: str) -> bool:
    """A line that is only an editor's page marker (not printed on a title page: volume2.py)."""
    return bool(_MARKER.match(re.sub("[⁦-⁩]", "", text).strip()))   # bidi.py's marks aside


# ------------------------------------------------------------------ the printed front (docs/plan-front-matter.md)
# The Rav, 3/12/2026 (ledger 10.6, Q49): the front pages "כמו בהדפסה הקודמת"; the user, 4/12: no photos of the old
# print ("תסתדר בלי"): the front prints by פתיחה's Word pages, for his marks.

WORD_PDF = os.path.join("input_dict", "פתיחה.pdf")   # Word's own PDF of PATH (gitignored), the oracle of its pages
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
    indent: float = 0.0         # the start indent, pt
    before: float = 0.0         # Word's spacing before / after, pt
    after: float = 0.0
    index: int = -1             # the DOCX paragraph
    cut: bool = False           # the paragraph goes on on the next Word page: its last line runs the full width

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


def _align(p) -> str:
    import word_pages
    a = str(word_pages._pformat(p, "alignment") or "")
    if "CENTER" in a:
        return "c"
    if "JUSTIFY" in a or "DISTRIBUTE" in a:
        return "j"
    if "LEFT" in a:         # an RTL paragraph: Word's left is its end
        return "l"
    if "RIGHT" in a:
        return "r"
    return "r"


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
    for i, (p, np_) in enumerate(zip(document.paragraphs, notes_doc.paragraphs)):
        ind_el = p._p.find(qn("w:pPr") + "/" + qn("w:ind"))
        # an RTL paragraph's start (right) indent is Word's w:left (as word_pages.back_layouts reads it)
        v = (ind_el.get(qn("w:left")) or ind_el.get(qn("w:start"))) if ind_el is not None else None
        before, after = word_pages._pformat(p, "space_before"), word_pages._pformat(p, "space_after")
        cur = FPara([], _align(p), int(v) / 20 if v else 0.0, before.pt if before is not None else 0.0,
                    after.pt if after is not None else 0.0, i)
        # each run's text with bidi.py's marks (a stretch Word prints left to right), as the body's (parse.py)
        texts = bidi.isolate_paragraph(directions, p, p.runs)
        for r, nr, rt in zip(p.runs, np_.runs, texts):
            font, size, bold = resolver.format(r, p)
            for part in re.split("(" + word_pages.MARK + "|\n|\t)", rt):
                if part == word_pages.MARK:
                    out.append((cur, broken))
                    broken = True
                    cur = FPara([], cur.align, cur.indent, 0.0, cur.after, i)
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
    kept, carry = [], False
    for p, b in out:
        _balance(p)
        if b and not p.pieces:
            carry = True
            continue
        kept.append((p, b or carry))
        carry = False
    return kept, notes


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
            out.append([(y, t) for y, t, raw, _ in rows
                        if not (re.fullmatch("עמ[א-ת]{0,3}", t) and "(" in raw and len(raw.strip()) <= 12)])
    return out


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
    a = FPara(head, p.align, p.indent, p.before, 0.0, p.index, cut=True)
    b = FPara(tail, p.align, 0.0, 0.0, p.after, p.index, cut=p.cut)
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
        out.append((k, at - first[k] if offsets and mid else 0) if offsets else (k, mid))
        pos = at + 1
    return out


def _lettered(p) -> bool:
    """A paragraph with letters, the editor's page markers aside."""
    return any(_LET.sub("", ln) and not page_marker(ln) for ln in p.text.split("\n"))


def word_pdf(path=PATH, pdf_path=WORD_PDF):
    import index_pdf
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
    pdf_path = pdf_path or word_pdf(path)
    if pdf_path:
        pdf_pages = _pdf_pages(pdf_path)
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
        g = FGroup(_kind(paras), paras, page=n + 1)
        g.notes = {num: notes[num] for p in paras for pc in p.pieces if len(pc) > 4 for num in [pc[4]]}
        if g.kind == "placed" and pdf_pages:
            g.tops = [(y - top) / height for y, _ in pdf_pages[n]]
        groups.append(g)
    return groups[1:] if groups and groups[0].kind != "blank" else groups   # the title page: volume1_title


# ------------------------------------------------------------------ the front as TeX (milon.tex's \milonfront...)
_SPECIAL = {"\\": r"\textbackslash{}", "%": r"\%", "&": r"\&", "#": r"\#", "_": r"\_", "$": r"\$",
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


def _text(pieces, size, notes, tab=r"\hfill ") -> str:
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
    for pc in joined:
        if len(pc) > 4:
            out.append("\\milonfrontnote{%d}{%s}" % (pc[4], _note(notes.get(pc[4], []))))
        elif pc[0] == "\t":
            out.append(tab)
        else:
            out.append(_piece(pc, size))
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
            out.append(_contents(g, index_first, index_name, pages_of))
        else:
            # running text in a box of the page's height, its notes at its foot; a page Word fits and we don't is
            # set smaller to fit (\milonfrontfit; a question for the Rav, plan-round-11 A)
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
            out.append("\\milonfrontskip{%.2f}" % (p.size * 6 / 7))   # a line at Word's single spacing, 1.2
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
                else:
                    out.append("\\milonfronthead{%g}{%d}{%s}" % (size, bold, _esc(text)))
    return "\n".join(out)


def _running(g, tabs=False) -> str:
    """Running text: each paragraph at Word's size, alignment and spacing, its line breaks kept; an empty paragraph a
    line of white; a list's tab lines in two parts at one indent (\\milonfronttab)."""
    out = []
    for p in g.paras:
        if p.empty:
            out.append("\\milonfrontskip{%g}" % p.size)
            continue
        size = p.size
        if tabs:
            out += _list_lines(p, g.notes)
            continue
        body = "\\\\\n".join(_text(line, size, g.notes) for line in _line_pieces(p))
        # (J: a paragraph cut at Word's page end: its last line justified to the full width, as Word goes on)
        out.append("\\milonfrontpar{%s}{%g}{%g}{%g}{%g}{%s}" % ("J" if p.cut else p.align, size, p.before, p.after,
                                                                 p.indent, body))
    return "\n".join(out)


def _list_lines(p, notes):
    """A list's paragraph, line by line (\\milonfronttab{size}{first}{dash}{rest}): a line cut at its tabs, or at
    spaces around a dash ("א״ק (א-ד)    -    אורות הקודש"), prints its first part, a dash when one follows it, then
    the rest at the list's one indent; a line without one: a heading line, or (indented, or after the first line) a
    continuation at that indent (\\milonfronttabcont)."""
    out, size = [], p.size
    for n, line in enumerate(_line_pieces(p)):
        plain = _MARKS.sub("", "".join(pc[0] for pc in line if len(pc) < 5)).strip()
        if not plain and not any(len(pc) > 4 for pc in line):
            continue
        cells = None
        if any(pc[0] == "\t" for pc in line):
            parts, cur = [], []
            for pc in line:
                if pc[0] == "\t":
                    parts.append(cur)
                    cur = []
                else:
                    cur.append(pc)
            parts.append(cur)
            parts = [x for x in parts if _MARKS.sub("", "".join(pc[0] for pc in x if len(pc) < 5)).strip()
                     or any(len(pc) > 4 for pc in x)]
            if len(parts) > 1:
                cells = [_text(x, size, notes) for x in parts]
        elif _SPACED.match(plain):
            m = _SPACED.match(plain)
            cells = [_esc(m.group(1)), m.group(2), _esc(m.group(3))]
            # its footnote marks after the rest (the line is cut from its plain text: until round 11 they were lost,
            # Word's note 8 on its page 12)
            marks = [pc for pc in line if len(pc) > 4]
            if marks:
                cells[-1] += _text(marks, size, notes)
        if cells:
            first = cells[0].rstrip()
            # a dash at the first part's end ("ג״ר (א-ו, ז)  -") is the list's dash
            m = re.match(r"^(.*\S)\s+([-–])$", _MARKS.sub("", first))
            if m and len(cells) >= 2:
                cells = [m.group(1), m.group(2)] + cells[1:]
            if len(cells) >= 3 and _MARKS.sub("", cells[1]).strip() in ("-", "–"):
                out.append("\\milonfronttab{%g}{%s}{%s}{%s}" % (size, cells[0], cells[1].strip(), " ".join(cells[2:])))
            elif _MARKS.sub("", cells[0]).strip() in ("-", "–"):
                out.append("\\milonfronttab{%g}{}{%s}{%s}" % (size, cells[0].strip(), " ".join(cells[1:])))
            else:
                out.append("\\milonfronttab{%g}{%s}{}{%s}" % (size, cells[0], " ".join(cells[1:])))
        elif p.indent > 0 or n > 0:
            out.append("\\milonfronttabcont{%g}{%s}" % (size, _text(line, size, notes)))
        else:
            out.append("\\milonfrontpar{r}{%g}{0}{0}{0}{%s}" % (size, _text(line, size, notes)))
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
        page.pop("lines")
        if not page["items"]:
            logger.warning("front matter section %r is empty", row["title"])
            continue
        page["items"].insert(0, ("heading_section", row["title"]))
        out.append(page)
    return out, skipped


def add_paragraph(page, paragraph, note_paragraph, resolver, notes_doc):
    items = page["items"]
    lines = page["lines"]

    def put(typ, text):
        if items and items[-1][0] == typ and typ != "new_line":
            items[-1] = (typ, items[-1][1] + text)
        else:
            items.append((typ, text))

    pending = False      # text of the current line seen (a line break after nothing is dropped)
    for run, note_run in zip(paragraph.runs, note_paragraph.runs):
        typ = "bold_definition_normal" if resolver.resolve(run, paragraph, "bold") else "definition_normal"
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
    items.append(("new_line", "\n\n"))
