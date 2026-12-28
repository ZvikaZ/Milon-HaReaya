"""Word-as-oracle for the text: every character Word shows is printed, in its order, and nothing else.

check_content.py follows the DOCX to debug.json (the parser) and ignores digits; word_oracle.py and
structure_oracle.py pair the Hebrew words only and don't fail on what they can't pair. This compares what the reader
sees: the words, the numbers (a page in a source, "[א״א 128]": its digits in their order) and the marks (brackets,
quotes, periods, °, ◊, makaf), in the body (headings too) and in the footnotes, between Word and the PDF, and fails
on whatever one side has and the other doesn't have in its place: a lost or added word, number or mark.

    uv run python qa/text_oracle.py [--docx NAME] [--pdf tex/milon.pdf] [--percent N] [--show N]

Both sides in the order a reader of Hebrew meets the tokens on the page, right to left; a number or a Latin word is
one token, in its own (left-to-right) order. Word side: the XML of every paragraph as Word shows it (text in
hyperlinks and in field results too, not the field codes; a tab is a space), without the footnote marks: a
footnote's reference, and a cross reference to one (superscript digits: qa/footnote_refs.py checks their numbers);
a stretch Word prints left to right (src/bidi.py, Word's rules: "Ecce homo") with its tokens in reverse. PDF side:
qa/pdfmodel.py's spans, every line's characters by their positions, right to left (a number's digits and a Latin
word's letters put back in their order), without the running header, the thumbs, the footnote marks and the
notes' numbers. Vowel points are not compared.

The two sequences are paired on runs of words found once in each (word_oracle.align), and what lies between
two pairs by difflib. Exit code 1 on any token left unpaired beyond ACCEPTED.
"""
import argparse
import collections
import difflib
import json
import os
import re
import sys
import time
import unicodedata
import zipfile
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from lxml import etree

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import bidi  # noqa: E402
import dashes  # noqa: E402
import pages  # noqa: E402
import pdfmodel  # noqa: E402
from footnote_refs import superscript_styles, is_superscript  # noqa: E402
from word_oracle import align  # noqa: E402

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
LETTER = re.compile(r"[א-ת]")
DIGIT = re.compile(r"\d")
LATIN = re.compile(r"[A-Za-z]")  # printed left to right, like a number ("Emanation", p712)
FN_TEXT_X1 = 506.0  # a footnote's text ends here (504.6); right of it, on a note's first line, its number ("11.")
SEPARATOR = set(".,:/-–")      # inside a number between two digits ("1.3", "5-6")
# one look for the marks Word types in more than one way
NORMAL = {'"': "״", "“": "״", "”": "״", "„": "״", "'": "׳", "‘": "׳", "’": "׳", "`": "׳", " ": " "}
MIRROR = {"(": ")", ")": "(", "[": "]", "]": "[", "<": ">", ">": "<", "{": "}", "}": "{"}
# what a font's glyph reads as in the PDF's text, against what it prints: Times New Roman Bold's lamed with holam
# (שְׁלֹמֹה, p165) reads U+02C4, and prints ל with its point
PDF_GLYPH = {"˄": "ל"}


@dataclass
class Tok:
    word: str                 # (named so for word_oracle.align)
    where: object             # Word: (part, paragraph or note index); PDF: (page number, bbox)
    context: str = ""


# ---------------------------------------------------------------- tokens
def tokens_of(chars: List[str]) -> List[str]:
    """Logical-order characters -> tokens: a Hebrew word, a number, or any other character on its own."""
    out, k = [], 0
    while k < len(chars):
        c = chars[k]
        if LETTER.match(c):
            j = k
            while j < len(chars) and LETTER.match(chars[j]):
                j += 1
            out.append("".join(chars[k:j]))
            k = j
        elif DIGIT.match(c):
            j = k + 1
            while j < len(chars) and (DIGIT.match(chars[j]) or
                                      (chars[j] in SEPARATOR and j + 1 < len(chars) and DIGIT.match(chars[j + 1]))):
                j += 1
            out.append("".join(chars[k:j]))
            k = j
        elif LATIN.match(c):
            j = k + 1
            while j < len(chars) and LATIN.match(chars[j]):
                j += 1
            out.append("".join(chars[k:j]))
            k = j
        else:
            if not c.isspace():
                out.append(NORMAL.get(c, c))
            else:
                out.append(" ")
            k += 1
    # spaces only part tokens ("אב" "גד" vs "אבגד"): drop them
    return [t for t in out if t != " "]


