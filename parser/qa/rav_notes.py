"""Mark where a PDF for the Rav deliberately departs from the Word formatting, for the user to verify.

The book follows Word's look except for a few deliberate rules. The user confirms those spots with the
Rav explicitly, so every occurrence is listed and highlighted in a review copy (the clean PDF is what
the Rav gets):

  yellow  "fake headword": an 11pt bold phrase in the middle of a paragraph prints as 10pt bold
          emphasis (analyze_and_fix fake_subject rule)
  blue    8pt bold in Word prints 9pt bold (there is no 8pt bold command)
  green   a [...] source left at 10pt in Word inside a normal definition prints 9pt like other sources
  red     any other departure from Word the oracle found: check it (a parser issue, or alignment noise)

    .venv/Scripts/python.exe qa/rav_notes.py [--pdf tex/milon.pdf] [--percent 20] [--docx NAME]

Writes <pdf>.review.pdf (annotated copy) and <pdf>.review.txt (the list, by page).
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
from word_oracle import align, deviations, pdf_tokens, word_tokens  # noqa: E402

import pymupdf  # noqa: E402

KINDS = {
    "fake_headword": ("yellow", (1.0, 0.9, 0.1),
                      "כותרת מדומה: 11 מודגש באמצע פסקה (בוורד) מודפס 10 מודגש"),
    "bold8": ("blue", (0.3, 0.7, 1.0), "8 מודגש בוורד מודפס 9 מודגש (אין גופן 8 מודגש)"),
    "source10": ("green", (0.4, 0.9, 0.4), "מקור בגודל 10 בוורד (בתוך הגדרה רגילה) מודפס 9 כשאר המקורות"),
    "other": ("red", (1.0, 0.35, 0.35), "שונה מהוורד - לבדוק"),
}


def kind_of(d) -> str:
    wf, ws, wb = d.word_key
    pf, ps, pb = d.pdf_key
    if (wf, ws, wb) == ("Times", 11.0, True) and (ps, pb) == (10.0, True):
        return "fake_headword"
    if (ws, wb) == (8.0, True) and (ps, pb) == (9.0, True):
        return "bold8"
    if (wf, ws, wb) == ("Times", 10.0, False) and (pf, ps, pb) == ("Times", 9.0, False):
        return "source10"  # analyze_and_fix: a [...] left at 10pt inside a normal definition
    return "other"


def fmt(key) -> str:
    f, s, b = key
    return f"{f} {s:g}{' bold' if b else ''}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default="tex/milon.pdf")
    ap.add_argument("--percent", type=int, default=100, help="the --percent the PDF was built with")
    args = ap.parse_args()

    a = word_tokens(os.path.join("input_dict", args.docx), args.percent)
    b = pdf_tokens(args.pdf)
    devs = deviations(a, b, align(a, b))

    doc = pymupdf.open(args.pdf)
    by_kind = collections.defaultdict(list)
    for d in devs:
        k = kind_of(d)
        by_kind[k].append(d)
        _, color, note = KINDS[k]
        page = doc[d.page - 1]
        for r in d.rects:
            annot = page.add_highlight_annot(pymupdf.Rect(r))
            annot.set_colors(stroke=color)
            annot.set_info(title=k, content=f"{note}\n{' '.join(d.words)}\nWord: {fmt(d.word_key)} / PDF: {fmt(d.pdf_key)}")
            annot.update()
    base = os.path.splitext(args.pdf)[0]
    doc.save(base + ".review.pdf")

    lines = [f"{args.pdf}: {len(devs)} places where the print departs from Word", ""]
    for k in KINDS:
        color, _, note = KINDS[k][0], None, KINDS[k][2]
        items = by_kind.get(k, [])
        lines.append(f"== {k} ({color}): {len(items)} - {note}")
        for d in sorted(items, key=lambda d: d.page):
            lines.append(f"  page {d.page:4d}  {' '.join(d.words)}   (Word {fmt(d.word_key)} -> PDF {fmt(d.pdf_key)})")
        lines.append("")
    with open(base + ".review.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print("\n".join(lines[:1] + [ln for ln in lines if ln.startswith("==")]))
    print(f"wrote {base}.review.pdf and {base}.review.txt")


if __name__ == "__main__":
    main()
