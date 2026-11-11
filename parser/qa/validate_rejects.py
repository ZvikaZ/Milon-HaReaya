"""Validate the rules against Rav Kalner's annotated reviews: does each of his notes get caught?

    python qa/validate_rejects.py [tex.golden.short/rejects*.pdf ...]

For every highlight annotation, report which rule findings overlap it (same page, nearby box).
"""
import glob
import sys

import pymupdf

import pdfmodel
import rules

PAD = 8.0  # points of slack around an annotation box


def overlaps(a, b, pad=PAD):
    return not (a[2] + pad < b[0] or b[2] + pad < a[0] or a[3] + pad < b[1] or b[3] + pad < a[1])


def main(paths):
    caught = total = 0
    for path in paths:
        findings = rules.run_all(pdfmodel.load(path))
        doc = pymupdf.open(path)
        print(f"\n===== {path}: {len(findings)} findings")
        for pg in doc:
            for a in pg.annots():
                note = (a.info.get("content") or "").replace("\r", " ").strip()
                hits = [f for f in findings if f.page == pg.number + 1 and overlaps(tuple(a.rect), f.bbox)]
                total += 1
                caught += bool(hits)
                tag = ", ".join(sorted({f.rule for f in hits})) or "-- MISSED --"
                print(f"  p{pg.number + 1:<4} [{tag}]  {note[:90] or '(highlight only)'}")
    print(f"\nCaught {caught}/{total} annotations")


if __name__ == "__main__":
    main(sys.argv[1:] or sorted(glob.glob("tex.golden.short/rejects*.pdf")))
