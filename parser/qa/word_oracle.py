"""Word-as-oracle check: compare every word's size/weight/font in the PDF with what it has in the DOCX.

The Rav's reference is Word ("ראה בוורד"): a word that is 11pt bold in Word should look like a
headword in the book, a 9pt word like רצי"ה text, etc. This aligns the two word sequences and
reports where the PDF rendering departs from the Word formatting.

    .venv/Scripts/python.exe qa/word_oracle.py [--docx NAME] [--pdf tex/milon.pdf] [--percent N] [--footnotes]

Pass/fail (Nov 2026: the Rav's answers settled the departures, "as in Word" for 11pt bold, 8pt bold and 7pt):
exit code 1 on any phrase whose look differs from Word's beyond the deliberate rules below (expected(): Miriam a
step up; רצי"ה headwords 10B -> 11B; Word's odd sizes and other fonts as body text; RULES, from the Rav's answers
of 17/11/2026: a 10B sub-heading after a רצי"ה headword -> 9B, a Stam letter of its own at 11pt) and ACCEPTED.
With --footnotes: the footnotes' weight.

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
import parse  # noqa: E402,F401  (the parser's modules as it loads them; until 26/11/2026 it also put a 2015 python-docx on sys.path)
import docx  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402

import pdfmodel  # noqa: E402
import hyperlinks  # noqa: E402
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
    rule: str = ""        # Word side: a deliberate departure from Word's look (RULES)

    @property
    def key(self) -> Tuple[str, float, bool]:
        return (self.font, self.size, self.bold)


# ---------------------------------------------------------------- Word side
def word_tokens(docx_path: str, percent: int) -> List[Tok]:
    document = docx.Document(docx_path)
    hyperlinks.unwrap_document(document)  # (paragraph.runs skips the runs of a hyperlink)
    res = StyleResolver(document)
    paragraphs = document.paragraphs
    limit = (len(paragraphs) * percent) // 100 + 1
    out = []
    for idx, p in enumerate(paragraphs[:limit + 1]):
        # the paragraph's words across its runs (Word splits "טוב ה|עליון" into two runs; the PDF has one word),
        # each with the format of the run of its first letter. Vowel points are dropped; a makaf parts two words,
        # as everything that isn't a letter (pdfmodel.line_words does the same on the PDF side).
        chars = [(c, run) for run in p.runs for c in run.text if c == "־" or not NIKUD.fullmatch(c)]
        text = "".join(c for c, _ in chars)
        fmt = {}
        for _, run in chars:
            if id(run) not in fmt:
                fmt[id(run)] = res.format(run, p)
        looks = [fmt[id(run)] for _, run in chars]
        rules = char_rules(text, looks)
        for m in WORD.finditer(text):
            font, size, bold = looks[m.start()]
            out.append(Tok(m.group(), font, size, bold, idx, rules[m.start()]))
    return out


# Departures from Word's look the Rav asked for, by context (Word side: char_rules marks the characters)
RULES = {
    # his answer 14 (17/11/2026, option C): Word's 10pt bold between a headword and 9pt text, with a 9pt dash on
    # either side ("אורות" - (עניינו של ספר אורות) - ...), prints 9pt bold; after a 10pt dash, or with a 10pt dash
    # after it ("אור וכלים - אור - ..."), it stays 10pt bold
    "subheading": ("Times", 9.0, True),
    # his answer 16 (17/11/2026, option C): a Stam letter of its own, "(ם)", prints in Stam at 11pt
    "stam-letter": ("Stam", 11.0, False),
}
LETTER = re.compile(r"[א-תA-Za-z0-9]")


def char_rules(text: str, looks: List[Tuple[str, float, bool]]) -> List[str]:
    """For each character of a paragraph, the RULES entry that sets its look ("" for none)."""
    out = [""] * len(text)
    n = len(text)
    # a Stam letter of its own: no letter right before or after it
    for i, c in enumerate(text):
        if "Stam" in looks[i][0] and LETTER.match(c) and not (i > 0 and LETTER.match(text[i - 1])) \
                and not (i + 1 < n and (LETTER.match(text[i + 1]) or text[i + 1] in "\"'״׳")):
            out[i] = "stam-letter"
    def dash9(lo, hi):  # a 9pt regular dash among text[lo:hi]
        return any(text[k] == "-" and looks[k][1] == 9 and not looks[k][2] for k in range(lo, hi))

    # the sub-heading: on each line, a headword (bold, 10pt or more), a 9pt dash, a 10pt bold phrase, a 9pt dash
    start = 0
    while start < n:
        end = text.find("\n", start)
        end = n if end < 0 else end
        i = start
        while i < end and not LETTER.match(text[i]):
            i += 1
        if i < end and looks[i][2] and looks[i][1] >= 10:
            while i < end and (not LETTER.match(text[i]) or (looks[i][2] and looks[i][1] >= 10)) and text[i] != "-":
                i += 1
            gap = i
            while i < end and not LETTER.match(text[i]):
                i += 1
            if dash9(gap, i) and i < end and looks[i][2] and looks[i][1] == 10:
                phrase = last = i
                while i < end and (not LETTER.match(text[i]) or looks[i][2] and looks[i][1] == 10):
                    if LETTER.match(text[i]):
                        last = i
                    i += 1
                if dash9(last + 1, i):
                    for k in range(phrase, last + 1):
                        out[k] = "subheading"
        start = end + 1
    return out


# ---------------------------------------------------------------- PDF side
def pdf_tokens(pdf_path: str) -> List[Tok]:
    out = []
    for page in pdfmodel.load(pdf_path):
        # reading order: segments between full-width headings; in each, right column then left column
        for top, bottom in page.segments():
            for col in ("R", "L"):
                for ln in page.column(col):
                    if top < ln.baseline <= bottom:
                        # by the positions of the characters (a span's text order can join characters of
                        # both sides of another span), across spans; each word with its first letter's span
                        for w, s in pdfmodel.line_words(ln, spans=True):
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
    """How a Word run should look in the PDF: Times keeps its size and weight; Miriam goes one step up; the
    Rav's RULES."""
    if w.rule:
        return RULES[w.rule]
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