def invisible(ch: str) -> bool:
    """A vowel point or accent (a combining mark), or a character that prints nothing (the PDF has a combining
    grapheme joiner, U+034F, inside pointed words; joiners, direction marks)."""
    return bool(unicodedata.combining(ch)) or unicodedata.category(ch) in ("Mn", "Me", "Cf") or ch == "͏"


def clean(text: str) -> List[str]:
    """Characters of a text, without the invisible ones, presentation forms (שׂ, U+FB2B) decomposed."""
    return [ch for ch in unicodedata.normalize("NFKD", text) if not invisible(ch)]


# ---------------------------------------------------------------- Word side
def paragraph_runs(p, sup_styles: set, directions: bidi.Directions) -> List[Tuple[str, bool]]:
    """What Word shows of a paragraph: its runs (in hyperlinks and field results too), not field codes nor the
    footnote marks, as (text, w:rtl). A tab is a space, a line break a newline."""
    out, fields = [], []
    for el in p.iter():
        tag = el.tag
        if tag == W + "fldChar":
            kind = el.get(W + "fldCharType")
            if kind == "begin":
                fields.append(["", False])
            elif kind == "separate" and fields:
                fields[-1][1] = True
            elif kind == "end" and fields:
                fields.pop()
        elif tag == W + "instrText" and fields:
            fields[-1][0] += el.text or ""
        elif tag == W + "r":
            noteref = any(f[1] and f[0].split()[:1] == ["NOTEREF"] for f in fields)
            if noteref or el.find(W + "footnoteReference") is not None:
                continue
            text = []
            for ch in el:
                if ch.tag == W + "t":
                    text.append(ch.text or "")
                elif ch.tag in (W + "tab", W + "ptab"):
                    text.append(" ")
                elif ch.tag in (W + "br", W + "cr"):
                    text.append("\n")
                elif ch.tag == W + "noBreakHyphen":
                    text.append("-")
                elif ch.tag == W + "sym":
                    text.append(chr(int(ch.get(W + "char"), 16)))
            t = "".join(text)
            if t.strip().isdigit() and is_superscript(el, sup_styles):
                continue  # a cross reference typed by hand (footnote_refs.py)
            out.append((t.replace("@", ""), directions.rtl(el, p)))  # (the parser strips every '@')
    return out


def reading_tokens(runs: List[Tuple[str, bool]]) -> List[str]:
    """A paragraph's tokens in the order a reader of Hebrew meets them on Word's page: a stretch Word prints left
    to right (bidi.py: "Ecce homo", "Meta-thronos") comes with its tokens in reverse, as the PDF side reads them
    (right to left); a mark Word leaves out of the stretch (the comma after "Ecce homo") stays where it is."""
    out = []
    for part in re.split(f"({bidi.LRI}[^{bidi.PDI}]*{bidi.PDI})", "".join(bidi.isolate(runs))):
        if part.startswith(bidi.LRI):
            out += tokens_of(clean(part[1:-1]))[::-1]
        else:
            out += tokens_of(clean(part))
    return out


