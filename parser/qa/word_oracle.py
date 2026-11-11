"""Word-as-oracle check: compare every word's size/weight/font in the PDF with what it has in the DOCX.

The Rav's reference is Word ("ראה בוורד"): a word that is 11pt bold in Word should look like a
headword in the book, a 9pt word like רצי"ה text, etc. This aligns the two word sequences and
reports where the PDF rendering departs from the Word formatting.

    .venv/Scripts/python.exe qa/word_oracle.py [--docx NAME] [--pdf tex/milon.pdf] [--percent N]

Word side: for Hebrew, Word uses the complex-script properties (szCs, bCs, rFonts/@cs), resolved
run -> character style chain -> paragraph style chain -> document defaults.
"""
import argparse
import collections
import os
import re
import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

sys.path.insert(0, "src")
sys.path.insert(0, os.path.dirname(__file__))
import parse  # noqa: E402,F401  (puts the patched python-docx on sys.path)
import docx  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

import pdfmodel  # noqa: E402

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
class StyleResolver:
    """Effective complex-script size/bold/font of a run, following Word's inheritance."""

    def __init__(self, document):
        # python-docx's styles.get_by_id()/paragraph.style rescan all styles on every call (too slow for
        # a whole book), so work on the raw XML with one lookup table and a cache per (style, property)
        self.cache: Dict[Tuple[str, str], object] = {}
        root = document.styles.element
        self.default_rpr = root.find(qn("w:docDefaults") + "/" + qn("w:rPrDefault") + "/" + qn("w:rPr"))
        self.styles = {s.get(qn("w:styleId")): s for s in root.findall(qn("w:style"))}
        self.default_para_style = next((sid for sid, s in self.styles.items()
                                        if s.get(qn("w:type")) == "paragraph"
                                        and s.get(qn("w:default")) in ("1", "true")), None)

    @staticmethod
    def _prop(rpr, prop):
        """Value of one property in an rPr element, or None if it isn't set there."""
        if rpr is None:
            return None
        if prop == "size":
            el = rpr.find(qn("w:szCs"))
            if el is None:
                el = rpr.find(qn("w:sz"))  # Word falls back to sz when szCs is absent
            return None if el is None else int(el.get(qn("w:val"))) / 2
        if prop == "bold":
            el = rpr.find(qn("w:bCs"))
            if el is None:
                return None
            v = el.get(qn("w:val"))
            return v is None or v.lower() not in FALSE
        if prop == "font":
            el = rpr.find(qn("w:rFonts"))
            return None if el is None else el.get(qn("w:cs"))
        raise KeyError(prop)

    def _style_value(self, style_id, prop):
        """Value from a style and its basedOn chain (None if the chain doesn't set it)."""
        key = (style_id, prop)
        if key not in self.cache:
            val, seen, sid = None, set(), style_id
            while sid and sid not in seen and sid in self.styles:
                seen.add(sid)
                st = self.styles[sid]
                val = self._prop(st.find(qn("w:rPr")), prop)
                if val is not None:
                    break
                based = st.find(qn("w:basedOn"))
                sid = based.get(qn("w:val")) if based is not None else None
            self.cache[key] = val
        return self.cache[key]

    def resolve(self, run, paragraph, prop):
        rpr = run._r.rPr
        val = self._prop(rpr, prop)
        if val is not None:
            return val
        rstyle = rpr.find(qn("w:rStyle")) if rpr is not None else None
        if rstyle is not None:
            val = self._style_value(rstyle.get(qn("w:val")), prop)
            if val is not None:
                return val
        ppr = paragraph._p.pPr
        pstyle = ppr.find(qn("w:pStyle")) if ppr is not None else None
        val = self._style_value(pstyle.get(qn("w:val")) if pstyle is not None else self.default_para_style, prop)
        if val is not None:
            return val
        return self._prop(self.default_rpr, prop)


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
            size = res.resolve(run, p, "size") or 0.0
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
        cuts = sorted(h.bbox[1] for h in page.headings)
        bounds = [-1.0] + cuts + [1e9]
        for top, bottom in zip(bounds, bounds[1:]):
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
        if p.key == expected(w):
            continue
        page, bbox = p.where
        last = out[-1] if out else None
        if last and last.page == page and last.word_key == wk and last.pdf_key == p.key and last.docx_para == w.where:
            last.words.append(p.word)
            last.bbox = (min(last.bbox[0], bbox[0]), min(last.bbox[1], bbox[1]),
                         max(last.bbox[2], bbox[2]), max(last.bbox[3], bbox[3]))
        else:
            out.append(Deviation(page, bbox, [p.word], wk, p.key, w.where))
    return out


# ---------------------------------------------------------------- report
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default="tex/milon.pdf")
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--show", type=int, default=40, help="how many deviations to list")
    args = ap.parse_args()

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
    main()
