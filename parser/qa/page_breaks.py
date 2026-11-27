"""Word's new pages kept in the book: the text after a Word page break (w:br w:type="page") or a section break that
starts a new page (w:sectPr in a paragraph, of any type but "continuous") opens a page in our PDF.

    uv run python qa/page_breaks.py [--docx NAME] [--pdf tex/milon.pdf] [--percent N] [--all]

The Rav's round 7 (26/11/2026, `review/rav-ledger.md` 7.3, 7.7, 7.8, 7.10): the line "רוב ערכי מדור זה נלקטו ..."
alone on the back of the title page of בעלי חיים, the appendices' contents on a page of their own, the title of
their first part on a page of its own, its entries on a new page after the list of their names. In each Word starts
a new page and the book went on on the same page.

How: the DOCX's words (as qa/structure_oracle.py reads them) are aligned with the PDF's body words
(word_oracle.align); for every break, the last word before it and the first word after it that the alignment pairs
must be on two PDF pages, the second later. Headings print bigger than the body and are not among the PDF's words,
so a break right after a chapter title compares the text before the title with the text after it.
A break the book does not keep on purpose is in KEPT_ON_PAGE, with the reason; any other is a finding (exit 1).
"""
import argparse
import os
import sys
from dataclasses import dataclass
from typing import List, Optional

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
import parse  # noqa: E402,F401  (the parser's modules as it loads them)
import docx  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
import hyperlinks  # noqa: E402

from structure_oracle import pdf_lines  # noqa: E402
from word_oracle import NIKUD, WORD, align  # noqa: E402

MARK = ""  # put in the text where Word's page break was (a private-use character: no word, and XML allows it)
REACH = 60      # how many words to look past a break for one the alignment paired

# Breaks the book does not keep, on purpose: (the first words after the break, the reason). The Rav read the whole
# book in round 7 (26/11/2026) and marked three of Word's new pages the book didn't keep (7.3, 7.7/7.8); these he
# didn't mark: the book's layout until he says otherwise (a question for him, ledger 7.15).
NOT_MARKED = "the book's layout: the Rav did not mark it in round 7 (ledger 7.15)"
KEPT_ON_PAGE: List[tuple] = [(w, NOT_MARKED + f" ({where})") for w, where in [
    ("אדם הראשון אחד מכל", "אישים: a sub-section"),
    ("מות המיתה יש בה", "אישים: after מוות ועניינו's introduction"),
    ("משה עומק התוכן", "אישים: a sub-section"),
    ("גוף הגוף הטבעי", "גוף האדם: the first entry"),
    ("אביר לב שמתקומם", "מדרגות אישיותיות: after its introduction"),
    ("איסור המאכלות וההנאות", "מצוות: a sub-section"),
    ("אליליות מבטאת שאיפה", "אליליות ודתות: the first entry"),
    ("ארץ המוריה הארץ", "מקומות וארצות: the first entry"),
    ("משכן המשכן ראשית", "משכן ומקדש: the first entry"),
    ("אחד קדושת החיים", "מספרים: after its introduction"),
    ("השגחה ההשגחה הצפיה", "השגחה: after its introduction"),
    ("אופנים האופנים כל", "מלאכים ושדים: the first entry"),
]]
# a one-letter word after the break: a letter's title (מונחי קבלה, שמות כינויים: \myletterslave goes on on its page)
LETTER_REASON = NOT_MARKED + " (a letter's title that goes on on its page, \\myletterslave)"

# New pages the Rav asked for where Word has no break: (the first words, why). 7.10: the entries of the appendices'
# first part after the list of their names (Word's section break there is "continuous"; Word's page happens to end).
RAV_NEW_PAGES = [
    ("אהבה ויראה שני ציורים", "the Rav's round 7, 7.10: \"זה צריך לרדת למטה ומכאן להתחיל עמוד בפני עצמו חדש\""),
]


@dataclass
class BTok:
    word: str
    para: int
    brk: Optional[str] = None   # the kind of break right before this word ("page", "section nextPage", ...)