def word_tokens(docx_path: str, percent: int) -> Tuple[List[Tok], List[Tok]]:
    """(body tokens, footnote tokens) in Word's order."""
    z = zipfile.ZipFile(docx_path)
    sup = superscript_styles(z.read("word/styles.xml"))
    directions = bidi.Directions(etree.fromstring(z.read("word/styles.xml")))
    body = etree.fromstring(z.read("word/document.xml")).find(W + "body")
    paras = list(body.iterchildren(W + "p"))
    limit = (len(paras) * percent) // 100 + 1  # parse.py's cut
    out, notes = [], []
    import parts
    titles = parts.Parts()
    for k, p in enumerate(paras[:limit + 1]):
        toks = reading_tokens(paragraph_runs(p, sup, directions))
        # (the paragraph's text with its line breaks: parts.Parts learns the titles from the contents list's lines)
        text = "".join((t.text or "") if t.tag == W + "t" else "\n" for t in p.iter(W + "t", W + "br", W + "cr"))
        titles.learn(text)
        if toks and toks[-1] == ":" and titles.heading(text, []):
            toks = toks[:-1]  # a part title's colon: the book's heading drops it (src/parts.py, the Rav's answer 26)
        for t in toks:
            out.append(Tok(t, ("body", k)))
        notes += [int(r.get(W + "id")) for r in p.iter(W + "footnoteReference")]
    fns = {int(fn.get(W + "id")): fn for fn in etree.fromstring(z.read("word/footnotes.xml")).iter(W + "footnote")}
    fout = []
    for n in notes:
        for p in fns[n].iter(W + "p"):
            for t in reading_tokens(paragraph_runs(p, sup, directions)):
                fout.append(Tok(t, ("note", n)))
    return out, fout


# ---------------------------------------------------------------- PDF side
def line_tokens(spans, mirror: bool = True, note: bool = False) -> List[str]:
    """A printed line's tokens in reading order: its characters right to left by their positions, a number's
    digits (printed left to right) put back in order; a bracket mirrored (an RTL line prints the glyph of the
    other side: the PDF's text has "]" where Word has "["). note: a footnote's line, without the note's number."""
    chars = []
    for s in spans:
        for c, x0, x1 in s.chars:
            if note and (x0 + x1) / 2 > FN_TEXT_X1 and (DIGIT.match(c) or c in ". "):
                continue  # the note's number ("11."), in its column right of the text: pymupdf can join it to
                # the text's span
            for ch in unicodedata.normalize("NFKD", PDF_GLYPH.get(c, c)):
                # (TeX writes no space: pymupdf makes them up from gaps, and inside a pointed word too, "אֵ ם")
                if not ch.isspace():
                    chars.append((ch, x0, x1))
    chars.sort(key=lambda c: -(c[1] + c[2]))
    seq: List[str] = []
    left = None  # the left edge of the last character printed (a point's box doesn't count: the points of the
    k = 0        # next word's first letter can sort before it)
    while k < len(chars):
        ch, x0, x1 = chars[k]
        if invisible(ch):
            k += 1
            continue
        if DIGIT.match(ch) or LATIN.match(ch):
            # a number: digits (and a separator between two) that touch, a gap ends it; or a Latin word. Both are
            # printed left to right: read them back in their order
            same = DIGIT if DIGIT.match(ch) else LATIN
            j = k + 1

            def touch(p, q):
                return chars[p][1] - chars[q][2] < 1.2
            while j < len(chars) and touch(j - 1, j) and (
                    same.match(chars[j][0]) or
                    (same is DIGIT and chars[j][0] in SEPARATOR and j + 1 < len(chars)
                     and DIGIT.match(chars[j + 1][0]) and touch(j, j + 1))):
                j += 1
            seq += [c for c, _, _ in reversed(chars[k:j])]
            seq.append(" ")
            left = None
            k = j
            continue
        if seq and LETTER.match(ch) and LETTER.match(seq[-1]) and left is not None and left - x1 >= 1.2:
            seq.append(" ")   # a gap between two letters: a new word
        seq.append(MIRROR.get(ch, ch) if mirror else ch)
        left = x0
        k += 1
    return tokens_of(seq)


