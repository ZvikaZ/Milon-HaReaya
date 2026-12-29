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


TITLE = 22  # pt: a title page's title (KOMA's part titles 24.8pt, its chapter titles 23.9, the book's name)


def title_notches(aux_text: str, drawn: list) -> int:
    """a section's notch sits on its title page (the Rav's answer 69, 29/12/2026: "כן. על עמוד השער"): a tab text whose
    first header follows a title page (after the last header with another text) has its notch on that page; of two
    (מדורים, then תורה; נספחות, then its first part's) the one naming it; א, the first text, on the book's title page. A letter and the sources
    index have no title page. Returns the number of findings."""
    import re
    heads = sorted({(int(p), t.strip()) for _s, p, t in re.findall(r"\\milonnotch\{(\d+)\}\{(\d+)\}\{([^}]*)\}", aux_text)
                    if t.strip()})
    titles = [n for n, page in enumerate(doc, 1)
              if any(s["size"] >= TITLE and s["text"].strip() for b in page.get_text("dict")["blocks"]
                     for line in b.get("lines", ()) for s in line["spans"])]
    at = {t: p for p, t in drawn}
    bad = on_title = 0
    before = (0, "")
    for p, t in heads:
        if t != before[1]:
            own = [n for n in titles if before[0] < n <= p]
            if own:
                named = [n for n in own if set(t.split()) & set(doc[n - 1].get_text().split())]
                own = named or own
                on_title += 1
                if at.get(t) != own[-1]:
                    bad += 1
                    print(f"NOT ON ITS TITLE PAGE: the notch of {t} is on PDF p{at.get(t)}, its title page is p{own[-1]}")
        before = (p, t)
    print(f"notches of sections with a title page: {on_title}, {bad} not on it")
    return bad


def notches(aux_text: str) -> int:
    """the book without tabs, with printed notches (polythumbs' \\milontabsoff, 28/12/2026): every tab text has its
    notch (\\milonnotchdrawn) on an odd (left-hand) PDF page, a brown half disc at the left edge, all of one size;
    each name's lines at one size (8.19). The name's distance from the paper's edge is printed, not tested (the Rav's
    question 66 of file 14). Returns the number of findings."""
    import re
    texts = {t.strip() for _s, _p, t in re.findall(r"\\milonnotch\{(\d+)\}\{(\d+)\}\{([^}]*)\}", aux_text) if t.strip()}
    drawn = [(int(p), t.strip()) for _n, p, t in re.findall(r"\\milonnotchdrawn\{(\d+)\}\{(\d+)\}\{([^}]*)\}", aux_text)]
    bad = 0
    for t in sorted(texts - {t for _p, t in drawn}):
        bad += 1
        print(f"NO NOTCH for {t}")
    discs, near = set(), []
    for p, t in drawn:
        page = doc[p - 1]
        if p % 2 == 0:
            bad += 1
            print(f"RIGHT-HAND PDF p{p}: the notch of {t}")
        brown = [d["rect"] for d in page.get_drawings() if d.get("fill") and d["rect"].x0 < 0.5
                 and abs(d["fill"][0] - 0x88 / 255) < 0.02 and abs(d["fill"][1] - 0x50 / 255) < 0.02]
        if not brown:
            bad += 1
            print(f"NO DISC PDF p{p}: {t}")
            continue
        discs |= {(round(r.width, 1), round(r.height, 1)) for r in brown}
        spans = [s for b in page.get_text("dict")["blocks"] for line in b.get("lines", ()) for s in line["spans"]
                 if s["color"] == 0xFFFFFF and s["text"].strip() and s["bbox"][0] < brown[0].x1]
        if len({round(s["size"], 1) for s in spans}) > 1:
            bad += 1
            print(f"SIZES PDF p{p} {t}: {sorted({round(s['size'], 1) for s in spans})}")
        # (29/12/2026: discs drawn off the page, with no name to be seen, passed until then)
        shown = "".join(s["text"] for s in spans)
        if not all(ch in shown for w in t.split() for ch in w) or \
                not any(r.y0 > 0 and r.y1 < page.rect.height and r.x1 > 10 for r in brown):
            bad += 1
            print(f"NOT SEEN PDF p{p}: the notch of {t} (its name reads {shown!r}, its disc {brown})")
        if spans:
            near.append((min(s["bbox"][0] for s in spans), p, t))
    bad += title_notches(aux_text, drawn)
    if len({d[1] for d in discs}) > 1:
        bad += 1
        print(f"DISCS not one size: {sorted(discs)}")
    if near:
        lo = min(near)
        print(f"notches: {len(drawn)} printed, disc {sorted(discs)} pt; the nearest name to the paper's edge "
              f"{lo[0] / 72 * 25.4:.1f}mm (PDF p{lo[1]} {lo[2]})")
    return bad


