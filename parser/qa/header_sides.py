"""The page number and the thumb tab must be on the outer edge of each page. In a Hebrew book page א is a
left-hand page, so odd pages carry both on the left and even pages on the right (the Rav, rejects6, Nov 2026:
the numbers were on the inner edge until then).

    uv run python qa/header_sides.py [tex/milon.pdf] [first last] [--offset 2]

The book's page number is the PDF page minus the offset (\\setcounter{page}{-1}: PDF page 3 is page א; with volume
1's own title page and back first, since 3/12/2026, PDF page 5: qa/pages.py reads \\milonfrontpages); in volume 2
(the Rav's answer 29) the number milon.aux records for its first page (qa/pages.py), when the aux is beside the
PDF and no --offset is given.
The thumb is its (white) text within 45pt of a side edge; the page number is the header line's word nearest
to a side, inside the text block. Exit code 1 when a page has either on the inner edge, or a thumb closer to
the paper's top edge than THUMB_TOP (the Rav, rejects1 p9: the tabs belong near the header rule, as in the
printed dictionary, since in the final print one near the top edge can come too close to it).
"""
import sys

import pymupdf

import pages

THUMB_TOP = 40.0  # pt: the first slot's text is at 46pt (the header rule at 63), Nov 2026; it was at 18pt

argv = sys.argv[1:]
off = None
if "--offset" in argv:
    i = argv.index("--offset")
    off = int(argv[i + 1])
    del argv[i:i + 2]
pdf = argv[0] if argv else "tex/milon.pdf"
book_of = pages.Book(pdf)
doc = pymupdf.open(pdf)
first, last = (int(argv[1]), int(argv[2])) if len(argv) >= 3 else (1, len(doc))
W = doc[0].rect.width
bad = numbered = 0
for n in range(first, last + 1):
    words = doc[n - 1].get_text("words")
    book = n - off if off is not None else book_of.number(n)[1]
    edge = [w for w in words if w[2] < 45 or w[0] > W - 45]
    tside = None if not edge else ("L" if edge[0][2] < 45 else "R")
    top = [w for w in words if w[1] < 56 and w not in edge]
    num = min(top, key=lambda w: min(w[0], W - w[2]), default=None)
    nside = None if num is None else ("L" if num[0] < W / 2 else "R")
    numbered += num is not None
    want = "L" if book % 2 else "R"
    if nside not in (None, want) or tside not in (None, want):
        bad += 1
        print(f"PDF page {n} (book {book_of.label(n)}): number {nside} '{num[4] if num else ''}', thumb {tside}, "
              f"should be {want}")
    elif edge and min(w[1] for w in edge) < THUMB_TOP:
        bad += 1
        print(f"PDF page {n} (book {book_of.label(n)}): thumb at {min(w[1] for w in edge):.0f}pt from the paper's top "
              f"edge, less than {THUMB_TOP:.0f}pt")
print(f"{pdf}: {numbered} numbered pages, {bad} with the number or the thumb on the inner edge or too high")
sys.exit(1 if bad else 0)
