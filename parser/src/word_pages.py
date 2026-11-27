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
A short line under a part's title (7.14) is texer's rule (texer.UNDER_WORDS): Word has no sign of it.
"""
import re
from dataclasses import dataclass, field
from typing import Dict, List, Set, Tuple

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


@dataclass
class WPara:
    text: str
    size: float          # its biggest lettered run
    headword: bool       # opens with an 11pt bold run (an entry's headword)
    index: int = -1      # the DOCX paragraph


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
                                             lettered[0][2] and abs(lettered[0][1] - 11) < 0.6, idx))
        if idx in sections:
            pages.append(WPage())
    return [pg for pg in pages if pg.paras]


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


def layout_rules(docx_path: str) -> List[Tuple[str, str, str]]:
    """(a paragraph's text, action, why) for every place the rules above apply in the DOCX."""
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
    return out
