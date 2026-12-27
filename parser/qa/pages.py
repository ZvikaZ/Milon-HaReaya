"""The book's page numbers in two volumes (the Rav's answer 29, 26/11/2026; docs/plan-two-volumes.md).

milon.tex's \\milonvolume writes to milon.aux the PDF page where volume 2 starts (\\milonvolumepage) and the
number that page carries (\\milonvolumenumber: 1 since 2/12/2026, its title page; volume 2's first body page is
then 7 = ז; until then -1, the opening page and a blank unnumbered, the body from א). Volume 1:
\\setcounter{page}{-1}, PDF page 3 is page 1 (א). A check that names a page or reads its side uses these:

    pages.Book("tex/milon.pdf").number(n)  ->  (volume, the number TeX gave the page)
    pages.Book("tex/milon.pdf").label(n)   ->  "p12" in volume 1, "vol2 p12" in volume 2 (a book without a break:
                                               "p12")
Without milon.aux beside the PDF (a cut file, milon-2.pdf), it is one volume numbered as volume 1 is.
"""
import os
import re

FIRST_OFFSET = 2   # volume 1: PDF page 3 is page 1 (with volume 1's own title page and back first: 5, front_pages)


def read_aux(aux):
    """(volume 2's first PDF page or None, its number, [volume 1's tab slots, volume 2's], volume 1's front pages:
    its own title page and back before \\mybookname, \\milonfrontpages, since 3/12/2026, ledger 10.11)"""
    if not os.path.exists(aux):
        return None, None, [None, None], 0
    with open(aux, encoding="utf-8", errors="replace") as f:
        t = f.read()

    def last(name, pat=r"(-?\d+)"):
        m = re.findall(r"\\gdef\s*\\" + name + r"\{" + pat + r"\}", t)
        return int(m[-1]) if m else None
    first = last("milonvolumenumber")
    return last("milonvolumepage"), (-1 if first is None else first), [last("milonthumbslotsi"),
                                                                        last("milonthumbslotsii")], \
        (last("milonfrontpages") or 0)


def read_sources(aux):
    """(the sources index's first PDF page, its page count) from milon.aux (\\milonsources, the Rav's round 15,
    ledger 15.2), or (None, 0)."""
    if not os.path.exists(aux):
        return None, 0
    with open(aux, encoding="utf-8", errors="replace") as f:
        t = f.read()
    first = re.findall(r"\\gdef\s*\\milonsourcespage\{(\d+)\}", t)
    count = re.findall(r"\\gdef\s*\\milonsourcescount\{(\d+)\}", t)
    return (int(first[-1]) if first else None), (int(count[-1]) if count else 0)


class Book:
    def __init__(self, pdf="tex/milon.pdf", aux=None):
        aux = aux or os.path.splitext(pdf)[0] + ".aux"
        self.start, self.first, self.slots, self.front = read_aux(aux)
        self.sources, self.sources_count = read_sources(aux)

    def sources_pages(self):
        """The 1-based PDF pages of the sources index (the old print's, sources_index.py)."""
        return set(range(self.sources, self.sources + self.sources_count)) if self.sources else set()

    def front_pages(self):
        """The 1-based PDF pages printed from another source than the book's DOCX (volume 1's title page and back,
        from פתיחה; volume 2's title, contents and their blanks, from שער לכרך ב; the sources index at the end, from
        the old print's PDF): the DOCX-to-PDF checks skip them."""
        out = set(range(1, self.front + 1))
        if self.start:
            out |= set(range(self.start, self.start + 4))
        return out | self.sources_pages()

    def number(self, n):
        """n: a 1-based PDF page -> (volume, its page number in TeX's counting; odd = a left-hand page)"""
        if self.start and n >= self.start:
            return 2, n - self.start + self.first
        return 1, n - FIRST_OFFSET - self.front

    def label(self, n):
        v, k = self.number(n)
        return ("vol2 p%d" % k) if v == 2 else ("p%d" % k)
