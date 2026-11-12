"""Compare two builds of the book: what changed in print, shown side by side.

A pure pixel diff stops being useful after the first changed line, because everything after it reflows.
So pages are compared both ways:
  1. pixels: pages that are identical in both PDFs (same index) are counted and skipped;
  2. content: the body words of both PDFs are aligned by text, and every word whose look changed
     (font/size/bold), or that exists in only one PDF, is highlighted. Pages are paired by the words they
     share, so the comparison follows the reflow.

    .venv/Scripts/python.exe qa/compare_pdfs.py OLD.pdf NEW.pdf [--out compare.pdf]

Output: compare.pdf, a summary page and then one wide page per changed page pair, OLD on the left and NEW
on the right:  orange = same word, different look;  red = only in OLD;  green = only in NEW.
Also compare.txt: every change with its words (Hebrew) and pages. Body text only (headings, running
headers and footnote areas are not compared word by word, but show in the page images).
"""
import argparse
import collections
import os
import sys

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
from word_oracle import align, pdf_tokens  # noqa: E402

import pymupdf  # noqa: E402

ORANGE, RED, GREEN = (1.0, 0.6, 0.0), (1.0, 0.2, 0.2), (0.2, 0.8, 0.2)
GAP, TOP = 24, 30  # points between the two pages / for the labels above them


def identical_pages(old, new, dpi=40):
    same = []
    for i in range(min(len(old), len(new))):
        a = old[i].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY).samples
        b = new[i].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY).samples
        if a == b:
            same.append(i + 1)
    return same


def fmt(key):
    f, s, b = key
    return f"{f} {s:g}{' bold' if b else ''}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    out = args.out or os.path.join(os.path.dirname(args.new) or ".", "compare.pdf")

    old, new = pymupdf.open(args.old), pymupdf.open(args.new)
    same = set(identical_pages(old, new))

    a, b = pdf_tokens(args.old), pdf_tokens(args.new)
    pairs = align(a, b)
    marks_old = collections.defaultdict(list)  # page -> [(rect, color)]
    marks_new = collections.defaultdict(list)
    pairing = collections.defaultdict(collections.Counter)  # new page -> old pages sharing its words
    changes = []  # (new page, old page, kind, words, detail)
    matched_a, matched_b = set(), set()
    for i, j in pairs:
        matched_a.add(i)
        matched_b.add(j)
        pa, pb = a[i].where[0], b[j].where[0]
        pairing[pb][pa] += 1
        if a[i].key != b[j].key:
            marks_old[pa].append((a[i].where[1], ORANGE))
            marks_new[pb].append((b[j].where[1], ORANGE))
            changes.append((pb, pa, "look", a[i].word, f"{fmt(a[i].key)} -> {fmt(b[j].key)}"))
    for i, t in enumerate(a):
        if i not in matched_a:
            marks_old[t.where[0]].append((t.where[1], RED))
            changes.append((None, t.where[0], "only old", t.word, fmt(t.key)))
    for j, t in enumerate(b):
        if j not in matched_b:
            marks_new[t.where[0]].append((t.where[1], GREEN))
            changes.append((t.where[0], None, "only new", t.word, fmt(t.key)))

    # page pairs to show: every new page with a mark, next to the old page it shares most words with;
    # plus old pages with marks that no shown pair covers
    shown = []
    for pn in sorted(set(marks_new) | {pb for pb, pa, *_ in changes if pb and pa}):
        po = pairing[pn].most_common(1)[0][0] if pairing[pn] else None
        shown.append((po, pn))
    covered = {po for po, _ in shown}
    for po in sorted(set(marks_old) - covered):
        pn = next((p for p, c in pairing.items() if po in c), None)
        shown.append((po, pn))
    shown = sorted(set(shown), key=lambda p: (p[1] or 0, p[0] or 0))

    w, h = new[0].rect.width, new[0].rect.height
    res = pymupdf.open()
    # summary page
    kinds = collections.Counter(k for _, _, k, _, _ in changes)
    looks = collections.Counter(d for _, _, k, _, d in changes if k == "look")
    lines = [f"OLD: {args.old}  ({len(old)} pages)", f"NEW: {args.new}  ({len(new)} pages)", "",
             f"pixel-identical pages (same index): {len(same)} of {min(len(old), len(new))}",
             f"body words: old {len(a)}, new {len(b)}, aligned {len(pairs)}",
             f"changed words: {kinds['look']} look (orange), {kinds['only old']} only in old (red), "
             f"{kinds['only new']} only in new (green)", "", "look changes (old -> new):"]
    lines += [f"   {n:5d}  {d}" for d, n in looks.most_common(20)]
    lines += ["", f"{len(shown)} page pairs follow (OLD left, NEW right). Words: see {os.path.basename(out)[:-4]}.txt"]
    sp = res.new_page(width=2 * w + GAP, height=h + TOP)
    sp.insert_textbox(pymupdf.Rect(40, 40, 2 * w, h), "\n".join(lines), fontsize=11, fontname="cour")
    for po, pn in shown:
        page = res.new_page(width=2 * w + GAP, height=h + TOP)
        for src, pno, x, marks, label in ((old, po, 0, marks_old, "OLD"), (new, pn, w + GAP, marks_new, "NEW")):
            if pno is None:
                page.insert_text((x + 20, 20), f"{label}: -", fontsize=12)
                continue
            page.show_pdf_page(pymupdf.Rect(x, TOP, x + w, TOP + h), src, pno - 1)
            page.draw_rect(pymupdf.Rect(x, TOP, x + w, TOP + h), color=(0.6, 0.6, 0.6), width=0.5)
            n = len(marks.get(pno, []))
            page.insert_text((x + 20, 20), f"{label} page {pno}   ({n} marked)", fontsize=12)
            for (x0, y0, x1, y1), color in marks.get(pno, []):
                page.draw_rect(pymupdf.Rect(x + x0, TOP + y0, x + x1, TOP + y1), color=color, fill=color,
                               fill_opacity=0.3, width=0.6)
    res.save(out)

    with open(out[:-4] + ".txt", "w", encoding="utf-8") as f:
        f.write("\n".join(lines[:6]) + "\n\n")
        for pn, po, kind, word, detail in sorted(changes, key=lambda c: (c[0] or 0, c[1] or 0)):
            f.write(f"new p{pn or '-':<4} old p{po or '-':<4} {kind:9} {word:20} {detail}\n")
    print("\n".join(lines))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
