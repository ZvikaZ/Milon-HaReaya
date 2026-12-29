"""The sources index at the book's end (the Rav's round 15, 27/12/2026, ledger 15.2; src/sources_index.py): page for
page as the table input_dict/מפתח מקורות.tsv (read from the old print's PDF): every cell the table prints is on
its page, in its order, its right edge where the old print had it (his distance from the text's right edge, within
1pt), its line at his depth (within 1pt, pressed together as sources_index.tex does), no other text; each page with
the running header "מפתח מקורות" and its tab, but the page that prints that title itself: no header text, no rule.

uv run python qa/sources_check.py [tex/milon.pdf]   exit 1 on any finding; a build without the index: a note, 0.
"""
import os
import re
import sys
import unicodedata

sys.path.insert(0, "src")
sys.path.insert(0, "qa")
sys.stdout.reconfigure(encoding="utf-8")

import pymupdf  # noqa: E402

import pages as pages_mod  # noqa: E402
import sources_index  # noqa: E402
import sources_pdf  # noqa: E402

NAME = "מפתח מקורות"
TEXT_RIGHT = 587.2 - 65.2   # our text's right edge (milon.tex's geometry: 20.7cm wide, 2.3cm margins)
LET = re.compile(r"[^\w]")
OUR_MARGIN = (45, 540)      # our text's x range and a little: the tabs outside
SRC_GAP = 3.0               # milon.tex's \milonsrcgap
DEPTH = 1.5                # pt: both sides' baselines are rounded to the point
# how our PDF gives back Times's glyphs: a letter with its point as a presentation form (NFKD splits it), lamed
# with holam as U+02C4, a combining grapheme joiner between them
GLYPHS = {"\u02c4": "ל", "\u034f": ""}


def norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", "".join(GLYPHS.get(c, c) for c in t))
    return LET.sub("", t.replace('"', "״").replace("'", "׳"))


def main():
    pdf = sys.argv[1] if len(sys.argv) > 1 else "tex/milon.pdf"
    book = pages_mod.Book(pdf)
    ours = sorted(book.sources_pages())
    if not ours:
        print("no sources index in this build (a slice or another DOCX): nothing to check")
        return 0
    table = sources_index.read()
    his = sorted({ln.page for ln in table})
    found = []
    if len(ours) != len(his):
        found.append(f"{len(ours)} pages here, {len(his)} in the table")
    printed = sources_pdf.read(pdf, set(ours), OUR_MARGIN)
    with pymupdf.open(pdf) as doc:
        for k, (p_his, p_ours) in enumerate(zip(his, ours)):
            want = [ln for ln in table if ln.page == p_his]
            got = [ln for ln in printed if ln.page == p_ours]
            label = f"PDF page {p_ours} (his page {p_his})"
            top = want[0].y
            span = want[-1].y - top
            scale = min(1.0, (sources_index.TEXT_HEIGHT - 20) / span) if span else 1.0
            wcells = [(ln.y, c) for ln in want for c in ln.cells if c.visible]
            gcells = [(ln.y, c) for ln in got for c in ln.cells]
            wtext = [norm(c.text) for _, c in wcells]
            gtext = [norm(c.text) for _, c in gcells]
            if "".join(wtext) != "".join(gtext):
                a, b = "".join(wtext), "".join(gtext)
                i = next((i for i in range(min(len(a), len(b))) if a[i] != b[i]), min(len(a), len(b)))
                found.append(f"{label}: the text differs from the table at '{a[max(0, i - 15):i + 15]}' "
                             f"(printed '{b[max(0, i - 15):i + 15]}')")
                continue
            if gcells:
                y0 = gcells[0][0] - (wcells[0][0] - top) * scale if wcells else gcells[0][0]
                prev = None     # the cell before on the same line, as printed
                for (wy, wc), (gy, gc) in zip(wcells, gcells):
                    if norm(wc.text) != norm(gc.text):
                        break       # cut otherwise (the same text): no place to compare
                    d_his, d_ours = sources_index.RIGHT - wc.right, TEXT_RIGHT - gc.right
                    pushed = d_his
                    if prev is not None and abs(prev[0] - gy) < 1:
                        # \milonsrccell: pushed left, \milonsrcgap (3pt) from the cell before, where that reaches past
                        # (by TeX's box widths: the ink may sit a point or two inside them)
                        pushed = max(d_his, TEXT_RIGHT - prev[1].left + SRC_GAP)
                    prev = (gy, gc)
                    if not d_his - 1 <= d_ours <= pushed + 1:
                        found.append(f"{label}: '{wc.text[:30]}' ends {d_ours:.1f}pt from the right, his "
                                     f"{d_his:.1f}")
                        break
                    if abs((gy - y0) - (wy - top) * scale) > DEPTH:
                        found.append(f"{label}: '{wc.text[:30]}' at depth {gy - y0:.1f}pt, his "
                                     f"{(wy - top) * scale:.1f}")
                        break
            page = doc[p_ours - 1]
            head = "".join(s["text"] for b in page.get_text("dict")["blocks"] for ln in b.get("lines", ())
                           for s in ln["spans"] if s["bbox"][3] < 80)
            named = norm(NAME) in norm(head) or norm(NAME)[::-1] in norm(head)
            if any(c.visible and norm(c.text) == norm(NAME) for ln in want for c in ln.cells):
                # the page that prints the index's own title: the number alone (the Rav, 29/12/2026, ledger 17.1)
                if named:
                    found.append(f"{label}: its running header names the title printed on it")
                if any(d["rect"].y1 < 80 and d["rect"].width > 100 and d["rect"].height < 3
                       for d in page.get_drawings()):
                    found.append(f"{label}: a header rule over the index's title")
            elif not named:
                found.append(f"{label}: no running header '{NAME}' (header: '{head[:40]}')")
            edge = "".join(s["text"] for b in page.get_text("dict")["blocks"] for ln in b.get("lines", ())
                           for s in ln["spans"] if s["bbox"][0] > TEXT_RIGHT + 10 or s["bbox"][2] < 65.2 - 10)
            # no tab where the book prints none (thumb notches instead, polythumbs' \milontabsoff; 28/12/2026)
            if not tabs_off(pdf) and \
                    not any(w in norm(edge) or w[::-1] in norm(edge) for w in norm(NAME).split() + [norm(NAME)]):
                found.append(f"{label}: no tab '{NAME}' at the edge ('{edge[:30]}')")
    for f in found:
        print(" ", f)
    print(f"{pdf}: the sources index, {len(ours)} pages; {len(found)} findings")
    return 1 if found else 0


def tabs_off(pdf) -> bool:
    """the book prints no tabs (polythumbs.sty writes \\milontabsoff to milon.aux): thumb notches instead"""
    aux = os.path.splitext(pdf)[0] + ".aux"
    return os.path.exists(aux) and "\\milontabsoff" in open(aux, encoding="utf-8", errors="replace").read()


if __name__ == "__main__":
    sys.exit(main())
