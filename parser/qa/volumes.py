"""The book in two volumes (the Rav's answer 29, 26/11/2026; docs/plan-two-volumes.md).

    uv run python qa/volumes.py [tex/milon.pdf]

texer cuts milon.pdf at volume 2's first page (milon.aux's \\milonvolumepage) into milon-1.pdf and milon-2.pdf.
Checks:
- the two files together are every page of milon.pdf once, in order (each page's text the same), and volume 1 holds
  מפתח הערכים (Word's PDF, index_pdf.py) after its opening pages: each index page's text, at the book's page size,
  no tab, a blank page after an odd count (3/12/2026, ledger 9.5, 9.6);
- volume 2 opens as the old print (2/12/2026, ledger 8.1, 8.2): its title page and its contents (the words of
  input_dict/שער לכרך ב.docx), each followed by a blank page, then פסוקים's title page and its motto: six pages with
  no number and no tab; each contents line shows the number of its section's title page;
- volume 2's first numbered page is ז, on the left-hand side;
- the tabs are one height in both volumes, the edge shared by the whole book's slots (2/12/2026, ledger 8.3): each
  volume's first tab in the top slot (volume 2's tabs start again at the top), its last in its own last slot, by
  the slot counts milon.aux records;
- volume 1 ends on its own sheet: its last page is even (a right-hand page) or followed by nothing.
Without a break (a slice before פסוקים) it says so and passes. Exit 1 on any finding.
"""
import collections
import os
import re
import sys

import pymupdf

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, "src")
import index_pdf  # noqa: E402
import pages  # noqa: E402

TOL = 3.0         # pt
CM, MM = 72 / 2.54, 72 / 25.4
HEAD_Y = 56       # pt: header words above it (header_sides)
EDGE_X = 45       # pt: a tab's text within it from a side edge


def white(page):
    return [s for b in page.get_text("dict")["blocks"] for ln in b.get("lines", ()) for s in ln["spans"]
            if s["color"] == 0xFFFFFF and s["text"].strip()]


def header_number(page):
    W = page.rect.width
    words = [w for w in page.get_text("words") if w[1] < HEAD_Y and EDGE_X <= w[0] and w[2] <= W - EDGE_X]
    if not words:
        return None
    w = min(words, key=lambda w: min(w[0], W - w[2]))
    return w[4], ("L" if w[0] < W / 2 else "R")


def text(page):
    return page.get_text("text").strip()


FRONT2 = os.path.join("input_dict", "שער לכרך ב.docx")
LET = re.compile(r"[^א-ת]")
VALUE = dict(zip("אבגדהוזחטיכלמנסעפצקרשת", [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100,
                                              200, 300, 400]))
VALUE.update({"ך": 20, "ם": 40, "ן": 50, "ף": 80, "ץ": 90})


def letters(s: str) -> str:
    return LET.sub("", s)


def front_docx(path):
    """(the title page's text, the contents page's text, the contents' lines: the names after "–"): the DOCX of
    volume 2's opening pages, its two pages parted by a page break."""
    import docx
    from docx.oxml.ns import qn
    pages_, cur = [], []
    for p in docx.Document(path).paragraphs:
        cur.append(p.text)
        if any(b.get(qn("w:type")) == "page" for b in p._p.iter(qn("w:br"))):
            pages_.append(cur)
            cur = []
    pages_.append(cur)
    lines = [ln.strip().lstrip("–-").strip() for t in pages_[1] for ln in t.split("\n") if ln.strip().startswith(("–", "-"))]
    return " ".join(pages_[0]), " ".join(pages_[1]), lines


def numeral(s: str) -> int:
    return sum(VALUE.get(c, 0) for c in s)


