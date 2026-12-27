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

Word's pages come from its breaks (src/word_pages.py, the rules texer applies: page breaks, and section breaks but
"continuous"). The PDF's title page is found by its big text (a span over 11.5pt holding the title's letters); the
note page's words by their letters on the PDF page after it. The lines under a part's title by texer's rule, read
from debug.json. Exit 1 on any finding.
"""
import argparse
import collections
import os
import re
import sys
from typing import List

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
import parse  # noqa: E402,F401  (the parser's modules as it loads them)
import json  # noqa: E402
import pymupdf  # noqa: E402
import word_pages as wp_mod  # noqa: E402
from word_pages import LET, WPage  # noqa: E402

import pdfmodel  # noqa: E402
import pages as pages_mod  # noqa: E402
import volumes  # noqa: E402

# a part's title's first word (letters) → the printed number of its title page (contents_pages(); back_layout's
# contents lists, ledger 10.15)
contents = {}


def load_model(pdf_path: str):
    """pdfmodel's pages, one per PDF page (indexed with the PDF's), the pages from other DOCXs empty (the front:
    pages.Book.front_pages(), docs/plan-front-matter.md)."""
    skip = pages_mod.Book(pdf_path).front_pages()
    return [pdfmodel.Page(number=p.number) if p.number in skip else p for p in pdfmodel.load(pdf_path, front=True)]


def contents_pages(pdf_path: str, ppages) -> dict:
    """Every big title's first word → its page's printed number (the first page it opens)."""
    book = pages_mod.Book(pdf_path)
    model = load_model(pdf_path)
    out = {}
    for k, page in enumerate(model):
        for s in page.headings:
            if s.size > 11.5:
                words = [LET.sub("", w) for w in s.text.split() if LET.sub("", w)]
                if words:
                    for w in (words[0], words[-1][::-1]):       # either order
                        out.setdefault(w, book.number(k + 1)[1])
    return out

# Word's page after a title page that the book prints elsewhere, on purpose: (the title's first words, why). None
# since 27/11/2026: the rule (src/word_pages.py "back", WPage.is_back) holds for every title page; an introduction
# (running text: מספרים, השגחה) is not a back page by the rule, and a question for the Rav (ledger 7.15).
BACK_ACCEPTED: List[tuple] = []


def word_pages(docx_path: str) -> List[WPage]:
    document, sections, _ = wp_mod.read(docx_path)
    return wp_mod.word_pages(document, sections)


def pdf_pages(pdf_path: str):
    """Per PDF page: (letters of its big text, letters of its body text, letters of its running header)."""
    model = load_model(pdf_path)
    doc = pymupdf.open(pdf_path)
    out = []
    for page, pg in zip(model, doc):
        # (big type only: pdfmodel also puts a line across the gutter among the headings, as a back's indented line)
        big = "".join(LET.sub("", s.text) for s in page.headings if s.size > 11.5)
        body = "".join(LET.sub("", ln.text) for ln in page.lines) + \
            "".join(LET.sub("", s.text) for s in page.headings if s.size <= 11.5)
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


# our page's text area (milon.tex's geometry: paper 10.7in x 20.7cm, top 3.5cm, bottom 1.8cm, sides 2.3cm), pt
AREA_TOP, AREA_H = 3.5 * 72 / 2.54, 10.7 * 72 - (3.5 + 1.8) * 72 / 2.54
AREA_X1, AREA_W = (20.7 - 2.3) * 72 / 2.54, (20.7 - 4.6) * 72 / 2.54
TOP_TOL = 14.0          # a line of ours (Word's lines are 12pt, ours 14: the places are fractions of the area)
INDENT_TOL = 2 * 72 / 25.4


def back_layout(lines, page) -> List[str]:
    """A back page's lines where Word has them (word_pages.back_layouts; the Rav, 2/12/2026, ledger 8.20: "לעמד את זה
    בשליש האחרון של העמוד"; 8.22: "להסיט את כל זה יותר למרכז הרוחב של העמוד"): each line's top at Word's, as a
    fraction of the text area, within a line; its start (right) edge at Word's indent within 2mm (a centered line:
    centered)."""
    out = []
    spans = [s for b in page.get_text("dict")["blocks"] for ln in b.get("lines", ()) for s in ln["spans"]
             if LET.sub("", s["text"])]
    rows = []           # the page's lines: spans whose middles are within 3pt, right to left
    for s in sorted(spans, key=lambda s: (s["bbox"][1] + s["bbox"][3]) / 2):
        y = (s["bbox"][1] + s["bbox"][3]) / 2
        if rows and abs(rows[-1][0] - y) < 3:
            rows[-1][1].append(s)
        else:
            rows.append((y, [s]))

    def letters(row, rev):
        return "".join(LET.sub("", s["text"])[::-1 if rev else 1] for s in sorted(row, key=lambda s: -s["bbox"][0]))
    heading, first_listed = None, True
    for wl in lines:
        key = LET.sub("", "".join(wl.text.split()[:2]))[:10]
        row = next((r for _, r in rows if any(key in letters(r, rev) or key[::-1] in letters(r, rev)
                                              for rev in (False, True))), None)
        if row is None:
            out.append(f"back page {page.number + 1}: Word's line '{wl.text[:30]}' not found")
            continue
        top, right = min(s["bbox"][1] for s in row), max(s["bbox"][2] for s in row)
        left = min(s["bbox"][0] for s in row)
        # a line Word sets larger than the body at Word's size (the Rav, 3/12/2026, ledger 10.16: "התוכן:" 12pt)
        if wl.size > 11.5 and abs(max(s["size"] for s in row) - wl.size) > 0.5:
            out.append(f"back page {page.number + 1}: '{wl.text[:30]}' at {max(s['size'] for s in row):.1f}pt, "
                       f"Word's is {wl.size:g}pt")
        # a contents list under its heading ("...:" then "- <title>" lines; ledger 10.15: "ולקרב ל- התוכן:
        # (שהמרווח ביניהם יהיה כשורה שתיים) גם כאן שיצויינו מספרי העמודים"): two lines under the heading, each
        # line ending with its part's page number
        if heading is not None and wl.text.strip()[:1] in "-–":
            if first_listed and not 2 * 13 <= top - heading <= 2.5 * 14.4 + 2:
                out.append(f"back page {page.number + 1}: the contents list starts {top - heading:.0f}pt under its "
                           f"heading, not about two lines")
            first_listed = False
            want = contents.get(LET.sub("", wl.text.split()[1] if len(wl.text.split()) > 1 else ""))
            num = min(row, key=lambda s: s["bbox"][0])["text"].strip()
            if want is None or volumes.numeral(LET.sub("", num)) != want:
                out.append(f"back page {page.number + 1}: '{wl.text[:30]}' ends with {num!r}, its part's title page "
                           f"is {want}")
            continue
        heading = top if wl.text.strip().endswith(":") else None
        want_top = AREA_TOP + wl.top * AREA_H
        if abs(top - want_top) > TOP_TOL:
            out.append(f"back page {page.number + 1}: '{wl.text[:30]}' at {top:.0f}pt, Word's place is "
                       f"{want_top:.0f}pt ({wl.top:.2f} of the text area)")
        if wl.centered:
            mid = AREA_X1 - AREA_W / 2
            if abs((left + right) / 2 - mid) > INDENT_TOL:
                out.append(f"back page {page.number + 1}: '{wl.text[:30]}' not centered")
        elif abs(right - (AREA_X1 - wl.indent * AREA_W)) > INDENT_TOL:
            out.append(f"back page {page.number + 1}: '{wl.text[:30]}' starts at {right:.0f}pt, Word's indent puts "
                       f"it at {AREA_X1 - wl.indent * AREA_W:.0f}pt")
    return out


def column_headings(headings, pdf_path: str, ppages, head_lines=None) -> List[str]:
    """Word's two-column list (word_pages.column_headings; the Rav, 2/12/2026, ledger 8.23, 8.24): its heading above
    both columns, which start level under it (their first lines within 1pt), and the running header of the list's
    pages is the heading (without its colon) until the page where Word goes back to one column.
    headings: (text, pitch) from word_pages.column_lists. Where Word sets the list's lines at an exact pitch (the
    Rav's PDF of the list, round 15, ledger 15.5): on its first page every line above the columns and in them on
    that grid (each baseline a whole number of pitches under the one before, within 0.5pt), the columns level within
    0.5pt, and the lines above them more than the heading alone when Word's empty line comes after the legend.
    head_lines: word_pages.list_head_lines, each list's lines above its columns in Word (the heading and the legend):
    none of them is a column's line (until 27/12/2026 only the heading was set apart, and the legend, above both
    columns, read as the right column's first line)."""
    out = []
    model = load_model(pdf_path)
    for k_list, (text, pitch) in enumerate(headings):
        key = LET.sub("", text)
        n = next((k for k, (_, body, _) in enumerate(ppages) if key in body or key[::-1] in body), None)
        if n is None:
            out.append(f"list heading '{text}': not in the PDF")
            continue
        page = model[n]
        r, l = page.column("R"), page.column("L")
        keys = [LET.sub("", t) for t in (head_lines[k_list] if head_lines and k_list < len(head_lines) else [text])]
        heads = [ln for ln in page.lines
                 if any(kk and (kk in LET.sub("", ln.text) or kk[::-1] in LET.sub("", ln.text)) for kk in keys)]
        l = [ln for ln in l if ln not in heads]
        r = [ln for ln in r if ln not in heads]
        if r and l and abs(min(x.baseline for x in r) - min(x.baseline for x in l)) > (0.5 if pitch else 1):
            out.append(f"list heading '{text}' (PDF page {n + 1}): the columns start at "
                       f"{min(x.baseline for x in r):.0f}pt and {min(x.baseline for x in l):.0f}pt, not level")
        if pitch and r and l:
            top = min(x.baseline for x in l)    # the left column's first line: what is above it is above both
            above = sorted({round(x.baseline, 1) for x in page.lines if x.baseline < top - 1 and x.baseline > 70})
            for name, col in (("right", [x for x in r if x.baseline >= top - 0.5]), ("left", l)):
                ys = above + sorted(x.baseline for x in col)
                bad = [(a, b) for a, b in zip(ys, ys[1:])
                       if abs((b - a) / pitch - round((b - a) / pitch)) * pitch > 0.5 or b - a < pitch - 0.5]
                if bad:
                    a, b = bad[0]
                    out.append(f"list heading '{text}' (PDF page {n + 1}): {len(bad)} lines of the {name} column "
                               f"off Word's {pitch:g}pt grid (first: {a:.1f} to {b:.1f})")
            if len(above) < 2:
                out.append(f"list heading '{text}' (PDF page {n + 1}): {len(above)} line(s) above the columns; Word "
                           f"has its heading and the line under it there")
        # (the heading's own page: no running header and no rule, the number alone, as a part's heading page: the
        # Rav, round 13, 23/12/2026, ledger 13.7, "למחוק את הכותרת והקו")
        import pymupdf
        with pymupdf.open(pdf_path) as doc:
            rules = [d for d in doc[n].get_drawings() if d["rect"].y1 < 80 and d["rect"].width > 100
                     and d["rect"].height < 3]
        if has(ppages[n][2], text) or rules:
            out.append(f"list heading '{text}' (PDF page {n + 1}): a running header or a rule over it")
        nxt = next((m for m in range(n + 1, min(n + 3, len(ppages))) if ppages[m][1]), None)
        if nxt is not None and not has(ppages[nxt][2], text):
            out.append(f"list heading '{text}': the running header of PDF page {nxt + 1} is not the heading")
    return out


