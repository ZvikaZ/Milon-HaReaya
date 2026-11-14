"""Printed lines glyph by glyph, for the line-identity property (P8).

Every body/footnote line becomes the sorted list of its glyphs (character, x relative to its column's left
edge), page and column boundaries are ignored, headings are left out (P2 checks them), and extracted text
strings are NOT compared (pymupdf orders Hebrew punctuation differently from one PDF to the next). It began
as an uncommitted lab script, glyphdiff.py; two differences from it:
  * the reading order is pdftext's: on a page with a heading in the middle (\\myletterslave) the columns
    above the heading come before the heading and the columns below it. glyphdiff reads all of the right
    column, then all of the left, which reorders lines whenever the two builds break pages differently.
  * the footnote rule is found anywhere below the header (glyphdiff: below y=300 only; a page that is
    mostly footnotes has it higher).
"""
import difflib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdftext  # noqa: E402

COL_X0_L = 65.0  # left column origin (qa/pdfmodel.COL_X0["L"])
COL_SHIFT = 237.15  # right column origin - left column origin (measured by glyphdiff.py)


def glyph_lines(path):
    """[(kind, page, glyphs)] in reading order: kind body/note, glyphs a tuple of (char, x) sorted."""
    out = []
    for p in pdftext.load(str(path)):
        for ln in p.lines:
            if ln.area == "H":
                continue
            x0 = COL_X0_L + (COL_SHIFT if ln.col == "R" else 0)
            g = tuple(sorted((c.c, round(c.x0 - x0, 2)) for c in ln.chars + ln.marks if not c.c.isspace()))
            if g:
                out.append(("note" if ln.area == "F" else "body", p.number, g))
    return out


def compare(ref_pdf, test_pdf, tol=0.05):
    """{kind: dict(nref, ntest, blocks=[(tag, ref pages, test pages, nref, ntest)], shifted=[(ref page,
    test page, worst)])}"""
    ref, test = glyph_lines(ref_pdf), glyph_lines(test_pdf)
    res = {}
    for kind in ("body", "note"):
        a = [(p, g) for k, p, g in ref if k == kind]
        b = [(p, g) for k, p, g in test if k == kind]
        ka = [tuple(sorted(ch for ch, _ in g)) for _, g in a]
        kb = [tuple(sorted(ch for ch, _ in g)) for _, g in b]
        sm = difflib.SequenceMatcher(None, ka, kb, autojunk=False)
        blocks, shifted = [], []
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != "equal":
                rp = sorted({a[i][0] for i in range(i1, i2)}) or ([a[i1][0]] if i1 < len(a) else [])
                tp = sorted({b[j][0] for j in range(j1, j2)}) or ([b[j1][0]] if j1 < len(b) else [])
                blocks.append((tag, rp, tp, i2 - i1, j2 - j1))
                continue
            for i, j in zip(range(i1, i2), range(j1, j2)):
                ga, gb = a[i][1], b[j][1]
                worst = max((abs(xa - xb) for (_, xa), (_, xb) in zip(ga, gb)), default=0)
                if worst > tol:
                    shifted.append((a[i][0], b[j][0], worst))
        res[kind] = dict(nref=len(a), ntest=len(b), blocks=blocks, shifted=shifted)
    return res


if __name__ == "__main__":  # uv run python qa/pagetest/glyphlines.py <ref.pdf> <test.pdf>
    for kind, x in compare(sys.argv[1], sys.argv[2]).items():
        print(f"{kind}: {x['nref']} vs {x['ntest']} lines | {len(x['blocks'])} differing blocks "
              f"({sum(max(b[3], b[4]) for b in x['blocks'])} lines) | {len(x['shifted'])} lines with moved glyphs")
        for blk in x["blocks"][:5]:
            print("   ", blk)