def group_lines(spans) -> List[list]:
    """Spans -> lines (by baseline), top to bottom."""
    lines: Dict[float, list] = {}
    for s in spans:
        key = next((b for b in lines if abs(b - s.baseline) < 2), s.baseline)
        lines.setdefault(key, []).append(s)
    return [lines[b] for b in sorted(lines)]


def pdf_tokens(pdf_path: str, mirror: bool = True) -> Tuple[List[Tok], List[Tok]]:
    body, notes = [], []
    # volume 2's title page and contents (and their blank backs) are another DOCX's (src/volume2.py, 2/12/2026), and
    # volume 1's title page and back (פתיחה, 3/12/2026): qa/volumes.py checks their words (pages.Book.front_pages)
    book = pages.Book(pdf_path)
    front2 = book.front_pages()
    for page in pdfmodel.load(pdf_path):
        if page.number in front2:
            continue

        def emit(spans, out, note=False):
            spans = [s for s in spans if not s.is_mark]
            for t in line_tokens(spans, mirror, note):
                out.append(Tok(t, (page.number, spans[0].bbox if spans else None)))

        if not page.body:
            spans = [s for ln in page.lines for s in ln.spans] + page.headings
            gutter = [s for s in spans if s.bbox[0] < pdfmodel.MIDDLE_X < s.bbox[2]]
            if not gutter and page.column("R") and page.column("L"):
                # a page in two columns without a running header: an introduction's clean page (texer
                # \milonintrobegin, 2/12/2026): the right column, then the left
                for col in ("R", "L"):
                    for ln in sorted(page.column(col), key=lambda ln: ln.baseline):
                        emit(ln.spans, body)
            else:
                for ln in group_lines(spans):
                    emit(ln, body)
        else:
            full = [h for h in page.headings if h.bbox[0] < pdfmodel.COL_X0["R"] - 1 and h.bbox[2] > pdfmodel.COL_X1["L"] + 1]
            for top, bottom in page.segments():
                for ln in group_lines([h for h in full if abs(h.bbox[1] - top) < 0.5]):
                    emit(ln, body)
                for col in ("R", "L"):
                    items = [(ln.baseline, ln.spans) for ln in page.column(col) if top < ln.baseline <= bottom]
                    inside = [h for h in page.headings if h not in full and top < h.baseline <= bottom
                              and ((h.bbox[0] + h.bbox[2]) / 2 > pdfmodel.MIDDLE_X) == (col == "R")]
                    items += [(h.baseline, [h]) for h in inside]
                    for _, spans in sorted(items, key=lambda it: it[0]):
                        emit(spans, body)
        for ln in group_lines(page.footnote_spans):
            emit(ln, notes, note=True)
    return body, notes


# ---------------------------------------------------------------- pairing
def pair(a: List[Tok], b: List[Tok]) -> List[Tuple[int, int]]:
    """word_oracle.align's anchors, then difflib between every two pairs."""
    pairs = sorted(align(a, b))
    out = []
    prev = (-1, -1)
    for i, j in pairs + [(len(a), len(b))]:
        ga, gb = range(prev[0] + 1, i), range(prev[1] + 1, j)
        if 0 < len(ga) <= 3000 and 0 < len(gb) <= 3000:  # (difflib is quadratic: a longer gap stays one finding)
            sm = difflib.SequenceMatcher(None, [a[x].word for x in ga], [b[y].word for y in gb], autojunk=False)
            for blk in sm.get_matching_blocks():
                out += [(ga[0] + blk.a + d, gb[0] + blk.b + d) for d in range(blk.size)]
        if i < len(a):
            out.append((i, j))
        prev = (i, j)
    return out