def check(wpages: List[WPage], ppages, layouts=None, doc=None):
    """(findings, accepted ones): lines to print. layouts: word_pages.back_layouts, checked on the PDF (doc)."""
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
        if k + 1 < len(wpages) and wpages[k + 1].is_back:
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
                # a contents line's page number (after its dot leader, ledger 10.15) is ours, not Word's
                lines_ = collections.defaultdict(list)
                for w in (doc[n + 1].get_text("words") if doc is not None else ()):
                    lines_[round(w[3])].append(w)        # (a row by its words' bottom: a far number is a line of its own)
                for ws in lines_.values():
                    # (its number: the line's leftmost word, a few letters, set apart from the title by a wide gap;
                    # a dot leader before it until round 12, ledger 12.14)
                    ws = sorted((w for w in ws if w[4].strip() != "."), key=lambda w: w[0])
                    if len(ws) > 1 and len(LET.sub("", ws[0][4])) <= 4 and ws[1][0] - ws[0][2] > 20:
                        have -= collections.Counter(LET.sub("", ws[0][4]))
                extra = sum((have - want).values())
                if extra > 0:
                    found.append(f"title page '{name}': its back (PDF page {n + 1 + 1}) holds more than Word's next "
                                 f"page ({extra} letters more)")
                if layouts and doc is not None and note.paras[0].index in layouts:
                    found += back_layout(layouts[note.paras[0].index], doc[n + 1])
    return found, accepted


