"""Validate the checks against Rav Kalner's annotated reviews: does each of his notes get caught, and by which?

    uv run python qa/validate_rejects.py [tex.golden.short/rejects*.pdf ...] [--docx NAME]

For every annotation, report the findings that overlap it (same page, nearby box), from each check:
    rules       qa/rules.py, the layout rules on the PDF alone
    structure   qa/structure_oracle.py, line breaks and gaps between entries against the DOCX (and the line
                breaks in the footnotes)
    word        qa/word_oracle.py, the look of the words against the DOCX (in the footnotes: their weight)
    header      qa/header_sides.py, the page number on the outer edge
    sanity      qa/sanity.py's print rules: no line opening with a closing mark, every ◊ at one size
(qa/text_oracle.py isn't run: the rounds' text is an older DOCX's, everything would differ.)
The reviews were made on older builds of an older DOCX: the checks compare them with today's DOCX, so a note
about text that changed since can be missed or caught by chance.
"""
import glob
import os
import re
import subprocess
import sys

import pymupdf

sys.path.insert(0, os.path.dirname(__file__))
import pdfmodel  # noqa: E402
import rules  # noqa: E402
import sanity  # noqa: E402
import structure_oracle  # noqa: E402
import word_oracle  # noqa: E402

PAD = 8.0  # points of slack around an annotation box


def overlaps(a, b, pad=PAD):
    return not (a[2] + pad < b[0] or b[2] + pad < a[0] or a[3] + pad < b[1] or b[3] + pad < a[1])


def findings(path, dt, wt, ft, fdt, explained):
    """[(check, page, bbox, message)] of every check on one PDF (a finding with several boxes: one entry each).
    dt, wt, ft, fdt: the DOCX tokens of structure_oracle, of word_oracle, of the footnotes (word_oracle), of the
    footnotes (structure_oracle); explained: the DOCX's spaces beside marks (sanity.py)."""
    out = [("rules:" + f.rule, f.page, box, f.message) for f in rules.run_all(pdfmodel.load(path))
           for box in (f.bbox,) + f.also]
    lines, pt = structure_oracle.pdf_lines(path)
    flines, fpt = structure_oracle.footnote_pdf_lines(path)
    for f in structure_oracle.check(dt, lines, pt) + structure_oracle.check_footnotes(fdt, flines, fpt):
        # (a footnote line spans both columns)
        x0, x1 = (pdfmodel.COL_X0["L"], pdfmodel.COL_X1["R"]) if f.col == "F" else (pdfmodel.COL_X0[f.col],
                                                                                    pdfmodel.COL_X1[f.col])
        out.append(("structure:" + f.kind, f.page, (x0, f.baseline - 24, x1, f.baseline + 3), f.words))
    b = word_oracle.pdf_tokens(path)
    for d in word_oracle.deviations(wt, b, word_oracle.align(wt, b)):
        out.append(("word:" + d.kind, d.page, d.bbox, d.describe()))
    for d in word_oracle.footnote_deviations(ft, word_oracle.footnote_pdf_tokens(path)):
        out.append(("word:footnote-" + d.kind, d.page, d.bbox, d.describe()))
    res = subprocess.run([sys.executable, os.path.join(os.path.dirname(__file__), "header_sides.py"), path],
                         capture_output=True, text=True, encoding="utf-8")
    for m in re.finditer(r"PDF page (\d+)", res.stdout):
        out.append(("header", int(m.group(1)), (0, 0, 1e4, 80), "page number on the inner edge"))
    for rule, rows in sanity.print_checks(pdfmodel.load(path), explained).items():
        out += [("sanity:" + rule, page, bbox, msg) for page, bbox, msg in rows]
    return out


def main(argv):
    docx_name = "מילון הראיה.docx"
    if "--docx" in argv:
        i = argv.index("--docx")
        docx_name = argv[i + 1]
        del argv[i:i + 2]
    paths = argv or sorted(glob.glob("tex.golden.short/rejects*.pdf"))
    docx_path = os.path.join("input_dict", docx_name)
    dt = structure_oracle.docx_tokens(docx_path, 100)
    wt = word_oracle.word_tokens(docx_path, 100)
    ft = word_oracle.footnote_word_tokens(docx_path)
    fdt = structure_oracle.footnote_docx_tokens(docx_path)
    explained = set()
    sanity.docx_checks(sanity.docx_paragraphs(docx_path, 100), [], explained)
    caught = total = 0
    by_check = {}
    for path in paths:
        found = findings(path, dt, wt, ft, fdt, explained)
        doc = pymupdf.open(path)
        print(f"\n===== {path}: {len(found)} findings")
        for pg in doc:
            for a in pg.annots():
                note = (a.info.get("content") or "").replace("\r", " ").strip()
                hits = [f for f in found if f[1] == pg.number + 1 and overlaps(tuple(a.rect), f[2])]
                total += 1
                caught += bool(hits)
                checks = sorted({f[0] for f in hits})
                for c in {c.split(":")[0] for c in checks}:
                    by_check[c] = by_check.get(c, 0) + 1
                print(f"  p{pg.number + 1:<4} [{', '.join(checks) or '-- MISSED --'}]  {note[:90] or '(highlight only)'}")
    print(f"\nCaught {caught}/{total} annotations; by check: {by_check}")


if __name__ == "__main__":
    main(sys.argv[1:])
