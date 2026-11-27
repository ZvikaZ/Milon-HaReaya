"""Word's new pages kept in the book: the text after a Word page break (w:br w:type="page"), a section break that
starts a new page (w:sectPr in a paragraph, of any type but "continuous"), or a change of the number of columns
(src/word_pages.py's "newpage" rule) opens a page in our PDF.

    uv run python qa/page_breaks.py [--docx NAME] [--pdf tex/milon.pdf] [--percent N] [--all]

The Rav's round 7 (26/11/2026, `review/rav-ledger.md` 7.3, 7.7, 7.8, 7.10): the line "רוב ערכי מדור זה נלקטו ..."
alone on the back of the title page of בעלי חיים, the appendices' contents on a page of their own, the title of
their first part on a page of its own, its entries on a new page after the list of their names (set in two columns
in Word). In each Word starts a new page (or changes its columns) and the book went on on the same page.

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
from word_pages import HEADING_SIZE, MARK, read, word_pages  # noqa: E402

from structure_oracle import pdf_lines  # noqa: E402
from word_oracle import NIKUD, WORD, align  # noqa: E402

REACH = 60      # how many words to look past a break for one the alignment paired

# Breaks the book does not keep, on purpose: (the first words after the break, the reason). The Rav read the whole
# book in round 7 (26/11/2026) and marked three of Word's new pages the book didn't keep (7.3, 7.7/7.8); these he
# didn't mark: the book's layout until he says otherwise (a question for him, ledger 7.15).
NOT_MARKED = "the book's layout: the Rav did not mark it in round 7 (ledger 7.15)"
# Of three kinds, one question each to the Rav (is the rule "keep every Word page break"?): the first entries after
# an introduction (as \myintrochapter already does for the sections sections_info.csv marks Intro), a sub-section's
# title, a letter of a section whose letters go on on their page (LETTER_REASON). Until 27/11/2026 the list held 7
# more: they were this check's error (a title's words paired with the same words in the body).
KEPT_ON_PAGE: List[tuple] = [(w, NOT_MARKED + f" ({where})") for w, where in [
    ("מות המיתה יש בה", "after an introduction: מוות ועניינו's"),
    ("אביר לב שמתקומם", "after an introduction: מדרגות אישיותיות'"),
    ("ארץ המוריה הארץ", "after an introduction: מקומות וארצות'"),
    ("אופנים האופנים כל", "after an introduction: מלאכים ושדים'"),
    ("אחד קדושת החיים", "after an introduction: מספרים' (alone after the title page in Word: word_pages.is_back)"),
    ("השגחה ההשגחה הצפיה", "after an introduction: השגחה's (alone after the title page in Word: word_pages.is_back)"),
    ("איסור המאכלות וההנאות", "a sub-section's title: מצוות"),
]]
# a one-letter word after the break: a letter's title (מונחי קבלה, שמות כינויים: \myletterslave goes on on its page)
LETTER_REASON = NOT_MARKED + " (a letter's title that goes on on its page, \\myletterslave)"


@dataclass
class BTok:
    word: str
    para: int
    brk: Optional[str] = None   # the kind of break right before this word ("page", "section nextPage", ...)


def docx_tokens(docx_path: str, percent: int):
    """(structure_oracle.docx_tokens's words (the same, so that they align alike), each with the break before it;
    the paragraphs Word sets as headings, 13pt or more: they don't print in the columns)."""
    document, sections, changes = read(docx_path)
    heads = {p.index for pg in word_pages(document, sections) for p in pg.paras if p.size >= HEADING_SIZE}
    # a change of the number of columns (the Rav's round 7, 7.10: "זה צריך לרדת למטה ומכאן להתחיל עמוד בפני עצמו
    # חדש", of the entries after the list of their names, set in two columns in Word)
    sections = {**sections, **{i: "columns change" for i in changes}}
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
    return out, heads


def check(dt: List[BTok], pt, pairs, heads=frozenset()) -> List[dict]:
    # (a heading's words are not compared: the alignment may pair them with the same words in the body, "גוף האדם"
    # with the entry "גוף" after its title page; until 27/11/2026 that read as a break not kept)
    d2p = {i: j for i, j in pairs if dt[i].para not in heads}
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
    dt, heads = docx_tokens(os.path.join("input_dict", args.docx), args.percent)
    _, pt = pdf_lines(args.pdf)
    pairs = align(dt, pt)
    found = check(dt, pt, pairs, heads)
    bad = [f for f in found if not f["accepted"]]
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