def under_lines(debug_json: str) -> List[str]:
    """The lines under a part's title by texer's rule (LatexProcessor.under_title: the first paragraph after a
    part's title, short, no headword, an entry after it), read from the parse (debug.json)."""
    from texer import LatexProcessor
    out = []
    for page in json.load(open(debug_json, encoding="utf-8")):
        items = page["items"]
        for i in range(len(items)):
            if (i == 0 or items[i - 1][0] == "new_line" or "heading" in items[i - 1][0]) \
                    and items[i][0] != "new_line" and "heading" not in items[i][0] \
                    and LatexProcessor.under_title(None, items, i):
                line = []
                for t, x in items[i:]:
                    if t == "new_line" or "heading" in t:
                        break
                    line.append(x)
                out.append("".join(line).strip())
    return out


def under_title_lines(pdf_path: str, debug_json: str = "debug.json") -> List[str]:
    """Every line under a part's title (7.14, "ליקט את רובם...": "לעמד שורה זו מתחת לשורה הקודמת במרכז, להתחיל
    את העמודות בשתי שורות למטה מזה"): printed centered across the page, and the next text at least two lines below
    it."""
    found = []
    doc = pymupdf.open(pdf_path)
    for written in under_lines(debug_json):
        want = LET.sub("", written)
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
            found.append(f"under a part title: '{written[:40]}' is not in the PDF")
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