def contents_numbers(doc, book, s, lines):
    """Each contents line carries the number of the page where its section opens (its title page) in volume 2 (the
    old print's contents; D2 of the Rav's round of 2/12/2026). A line whose section is not in the book (מפתח מקורות,
    until its PDF comes) is listed, not failed."""
    out = []
    contents = doc[s + 1]
    words = contents.get_text("words")
    for name in lines:
        # its title page: the first page after volume 2's opening with a title (a span over 11.5pt) that opens with
        # the line's first word (a contents line names "אותיות" with its subtitle)
        first, second = (letters(w) for w in (name.split() + [""])[:2])
        page = next((n for n in range(s + 4, doc.page_count + 1)
                     if any(letters(sp["text"]).startswith(first) or letters(sp["text"]).endswith(first[::-1])
                            for b in doc[n - 1].get_text("dict")["blocks"] for ln in b.get("lines", ())
                            for sp in ln["spans"] if sp["size"] > 11.5)), None)
        if page is None:
            print(f"  (contents: '{name}' has no title page in the book yet)")
            continue
        # its line: the row holding its first two words ("שני" alone is also "כרך שני")
        def row_of(w):
            y = (w[1] + w[3]) / 2
            return sorted((v for v in words if v[1] < y < v[3] and letters(v[4])), key=lambda v: v[0])
        rows = [row_of(w) for w in words if letters(w[4]) in (first, first[::-1])]
        rows = [r for r in rows if not second or any(letters(v[4]) in (second, second[::-1]) for v in r)]
        if not rows:
            out.append(f"contents: the line of '{name}' is not on PDF page {s + 2}")
            continue
        same = rows[0]
        got = numeral(letters(same[0][4])) if same else None
        if got != book.number(page)[1]:
            out.append(f"contents: '{name}' shows page {same[0][4] if same else None!r} ({got}), its title page is "
                       f"page {book.number(page)[1]} (PDF page {page})")
    return out


def contents_bold(doc, s, path=FRONT2) -> list:
    """Volume 2's contents page prints a heading line ("כרך שני", "התוכן:", "מדורים:", "נספחות:"...: every line not
    opening with "–") bold where Word's runs are (the Rav, 3/12/2026, ledger 10.5: "נספחות:" in Word 11B, "להדגיש").
    Word's lines: a paragraph's runs cut at line breaks, bold by StyleResolver (bCs)."""
    import docx
    from format_classifier import StyleResolver
    document = docx.Document(path)
    res = StyleResolver(document)
    lines, seen_break = [], False
    for p in document.paragraphs:
        if seen_break:
            cur = []
            for r in p.runs:
                bold = res.format(r, p)[2]
                for k, piece in enumerate(r.text.split("\n")):
                    if k:
                        lines.append(cur)
                        cur = []
                    cur.append((piece, bold))
            lines.append(cur)
        if any(b.get(docx.oxml.ns.qn("w:type")) == "page" for b in p._p.iter(docx.oxml.ns.qn("w:br"))):
            seen_break = True
    spans = [sp for b in doc[s + 1].get_text("dict")["blocks"] for ln in b.get("lines", ()) for sp in ln["spans"]
             if letters(sp["text"])]
    out = []
    for line in lines:
        text_ = "".join(t for t, _ in line).strip()
        if not letters(text_) or text_.startswith(("–", "-")):
            continue
        want = any(b for t, b in line if letters(t))
        first = letters(text_.split()[0])
        # its first word opens a span (a span may hold the line's other words too, in either order)
        got = [("Bold" in sp["font"]) for sp in spans
               if letters(sp["text"]).startswith(first) or letters(sp["text"]).endswith(first[::-1])]
        if not got:
            out.append(f"contents: the line '{text_}' is not on PDF page {s + 2}")
        elif got[0] != want:
            out.append(f"contents: '{text_}' prints {'bold' if got[0] else 'regular'}, Word's is "
                       f"{'bold' if want else 'regular'}")
    return out


CON_MARGIN = 4 * 72 / 2.54     # pt: a contents page's margins (the Rav, round 12, ledger 12.6)


