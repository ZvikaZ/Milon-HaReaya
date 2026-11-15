"""Word-as-oracle check: compare every word's size/weight/font in the PDF with what it has in the DOCX.

The Rav's reference is Word ("ראה בוורד"): a word that is 11pt bold in Word should look like a
headword in the book, a 9pt word like רצי"ה text, etc. This aligns the two word sequences and
reports where the PDF rendering departs from the Word formatting.

    .venv/Scripts/python.exe qa/word_oracle.py [--docx NAME] [--pdf tex/milon.pdf] [--percent N] [--footnotes]

The body's list is for reading (the book departs from Word on purpose in places: qa/rav_notes.py). With
--footnotes it is pass/fail: exit code 1 on any footnote word whose weight differs from Word's.

Word side: for Hebrew, Word uses the complex-script properties (szCs, bCs, rFonts/@cs), resolved
run -> character style chain -> paragraph style chain -> document defaults.
"""
import argparse
import collections
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
import parse  # noqa: E402,F401  (puts the patched python-docx on sys.path)
import docx  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

import pdfmodel  # noqa: E402
from format_classifier import StyleResolver  # noqa: E402

NIKUD = re.compile(r"[֑-ׇ]")
WORD = re.compile(r"[א-ת]+")
FALSE = {"0", "false", "off", "none"}


@dataclass
class Tok:
    word: str
    font: str
    size: float
    bold: bool
    where: object = None  # docx paragraph index, or pdf (page, bbox)

    @property
    def key(self) -> Tuple[str, float, bool]:
        return (self.font, self.size, self.bold)


# ---------------------------------------------------------------- Word side
def word_tokens(docx_path: str, percent: int) -> List[Tok]:
    document = docx.Document(docx_path)
    res = StyleResolver(document)
    paragraphs = document.paragraphs
    limit = (len(paragraphs) * percent) // 100 + 1
    out = []
    for idx, p in enumerate(paragraphs[:limit + 1]):
        for run in p.runs:
            text = NIKUD.sub("", run.text)
            if not WORD.search(text):
                continue
            size = res.format(run, p)[1]
            bold = bool(res.resolve(run, p, "bold"))
            font = res.resolve(run, p, "font") or "?"
            for w in WORD.findall(text):
                out.append(Tok(w, font, size, bold, idx))
    _merge_split_words(out, lambda t: t.where)
    return out


def _merge_split_words(toks: List[Tok], unit) -> None:
    """Nothing to do for now: a word split across runs stays split on both sides (the PDF splits it into
    spans the same way), and the aligner tolerates the rare mismatch."""


# ---------------------------------------------------------------- PDF side
def pdf_tokens(pdf_path: str) -> List[Tok]:
    out = []
    for page in pdfmodel.load(pdf_path):
        # reading order: segments between full-width headings; in each, right column then left column
        for top, bottom in page.segments():
            for col in ("R", "L"):
                for ln in page.column(col):
                    if top < ln.baseline <= bottom:
                        for s in ln.spans:
                            if s.is_mark:
                                continue
                            for w in WORD.findall(NIKUD.sub("", s.text)):
                                out.append(Tok(w, s.family, round(s.size, 1), s.bold, (page.number, s.bbox)))
    return out


# ---------------------------------------------------------------- alignment
def align(a: List[Tok], b: List[Tok], n: int = 5) -> List[Tuple[int, int]]:
    """Patience-style alignment: anchor on n-word sequences that occur exactly once in each text,
    keep the longest chain of anchors that is increasing on both sides (so text the PDF prints in a
    different order is skipped, not allowed to derail everything after it), then extend each anchor
    forward over equal words."""
    import bisect
    aw, bw = [t.word for t in a], [t.word for t in b]

    def unique_grams(w):
        seen = collections.Counter(tuple(w[k:k + n]) for k in range(len(w) - n + 1))
        return {tuple(w[k:k + n]): k for k in range(len(w) - n + 1) if seen[tuple(w[k:k + n])] == 1}

    ua, ub = unique_grams(aw), unique_grams(bw)
    anchors = sorted((ua[g], ub[g]) for g in ua.keys() & ub.keys())
    # longest increasing subsequence on the b positions (anchors are sorted by a position)
    tails, tails_idx, prev = [], [], [-1] * len(anchors)
    for k, (_, jb) in enumerate(anchors):
        p = bisect.bisect_left(tails, jb)
        if p == len(tails):
            tails.append(jb)
            tails_idx.append(k)
        else:
            tails[p] = jb
            tails_idx[p] = k
        prev[k] = tails_idx[p - 1] if p else -1
    chain, k = [], tails_idx[-1] if tails_idx else -1
    while k >= 0:
        chain.append(anchors[k])
        k = prev[k]
    chain.reverse()
    pairs, last_i, last_j = [], -1, -1
    for ia, jb in chain:
        if ia <= last_i or jb <= last_j:
            continue
        while ia < len(aw) and jb < len(bw) and aw[ia] == bw[jb]:
            pairs.append((ia, jb))
            ia += 1
            jb += 1
        last_i, last_j = ia - 1, jb - 1
    return pairs


