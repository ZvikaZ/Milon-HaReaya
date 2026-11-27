"""Word's title pages kept in the book: a Word page that holds only headings (a chapter's or a part's title, with its
subtitle) prints on one PDF page with no body text, and the short page of notes Word puts right after a title page
(no headword on it) prints alone on the PDF page right after it, the title page's back. The running header of the
pages after a chapter's title page carries the chapter's name, not its subtitle.

    uv run python qa/title_pages.py [--docx NAME] [--pdf tex/milon.pdf]

The Rav's round 7 (26/11/2026, `review/rav-ledger.md`): 7.3 "רוב ערכי מדור זה נלקטו ..." is on the back of the
title page of בעלי חיים in Word ("בעמוד הבא נשמטה השורה המצוייה בוורד"); 7.4 the subtitle "עניינם, ונמשליהם" is
under the title on Word's title page ("צריך לעבור לעמוד שנא מתחת לכותרת הראשית"); 7.5 the running header ("צ"ל:
בעלי חיים"); 7.14 a part title's line (layout_requests.csv "under") centered under it, the columns two lines lower;
7.7 the appendices' contents on a page of their own, the back of the נספחות page ("להעלות אותו לעמוד
הקודם"); 7.8 the title "מחקרים, באורים והשוואות..." alone on its page ("כמו בפתיחת המדורים האחרים").

Word's pages come from its breaks (qa/page_breaks.py: page breaks, and section breaks but "continuous"). The PDF's
title page is found by its big text (a span over 11.5pt holding the title's letters); the note page's words by their
letters on the PDF page after it. Exit 1 on any finding.
"""
import argparse
import collections
import os
import re
import sys
from dataclasses import dataclass, field
from typing import List

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
import parse  # noqa: E402,F401  (the parser's modules as it loads them)
import docx  # noqa: E402
import pymupdf  # noqa: E402
import hyperlinks  # noqa: E402
from format_classifier import StyleResolver  # noqa: E402

import pdfmodel  # noqa: E402
from page_breaks import MARK, mark_breaks  # noqa: E402

LET = re.compile(r"[^א-ת]")
TITLE_SIZE = 20     # Word: a chapter's title 26pt, a part's 22-30pt (a letter's title, one letter, is left out)
HEADING_SIZE = 13   # Word: a subtitle 16-18pt; the body 7-12pt
NOTE_WORDS = 150    # a page of notes, not of entries

# Word's page after a title page that the book prints atop the first body page, on purpose: (the title's first
# words, why). An introduction alone on its page in Word; the Rav read the whole book (round 7) and marked only the
# line under בעלי חיים: a question for him (ledger 7.15).
BACK_ACCEPTED = [
    ("מספרים", "an introduction, printed atop the body; the Rav did not mark it in round 7 (ledger 7.15)"),
    ("השגחה", "an introduction, printed atop the body; the Rav did not mark it in round 7 (ledger 7.15)"),
]


@dataclass
class WPara:
    text: str
    size: float          # its biggest lettered run
    headword: bool       # opens with an 11pt bold run (an entry's headword)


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


def word_pages(docx_path: str) -> List[WPage]:
    document = docx.Document(docx_path)
    sections = mark_breaks(document)
    hyperlinks.unwrap_document(document)
    res = StyleResolver(document)
    pages = [WPage()]
    for idx, p in enumerate(document.paragraphs):
        pieces = [[]]                      # the runs' (text, size, bold) before and after each page break
        for r in p.runs:
            _, size, bold = res.format(r, p)
            parts = r.text.split(MARK)
            for k, part in enumerate(parts):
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
                                             lettered[0][2] and abs(lettered[0][1] - 11) < 0.6))
        if idx in sections:
            pages.append(WPage())
    return [pg for pg in pages if pg.paras]


def pdf_pages(pdf_path: str):
    """Per PDF page: (letters of its big text, letters of its body text, letters of its running header)."""
    model = pdfmodel.load(pdf_path)
    doc = pymupdf.open(pdf_path)
    out = []
    for page, pg in zip(model, doc):
        big = "".join(LET.sub("", s.text) for s in page.headings)
        body = "".join(LET.sub("", ln.text) for ln in page.lines)
        head = ""
        for b in pg.get_text("dict")["blocks"]:
            for ln in b.get("lines", []):
                for s in ln["spans"]:
                    x0, y0, x1, y1 = s["bbox"]
                    letters = LET.sub("", s["text"])
                    # (the page number: a few letters at the header's outer edge)
                    if y1 < pdfmodel.HEADER_RULE_Y and pdfmodel.COL_X0["L"] - 5 < x0 and x1 < pdfmodel.COL_X1["R"] + 5 \
                            and not (len(letters) <= 4 and (x0 > 450 or x1 < 140)):
                        head += letters
        out.append((big, body, head))
    return out


def has(hay: str, text: str) -> bool:
    w = LET.sub("", text)
    return bool(w) and (w in hay or w[::-1] in hay)


