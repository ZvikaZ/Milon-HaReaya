"""מפתח הערכים: every line of its DOCX is printed, whole, in its PDF (29/12/2026: the Rav's Word 2016 left out about 85
lines, each after a line break inside a paragraph; nothing compared his PDF with his DOCX).

A DOCX line is what stands between paragraph marks and line breaks. The PDF's rows are read by position: the right column,
then the left. In order, each line must be made of whole rows holding exactly its letters (as a multiset: a pointed letter
can come out of order). Text boxes (the legend at a page's foot) and the running header are left out. A line not found in
its order (a title across both columns, the last page's three columns) is looked for among the rows left over on its page
and the pages beside it, read across the whole page too, with a note's box between its rows, or with a box's text on its
own row; a row is used once.

usage: uv run python qa/index_check.py [PDF] [DOCX]   (default: the PDF the book takes, index_pdf.source, and its DOCX)
Exit 1 on any line not printed.
"""
import os
import re
import sys
from collections import Counter

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src"))
import docx
import pymupdf
from docx.oxml.ns import qn

import index_pdf

BOX_ROWS = 14       # rows a note's box may put between a line's first row and its last
LOOKAHEAD = 60      # rows that may be passed over before a line's first row (a header, a text box, lines not found)
LEGEND = re.compile("^(ערךשלאצויןמקומו|במדורנמצאבמילון|ערךשלאצויןמקומובמדורנמצאבמילון)$")    # each page's foot
TOP = 60            # pt: the running header's band


def letters(s):
    return re.sub(r"[^א-תA-Za-z]", "", s)


def docx_lines(path):
    out = []
    for p in docx.Document(path).element.body.iter(qn("w:p")):
        if any(a.tag == qn("w:txbxContent") for a in p.iterancestors()):
            continue
        text = ""
        for e in p.iter(qn("w:t"), qn("w:tab"), qn("w:br"), qn("w:cr")):
            if any(a.tag == qn("w:txbxContent") for a in e.iterancestors()):
                continue
            text += (e.text or "") if e.tag == qn("w:t") else " " if e.tag == qn("w:tab") else "\n"
        out += [ln.strip() for ln in text.split("\n") if letters(ln)]
    return out


def pdf_rows(path, across=False):
    """[(page, letters of the row)] in reading order; across: a row over the whole page's width, not a column's."""
    rows = []
    for page in pymupdf.open(path):
        mid = page.rect.width / 2
        chars = [(c["origin"][1], (c["bbox"][0] + c["bbox"][2]) / 2, c["c"])
                 for b in page.get_text("rawdict")["blocks"] for ln in b.get("lines", ())
                 for s in ln["spans"] for c in s["chars"] if letters(c["c"]) and c["origin"][1] > TOP]
        for right in ((None,) if across else (True, False)):
            col = []
            for c in sorted(c for c in chars if right is None or (c[1] > mid) == right):
                if col and c[0] - col[-1][0][0] < 4:
                    col[-1].append(c)
                else:
                    col.append([c])
            col = [r for r in col if not LEGEND.search("".join(c[2] for c in sorted(r, key=lambda c: -c[1])))
                   or page.number == 0]
            rows += [(page.number + 1, "".join(c[2] for c in sorted(r, key=lambda c: -c[1]))) for r in col]
    return rows


def box_texts(path):
    """The letters of the text boxes' paragraphs, as bags."""
    return [Counter(t) for p in docx.Document(path).element.body.iter(qn("w:p"))
            if any(a.tag == qn("w:txbxContent") for a in p.iterancestors())
            and (t := letters("".join(e.text or "" for e in p.iter(qn("w:t")))))]


def run_from(want, size, bags, sizes, used, start):
    """The row after the run of unused whole rows from start that holds exactly want, or None."""
    got, n, k = Counter(), 0, start
    while k < len(bags) and n < size and k not in used and not bags[k] - want:
        got += bags[k]
        n += sizes[k]
        k += 1
    return k if got == want else None


def beside_box(want, size, page, rows, bags, used, boxes):
    """The line's first row, then its other rows after a box's rows; or its row with a box's text on it."""
    near = [i for i, r in enumerate(rows) if abs(r[0] - page) <= 1 and i not in used]
    for i in near:
        if any(bags[i] - want == b and not want - bags[i] for b in boxes):
            used.add(i)
            return True
        rest = want - bags[i]
        if bags[i] - want or sum(bags[i].values()) < min(size, 12):
            continue
        for j in near:
            if i < j <= i + BOX_ROWS and bags[j] == rest:
                used.update((i, j))
                return True
    return False


def missing(lines, rows, wide, boxes=()):
    """[(page, line)] of the lines no run of whole rows makes up (wide: the rows across the page)."""
    bags, sizes = [Counter(r[1]) for r in rows], [len(r[1]) for r in rows]
    left, used, at = [], set(), 0
    for ln in lines:
        want, size = Counter(letters(ln)), len(letters(ln))
        for start in range(at, min(at + LOOKAHEAD, len(rows))):
            k = run_from(want, size, bags, sizes, used, start)
            if k:
                used.update(range(start, k))
                at = k
                break
        else:
            left.append((rows[min(at, len(rows) - 1)][0], ln))
    out, wbags, wused = [], [Counter(r[1]) for r in wide], set()
    for page, ln in left:
        want, size = Counter(letters(ln)), len(letters(ln))
        for start in range(len(rows)):
            if abs(rows[start][0] - page) <= 1 and (k := run_from(want, size, bags, sizes, used, start)):
                used.update(range(start, k))
                break
        else:
            hit = next((i for i, r in enumerate(wide) if i not in wused and abs(r[0] - page) <= 1
                        and wbags[i] == want), None)
            if hit is None and not beside_box(want, size, page, rows, bags, used, boxes):
                out.append((page, ln))
            elif hit is None:
                continue
            else:
                wused.add(hit)
    return out


def main():
    pdf = sys.argv[1] if len(sys.argv) > 1 else index_pdf.source()
    doc = sys.argv[2] if len(sys.argv) > 2 else index_pdf.DOCX
    if not pdf or not os.path.exists(doc):
        print("no index here: nothing to check")
        return 0
    lines, rows = docx_lines(doc), pdf_rows(pdf)
    lost = missing(lines, rows, pdf_rows(pdf, across=True), box_texts(doc))
    print(f"{os.path.basename(pdf)}: {len(lines)} lines in the DOCX, {len(rows)} printed rows, "
          f"{len(lost)} lines not printed whole")
    for page, ln in lost:
        print(f"  p{page}: {ln[:100]}")
    return 1 if lost else 0


if __name__ == "__main__":
    sys.exit(main())
