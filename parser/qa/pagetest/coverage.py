"""Where did the footnote marks land? For each footnote: the page of its mark and how many body lines follow
the mark's line on that page (0 = the mark is on the last line of the page). Shows that a sweep scenario
really moved the mark through the bottom of the page.

    uv run python qa/pagetest/coverage.py <build dir> [--per-footnote]
"""
import collections
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pdftext  # noqa: E402


def mark_positions(d):
    d = Path(d)
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    pages = pdftext.load(str(d / "milon.pdf"))
    where = {}
    for p in pages:
        body = [ln for ln in p.lines if ln.area == "B"]
        for i, ln in enumerate(body):
            for t, _, _ in ln.tokens()[0]:
                where[t] = (p.number, len(body) - 1 - i)
    out = []
    for f in man["footnotes"]:
        if f["anchor"] in where:
            page, after = where[f["anchor"]]
            out.append((f["label"], f["num"], f["lines"], page, after))
    return out


if __name__ == "__main__":
    pos = mark_positions(sys.argv[1])
    hist = collections.Counter(min(a, 99) for *_, a in pos)
    print(f"{len(pos)} footnotes; body lines after the mark's line on its page -> count:")
    print("   " + ", ".join(f"{k}: {hist[k]}" for k in sorted(hist)))
    if "--per-footnote" in sys.argv:
        for label, num, lines, page, after in pos:
            print(f"   {label:12} fn {num} ({lines} lines): page {page}, {after} lines after it")