def contents_margins(page, what) -> list:
    """A contents page sits 4cm in from both edges of the paper and has no dot leaders (the Rav, round 12, 23/12/2026,
    ledger 12.6: "להגדיל את השוליים משני הצדדים ל4 ס"מ מכל צד זה יקרב את הכותרות למספר העמודים המקבילים להם, וייתר את
    הצורך בנקודות המחברות ביניהם"): every lettered or numbered row between 4cm from the left and 4cm from the right
    (within 2pt), its widest row reaching both, and no row of dots."""
    out = []
    w = page.rect.width
    rows = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", ()):
            t = "".join(s["text"] for s in ln["spans"])
            if ln["bbox"][1] < 70:          # the page number
                continue
            if "...." in t.replace(" ", ""):
                out.append(f"{what}: a dot leader")
            if t.strip():
                rows.append(ln["bbox"])
    if not rows:
        return [f"{what}: no rows"]
    left, right = min(r[0] for r in rows), max(r[2] for r in rows)
    if abs(left - CON_MARGIN) > 2 or abs(w - right - CON_MARGIN) > 2:
        out.append(f"{what}: rows from {left:.0f}pt to {w - right:.0f}pt off the edges, want {CON_MARGIN:.0f}pt each")
    return sorted(set(out))


def index_pages(vol1, index, op) -> list:
    """מפתח הערכים in volume 1 (the Rav, 3/12/2026: Q43 "כך לעשות.", shrink Word's pages to the book's; Q44 "לא –
    בלי לשונית"): right after the opening pages, each Word page's text on a page of the book's size, no tab, a blank
    page after an odd count, so page א (the first page after them) is a left-hand page: an odd PDF page."""
    out = []
    if index is None:
        return out
    w, h = vol1[0].rect.width, vol1[0].rect.height
    for k in range(index.page_count):
        p = vol1[op + k]
        if abs(p.rect.width - w) > 0.5 or abs(p.rect.height - h) > 0.5:
            out.append(f"volume 1 page {op + k + 1} (the index's page {k + 1}): {p.rect.width:.0f}x{p.rect.height:.0f}pt,"
                       f" not the book's {w:.0f}x{h:.0f}pt")
        if collections.Counter(letters(text(p))) != collections.Counter(letters(text(index[k]))):
            out.append(f"volume 1 page {op + k + 1}: not the index's page {k + 1}")
        # a tab = white text of our own (Word's index has white text of its own, e.g. its page 10)
        tab = (collections.Counter(s["text"].strip() for s in white(p))
               - collections.Counter(s["text"].strip() for s in white(index[k])))
        if tab:
            out.append(f"volume 1 page {op + k + 1} (the index's page {k + 1}): a tab ({' '.join(tab)})")
    after = op + index.page_count
    if index.page_count % 2 and letters(text(vol1[after])):
        out.append(f"volume 1 page {after + 1}: the index has {index.page_count} pages, the page after it is not blank")
    first = op + index_pdf.pages_added(index.page_count)        # 0-based: the page after the index
    if first % 2:
        out.append(f"volume 1: the page after the index on PDF page {first + 1}, a right-hand page")
    return out


def title_rows(page):
    """A title page's lines: (top, size, letters), top down."""
    rows = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", ()):
            t = letters("".join(s["text"] for s in ln["spans"]))
            if t:
                rows.append((round(ln["bbox"][1], 1), max(s["size"] for s in ln["spans"]), t))
    return sorted(rows)