# phrases (their words, as listed) checked and accepted although their look differs from Word's -> why
MIRIAM9 =("one Miriam 9pt phrase in 8pt תלמידים text, a Word slip, printed like the text around it (formats.csv); "
           "for the Rav's list of Word fixes")
ACCEPTED = {  # (the phrase's words, Word's look of them) -> why
    # (until 17/11/2026 also the 4 sources at their text's size that the Rav fixed in Word, his answer 7)
    ("דבר ד", ("Miriam", 9.0, False)): MIRIAM9,
}
NEAR = 12  # words: how far another occurrence of a word may be for the aligner to have taken it instead


def accepted(d: "Deviation") -> Optional[str]:
    """Why the deviation is accepted: Word's look of it is the entry's and its words are the entry's phrase, or
    two words or more of it in their order (a word of the phrase can be set right where the same word stands
    nearby, and drop out of the deviation: "ע ר א סו" -> "ע א סו")."""
    words = d.words
    for (phrase, look), why in ACCEPTED.items():
        rest = iter(phrase.split())
        if look == d.word_key and (len(words) >= 2 or words == phrase.split()) and all(w in rest for w in words):
            return why
    return None

# Word sizes the book deliberately normalizes (headings/odd sizes in Word set as body text)
IGNORE_WORD_SIZES = {11.0: {False}, 12.0: {False, True}}  # 11/12pt non-bold (and 12 bold) -> body text


def word_key(w: Tok) -> Tuple[str, float, bool]:
    return ("Miriam" if w.font == "Miriam" else "Times"), w.size, w.bold


def departs(w: Tok, p: Tok) -> bool:
    """Whether the PDF word p departs from how the Word word w should print."""
    if "Stam" in w.font:
        # a letter Word sets in Stam (section אותיות) prints in Stam: a headword's first letter at \stamletter's
        # size whatever Word's, a letter of its own at 11pt (RULES)
        return "Stam" not in p.font or (w.rule == "stam-letter" and abs(p.size - RULES[w.rule][1]) > .5)
    if w.font not in ("Miriam",) and w.size in IGNORE_WORD_SIZES and w.bold in IGNORE_WORD_SIZES[w.size]:
        return False
    if w.font not in ("Times New Roman", "Miriam", "?"):
        return False  # other Word fonts (Hadassah, QFrank...) are deliberately set in Times
    if w.size >= 13:
        # a heading's size: the PDF's headings aren't body words (a heading's word in Word aligns at most with
        # the same word in an entry nearby), and 14pt bold outside a heading prints as a headword (formats.csv)
        return False
    if "Stam" in p.font:
        return False  # the first letter of a headword in section אותיות is set in Stam (\stamletter)
    if "Calibri" in p.font:
        # the 7th edition's text (round 15, ledger 15.4; qa/edition_check.py checks which words): Calibri Light at
        # Word's size, regular as the Rav's PDF of the list shows his bold green names (Word draws no bold of it)
        return abs(p.size - w.size) > .5
    if p.key == expected(w):
        return False
    if word_key(w) == ("Times", 10.0, True) and p.key == ("Times", 11.0, True):
        return False  # a רצי"ה headword (10B opening a line, 9pt text) prints as a headword (the Rav, 2/11/2025)
    return True


def deviations(a: List[Tok], b: List[Tok], pairs) -> List[Deviation]:
    out: List[Deviation] = []
    for i, j in pairs:
        w, p = a[i], b[j]
        if not departs(w, p):
            continue
        if any(a[k].word == p.word and a[k].where == w.where and not departs(a[k], p)
               for k in range(max(0, i - NEAR), min(len(a), i + NEAR + 1))):
            # the same word a few words away is set the way the PDF shows it: the aligner paired the PDF word
            # with the other occurrence ("וזרוע נטויה", bold, and "ועוד ידו נטויה" a few words on)
            continue
        wk = word_key(w)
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
    notes_doc = docx_fork_ludoo.Document(docx_path)
    hyperlinks.unwrap_ludoo(notes_doc)
    for k, note in enumerate(notes_doc.footnotes_part.notes):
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
    ok = [d for d in devs if accepted(d)]
    bad = [d for d in devs if not accepted(d)]
    kinds = collections.Counter(d.kind for d in bad)
    for d in ok:
        print("   accepted", d.describe(), "-", accepted(d))
    print(f"\n{len(bad)} deviations (phrases whose PDF look differs from Word): {dict(kinds)}; {len(ok)} accepted")
    for d in bad[:args.show]:
        print("  ", d.kind.ljust(18), d.describe())
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
