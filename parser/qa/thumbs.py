"""Every side thumb's text fits its black tab, and stays EDGE away from the paper's edge (the printed sheets are
trimmed: text near the edge may be cut). Per distinct thumb (text, side): the white text's box (fancytabs prints the
thumb's text white) against the tab, measured on the rendered page along the text's middle row (pymupdf's
get_drawings doesn't see the tab's fill), and never wider than the tab's set width, TAB.

    uv run python qa/thumbs.py [tex/milon.pdf] [--all]

Exit 1 on any thumb that doesn't fit. Until Nov 2026 "תיאורים אלהיים" was wider than its tab, and 13 more names
came within 8pt of the paper's edge (tex.baseline: 1-7pt): input_tex/polythumbs.sty now sets a long name on two
lines at 9pt.
"""
import sys

import pymupdf

DPI = 144
TAB = 53.86  # pt: \fancytabsWidth{1.9cm}
EDGE = 13.8  # pt between the text and the paper's edge (5mm = 14.2pt, the Rav's answer 27 of 26/11/2026; 3mm
             # until then), less rounding
args = sys.argv[1:]
show_all = "--all" in args
args = [a for a in args if a != "--all"]
pdf = args[0] if args else "tex/milon.pdf"
doc = pymupdf.open(pdf)
W = doc[0].rect.width
seen = {}
for n, page in enumerate(doc, 1):
    spans = [s for b in page.get_text("dict")["blocks"] for line in b.get("lines", ()) for s in line["spans"]
             if s["color"] == 0xFFFFFF and s["text"].strip()]
    if not spans:
        continue
    x0, y0 = min(s["bbox"][0] for s in spans), min(s["bbox"][1] for s in spans)
    x1, y1 = max(s["bbox"][2] for s in spans), max(s["bbox"][3] for s in spans)
    text = " ".join(s["text"].strip() for s in spans)
    side = "L" if x0 < W / 2 else "R"
    if (text, side) in seen:
        continue
    # the black run along the text's middle row, from the paper's edge; the text's own white breaks it
    ym = (y0 + y1) / 2
    pix = page.get_pixmap(dpi=DPI, clip=pymupdf.Rect(0, ym - 0.5, W, ym + 0.5))
    dark = [sum(pix.pixel(i, pix.height // 2)[:3]) < 150 for i in range(pix.width)]
    if side == "R":
        dark = dark[::-1]
    k = 0
    while k < len(dark) and (dark[k] or k < 3):  # a few px of anti-aliasing at the edge aside
        k += 1
    while k < len(dark):
        j = k
        while j < len(dark) and not dark[j]:
            j += 1
        if j < len(dark) and (j - k) * 72 / DPI < 12:  # a gap between letters, black after it
            while j < len(dark) and dark[j]:
                j += 1
            k = j
        else:
            break
    tab = min(k * 72 / DPI, TAB)
    inner = (W - x0) if side == "R" else x1  # the text's far edge, from the paper's edge
    outer = (W - x1) if side == "R" else x0
    seen[(text, side)] = (n, tab, x1 - x0, outer, tab - inner)
bad = 0
for (text, side), (n, tab, tw, outer, inner) in sorted(seen.items(), key=lambda kv: kv[1][0]):
    ok = outer >= EDGE and inner >= 1
    bad += not ok
    if show_all or not ok:
        print(f"{'ok ' if ok else 'CUT'} PDF p{n:<4} {side} tab {tab:5.1f}pt text {tw:5.1f}pt  from the paper's edge "
              f"{outer:5.1f}, inside {inner:5.1f}  {text}")
print(f"{pdf}: {len(seen)} distinct thumbs, {bad} not fitting their tab {EDGE:.0f}pt from the paper's edge")
sys.exit(1 if bad else 0)