def opening1(vol1, doc, book, op, added) -> list:
    """Volume 1 opens as the Rav's files (3/12/2026, ledger 10.11: after the index "צריך לבוא כאן עוד עמוד שער עם
    מילון הראיה (בעמוד שמאלי. ועמוד ימני ריק אחריו) כמו בוורד אצלי"): its own title page (פתיחה's first page, the
    editor's page markers aside), the rest of פתיחה (since 4/12/2026; qa/front_print.py), the index, the book's title
    page (only the book's name, on a left-hand page), a blank page, then the body from א on a left-hand page."""
    import volume2
    import front
    out = []
    if not os.path.exists(front.PATH):
        print(f"  ({front.PATH} is not here: volume 1 opens with the book's title page, as before)")
        return out
    # the front: the title page, then the rest of פתיחה (qa/front_print.py checks those pages; docs/plan-front-matter
    # .md R7: an even count, the index after it)
    if book.front != op or op < 2 or op % 2:
        return [f"milon.aux: {book.front} front pages before the book's title page, the index after {op}: want one "
                f"even count of 2 or more"]
    want = collections.Counter(letters(" ".join(ln.text for ln in volume2.title_lines(front.PATH))))
    if collections.Counter(letters(text(doc[0]))) != want:
        out.append(f"volume 1's page 1: not the title page of {front.PATH} ({text(doc[0])[:40]!r})")
    k = op + added                                   # 0-based in milon-1.pdf: the page after the index
    name = vol1[k] if vol1 and k < vol1.page_count else None
    # (its thumb notch, white on brown, aside: א's, the Rav's answer 69, 29/12/2026; nothing else)
    spans = [s for b in name.get_text("dict")["blocks"] for ln in b.get("lines", ()) for s in ln["spans"]] if name else []
    title = letters("".join(s["text"] for s in spans if s["color"] != 0xFFFFFF))
    notch = letters("".join(s["text"] for s in spans if s["color"] == 0xFFFFFF))
    if title not in ("מילוןהראיה", "מילוןהראיה"[::-1]) or notch not in ("", "א") or k % 2:
        out.append(f"volume 1's PDF page {k + 1}: not the book's title page alone on a left-hand page "
                   f"({text(name)[:30] if name else None!r})")
    if vol1 and k + 1 < vol1.page_count and letters(text(vol1[k + 1])):
        out.append(f"volume 1's PDF page {k + 2}: not blank after the book's title page")
    body = k + 2
    hn = header_number(vol1[body]) if vol1 and body < vol1.page_count else None
    if body % 2 or hn != ("א", "L"):
        out.append(f"volume 1's PDF page {body + 1}: the body's first page, numbered {hn}, want א on the left")
    return out


def title_shapes(doc, s) -> list:
    """Volume 2's title page in the shape of volume 1's (the Rav, 3/12/2026, ledger 10.2: "העמוד הזה צריך להיות זהה
    בצורתו לעמוד השער בכרך א"; 10.3: "לעשות רווח בין השורות האלה כשורה וחצי" between מהדורה and ירושלים): the two
    printed pages line by line, each line's top within 2pt and its size within 0.5pt; the gap between those two
    lines at least 1.5 of their lines."""
    import front
    out = []
    one, two = title_rows(doc[0]), title_rows(doc[s - 1])
    if os.path.exists(front.PATH):
        if len(one) != len(two):
            return [f"title pages: volume 1's has {len(one)} lines, volume 2's {len(two)}"]
        for a, b in zip(one, two):
            if abs(a[0] - b[0]) > 2 or abs(a[1] - b[1]) > 0.5:
                out.append(f"title pages: volume 2's line '{b[2][:12]}' at {b[0]:.0f}pt {b[1]:.1f}pt, volume 1's "
                           f"'{a[2][:12]}' at {a[0]:.0f}pt {a[1]:.1f}pt")
    m = next((r for r in two if "מהדורה" in r[2] or "הרודהמ" in r[2]), None)
    j = next((r for r in two if "ירושלים" in r[2] or "םילשורי" in r[2]), None)
    if m and j and j[0] - m[0] < 1.5 * m[1] * 1.2:
        out.append(f"volume 2's title page: {j[0] - m[0]:.0f}pt between מהדורה and ירושלים, less than a line and a half "
                   f"({1.5 * m[1] * 1.2:.0f}pt)")
    return out