def check(wpages: List[WPage], ppages):
    """(findings, accepted ones): lines to print."""
    found, accepted = [], []
    for k, wp in enumerate(wpages):
        if not wp.is_title:
            continue
        title = max(wp.paras, key=lambda p: p.size)
        name = re.sub(r"\s+", " ", title.text)
        where = [n for n, (big, _, _) in enumerate(ppages) if has(big, title.text)]
        if not where:
            found.append(f"title page '{name}': no PDF page prints the title in big type")
            continue
        n = where[0]
        big, body, _ = ppages[n]
        for p in wp.paras:
            if not has(big, p.text):
                found.append(f"title page '{name}' (PDF page {n + 1}): '{p.text}' is not on it")
        if body:
            found.append(f"title page '{name}' (PDF page {n + 1}): body text on it ({body[:30][::-1]}…)")
        subs = [p for p in wp.paras if p is not title and p.size < title.size]
        # the running header of the first page with body text after the title page (and its back)
        nxt = next((m for m in range(n + 1, min(n + 4, len(ppages))) if ppages[m][1] and ppages[m][2]), None)
        if subs and nxt is not None and not has(ppages[nxt][2], title.text):
            found.append(f"title page '{name}': the running header after it (PDF page {nxt + 1}) is not the title")
        if k + 1 < len(wpages) and wpages[k + 1].is_note:
            note = wpages[k + 1]
            if n + 1 >= len(ppages):
                found.append(f"title page '{name}': its back page is missing")
                continue
            big2, body2, _ = ppages[n + 1]
            # by letter counts: a centered block (the motto) is cut by pdfmodel's columns, out of order
            want = collections.Counter(LET.sub("", note.text))
            have = collections.Counter(body2 + big2)
            if want - have:
                why = next((r for t, r in BACK_ACCEPTED if name.startswith(t)), None)
                msg = (f"title page '{name}': its back (PDF page {n + 1 + 1}) does not hold Word's next page "
                       f"('{note.paras[0].text[:40]}'…)")
                if why:
                    accepted.append(msg + f" [accepted: {why}]")
                else:
                    found.append(msg)
            else:
                extra = sum((have - want).values())
                if extra > 0:
                    found.append(f"title page '{name}': its back (PDF page {n + 1 + 1}) holds more than Word's next "
                                 f"page ({extra} letters more)")
    return found, accepted


def under_title_lines(pdf_path: str) -> List[str]:
    """layout_requests.csv's "under" lines (7.14, "ליקט את רובם...": "לעמד שורה זו מתחת לשורה הקודמת במרכז,
    להתחיל את העמודות בשתי שורות למטה מזה"): printed centered across the page, and the next text at least two
    lines below it."""
    import layout_requests
    found = []
    doc = pymupdf.open(pdf_path)
    for key, action, written in layout_requests.LayoutRequests().rows:
        if action != "under":
            continue
        want = LET.sub("", key)
        hit = None
        for pg in doc:
            for b in pg.get_text("dict")["blocks"]:
                for ln in b.get("lines", []):
                    t = LET.sub("", "".join(s["text"] for s in ln["spans"]))
                    if t and (t.startswith(want) or t[::-1].startswith(want) or want in t or want[::-1] in t):
                        hit = (pg, ln)
                        break
                if hit:
                    break
            if hit:
                break
        if not hit:
            found.append(f"under a part title: '{written}' is not in the PDF")
            continue
        pg, ln = hit
        x0, y0, x1, y1 = ln["bbox"]
        mid, page_mid = (x0 + x1) / 2, (pdfmodel.COL_X0["L"] + pdfmodel.COL_X1["R"]) / 2
        if abs(mid - page_mid) > 6:
            found.append(f"under a part title (PDF page {pg.number + 1}): '{written}' is {mid - page_mid:+.0f}pt off "
                         f"the page's center")
        below = [s["origin"][1] for b in pg.get_text("dict")["blocks"] for l2 in b.get("lines", [])
                 for s in l2["spans"] if s["bbox"][1] > y1 and s["size"] < 11.5 and LET.sub("", s["text"])
                 and pdfmodel.COL_X0["L"] - 5 < s["bbox"][0] and s["bbox"][2] < pdfmodel.COL_X1["R"] + 5]
        base = ln["spans"][0]["origin"][1]
        if below and min(below) - base < 3 * pdfmodel.LEADING - 4:
            found.append(f"under a part title (PDF page {pg.number + 1}): the columns start "
                         f"{min(below) - base:.0f}pt below '{written}', less than two lines")
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default="tex/milon.pdf")
    ap.add_argument("--all", action="store_true", help="list the accepted ones too")
    args = ap.parse_args(argv)
    wpages = word_pages(os.path.join("input_dict", args.docx))
    ppages = pdf_pages(args.pdf)
    found, accepted = check(wpages, ppages)
    found += under_title_lines(args.pdf)
    for f in accepted if args.all else []:
        print("  " + f)
    for f in found:
        print("  " + f)
    titles = sum(1 for p in wpages if p.is_title)
    notes = sum(1 for k, p in enumerate(wpages[1:], 1) if p.is_note and wpages[k - 1].is_title)
    print(f"{args.pdf}: {titles} Word title pages, {notes} with a page of notes after them; {len(found)} findings"
          f" ({len(accepted)} accepted)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