INTRO_HEAD = "הגדרות מבוא"


def moto_titles() -> set:
    """The motto sections' long names (sections_info.csv Moto?): their first page is the motto's (texer)."""
    import csv
    with open("sections_info.csv", encoding="utf-8-sig", newline="") as f:
        return {LET.sub("", r[0]) for r in csv.reader(f) if len(r) > 2 and r[2].strip().lower() == "yes"}


def intro_pages(intros, pdf_path: str, ppages) -> List[str]:
    """Every introduction (word_pages.introductions) as the Rav asked, 2/12/2026 (ledger 8.7, 8.8, 8.13, 8.15, 8.16):
    the entries after it open a new page; a short one (Intro.short) is alone on its title page's back, a clean page
    (no running header, no page number, no header rule, and no tab: 3/12/2026, 9.9) in one column in the page's
    middle (Intro.one_column, 9.8) or else in two columns, the right one longer by two lines at most; a longer
    one runs under the header "<title>, הגדרות מבוא" (intro_headers checks the header after it)."""
    found = []
    model = load_model(pdf_path)
    doc = pymupdf.open(pdf_path)
    motos = moto_titles()
    for it in intros:
        if LET.sub("", it.title) in motos:
            continue
        name = re.sub(r"\s+", " ", it.title)
        n = next((k for k, (big, _, _) in enumerate(ppages) if has(big, it.title.split()[0]) and has(big, it.title)
                  ), None)
        if n is None:
            found.append(f"introduction of '{name}': its title page is not found")
            continue
        # the entries after it: the first page whose right column opens with their first words (each word by
        # itself: a PDF line's words come in either order)
        words = [LET.sub("", w) for w in it.after.split() if LET.sub("", w)][:3]

        def opens(k):
            top = LET.sub("", " ".join(ln.text for ln in sorted(model[k].column("R"), key=lambda ln: ln.baseline)[:2]))
            return all(has(top, w) for w in words)
        m = next((k for k in range(n + 1, min(n + 80, len(ppages))) if opens(k)), None)
        if m is None:
            found.append(f"introduction of '{name}': the entries after it do not open a page (no page within 80 "
                         f"of its title page opens with '{' '.join(words)}')")
            continue
        if not it.short:
            continue
        if m != n + 2:
            found.append(f"introduction of '{name}' (short): {m - n - 1} pages between its title page (PDF page "
                         f"{n + 1}) and the entries, not one (its back)")
            continue
        back, pg = model[n + 1], doc[n + 1]
        want = collections.Counter(LET.sub("", " ".join(p.text for p in it.paras)))
        if want - collections.Counter(ppages[n + 1][1]):
            found.append(f"introduction of '{name}' (short): not on its title page's back (PDF page {n + 2})")
        above = [s for b in pg.get_text("dict")["blocks"] for ln in b.get("lines", []) for s in ln["spans"]
                 if s["bbox"][3] < pdfmodel.HEADER_RULE_Y and s["text"].strip()
                 and pdfmodel.COL_X0["L"] - 5 < s["bbox"][0] and s["bbox"][2] < pdfmodel.COL_X1["R"] + 5]
        if above:
            found.append(f"introduction of '{name}' (short, PDF page {n + 2}): a running header or a page number "
                         f"({above[0]['text'].strip()[:20]!r})")
        rule = [d for d in pg.get_drawings() if abs(d["rect"].y0 - d["rect"].y1) < 2
                and d["rect"].y1 < pdfmodel.HEADER_RULE_Y + 3 and d["rect"].width > 200]
        if rule:
            found.append(f"introduction of '{name}' (short, PDF page {n + 2}): a header rule")
        # no tab (the Rav, 3/12/2026, ledger 9.9: "למחוק לשונית כאן"): the tab's name is white text (qa/thumbs.py)
        white = [s for b in pg.get_text("dict")["blocks"] for ln in b.get("lines", []) for s in ln["spans"]
                 if s["color"] == 0xFFFFFF and s["text"].strip()]
        if white:
            found.append(f"introduction of '{name}' (short, PDF page {n + 2}): a tab ('{white[0]['text'].strip()}')")
        if it.one_column:
            found += one_column(name, n + 2, pg)
            continue
        # (the right column the longer by at most two lines: milonpage's balancing keeps a two-line paragraph whole,
        # as on the body's pages, rules.py column_balance)
        found += two_columns_top(name, n + 2, back)
        r, l = sorted(back.column("R"), key=lambda ln: ln.baseline), back.column("L")
        if r and is_heading_line(r[0].text):
            r = r[1:]                   # its heading line, above the columns (ledger 10.13)
        if not l or not 0 <= len(r) - len(l) <= 2:
            found.append(f"introduction of '{name}' (short, PDF page {n + 2}): not two balanced columns "
                         f"({len(r)} and {len(l)} lines)")
    return found