def one_volume(pdf, book) -> int:
    """One volume (texer.VOLUME2_FIRST None; the Rav, 28/12/2026: "הולכים על כרך אחד"): texer.BOOK_PDF is every page
    of milon.pdf once, with מפתח הערכים after the front, and opens as volume 1 did (opening1)."""
    import texer
    path = os.path.join(os.path.dirname(pdf), texer.BOOK_PDF)
    if not os.path.exists(path):
        print(f"{pdf}: one volume, but {path} is missing")
        return 1
    doc, whole = pymupdf.open(pdf), pymupdf.open(path)
    src = index_pdf.RAV_PDF if os.path.exists(index_pdf.RAV_PDF) else index_pdf.PDF
    index = pymupdf.open(src) if os.path.exists(src) else None
    added = index_pdf.pages_added(index.page_count) if index else 0
    op = index_pdf.front_pages(os.path.splitext(pdf)[0] + ".aux")
    bad = []
    if whole.page_count != doc.page_count + added:
        bad.append(f"{path}: {whole.page_count} pages, milon.pdf {doc.page_count} + the index's {added}")
    else:
        for i in range(doc.page_count):
            if text(whole[i if i < op else i + added]) != text(doc[i]):
                bad.append(f"PDF page {i + 1}: its text differs in {path}")
                break
        bad += index_pages(whole, index, op)
        bad += opening1(whole, doc, book, op, added)
    for b in bad:
        print("  " + b)
    print(f"{pdf}: one volume, {path} {whole.page_count} pages: {len(bad)} finding(s)")
    return 1 if bad else 0