@dataclass
class Finding:
    part: str
    lost: List[Tok]
    added: List[Tok]
    before: List[Tok]   # Word's tokens just before
    page: Optional[int] = None  # the PDF page: of its PDF-only tokens, or of the PDF token after the gap

    def key(self) -> Tuple[str, str, str]:
        return (self.part, " ".join(t.word for t in self.lost), " ".join(t.word for t in self.added))

    def describe(self) -> str:
        page = self.page
        where = self.lost[0].where if self.lost else (self.before[-1].where if self.before else "?")
        out = (f"{self.part} {pages.Book().label(page) if page else 'p?'} {where} after «{' '.join(t.word for t in self.before)}»: ")
        if self.lost:
            out += f"Word only «{' '.join(t.word for t in self.lost[:30])}{' …' if len(self.lost) > 30 else ''}»"
        if self.added:
            out += (" " if self.lost else "") + \
                   f"PDF only «{' '.join(t.word for t in self.added[:30])}{' …' if len(self.added) > 30 else ''}»"
        return out


def findings(part: str, a: List[Tok], b: List[Tok]) -> List[Finding]:
    pairs = pair(a, b)
    out = []
    prev = (-1, -1)
    for i, j in pairs + [(len(a), len(b))]:
        ga, gb = a[prev[0] + 1:i], b[prev[1] + 1:j]
        if ga or gb:
            # the page: of the PDF-only tokens, or of the PDF token after the gap
            at = gb[0] if gb else (b[j] if j < len(b) else None)
            out.append(Finding(part, list(ga), list(gb), a[max(0, prev[0] - 4):prev[0] + 1],
                               at.where[0] if at else None))
        prev = (i, j)
    return out


# (part, Word's tokens, the PDF's tokens) of a difference checked and accepted -> why
ACCEPTED: Dict[Tuple[str, str, str], str] = {}

# a rule of the book, not a slip: the dash after a headword prints "-" (src/dashes.py, the Rav's 2/12/2026, ledger
# 8.12). Accepted as many times as the rule changes a dash in the parse (debug.json), no more.
DASH_RULE = {("body", "–", "-"), ("body", "—", "-")}


LEADER_MIN = 5  # a dot leader: at least this many "." in a row
PAGE_NUMBER = re.compile(r"^([א-ת׳״]+|\d+)$")   # the book's, or the index's Word number (the front's contents)


def contents_rule(f: Finding) -> Optional[Tuple[int, int]]:
    """A back's contents list (texer \\milonbackconline, the Rav's round 10, ledger 10.16): each "- <title>" line of
    Word prints its title, a dot leader and its part's page, without the dash. (Word's dashes, the PDF's leaders) in
    the finding when it is made of those only (each leader with an optional page number after it), else None."""
    if f.part != "body" or any(t.word not in ("-", "–") for t in f.lost):
        return None
    # (each entry a dot leader, a page number, or both; since round 12, ledger 12.14, the page number alone)
    words, i, leaders = [t.word for t in f.added], 0, 0
    while i < len(words):
        j = i
        while j < len(words) and words[j] == ".":
            j += 1
        if 0 < j - i < LEADER_MIN:
            return None
        if j < len(words) and PAGE_NUMBER.match(words[j]):
            j += 1
        elif j == i:
            return None
        leaders += 1
        i = j
    return len(f.lost), leaders


def contents_line_count(content_tex: str) -> int:
    """texer's contents lines (\\milonbackconline): the most the contents rule may account for, each side."""
    try:
        return open(content_tex, encoding="utf-8").read().count("\\milonbackconline")
    except OSError:
        return 0


PAGERANGE = re.compile(r"\\milonpagerange\{[^}]*\}\{[^}]*\}\{([^}]*)\}")


def pageref_written(content_tex: str) -> List[str]:
    """The pages as the DOCX writes them of each reference to the book's own pages (src/pagerefs.py, the Rav's
    28/12/2026), which the PDF prints with this build's pages."""
    try:
        return PAGERANGE.findall(open(content_tex, encoding="utf-8").read())
    except OSError:
        return []