COLUMN_W = (AREA_W - 18) / 2   # the body's column: (the text width less milon.tex's \columnsep, 1.5pc) / 2


def one_column(name: str, number: int, pg) -> List[str]:
    """A short introduction in one column in the page's middle (word_pages.Intro.one_column; the Rav, 3/12/2026,
    ledger 9.8: "לעמד במרכז העמוד בעמודה אחת"): every text line within one column's width of the text area's
    centre line, the block's middle within 2pt of it across, and its white above and below within two lines."""
    out = []
    spans = [s for b in pg.get_text("dict")["blocks"] for ln in b.get("lines", []) for s in ln["spans"]
             if LET.sub("", s["text"]) and s["color"] != 0xFFFFFF]
    if not spans:
        return [f"introduction of '{name}' (short, PDF page {number}): no text"]
    x0, x1 = min(s["bbox"][0] for s in spans), max(s["bbox"][2] for s in spans)
    y0, y1 = min(s["bbox"][1] for s in spans), max(s["bbox"][3] for s in spans)
    mid = AREA_X1 - AREA_W / 2
    if x1 - x0 > COLUMN_W + 1:
        out.append(f"introduction of '{name}' (short, PDF page {number}): {x1 - x0:.0f}pt wide, not one column "
                   f"({COLUMN_W:.0f}pt)")
    if abs((x0 + x1) / 2 - mid) > 2:
        out.append(f"introduction of '{name}' (short, PDF page {number}): its block's middle at {(x0 + x1) / 2:.0f}pt, "
                   f"the page's at {mid:.0f}pt")
    # down (the Rav, 3/12/2026, ledger 10.12: "צריך להגביה שהשורה התחתונה תהיה כשתי שורות מעל חצי העמוד", and on
    # two more, 3-4 lines above it and at it): its first line INTRO_SKIP body lines below the body's first line, or,
    # when taller, its last line at the page's middle; never below the middle
    middle = pg.rect.height / 2
    want = FIRST_LINE_TOP + INTRO_SKIP * PITCH
    if y1 > middle + 3:
        out.append(f"introduction of '{name}' (short, PDF page {number}): its last line ends at {y1:.0f}pt, below the "
                   f"page's middle ({middle:.0f}pt)")
    elif want + (y1 - y0) > middle + 3:
        if y1 < middle - 3:
            out.append(f"introduction of '{name}' (short, PDF page {number}): a tall block ends at {y1:.0f}pt, not at the "
                       f"page's middle ({middle:.0f}pt)")
    elif abs(y0 - want) > 3:
        out.append(f"introduction of '{name}' (short, PDF page {number}): its first line at {y0:.0f}pt, not "
                   f"{INTRO_SKIP} lines below the body's first line ({want:.0f}pt)")
    return out


