"""Check the effective-format resolver against Word itself.

Word (via COM automation) exports the DOCX to PDF; every word's font/size/bold as Word rendered it is
compared with what format_classifier.StyleResolver computes for the same word. Any disagreement is a
resolver bug: the resolver must see exactly what Word shows.

    .venv/Scripts/python.exe qa/word_render.py [--docx dict_check.docx] [--show N]

Needs Microsoft Word installed (Windows). The export is cached next to the scratch copy and redone only
when the DOCX is newer.
"""
import argparse
import collections
import os
import shutil
import sys
import tempfile

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
from word_oracle import Tok, align, word_tokens, NIKUD, WORD  # noqa: E402

import pymupdf  # noqa: E402

CACHE = os.path.join(tempfile.gettempdir(), "milon_word_render")


def export_pdf(docx_path: str) -> str:
    """Word -> PDF, on a copy (Word must not touch or lock the original)."""
    import win32com.client  # pywin32

    os.makedirs(CACHE, exist_ok=True)
    base = os.path.splitext(os.path.basename(docx_path))[0]
    copy = os.path.join(CACHE, base + ".docx")
    pdf = os.path.join(CACHE, base + ".word.pdf")
    if os.path.exists(pdf) and os.path.getmtime(pdf) > os.path.getmtime(docx_path):
        return pdf
    shutil.copyfile(docx_path, copy)
    word = win32com.client.DispatchEx("Word.Application")
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(os.path.abspath(copy), False, True)  # ConfirmConversions, ReadOnly
        doc.ExportAsFixedFormat(os.path.abspath(pdf), 17)  # wdExportFormatPDF
        doc.Close(0)
    finally:
        word.Quit()
    return pdf


def family(font: str) -> str:
    f = font.replace(" ", "")
    if "Miriam" in f:
        return "Miriam"
    if "TimesNewRoman" in f:
        return "Times"
    return font.split(",")[0].split("-")[0]


def pdf_words(pdf: str):
    out = []
    for pg in pymupdf.open(pdf):
        # fonts without a bold face (Miriam) are made bold by drawing the glyphs once more as a stroke
        strokes = [pymupdf.Rect(t["bbox"]) for t in pg.get_texttrace() if t["type"] == 1]
        for b in pg.get_text("dict")["blocks"]:
            for line in b.get("lines", []):
                for s in line["spans"]:
                    text = NIKUD.sub("", s["text"])
                    r = pymupdf.Rect(s["bbox"])
                    stroked = any((r & st).get_area() > 0.5 * r.get_area() for st in strokes if r.intersects(st))
                    bold = "Bold" in s["font"] or bool(s["flags"] & 16) or stroked
                    for w in WORD.findall(text):
                        out.append(Tok(w, family(s["font"]), round(s["size"] * 2) / 2, bold, pg.number + 1))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="dict_check.docx")
    ap.add_argument("--show", type=int, default=30)
    args = ap.parse_args()
    path = os.path.join("input_dict", args.docx)
    pdf = export_pdf(path)
    a = [Tok(t.word, family(t.font), t.size, t.bold, t.where) for t in word_tokens(path, 100)]
    b = pdf_words(pdf)
    pairs = align(a, b)
    print(f"resolver words {len(a)}, Word-rendered words {len(b)}, aligned {len(pairs)}")
    bad = collections.Counter()
    shown = 0
    for i, j in pairs:
        font_ok = a[i].font == b[j].font or b[j].font not in ("Times", "Miriam")  # Word substituted a missing font
        if not font_ok or (a[i].size, a[i].bold) != (b[j].size, b[j].bold):
            key = ((a[i].font, a[i].size, a[i].bold), (b[j].font, b[j].size, b[j].bold))
            bad[key] += 1
            if shown < args.show:
                shown += 1
                print(f"  para {a[i].where} {a[i].word!r}: resolver {key[0]} Word {key[1]} (page {b[j].where})")
    print(f"\n{sum(bad.values())} of {len(pairs)} words differ")
    for (r, w), n in bad.most_common():
        print(f"  {n:6d}  resolver {r}  Word {w}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
