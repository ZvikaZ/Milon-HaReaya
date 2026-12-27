"""The 7th edition's mark (ledger 15.4, src/edition.py): every word Word shows green (70AD47) or in Calibri Light
prints in Calibri Light, and no other word does.

    uv run python qa/edition_check.py [--docx NAME] [--pdf tex/milon.pdf]

Words are compared as letters only (quote marks, punctuation and points aside), each counted as many times as it
appears. Exit 1 on any finding."""
import argparse
import os
import re
import sys
from collections import Counter

sys.path.insert(0, "src")
sys.stdout.reconfigure(encoding="utf-8")
import docx  # noqa: E402
import pymupdf  # noqa: E402

import edition  # noqa: E402
import hyperlinks  # noqa: E402
from format_classifier import StyleResolver  # noqa: E402

LETTERS = re.compile(r"[א-תA-Za-z0-9]+")


def words(text: str):
    return ["".join(LETTERS.findall(w)) for w in text.split() if LETTERS.search(w)]


def docx_words(path: str) -> Counter:
    doc = docx.Document(path)
    hyperlinks.unwrap_document(doc)
    res = StyleResolver(doc)
    out = Counter()
    for p in doc.paragraphs:
        new = "".join(r.text if edition.is_new(r, res.resolve(r, p, "font")) else " " for r in p.runs)
        out.update(words(new))
    return out


def pdf_words(path: str) -> Counter:
    out = Counter()
    for page in pymupdf.open(path):
        for b in page.get_text("dict")["blocks"]:
            for ln in b.get("lines", ()):
                text = "".join(s["text"] if "calibri" in s["font"].lower() else " " for s in ln["spans"])
                out.update(words(text))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default=os.path.join("tex", "milon.pdf"))
    a = ap.parse_args()
    want, got = docx_words(os.path.join("input_dict", a.docx)), pdf_words(a.pdf)
    # a word may come out of the PDF in visual order: take its reverse where that is what Word has
    for w in list(got):
        if w not in want and w[::-1] in want:
            got[w[::-1]] += got.pop(w)
    missing, extra = want - got, got - want
    for w, n in sorted(missing.items()):
        print(f"not in Calibri Light: {w} ×{n}")
    for w, n in sorted(extra.items()):
        print(f"in Calibri Light, not the 7th edition's in Word: {w} ×{n}")
    findings = sum(missing.values()) + sum(extra.values())
    print(f"7th edition: {sum(want.values())} words in Word; {findings} findings")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