def pageref_rule(f: Finding, written: List[str]) -> bool:
    """A difference made only of a reference's pages: Word's as written (a range's ends may be paired apart, each
    its own difference), the PDF's book page numbers."""
    pages = {p.strip() for w in written for p in w.split("-")} | {w.replace(" ", "") for w in written}
    return bool(f.lost) and bool(f.added) and \
        all(t.word in pages or t.word in ("-", "–") for t in f.lost) and \
        all(PAGE_NUMBER.match(t.word) or t.word in ("-", "–") for t in f.added)


def dash_rule_count(debug_path: str) -> int:
    pages_ = json.load(open(debug_path, encoding="utf-8"))
    n = 0
    for pg in pages_:
        items = [tuple(x) for x in pg["items"]]
        n += sum(a != b for a, b in zip(items, dashes.headword_dashes(items)))
    return n


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--docx", default="מילון הראיה.docx")
    ap.add_argument("--pdf", default=os.path.join("tex", "milon.pdf"))
    ap.add_argument("--percent", type=int, default=100)
    ap.add_argument("--debug", default="debug.json", help="the parse of the same DOCX (the dash rule's count)")
    ap.add_argument("--show", type=int, default=40)
    ap.add_argument("--no-mirror", action="store_true", help="read the PDF's brackets as they are")
    args = ap.parse_args(argv)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    t0 = time.time()
    wb, wn = word_tokens(os.path.join("input_dict", args.docx), args.percent)
    t1 = time.time()
    pb, pn = pdf_tokens(args.pdf, not args.no_mirror)
    t2 = time.time()
    found = findings("body", wb, pb) + findings("notes", wn, pn)
    print(f"(Word {t1 - t0:.0f}s, PDF {t2 - t1:.0f}s, pairing {time.time() - t2:.0f}s)")
    by_rule = [f for f in found if f.key() in DASH_RULE]
    expected = dash_rule_count(args.debug)
    if len(by_rule) == expected:
        found = [f for f in found if f.key() not in DASH_RULE]
    by_contents = [(f, contents_rule(f)) for f in found]
    by_contents = [(f, c) for f, c in by_contents if c is not None]
    lines = contents_line_count(os.path.join(os.path.dirname(args.pdf), "content.tex"))
    dashes_, leaders = (sum(c[k] for _, c in by_contents) for k in (0, 1))
    contents_ok = dashes_ == leaders == lines
    if contents_ok:
        found = [f for f in found if f not in [g for g, _ in by_contents]]
    written = pageref_written(os.path.join(os.path.dirname(args.pdf), "content.tex"))
    by_pageref = [f for f in found if pageref_rule(f, written)]
    if len(by_pageref) <= 2 * len(written):   # (a range's two ends at most, each reference)
        found = [f for f in found if f not in by_pageref]
    print(f"differences in references to the book's pages, printed with this build's (pagerefs.py): "
          f"{len(by_pageref)}, {len(written)} references" +
          ("" if len(by_pageref) <= 2 * len(written) else ": more than they account for, listed below"))
    bad =[f for f in found if f.key() not in ACCEPTED]
    ok = [f for f in found if f.key() in ACCEPTED]
    kinds = collections.Counter(("lost" if not f.added else "added" if not f.lost else "changed") for f in bad)
    print(f"Word: body {len(wb)} tokens, notes {len(wn)}; PDF: body {len(pb)}, notes {len(pn)}")
    print(f"dashes after a headword printed '-' (dashes.py): {len(by_rule)}, the parse's {expected}"
          + ("" if len(by_rule) == expected else ": they differ, each listed below"))
    print(f"contents lines printed with a dot leader for Word's dash (\\milonbackconline): {lines}; Word's dashes "
          f"{dashes_}, the PDF's leaders {leaders}" + ("" if contents_ok else ": they differ, each listed below"))
    for f in ok:
        print("   accepted", f.describe(), "-", ACCEPTED[f.key()])
    print(f"{len(bad)} differences between Word's text and the PDF's {dict(kinds)}; {len(ok)} accepted")
    for f in bad[:args.show]:
        print("  ", f.describe())
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
