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

FIRST_OFFSET = 2   # volume 1: PDF page 3 is page 1


def read_aux(aux):
    """(volume 2's first PDF page or None, its number, [volume 1's tab slots, volume 2's])"""
    if not os.path.exists(aux):
        return None, None, [None, None]
    with open(aux, encoding="utf-8", errors="replace") as f:
        t = f.read()

    def last(name, pat=r"(-?\d+)"):
        m = re.findall(r"\\gdef\s*\\" + name + r"\{" + pat + r"\}", t)
        return int(m[-1]) if m else None
    first = last("milonvolumenumber")
    return last("milonvolumepage"), (-1 if first is None else first), [last("milonthumbslotsi"),
                                                                        last("milonthumbslotsii")]


class Book:
    def __init__(self, pdf="tex/milon.pdf", aux=None):
        self.start, self.first, self.slots = read_aux(aux or os.path.splitext(pdf)[0] + ".aux")

    def number(self, n):
        """n: a 1-based PDF page -> (volume, its page number in TeX's counting; odd = a left-hand page)"""
        if self.start and n >= self.start:
            return 2, n - self.start + self.first
        return 1, n - FIRST_OFFSET

    def label(self, n):
        v, k = self.number(n)
        return ("vol2 p%d" % k) if v == 2 else ("p%d" % k)