FIRST_LINE_TOP = 102.9   # pt: the top of a body page's first line (its tallest glyph), milon.tex's geometry
PITCH = 14.4             # pt: the body's line pitch
INTRO_SKIP = 8           # milon.tex's \milonintroskip, in body lines


def is_heading_line(text: str) -> bool:
    """An introduction's heading line ("הגדרות מבוא:"; the PDF may give its colon first): a colon at an end, at most
    4 words."""
    t = text.strip()
    return (t.endswith(":") or t.startswith(":")) and len(t.split()) <= 4


def two_columns_top(name: str, number: int, back) -> List[str]:
    """A two-column introduction at the page's top, both columns opening level: an opening heading line (ending in
    ":") above them (the Rav, 3/12/2026, ledger 10.13: "להגביה לראש העמוד להנמיך את העמודה השמאלית שתתחיל בגובה
    השורה של אישיות - מימין")."""
    out = []
    r = sorted(back.column("R"), key=lambda ln: ln.baseline)
    l = sorted(back.column("L"), key=lambda ln: ln.baseline)
    if not r or not l:
        return out
    top = min(r[0].baseline, l[0].baseline)
    first = FIRST_LINE_TOP + PITCH * 0.75        # a body page's first baseline, about
    if top > first + PITCH:
        out.append(f"introduction of '{name}' (two columns, PDF page {number}): its first line at {top:.0f}pt (baseline), "
                   f"not at the page's top (~{first:.0f}pt)")
    if is_heading_line(r[0].text) and len(r) > 1:
        r = r[1:]
    if abs(r[0].baseline - l[0].baseline) > 2:
        out.append(f"introduction of '{name}' (two columns, PDF page {number}): the columns open at "
                   f"{r[0].baseline:.0f}pt and {l[0].baseline:.0f}pt, not level")
    return out


def motto_pages(pdf_path: str, ppages) -> List[str]:
    """A motto page (the page after a motto chapter's title page, sections_info.csv Moto?): two body lines lower than
    before 3/12/2026 (its first line at FIRST_LINE_TOP + 0.2cm + 2 lines and more) and its lines 1.15 apart (the Rav,
    ledger 10.14: "להנמיך בשתי שורות ולהגדיל קצת את הרווח בין השורות")."""
    out = []
    doc = pymupdf.open(pdf_path)
    for title in moto_titles():
        n = next((k for k, (big, _, _) in enumerate(ppages) if has(big, title)), None)
        if n is None or n + 1 >= doc.page_count:
            continue
        lines = sorted({round(ln["bbox"][1], 1) for b in doc[n + 1].get_text("dict")["blocks"]
                        for ln in b.get("lines", []) if LET.sub("", "".join(s["text"] for s in ln["spans"]))})
        if not lines:
            out.append(f"motto of '{title}' (PDF page {n + 2}): no text")
            continue
        if lines[0] < 149:
            out.append(f"motto of '{title}' (PDF page {n + 2}): its first line at {lines[0]:.0f}pt, not two lines "
                       f"lower than before (149pt)")
        pitch = [b - a for a, b in zip(lines, lines[1:])]
        if pitch and not 16 <= min(pitch) <= 17.5:
            out.append(f"motto of '{title}' (PDF page {n + 2}): its lines {min(pitch):.1f}pt apart, not 16-17.5pt")
    return out