import os  # noqa: E402
aux = os.path.join(os.path.dirname(pdf) or ".", "milon.aux")
if os.path.exists(aux) and "\\milontabsoff" in open(aux, encoding="utf-8", errors="replace").read():
    found = notches(open(aux, encoding="utf-8", errors="replace").read())
    print(f"{pdf}: no tabs (thumb notches), {found} findings (a tab text without its notch, a notch on a right-hand "
          f"page or without its disc, discs of more than one size, a name's lines in two sizes)")
    sys.exit(1 if found else 0)
seen = {}
heights, mixed = [], []   # (height pt, PDF page, text) of each distinct tab; two-line names in two sizes
HEIGHT_TOL = 1.0          # pt (pixels at 144 dpi: 0.5pt)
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
    # the tab's height: the black run down a pixel column 3pt from the paper's edge, through the text's middle
    xe = W - 3 if side == "R" else 3
    col = page.get_pixmap(dpi=DPI, clip=pymupdf.Rect(xe - 0.5, 0, xe + 0.5, page.rect.height))
    dk = [sum(col.pixel(col.width // 2, j)[:3]) < 150 for j in range(col.height)]
    j0 = j1 = int(ym * DPI / 72)
    if 0 <= j0 < len(dk) and dk[j0]:
        while j0 > 0 and dk[j0 - 1]:
            j0 -= 1
        while j1 + 1 < len(dk) and dk[j1 + 1]:
            j1 += 1
        heights.append(((j1 - j0 + 1) * 72 / DPI, n, text))
    # (a line scaled down by \resizebox keeps its font's size in the PDF's text: compared by the lines' heights)
    sizes = sorted({round(s["bbox"][3] - s["bbox"][1], 1) for s in spans})
    if len(spans) > 1 and sizes[-1] - sizes[0] > 0.3:
        mixed.append((n, text, sizes))
bad = 0
# one tab height for the whole book, in both volumes (the Rav, 2/12/2026, ledger 8.3: "הלשונית צריכה לעבור
# "דיאטה"  גודל הלשוניות ששלחת בפעם הקודמת היה טוב ורצוי": the 24/11 book, one volume, its tabs sharing the edge)
if heights:
    lo, hi = min(heights), max(heights)
    print(f"tab heights: {lo[0]:.1f}-{hi[0]:.1f}pt ({len(heights)} tabs)")
    if hi[0] - lo[0] > HEIGHT_TOL:
        bad += 1
        print(f"TABS not one height: {lo[0]:.1f}pt (PDF p{lo[1]} {lo[2]}) to {hi[0]:.1f}pt (PDF p{hi[1]} {hi[2]})")
# a name on two lines: both lines at one size (8.19: "גודל הגופן ב'אישיותיות' צריך להיות זהה לגודל הגופן של
# המלה 'מדרגות'")
for n, text, ss in mixed:
    bad += 1
    print(f"SIZES PDF p{n} {text}: its lines at {ss}pt")
for (text, side), (n, tab, tw, outer, inner) in sorted(seen.items(), key=lambda kv: kv[1][0]):
    ok = outer >= EDGE and inner >= 1
    bad += not ok
    if show_all or not ok:
        print(f"{'ok ' if ok else 'CUT'} PDF p{n:<4} {side} tab {tab:5.1f}pt text {tw:5.1f}pt  from the paper's edge "
              f"{outer:5.1f}, inside {inner:5.1f}  {text}")
print(f"{pdf}: {len(seen)} distinct thumbs, {bad} findings (a tab not fitting {EDGE:.0f}pt from the paper's edge, "
      f"tabs of more than one height, a name's lines in two sizes)")
sys.exit(1 if bad else 0)
