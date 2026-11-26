"""The book in two volumes (the Rav's answer 29, 26/11/2026; docs/plan-two-volumes.md).

    uv run python qa/volumes.py [tex/milon.pdf]

texer cuts milon.pdf at volume 2's first page (milon.aux's \\milonvolumepage) into milon-1.pdf and milon-2.pdf.
Checks:
- the two files together are every page of milon.pdf once, in order (each page's text the same);
- volume 2's first page is its opening chapter page ("פסוקים" on it), with no page number and no tab; with
  \\milonvolumenumber -1, the page after it (the motto of פסוקים, or a blank page) has none either (a stale tab
  would print there if it were made with a header);
- volume 2's first numbered page is א, on the left-hand side;
- each volume's tabs share its own page height: its first tab in the top slot (volume 2's tabs start again at
  the top), its last in the bottom one, by the slot counts milon.aux records;
- volume 1 ends on its own sheet: its last page is even (a right-hand page) or followed by nothing.
Without a break (a slice before פסוקים) it says so and passes. Exit 1 on any finding.
"""
import os
import sys

import pymupdf

sys.path.insert(0, os.path.dirname(__file__))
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


def main():
    pdf = sys.argv[1] if len(sys.argv) > 1 else "tex/milon.pdf"
    book = pages.Book(pdf)
    base = os.path.splitext(pdf)[0]
    if not book.start:
        print(f"{pdf}: one volume (no volume break in milon.aux): nothing to check")
        return 0
    bad = []
    doc = pymupdf.open(pdf)
    s = book.start                               # 1-based PDF page of volume 2's first page
    parts = [pymupdf.open(base + "-%d.pdf" % k) if os.path.exists(base + "-%d.pdf" % k) else None for k in (1, 2)]
    if None in parts:
        bad.append("milon-1.pdf or milon-2.pdf missing")
    else:
        if parts[0].page_count != s - 1 or parts[0].page_count + parts[1].page_count != doc.page_count:
            bad.append(f"pages: volume 1 {parts[0].page_count} + volume 2 {parts[1].page_count}, milon.pdf "
                       f"{doc.page_count}, volume 2 from PDF page {s}")
        else:
            for i in range(doc.page_count):
                p = parts[0][i] if i < s - 1 else parts[1][i - s + 1]
                if text(p) != text(doc[i]):
                    bad.append(f"PDF page {i + 1}: its text differs in the cut file")
                    break
    if (s - 1) % 2:
        bad.append(f"volume 1 has {s - 1} pages: it does not end on a whole sheet")
    opening = doc[s - 1]
    t = text(opening)
    if "פסוקים" not in t and "םיקוספ" not in t:
        bad.append(f"PDF page {s} (volume 2's first): no 'פסוקים' on it: {t[:60]!r}")
    if header_number(opening) or white(opening):
        bad.append(f"PDF page {s} (volume 2's opening page): a number {header_number(opening)} or a tab")
    first_numbered = s
    if book.first == -1:
        # the opening page's back: the motto (פסוקים is a motto chapter) or a blank page
        back = doc[s]
        if header_number(back) or white(back):
            bad.append(f"PDF page {s + 1} (the back of volume 2's opening page): a number {header_number(back)} "
                       f"or a tab")
        first_numbered = s + 2
    p1 = doc[first_numbered - 1]
    v, k = book.number(first_numbered)
    hn = header_number(p1)
    if (v, k) != (2, 1) or not hn or hn != ("א", "L"):
        bad.append(f"PDF page {first_numbered} (volume 2's first body page): number {hn}, counted {v}/{k}; "
                   f"want א on the left")

    # each volume's tabs share its own page height (polythumbs: from \fancytabsTop 1.6cm to \milonthumbbottom 2cm
    # above the paper's foot, 1mm gaps, \milonthumbslotsi/ii slots): its first tab's text in the top slot, its
    # last in the bottom one
    H = doc[0].rect.height
    for vol, rng, slots in ((1, range(3, s), book.slots[0]), (2, range(first_numbered, doc.page_count + 1),
                                                             book.slots[1])):
        boxes = [(n, min(sp["bbox"][1] for sp in w), max(sp["bbox"][3] for sp in w))
                 for n in rng for w in [white(doc[n - 1])] if w]
        if not boxes or not slots:
            bad.append(f"volume {vol}: no tabs ({len(boxes)} pages with one, {slots} slots in milon.aux)")
            continue
        h = (H - CM * 3.6 - MM * (slots - 1)) / slots
        for what, (n, y0, y1), k in (("first", boxes[0], 0), ("last", boxes[-1], slots - 1)):
            top = CM * 1.6 + k * (h + MM)
            if not (top - TOL <= y0 and y1 <= top + h + TOL):
                bad.append(f"volume {vol}: its {what} tab (PDF page {n}) at {y0:.1f}-{y1:.1f}pt, not in slot {k + 1} "
                           f"of {slots} ({top:.1f}-{top + h:.1f}pt)")
        print(f"tabs: volume {vol}, {slots} slots of {h:.1f}pt; first at {boxes[0][1]:.1f}pt, last at "
              f"{boxes[-1][2]:.1f}pt")
    print(f"{pdf}: volume 1 PDF pages 1-{s - 1}, volume 2 {s}-{doc.page_count} (its body from PDF page "
          f"{first_numbered}, numbered א); {len(bad)} findings")
    for b in bad:
        print("  " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