def mark_breaks(document) -> dict:
    """Before hyperlinks.unwrap_document makes the page breaks line breaks: a MARK after each, in its run. Returns
    {paragraph index: kind} of the section breaks (the break is after that paragraph)."""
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


def docx_tokens(docx_path: str, percent: int) -> List[BTok]:
    """structure_oracle.docx_tokens's words (the same, so that they align alike), each with the break before it."""
    document = docx.Document(docx_path)
    sections = mark_breaks(document)
    hyperlinks.unwrap_document(document)
    paragraphs = document.paragraphs
    limit = (len(paragraphs) * percent) // 100 + 1
    out: List[BTok] = []
    pending = None
    for idx, p in enumerate(paragraphs[:limit + 1]):
        text = NIKUD.sub("", "".join(r.text for r in p.runs).replace("־", " "))
        for piece_no, piece in enumerate(text.split(MARK)):
            if piece_no:
                pending = pending or "page"
            for line in piece.split("\n"):
                words = WORD.findall(line)
                if not words and "◊" in line:
                    words = ["◊"]
                for w in words:
                    out.append(BTok(w, idx, pending))
                    pending = None
        if idx in sections:
            pending = pending or sections[idx]
    return out


def mark_rav_pages(dt: List[BTok]) -> List[str]:
    """Mark the Rav's new pages (RAV_NEW_PAGES) as breaks; returns the ones not found in the DOCX."""
    words = [t.word for t in dt]
    missing = []
    for start, _ in RAV_NEW_PAGES:
        want = start.split()
        at = next((k for k in range(len(words) - len(want)) if words[k:k + len(want)] == want), None)
        if at is None:
            missing.append(start)
        else:
            dt[at].brk = "the Rav's new page"
    return missing


def check(dt: List[BTok], pt, pairs) -> List[dict]:
    d2p = dict(pairs)
    found = []
    for k, t in enumerate(dt):
        if not t.brk:
            continue
        before = next((d2p[i] for i in range(k - 1, max(-1, k - REACH), -1) if i in d2p), None)
        after = next((d2p[i] for i in range(k, min(len(dt), k + REACH)) if i in d2p), None)
        words = " ".join(x.word for x in dt[k:k + 6])
        if before is None or after is None:
            continue   # the start or the end of the book, or text the PDF doesn't hold: nothing to compare
        pb, pa = pt[before].line.page, pt[after].line.page
        if pa > pb:
            continue
        reason = next((why for start, why in KEPT_ON_PAGE if words.startswith(start)), None)
        if reason is None and len(t.word) == 1:
            reason = LETTER_REASON
        found.append({"para": t.para, "kind": t.brk, "page": pa, "words": words,
                      "before": " ".join(x.word for x in dt[max(0, k - 5):k]), "accepted": reason})
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default="tex/milon.pdf")
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--all", action="store_true", help="list the accepted ones too")
    args = ap.parse_args(argv)
    dt = docx_tokens(os.path.join("input_dict", args.docx), args.percent)
    missing = mark_rav_pages(dt) if args.percent == 100 else []
    for m in missing:
        print(f"  NOT FOUND  the Rav's new page before '{m}': no such words in the DOCX (did he change them?)")
    _, pt = pdf_lines(args.pdf)
    pairs = align(dt, pt)
    found = check(dt, pt, pairs)
    bad = [f for f in found if not f["accepted"]] + missing
    for f in found:
        if f["accepted"] and not args.all:
            continue
        tag = f"accepted: {f['accepted']}" if f["accepted"] else "NOT KEPT"
        print(f"  {tag:10s} docx para {f['para']:<6} {f['kind']:18s} PDF page {f['page']:<4} "
              f"…{f['before']} | {f['words']}")
    nbreaks = sum(1 for t in dt if t.brk)
    print(f"{args.pdf}: {nbreaks} Word breaks before a word; {len(bad)} not kept, "
          f"{len(found) - len(bad)} accepted")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