def intro_headers(ppages) -> List[str]:
    """The running header "<chapter>, הגדרות מבוא" (milon.tex \\myintrochapter) is the introduction's: the entries
    after it carry the section's name alone (texer.handle_intro). Each run of pages with that header must be followed,
    before the next title page, by a page of body text whose header has no "הגדרות מבוא". Until 27/11/2026 the whole
    of מונחי קבלה ונסתר (80 pages) carried it: the header was set inside the columns, and the letter heading right after
    it (\\myletterslave) closed them, which undid it."""
    found = []

    def intro(head):   # word by word: a header's spans come in either order
        return all(has(head, w) for w in INTRO_HEAD.split())

    n = 0
    while n < len(ppages):
        if not intro(ppages[n][2]):
            n += 1
            continue
        start = n
        while n < len(ppages) and intro(ppages[n][2]):
            n += 1
        last = n - 1
        nxt = next((m for m in range(last + 1, len(ppages)) if ppages[m][1] and ppages[m][2]), None)
        title = next((m for m in range(last + 1, len(ppages)) if len(ppages[m][0]) > 3), None)
        if nxt is None or intro(ppages[nxt][2]) or (title is not None and title < nxt):
            found.append(f"PDF pages {start + 1}-{last + 1}: the introduction's running header ('{INTRO_HEAD}') "
                         f"goes on to the end of the section ({last - start + 1} pages)")
        else:
            # the header after it is the section's full title, the words before "הגדרות מבוא" (the Rav, 2/12/2026,
            # ledger 8.9: "צ"ל: מונחי קבלה ונסתר", where it printed the tab's short name "קבלה")
            # (headers are letters only, their spans in either order: compared as letter counts)
            title = collections.Counter(ppages[start][2]) - collections.Counter(LET.sub("", INTRO_HEAD))
            if collections.Counter(ppages[nxt][2]) != title:
                found.append(f"PDF page {nxt + 1}: the header after the introduction is not the section's title "
                             f"(the introduction's header less '{INTRO_HEAD}')")
        n = last + 1
    return found


def heading_headers(ppages) -> List[str]:
    """No running header naming a heading printed on its own page (the Rav, round 11, 7/12/2026, ledger 11.12, on the
    appendices' parts: "אין צורך בכותרת הזו כאן וכמו כן כל הכותרות שבראש העמוד נמצאת הכותרת הראשית בעצמה. - למחוק את
    הכיתוב מעל הקו בראש העמוד"): a page whose header's letters are its big type's (a heading, >11.5pt) fails. The page
    number and the rule stay. (A letter's opening page has no header text, only its tab and number.)"""
    found = []
    for n, (big, _, head) in enumerate(ppages):
        if head and len(head) > 2 and (head in big or head[::-1] in big):
            found.append(f"PDF page {n + 1}: its running header names the heading printed on it")
    return found


def heading_rules(doc, aux_path: str) -> List[str]:
    """No header rule either on a page that prints a part's or sub-section's heading (the Rav, round 12, 23/12/2026,
    ledger 12.1, on file 11's notice: "למחוק גם את הקו ולהשאיר רק את מספר העמוד (וכן בשאר המקומות שבהם עמוד שבו מודפסת
    כותרת חלק בנספחות)"): every page milon.aux lists for \\milonnohead carries no horizontal line above the text area
    (until then 11.12 took the header's text away and left the rule)."""
    import os
    import re
    if not os.path.exists(aux_path):
        return []
    with open(aux_path, encoding="utf-8", errors="replace") as f:
        pages = sorted({int(n) for n in re.findall(r"\\milonnohead\{(\d+)\}", f.read())})
    found = []
    for n in pages:
        if n > len(doc):
            continue
        rules = [d for d in doc[n - 1].get_drawings() if d["rect"].y1 < 80 and d["rect"].width > 100
                 and d["rect"].height < 3]
        if rules:
            found.append(f"PDF page {n}: a header rule over a part's or sub-section's heading")
    if not pages:
        found.append("milon.aux lists no page for \\milonnohead: the heading pages can't be checked")
    return found