def align_greedy(a: List[Tok], b: List[Tok], window: int = 400, anchor: int = 4) -> List[Tuple[int, int]]:
    """Greedy alignment with resynchronisation: pair equal words; on a mismatch, find the nearest
    position where `anchor` consecutive words agree again (within `window`), skipping the gap."""
    import bisect
    pairs, i, j = [], 0, 0
    aw, bw = [t.word for t in a], [t.word for t in b]
    where = collections.defaultdict(list)  # word -> sorted positions in b
    for k, w in enumerate(bw):
        where[w].append(k)
    while i < len(a) and j < len(b):
        if aw[i] == bw[j]:
            pairs.append((i, j))
            i += 1
            j += 1
            continue
        best = None  # (cost, ii, jj): cheapest skip on both sides that re-establishes `anchor` equal words
        for di in range(window):
            if best and di >= best[0]:
                break
            ii = i + di
            if ii + anchor > len(a):
                break
            pos = where.get(aw[ii], [])
            for k in range(bisect.bisect_left(pos, j), len(pos)):  # by index: slicing copies huge lists
                jj = pos[k]
                if jj - j >= window or (best and di + jj - j >= best[0]):
                    break
                if bw[jj:jj + anchor] == aw[ii:ii + anchor]:
                    best = (di + jj - j, ii, jj)
                    break
        if not best:
            i += 1  # Word text with no counterpart nearby (e.g. a heading the PDF prints elsewhere)
            continue
        _, i, j = best
    return pairs


# ---------------------------------------------------------------- deviations
MIRIAM_UP = {7.0: 8.0, 8.0: 9.0, 9.0: 11.0}  # the תלמידים (Miriam) material is set one step larger


def expected(w: Tok) -> Tuple[str, float, bool]:
    """How a Word run should look in the PDF: Times keeps its size and weight; Miriam goes one step up."""
    if w.font == "Miriam":
        return ("Miriam", MIRIAM_UP.get(w.size, w.size + 1), w.bold)
    return ("Times", w.size, w.bold)


@dataclass
class Deviation:
    page: int
    bbox: tuple
    words: List[str]
    word_key: tuple
    pdf_key: tuple
    docx_para: int
    rects: List[tuple] = field(default_factory=list)  # the PDF spans holding the words

    @property
    def kind(self) -> str:
        (wf, ws, wb), (pf, ps, pb) = self.word_key, self.pdf_key
        parts = []
        if ps != expected_size(wf, ws):
            parts.append("smaller" if ps < expected_size(wf, ws) else "bigger")
        if pb != wb:
            parts.append("bolded" if pb else "un-bolded")
        return "+".join(parts) or "font"

    def describe(self) -> str:
        (wf, ws, wb), (pf, ps, pb) = self.word_key, self.pdf_key
        return (f"p{self.page} {' '.join(self.words)[:60]!r}: Word {wf} {ws:g}{' bold' if wb else ''}"
                f" -> PDF {pf} {ps:g}{' bold' if pb else ''}")


def expected_size(font, size):
    return MIRIAM_UP.get(size, size + 1) if font == "Miriam" else size


# Word sizes the book deliberately normalizes (headings/odd sizes in Word set as body text)
IGNORE_WORD_SIZES = {11.0: {False}, 12.0: {False, True}}  # 11/12pt non-bold (and 12 bold) -> body text


def deviations(a: List[Tok], b: List[Tok], pairs) -> List[Deviation]:
    out: List[Deviation] = []
    for i, j in pairs:
        w, p = a[i], b[j]
        wk = (("Miriam" if w.font == "Miriam" else "Times"), w.size, w.bold)
        if w.font not in ("Miriam",) and w.size in IGNORE_WORD_SIZES and w.bold in IGNORE_WORD_SIZES[w.size]:
            continue
        if w.font not in ("Times New Roman", "Miriam", "?"):
            continue  # other Word fonts (Hadassah, QFrank...) are deliberately set in Times
        if "Stam" in p.font:
            continue  # the first letter of a headword in section אותיות is set in Stam (\stamletter)
        if p.key == expected(w):
            continue
        if wk == ("Times", 10.0, True) and p.key == ("Times", 11.0, True):
            continue  # a רצי"ה headword (10B opening a line, 9pt text) prints as a headword (the Rav, 2/11/2025)
        page, bbox = p.where
        last = out[-1] if out else None
        if last and last.page == page and last.word_key == wk and last.pdf_key == p.key and last.docx_para == w.where:
            last.words.append(p.word)
            last.bbox = (min(last.bbox[0], bbox[0]), min(last.bbox[1], bbox[1]),
                         max(last.bbox[2], bbox[2]), max(last.bbox[3], bbox[3]))
            if bbox not in last.rects:
                last.rects.append(bbox)
        else:
            out.append(Deviation(page, bbox, [p.word], wk, p.key, w.where, [bbox]))
    return out