def main():
    pdf = sys.argv[1] if len(sys.argv) > 1 else "tex/milon.pdf"
    book = pages.Book(pdf)
    base = os.path.splitext(pdf)[0]
    if not book.start:
        return one_volume(pdf, book)
    bad = []
    doc = pymupdf.open(pdf)
    s = book.start                               # 1-based PDF page of volume 2's first page
    parts = [pymupdf.open(base + "-%d.pdf" % k) if os.path.exists(base + "-%d.pdf" % k) else None for k in (1, 2)]
    # מפתח הערכים in volume 1 (index_pdf.py; the Rav, 3/12/2026, ledger 9.5, 9.6)
    src = index_pdf.RAV_PDF if os.path.exists(index_pdf.RAV_PDF) else index_pdf.PDF
    index = pymupdf.open(src) if os.path.exists(src) else None
    if index is None and os.path.exists(index_pdf.DOCX):
        bad.append(f"{index_pdf.DOCX} is here but not its PDF: volume 1 has no מפתח הערכים")
    added = index_pdf.pages_added(index.page_count) if index else 0
    op = index_pdf.front_pages(base + ".aux")   # the index after volume 1's front (\milonfrontpages)
    if None in parts:
        bad.append("milon-1.pdf or milon-2.pdf missing")
    else:
        if parts[0].page_count != s - 1 + added or parts[0].page_count - added + parts[1].page_count != doc.page_count:
            bad.append(f"pages: volume 1 {parts[0].page_count} (with the index's {added}) + volume 2 "
                       f"{parts[1].page_count}, milon.pdf {doc.page_count}, volume 2 from PDF page {s}")
        else:
            for i in range(doc.page_count):
                p = (parts[0][i if i < op else i + added] if i < s - 1 else parts[1][i - s + 1])
                if text(p) != text(doc[i]):
                    bad.append(f"PDF page {i + 1}: its text differs in the cut file")
                    break
            bad += index_pages(parts[0], index, op)
            bad += opening1(parts[0], doc, book, op, added)
    bad += title_shapes(doc, s)
    # each section's key (volume2.add_keys: its title's first word) once: the .aux's last definition wins, so a shared
    # key gives a contents line another section's page (plan-round-10 G)
    content = os.path.join(os.path.dirname(pdf), "content.tex")
    if os.path.exists(content):
        with open(content, encoding="utf-8") as f:
            keys = collections.Counter(re.findall(r"\\milonnextkey\{([^}]*)\}", f.read()))
        bad += [f"the key '{k}' names {n} sections (contents page numbers)" for k, n in keys.items() if n > 1]
    if (s - 1) % 2:
        bad.append(f"volume 1 has {s - 1} pages: it does not end on a whole sheet")
    # volume 2 opens as the old print (the Rav's answer 32, 2/12/2026, ledger 8.1-8.2: "זהה לצורת ההדפסה
    # הקודמת"): its title page, a blank page, its contents, a blank page, פסוקים's title page, its motto, all
    # unnumbered and without a tab; the first body page is ז ("צריך להתחיל בעמוד ז אחר צירוף העמודים של השערים
    # לכרך ב"), on the left-hand side
    title_words, contents_words, contents_lines = front_docx(FRONT2)
    want = {0: "the volume's title page", 1: "blank", 2: "the contents", 3: "blank", 4: "פסוקים's title page",
            5: "פסוקים's motto"}
    for k, what in want.items():
        p = doc[s - 1 + k] if s - 1 + k < doc.page_count else None
        if p is None:
            bad.append(f"volume 2's page {k + 1} ({what}) is missing")
            continue
        if header_number(p) or white(p):
            bad.append(f"PDF page {s + k} (volume 2's page {k + 1}, {what}): a number {header_number(p)} or a tab")
        t = letters(text(p))
        if what == "blank" and t:
            bad.append(f"PDF page {s + k} (volume 2's page {k + 1}): not blank ({text(p)[:30]!r})")
        for name, words in (("the volume's title page", title_words), ("the contents", contents_words)):
            if what == name and collections.Counter(letters(words)) - collections.Counter(t):
                bad.append(f"PDF page {s + k} ({name}): not all the words of {FRONT2}")
        if k == 4 and "פסוקים" not in t and "םיקוספ" not in t:
            bad.append(f"PDF page {s + k} (volume 2's page 5): no 'פסוקים' on it: {text(p)[:60]!r}")
    first_numbered = s + 6
    p1 = doc[first_numbered - 1] if first_numbered <= doc.page_count else None
    v, k = book.number(first_numbered)
    hn = header_number(p1) if p1 else None
    if (v, k) != (2, 7) or not hn or hn != ("ז", "L"):
        bad.append(f"PDF page {first_numbered} (volume 2's first body page): number {hn}, counted {v}/{k}; "
                   f"want ז on the left")
    bad += contents_numbers(doc, book, s, contents_lines)
    bad += contents_bold(doc, s)
    bad += contents_margins(doc[s + 1], "volume 2's contents (PDF page %d)" % (s + 2))
    if parts[0] is not None and op > 4:
        bad += contents_margins(parts[0][4], "volume 1's contents (its page 5)")

    # each volume's tabs share its own page height (polythumbs: from \fancytabsTop 1.6cm to \milonthumbbottom 2cm
    # above the paper's foot, 1mm gaps, \milonthumbslotsi/ii slots): its first tab's text in the top slot, its
    # last in the bottom one
    # Since 2/12/2026 one slot height for the book: the edge divided by both volumes' slots together (the Rav, ledger
    # 8.3); each volume's first tab in the top slot, its last in its own last slot
    H = doc[0].rect.height
    total = (book.slots[0] or 0) + (book.slots[1] or 0)
    for vol, rng, slots in ((1, range(3, s), book.slots[0]), (2, range(first_numbered, doc.page_count + 1),
                                                             book.slots[1])):
        boxes = [(n, min(sp["bbox"][1] for sp in w), max(sp["bbox"][3] for sp in w))
                 for n in rng for w in [white(doc[n - 1])] if w]
        if not boxes or not slots:
            bad.append(f"volume {vol}: no tabs ({len(boxes)} pages with one, {slots} slots in milon.aux)")
            continue
        h = (H - CM * 3.6 - MM * (total - 1)) / total
        for what, (n, y0, y1), k in (("first", boxes[0], 0), ("last", boxes[-1], slots - 1)):
            top = CM * 1.6 + k * (h + MM)
            if not (top - TOL <= y0 and y1 <= top + h + TOL):
                bad.append(f"volume {vol}: its {what} tab (PDF page {n}) at {y0:.1f}-{y1:.1f}pt, not in slot {k + 1} "
                           f"of {slots} ({top:.1f}-{top + h:.1f}pt)")
        print(f"tabs: volume {vol}, {slots} slots of {h:.1f}pt; first at {boxes[0][1]:.1f}pt, last at "
              f"{boxes[-1][2]:.1f}pt")
    print(f"{pdf}: volume 1 PDF pages 1-{s - 1}, volume 2 {s}-{doc.page_count} (its body from PDF page "
          f"{first_numbered}, numbered ז); {len(bad)} findings")
    for b in bad:
        print("  " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