def leader_margins(doc) -> List[str]:
    """A contents list (lines with a dot leader) ends as far from the text's left edge as it starts from the right
    (the Rav, round 11, 7/12/2026, ledger 11.11, on the appendices' contents: "השוליים השמאליים שיהיו ברוחב השוליים
    הימניים"; our text area is centred, so the page's margins are then equal too): on every page, its leader lines'
    rightmost start and leftmost end, within 2mm."""
    found = []
    x0_area = AREA_X1 - AREA_W
    for n, page in enumerate(doc):
        rows = [ln["bbox"] for b in page.get_text("dict")["blocks"] for ln in b.get("lines", ())
                if "....." in "".join(s["text"] for s in ln["spans"]).replace(" ", "")]
        if len(rows) < 2:
            continue
        right, left = AREA_X1 - max(r[2] for r in rows), min(r[0] for r in rows) - x0_area
        if abs(right - left) > INDENT_TOL:
            found.append(f"PDF page {n + 1}: a contents list {right:.0f}pt from the text's right edge, {left:.0f}pt "
                         f"from its left")
    return found


def end_aligned(lines, doc) -> List[str]:
    """Every line of a paragraph Word aligns to its end (word_pages.end_lines) prints flush left in its column (the
    Rav, round 11, 7/12/2026, ledger 11.13: "להזיח לצד השמאלי"): its PDF line's left edge as far left as its block's
    (the other lines of its column, or of a block across both, as a motto's) within 2mm. Body type only (11pt and
    less: a title page's lines are bigger). A line not found in the PDF fails too."""
    found = []
    want = {LET.sub("", t) for t in lines if LET.sub("", t)}
    seen = set()

    def block(bb):          # the line's column, or "wide" for a line across the gutter
        return "L" if bb[2] < pdfmodel.COL_X1["L"] + 5 else "R" if bb[0] > pdfmodel.COL_X0["R"] - 5 else "wide"
    for n, page in enumerate(doc):
        rows = [(LET.sub("", "".join(s["text"] for s in ln["spans"])), ln["bbox"],
                 max(s["size"] for s in ln["spans"]))
                for b in page.get_text("dict")["blocks"] for ln in b.get("lines", ()) if ln["spans"]]
        for t, bb, size in rows:
            key = t if t in want else t[::-1] if t[::-1] in want else None
            if key is None or size > 11.5:
                continue
            seen.add(key)
            others = [o[1][0] for o in rows if o[0] and o[2] <= 11.5 and block(o[1]) == block(bb)
                      and o[1][1] > pdfmodel.HEADER_RULE_Y and o[1][0] > pdfmodel.COL_X0["L"] - 5]   # (not a tab)
            if bb[0] > min(others) + INDENT_TOL:
                found.append(f"PDF page {n + 1}: '{key[:20]}' (Word aligns it to its end) starts at {bb[0]:.0f}pt, "
                             f"its block at {min(others):.0f}pt")
    found += [f"'{k[:20]}' (Word aligns it to its end): not found in the PDF" for k in want - seen]
    return found


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default="tex/milon.pdf")
    ap.add_argument("--all", action="store_true", help="list the accepted ones too")
    args = ap.parse_args(argv)
    document, sections, _ = wp_mod.read(os.path.join("input_dict", args.docx))
    wpages = wp_mod.word_pages(document, sections)
    ppages = pdf_pages(args.pdf)
    contents.update(contents_pages(args.pdf, ppages))
    found, accepted = check(wpages, ppages, wp_mod.back_layouts(document, sections, wpages), pymupdf.open(args.pdf))
    found += under_title_lines(args.pdf)
    found += intro_headers(ppages)
    found += intro_pages(wp_mod.introductions(wpages), args.pdf, ppages)
    found += column_headings(wp_mod.column_lists(document), args.pdf, ppages, wp_mod.list_head_lines(document))
    found += motto_pages(args.pdf, ppages)
    found += heading_headers(ppages)
    found += heading_rules(pymupdf.open(args.pdf), os.path.splitext(args.pdf)[0] + ".aux")
    found += leader_margins(pymupdf.open(args.pdf))
    found += end_aligned(wp_mod.end_lines(document), pymupdf.open(args.pdf))
    for f in accepted if args.all else []:
        print("  " + f)
    for f in found:
        print("  " + f)
    titles = sum(1 for p in wpages if p.is_title)
    notes = sum(1 for k, p in enumerate(wpages[1:], 1) if p.is_back and wpages[k - 1].is_title)
    print(f"{args.pdf}: {titles} Word title pages, {notes} with a page of notes after them; {len(found)} findings"
          f" ({len(accepted)} accepted)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