# ---------------------------------------------------------------- footnotes
def footnote_word_tokens(docx_path: str) -> List[Tok]:
    """The words of the DOCX footnotes, in order, with Word's bold (bCs). where = the note's index."""
    import docx_fork_ludoo
    res = StyleResolver(docx.Document(docx_path))
    out = []
    for k, note in enumerate(docx_fork_ludoo.Document(docx_path).footnotes_part.notes):
        for p in note.paragraphs:
            for run in p.runs:
                # (a makaf parts two words, as on the PDF side: NIKUD's range holds it)
                for w in WORD.findall(NIKUD.sub("", run.text.replace("־", " "))):
                    out.append(Tok(w, "Times", 9.0, bool(res.resolve(run, p, "bold")), k))
    return out


def footnote_pdf_tokens(pdf_path: str) -> List[Tok]:
    """The words under the footnote rules, line by line (one full-width block), right to left by the positions
    of their characters (pdfmodel.line_words: a span's text order can join characters from both sides of
    another span)."""
    out = []
    for page in pdfmodel.load(pdf_path):
        lines: Dict[float, list] = {}
        for s in page.footnote_spans:
            key = next((b for b in lines if abs(b - s.baseline) < 2), s.baseline)
            lines.setdefault(key, []).append(s)
        for b in sorted(lines):
            ss = lines[b]
            line = pdfmodel.Line("F", ss, b, min(s.bbox[0] for s in ss), max(s.bbox[2] for s in ss))
            for w, s in pdfmodel.line_words(line, spans=True):
                out.append(Tok(w, s.family, round(s.size, 1), s.bold, (page.number, s.bbox)))
    return out


def footnote_deviations(a: List[Tok], b: List[Tok]) -> List[Deviation]:
    """Footnote words (footnote_word_tokens, footnote_pdf_tokens) whose weight in the PDF differs from Word's
    (footnotes print at one size, 9pt: only bold is compared). Rav (rejects5 p24, a footnote): 'לא אמור להיות
    מודגש'."""
    out: List[Deviation] = []
    for i, j in align(a, b):
        w, p = a[i], b[j]
        if w.bold == p.bold:
            continue
        page, bbox = p.where
        last = out[-1] if out else None
        if last and last.page == page and last.docx_para == w.where and last.pdf_key[2] == p.bold:
            last.words.append(p.word)
            last.bbox = (min(last.bbox[0], bbox[0]), min(last.bbox[1], bbox[1]),
                         max(last.bbox[2], bbox[2]), max(last.bbox[3], bbox[3]))
            last.rects.append(bbox)
        else:
            out.append(Deviation(page, bbox, [p.word], ("Times", 9.0, w.bold), (p.font, p.size, p.bold), w.where,
                                 [bbox]))
    return out


# ---------------------------------------------------------------- report
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default="tex/milon.pdf")
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--show", type=int, default=40, help="how many deviations to list")
    ap.add_argument("--footnotes", action="store_true", help="the footnotes' bold against Word, instead")
    args = ap.parse_args()

    if args.footnotes:
        devs = footnote_deviations(footnote_word_tokens(os.path.join("input_dict", args.docx)),
                                   footnote_pdf_tokens(args.pdf))
        print(f"{len(devs)} footnote phrases whose weight differs from Word")
        for d in devs[:args.show]:
            print("  ", d.kind.ljust(18), d.describe(), f"(note {d.docx_para})")
        return devs

    a = word_tokens(os.path.join("input_dict", args.docx), args.percent)
    b = pdf_tokens(args.pdf)
    pairs = align(a, b)
    print(f"Word tokens {len(a)}, PDF tokens {len(b)}, aligned {len(pairs)} "
          f"({100 * len(pairs) / max(1, len(b)):.1f}% of PDF body words)")

    matrix = collections.defaultdict(collections.Counter)
    for i, j in pairs:
        matrix[a[i].key][b[j].key] += 1
    print("\nWord (font, size, bold)  ->  PDF (font, size, bold)  [count]")
    for wk in sorted(matrix, key=lambda k: -sum(matrix[k].values())):
        total = sum(matrix[wk].values())
        if total < 20:
            continue
        cells = ", ".join(f"{pk[0]} {pk[1]:g}{' B' if pk[2] else ''}: {n}" for pk, n in matrix[wk].most_common(4))
        print(f"  {wk[0]:>12} {wk[1]:>4g}{' B' if wk[2] else '  '}  ({total:6d})  ->  {cells}")

    devs = deviations(a, b, pairs)
    kinds = collections.Counter(d.kind for d in devs)
    print(f"\n{len(devs)} deviations (phrases whose PDF look differs from Word): {dict(kinds)}")
    for d in devs[:args.show]:
        print("  ", d.kind.ljust(18), d.describe())
    return devs


if __name__ == "__main__":
    found = main()
    sys.exit(1 if found and "--footnotes" in sys.argv else 0)
