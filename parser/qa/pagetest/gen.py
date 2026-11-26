"""Synthetic content.tex scenarios for testing milonpage.sty (the page cutter of the two-column body).

    uv run python qa/pagetest/gen.py OUTDIR [--only NAME[,NAME..]] [--list]

Writes OUTDIR/<scenario>/content.tex and OUTDIR/<scenario>/manifest.json. Deterministic (fixed seeds).

Every body item carries Latin-digit tokens so the PDF can be checked exactly:
  * body tokens 100000..899999, increasing in document order. Every paragraph starts with one (in the
    headword) and ends with one (inside the source [...]); in between there is one every 3rd item, so every
    printed line holds at least one token.
  * footnote tokens 900000..999999, increasing; every footnote starts with one.
A footnote mark is always glued directly to the body token before it (no break is possible between them),
so the page of that token is the page of the mark.

Two ways of setting text:
  * "lines": the paragraph is broken by \\newline into segments short enough for one line each, so the
    paragraph has exactly that many lines (and a footnote exactly that many lines).
  * "free": a justified paragraph of a given number of items (about 7 items per body line).
"""
import json
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))
import widowmarks  # noqa: E402

# The words of the synthetic text, written here last to first (reversed below): in their order they are runs of
# the book's text, which the public repo must not hold (qa/text_guard.py). The list itself is unchanged.
WORDS = list(reversed((
    "המצוחצח והמוסרי השכלי האצילי הישות הוית השפעה המאור "
    "החמריות דרגה המשתפלת היציריים החיים שפעת המנצחתה השמימית הארציות מלכות יסוד הוד נצח תפארת "
    "גבורה חסד דעת בינה חכמה שלום ישראל אמונה תורה קדש חי יד עם נפש רוח לב דרך אור עז כח התשובה "
    "ולהתקרב להתאחד והקדושה החזק היחש אמנם שמורה השפלים הגופניים שבגוף התחתון הנפשיים הכחות העליון "
    "אמצעי בתור מכוון השפעתו לקבל הצריכה הבנים הצעירות מהמעלה גבוה יותר הרבה נפשו במעלות העומד מדריך "
    "הנאמן הרועה הרוחנית בהשפעתו חייהם ארחות המדריך הבית המקים התולדות המחולל המוליד הנושא אדם אב").split()))
SHORT = [w for w in WORDS if len(w) <= 4]
MID = [w for w in WORDS if len(w) <= 6]
LETTERS = "אבגדהוזחטיכלמנסעפצקרשת"
ITEMS_PER_LINE = 7  # free mode: about this many items (words/tokens) per body line
FN_ITEMS_PER_LINE = 13  # footnote line (full text width, 9pt)


class Doc:
    def __init__(self, name, seed=1):
        self.name = name
        self.rng = random.Random(seed)
        self.tex = []
        self.tok = 100000
        self.ftok = 900000
        self.fnnum = 0
        self.paras = []  # {tokens, lines, label}
        self.footnotes = []  # {id, num, anchor, tokens, lines, label}
        self.headings = []  # letters, in order
        self.nletter = 0
        self.notes = []

    # ------------------------------------------------------------------ atoms
    def btok(self):
        self.tok += 1
        assert self.tok < 900000
        return self.tok

    def word(self, pool=None):
        return self.rng.choice(pool or WORDS)

    def footnote_tex(self, size, mode="lines", label=""):
        """The text of one footnote of `size` lines (lines mode) or about that (free)."""
        toks, parts = [], []
        if mode == "lines":
            for i in range(size):
                seg = []
                for j in range(3):
                    self.ftok += 1
                    toks.append(self.ftok)
                    seg.append(str(self.ftok))
                    seg += [self.word(MID) for _ in range(3)]
                parts.append(" ".join(seg))
            body = " \\newline ".join(parts)
        else:
            n = max(3, size * FN_ITEMS_PER_LINE - 4)
            seg = []
            for i in range(n):
                if i % 3 == 0:
                    self.ftok += 1
                    toks.append(self.ftok)
                    seg.append(str(self.ftok))
                else:
                    seg.append(self.word())
            body = " ".join(seg)
        assert self.ftok < 1000000
        return body, toks

    def add_footnote(self, anchor, size, mode, label):
        self.fnnum += 1
        body, toks = self.footnote_tex(size, mode, label)
        self.footnotes.append(dict(id=toks[0], num=self.fnnum, anchor=anchor, tokens=toks,
                                   lines=size if mode == "lines" else None, label=label))
        return "\\myfootnote{%d}{ %s}" % (self.fnnum, body)

    # ------------------------------------------------------------------ entries
    def entry(self, lines=None, items=None, fns=None, gap=True, label="", fnmode="lines", short=False,
              per_line_tokens=1, last_nw=None):
        """One entry = one paragraph.
        lines: exact number of lines (lines mode); items: free mode, number of words+tokens.
        fns: {token_index: [size, ...]} footnotes glued after the token with that index (0 = headword token,
             -1 = the last token, the one in the source); several sizes = adjacent marks.
        last_nw: lines mode, the words before the last line's token (2 by default): the line then has
             last_nw + 2 words, as widowmarks counts them (the token printed glued to the source's "[", and the
             source's second).
        """
        fns = dict(fns or {})
        pool = SHORT if short else MID
        segs = []  # list of lists of atoms ('t', n) / ('w', s)
        if lines is not None:
            for i in range(lines):
                seg = []
                if per_line_tokens == 1:
                    nw = 2 if i == 0 or i == lines - 1 else 3
                    if i == lines - 1 and last_nw is not None and lines > 1:
                        nw = last_nw
                    seg += [("w", self.word(pool)) for _ in range(nw)]
                    seg.append(("t", None))
                else:
                    for k in range(per_line_tokens):
                        seg += [("w", self.word(SHORT)), ("t", None)]
                segs.append(seg)
        else:
            n = max(2, items)
            seg = []
            for i in range(n):
                seg.append(("t", None) if i % 3 == 2 else ("w", self.word()))
            segs.append(seg)
        # the last token goes into the source [...] at the very end
        toks = []
        head = self.btok()
        toks.append(head)
        out = ["\\ערך{%s %d}" % (self.word(SHORT), head)]  # the token last: a mark after it is glued to it
        out_fn = []

        def fn_after(idx):
            s = ""
            for size in fns.pop(idx, []):
                s += self.add_footnote(toks[-1], size, fnmode, label)
            return s

        out.append(fn_after(0))
        out.append("\\הגדרה{ - ")
        ti = 0
        body = []
        for si, seg in enumerate(segs):
            for a in seg:
                if a[0] == "w":
                    body.append(a[1] + " ")
                else:
                    t = self.btok()
                    toks.append(t)
                    ti += 1
                    f = fn_after(ti)
                    if f:
                        body.append("%d}%s\\הגדרה{ }\\הגדרה{" % (t, f))
                    else:
                        body.append("%d " % t)
            if si < len(segs) - 1:
                body.append("\\newline ")
        out.append("".join(body).rstrip() + "}")
        last = self.btok()
        toks.append(last)
        ti += 1
        out.append("\\מקור{[%s %d]}" % (self.word(SHORT), last))
        tail = fn_after(ti)
        if -1 in fns:
            tail += fn_after(-1)
        out.append(tail)
        out.append("\\צהגדרה{.}")
        assert not fns, ("footnote index beyond the entry", fns)
        gap = bool(gap and self.paras and not self.tex[-1].startswith("\\my") and self.tex[-1] != "\\newpage")
        if gap:
            self.tex.append("\\paragraphs")
        self.tex.append("".join(out))
        # gap: a \paragraphs (4.47pt plus 1.2 minus 0.4) stands before this entry
        self.paras.append(dict(tokens=toks, lines=lines, label=label, gap=gap))
        return toks

    def run_of_entries(self, total_lines, label="", fn_every=0, fnsize=2, gap=True, maxlen=5):
        """Entries of 1..maxlen lines (lines mode) adding up to total_lines."""
        left = total_lines
        i = 0
        while left > 0:
            n = min(left, self.rng.randint(1, maxlen))
            fns = None
            if fn_every and i % fn_every == fn_every - 1:
                fns = {0: [fnsize]}
            self.entry(lines=n, fns=fns, gap=gap, label=label)
            left -= n
            i += 1

    # ------------------------------------------------------------------ structure
    def title(self, letter=None):
        letter = letter or LETTERS[self.nletter % len(LETTERS)]
        self.nletter += 1
        self.tex.append("\\mylettertitle{%s}" % letter)
        self.headings.append(letter)
        self.fnnum = 0

    def slave(self, letter=None):
        letter = letter or LETTERS[self.nletter % len(LETTERS)]
        self.nletter += 1
        self.tex.append("\\myletterslave{%s}" % letter)
        self.headings.append(letter)
        self.fnnum = 0

    def newpage(self):
        self.tex.append("\\newpage")

    def chapter(self, name, command="mymotochapter"):
        """a chapter of the book's (milon.tex's \\mymotochapter or \\myintrochapter: its own page, a thumb); name:
        one letter (P2 reads headings as their letters)"""
        self.tex.append("\\%s{%s}{%s}" % (command, name, name))
        self.headings.append(name)
        self.fnnum = 0

    def volume(self):
        self.tex.append("\\milonvolume")

    # ------------------------------------------------------------------ output
    def write(self, outdir):
        d = os.path.join(outdir, self.name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "content.tex"), "w", encoding="utf-8", newline="\n") as f:
            # with texer's marks for the widow rule (src/widowmarks.py), as the book's content.tex
            f.write(widowmarks.mark_all("\n\n".join(self.tex) + "\n"))
        man = dict(name=self.name, paras=self.paras, footnotes=self.footnotes, headings=self.headings,
                   notes=self.notes)
        with open(os.path.join(d, "manifest.json"), "w", encoding="utf-8") as f:
            json.dump(man, f, ensure_ascii=False, indent=0)
        return d


# ====================================================================== scenarios
def sc_plain(d):
    d.notes.append("no footnotes; free paragraphs of 1..12 lines")
    for sec in range(3):
        d.title()
        for i in range(70):
            d.entry(items=d.rng.randint(1, 12) * 7 - 3, label=f"sec{sec}", gap=d.rng.random() < 0.8)


TRAIL = [3, 4, 2, 5, 3, 6, 4, 3, 5, 2, 4, 6, 3, 5, 4, 3]


SWEEP_H = 80  # lines of a heading page (2 columns of ~38 lines, with gaps between entries)
SWEEP_F = 92  # lines of a full page (2 columns of ~44 lines)


def make_sweep(full, size):
    def sc(d):
        where = "full page (after a 2-line entry and \\newpage)" if full else "heading page"
        top = SWEEP_F if full else SWEEP_H
        d.notes.append(f"for v=0..{top}: a {where}, entries adding up to v lines, then an entry whose "
                       f"1st-line token carries a {size}-line footnote, then more entries: the mark walks "
                       f"through every line of the page, both columns")
        for v in range(top + 1):
            d.title()
            if full:
                d.entry(lines=2, label=f"v{v}")
                d.newpage()
            d.run_of_entries(v, label=f"v{v}")
            d.entry(lines=4, fns={1: [size]}, label=f"v{v}")
            for n in TRAIL:
                d.entry(lines=n, label=f"v{v}")
    return sc


def sc_club(d):
    d.notes.append("the club rule (the Rav, question 5): one-line entries adding up to v lines (v = 68..86, no "
                   "gaps), then a 5-line entry - its first line walks through the foot of the left column - and "
                   "more entries; each variant on a fresh letter page; the 5-line entry carries a 2-line footnote "
                   "on its first line in every other variant; the whole sweep twice, the second shifted by one "
                   "page, so that every position comes on a left-hand (odd) and a right-hand page")
    for shift in (0, 1):
        if shift:
            d.title()  # one page more: the second sweep's pages have the other parity
            d.entry(lines=2, label="shift")
        for v in range(68, 87):
            d.title()
            for _ in range(v):
                d.entry(lines=1, gap=False, label=f"s{shift}v{v}")
            d.entry(lines=5, gap=False, fns={0: [2]} if v % 2 else None, label=f"s{shift}v{v}-probe")
            for n in TRAIL[:6]:
                d.entry(lines=n, gap=False, label=f"s{shift}v{v}")
    d.notes.append("then sections of v one-line entries (v = 0..11) and 50 three-line entries (every 4th with "
                   "a footnote on its first line, with and without gaps): an entry starts at the foot of a "
                   "column on about every third page, both columns, both kinds of page")
    for v in range(12):
        d.title()
        for _ in range(v):
            d.entry(lines=1, gap=False, label=f"three-v{v}")
        for i in range(50):
            d.entry(lines=3, gap=v % 3 == 0, fns={0: [1]} if i % 4 == 3 else None, label=f"three-v{v}")


def sc_widow(d):
    d.notes.append("the widow rule (the Rav, question 12): a paragraph's last line may open the left column, when "
                   "it has four words or more (a source's words counted), never the right column or a page. One-line "
                   "entries adding up to v lines, then a 4-line entry whose last line has w = 3, 4, 5 words, then more "
                   "entries: its last line walks through the foot of the right column (v = 30..48: a heading page, "
                   "and a full page after \\newpage) and of the left one (v = 70..92, a full page); every other "
                   "variant with a 2-line footnote on its first line; the whole sweep twice, the second shifted by a "
                   "page (both kinds of page)")
    for shift in (0, 1):
        if shift:
            d.title()
            d.entry(lines=2, label="shift")
        for w in (3, 4, 5):
            for full, vs in ((False, range(30, 41)), (True, range(36, 49)), (True, range(78, 93))):
                for v in vs:
                    lab = f"s{shift}w{w}{'F' if full else 'H'}v{v}"
                    d.title()
                    if full:
                        d.entry(lines=2, label=lab)
                        d.newpage()
                    for _ in range(v):
                        d.entry(lines=1, gap=False, label=lab)
                    d.entry(lines=4, gap=False, last_nw=w - 2, fns={0: [2]} if v % 2 else None,
                            label=f"{lab}-probe")
                    for n in TRAIL[:6]:
                        d.entry(lines=n, gap=False, label=lab)
    d.notes.append("then sections that end on their page (the next \\mylettertitle: columns balanced at their "
                   "natural height, the right one the longer - the pages of question 12): k = 0..5 one-line entries "
                   "and m = 6, 7, 8 three-line entries whose last line has w = 3, 4, 5 words, so that the middle of "
                   "the section falls on every line of a three-line entry; a widow of w >= 4 evens the columns, "
                   "one of 3 words may not")
    for w in (3, 4, 5):
        for k in range(6):
            for m in (6, 7, 8):
                lab = f"end-w{w}k{k}m{m}"
                d.title()
                for _ in range(k):
                    d.entry(lines=1, gap=False, label=lab)
                for _ in range(m):
                    d.entry(lines=3, gap=False, last_nw=w - 2, label=lab)
    d.title()
    d.entry(lines=2, label="end")


def sc_pair(d):
    d.notes.append("a two-line paragraph parted (the Rav, question 19: C): its first line at the foot of the right "
                   "column, its last line alone atop the left one when it has four words or more, never at the foot "
                   "of a page. One-line entries adding up to v lines, then a 2-line entry whose last line has w = 3, "
                   "4, 5 words, then more entries: its lines walk through the foot of the right column (v = 30..40 "
                   "on a heading page, 36..48 on a full page) and of the left one (v = 78..92); every other variant "
                   "with a 2-line footnote on its first line; the whole sweep twice, the second shifted by a page")
    for shift in (0, 1):
        if shift:
            d.title()
            d.entry(lines=2, label="shift")
        for w in (3, 4, 5):
            for full, vs in ((False, range(30, 41)), (True, range(36, 49)), (True, range(78, 93))):
                for v in vs:
                    lab = f"s{shift}w{w}{'F' if full else 'H'}v{v}"
                    d.title()
                    if full:
                        d.entry(lines=2, label=lab)
                        d.newpage()
                    for _ in range(v):
                        d.entry(lines=1, gap=False, label=lab)
                    d.entry(lines=2, gap=False, last_nw=w - 2, fns={0: [2]} if v % 2 else None,
                            label=f"{lab}-probe")
                    for n in TRAIL[:6]:
                        d.entry(lines=n, gap=False, label=lab)
    d.notes.append("then sections that end on their page (columns balanced at their natural height, the right one "
                   "the longer - the page of question 19): k = 0..5 one-line entries and m = 9..16 two-line entries "
                   "whose last line has w = 3, 4, 5 words, so that the middle of the section falls between the two "
                   "lines of a two-line entry; a last line of w >= 4 evens the columns, one of 3 words may not")
    for w in (3, 4, 5):
        for k in range(6):
            for m in range(9, 17):
                lab = f"end-w{w}k{k}m{m}"
                d.title()
                for _ in range(k):
                    d.entry(lines=1, gap=False, label=lab)
                for _ in range(m):
                    d.entry(lines=2, gap=False, last_nw=w - 2, label=lab)
    d.title()
    d.entry(lines=2, label="end")


def make_gap(sizes):
    def sc(d):
        d.notes.append(f"the gap rule (the Rav, question 2): on a full page, entries adding up to v lines "
                       f"(v = 60..92), then an entry whose 1st-line token carries a footnote of {sizes} lines: "
                       f"near the page foot it does not fit, and the white it would leave grows and shrinks "
                       f"with v - up to two lines keep it whole (S), more split it (C)")
        for size in sizes:
            for v in range(60, 93):
                d.title()
                d.entry(lines=2, label=f"f{size}v{v}")
                d.newpage()
                d.run_of_entries(v, label=f"f{size}v{v}")
                d.entry(lines=4, fns={1: [size]}, label=f"f{size}v{v}-probe")
                for n in TRAIL:
                    d.entry(lines=n, label=f"f{size}v{v}")
    return sc


def sc_gapfine(d):
    d.notes.append("the gap rule's threshold (the Rav, question 2): a split needs the mark line, two footnote "
                   "lines and the least band (7pt less than the usual one), so on a page that has footnotes "
                   "already only a white of about 31..35pt beyond the band can go either way. On a full page: v "
                   "one-line entries, the first with a footnote of m lines (12pt a line: -2pt modulo a body "
                   "line), k of them with the gap between entries (4.47pt) and the rest without, so the white "
                   "moves by about 2pt; then a one-line entry with an 8-line footnote")
    for m in (1, 2, 3):
        for v in range(76, 87):
            for k in range(4):
                lab = f"m{m}v{v}k{k}"
                d.title()
                d.entry(lines=2, label=lab)
                d.newpage()
                for i in range(v):
                    d.entry(lines=1, gap=i < k, fns={0: [m]} if i == 0 else None, label=lab)
                d.entry(lines=1, fns={0: [8]}, gap=False, label=f"{lab}-probe")
                for n in TRAIL:
                    d.entry(lines=n, label=lab)


def sc_splitlines(d):
    d.notes.append("the split's lines (the Rav, question 2, with at least two lines of the footnote on each page): "
                   "on a full page, v one-line entries (k of them with the gap between entries, 4.47pt, so the "
                   "room moves by a few points), then a one-line entry with a footnote of m = 4, 5, 6 lines and "
                   "right after it one with a one-line footnote: no cut can take more lines than the first mark's "
                   "(the second would have to fit whole after it), so the room under the columns for the first "
                   "footnote walks through each of its lines: from two lines and while two or more go on, it is "
                   "split; else kept whole. Until Nov 2026 the package compared 24pt with the whole height: it "
                   "never split a 4-line footnote")
    for m in (4, 5, 6):
        for v in range(70, 92):
            for k in range(3):
                lab = f"m{m}v{v}k{k}"
                d.title()
                d.entry(lines=2, label=lab)
                d.newpage()
                for i in range(v):
                    d.entry(lines=1, gap=i < k, label=lab)
                d.entry(lines=1, fns={0: [m]}, gap=False, label=f"{lab}-probe")
                d.entry(lines=1, fns={0: [1]}, gap=False, label=f"{lab}-next")
                for n in TRAIL[:6]:
                    d.entry(lines=n, label=lab)


def sc_longend(d):
    d.notes.append("a long footnote (44, 55 and 120 lines: under, about and over a page) whose mark comes k = 0, 2, "
                   "5, 9 lines into a fresh page, in a 2-line entry, and t = 0, 1, 3, 8, 30 lines before the section "
                   "ends (\\mylettertitle): the page cannot hold it whole, a split with full columns would end the "
                   "section on it (nosplit 4), so it is split under the line of its mark (G) - the book's page 197 "
                   "of 16/11/2026 (k 4, t 22, 48 lines) kept two lines a column and 596pt of white")
    for f in (44, 55, 120):
        for k in (0, 2, 5, 9):
            for t in (0, 1, 3, 8, 30):
                lab = f"f{f}k{k}t{t}"
                d.title()
                d.entry(lines=2, label=lab)
                d.newpage()
                for i in range(k):
                    d.entry(lines=1, label=lab)
                d.entry(lines=2, fns={0: [f]}, label=f"{lab}-mark")
                d.run_of_entries(t, label=lab, maxlen=3)
    # the mark on a one-line entry, and on every line after it, to the section's end: one more line in each
    # column brings two marks, so the cut that ends with the mark's line has the right column one line longer
    # (\milon@underlast)
    for f in (44, 120):
        for k in (2, 3, 5, 8):
            for t in (1, 3):
                lab = f"dense-f{f}k{k}t{t}"
                d.title()
                d.entry(lines=2, label=lab)
                d.newpage()
                for i in range(k):
                    d.entry(lines=1, label=lab)
                d.entry(lines=1, fns={0: [f]}, label=f"{lab}-mark")
                d.run_of_entries(t, label=lab, fn_every=1, fnsize=1, maxlen=1)
    d.title()
    d.entry(lines=3)


def sc_giant_dense(d):
    d.notes.append("the giant rule (the Rav, question 3): footnotes of 70 and 120 lines with marks close after "
                   "them: on the long one's own line, on the next lines, and on the first lines after it - the "
                   "lines atop a page it runs over may hold no footnote of their own")
    for s in (70, 120):
        d.title()
        d.run_of_entries(20, label=f"before{s}")
        d.entry(lines=4, fns={1: [s], 2: [1]}, label=f"giant{s}-then-mark-next-line")
        d.entry(lines=2, fns={0: [2]}, label=f"giant{s}-mark-first-line-after")
        d.run_of_entries(40, label=f"after{s}", fn_every=2, fnsize=1)
        d.title()
        d.run_of_entries(20, label=f"before{s}b")
        d.entry(lines=6, fns={1: [s]}, label=f"giant{s}-plain")
        d.run_of_entries(12, label=f"gap{s}b", maxlen=3)
        d.entry(lines=3, fns={1: [2]}, label=f"giant{s}-later-mark")
        d.run_of_entries(40, label=f"after{s}b")
    # a footnote taller than two pages whose mark comes in mid-page, a few lines before the next mark: split
    # under the line of its mark (G), and those lines open the next page, all of its rest; a split that fills
    # the columns (C, D) would take them (the book's page 679 of 16/11/2026: then its next page all footnote)
    for s in (100, 140):
        d.title()
        d.run_of_entries(20, label=f"mid{s}")
        d.entry(lines=2, fns={0: [s]}, label=f"giant{s}-mid")
        d.run_of_entries(8, label=f"mid{s}-after", maxlen=2)
        d.entry(lines=1, fns={0: [1]}, label=f"mid{s}-next-mark")
        d.run_of_entries(30, label=f"mid{s}-tail")


def sc_sizes(d):
    d.notes.append("א: footnotes of 1..40 lines in order; ב: mixed sizes; ג: 3 marks on one line; "
                   "ד: a mark on each of 10 consecutive lines; ה: ~30 one-line footnotes over a page; "
                   "ו: adjacent marks (two footnotes after one token); ז: marks in headword / source")
    d.title()
    for s in range(1, 41):
        d.entry(lines=4, fns={2: [s]}, label=f"size{s}")
    d.title()
    for s in [12, 1, 25, 3, 30, 2, 18, 7, 35, 1, 1, 22, 9, 14, 5]:
        d.entry(lines=d.rng.randint(2, 6), fns={1: [s]}, label=f"mixed{s}")
        d.entry(lines=d.rng.randint(1, 4), label="mixed")
    d.title()
    for i in range(12):
        d.entry(lines=2, per_line_tokens=3, fns={1: [1], 2: [2], 3: [1]}, label=f"three-on-a-line{i}")
        d.entry(lines=3, label="filler")
    d.title()
    for i in range(4):
        d.entry(lines=10, fns={k: [1 + (k % 3)] for k in range(1, 11)}, label=f"consecutive{i}")
        d.entry(lines=5, label="filler")
    d.title()
    for i in range(45):
        d.entry(lines=2, fns={1: [1]}, label=f"many{i}")
    d.title()
    for i in range(10):
        d.entry(lines=3, fns={1: [1, 2]}, label=f"adjacent{i}")
        d.entry(lines=2, fns={2: [1, 1, 1]}, label=f"adjacent3-{i}")
        d.entry(lines=3, label="filler")
    d.title()
    for i in range(10):
        d.entry(lines=3, fns={0: [2], -1: [1]}, label=f"head-and-source{i}")
        d.entry(lines=4, label="filler")


def make_giant(sizes):
    def sc(d):
        d.notes.append(f"footnotes taller than a page or nearly: {sizes} lines (a page body is ~51 footnote lines)")
        for s in sizes:
            d.title()
            d.run_of_entries(30, label=f"before{s}")
            d.entry(lines=4, fns={1: [s]}, label=f"giant{s}")
            d.run_of_entries(60, label=f"after{s}", fn_every=4, fnsize=2)
    return sc


END_SIZES = [1, 2, 3] + list(range(30, 43)) + list(range(64, 81))


def sc_ends_title(d):
    d.notes.append(f"sections of n lines (n in {END_SIZES}) each followed by \\mylettertitle")
    for n in END_SIZES:
        d.title()
        if n >= 3:
            d.entry(lines=2, fns={1: [2]}, label=f"n{n}")
            d.run_of_entries(n - 4 if n > 4 else 0, label=f"n{n}")
            if n > 4:
                d.entry(lines=2, fns={1: [1]}, label=f"n{n}")
            else:
                d.entry(lines=n - 2, label=f"n{n}")
        else:
            d.entry(lines=n, label=f"n{n}")
    d.title()
    d.entry(lines=3)


def sc_ends_slave(d):
    d.notes.append(f"\\mylettertitle, a section of n lines (n in {END_SIZES}) with footnotes, then "
                   "\\myletterslave and 8 more lines with a footnote")
    for n in END_SIZES:
        d.title()
        if n >= 3:
            d.entry(lines=2, fns={1: [2]}, label=f"n{n}")
            d.run_of_entries(n - 2, label=f"n{n}")
        else:
            d.entry(lines=n, fns={1: [1]}, label=f"n{n}")
        d.slave()
        d.entry(lines=3, fns={1: [2]}, label=f"n{n}-cont")
        d.entry(lines=5, label=f"n{n}-cont")


def sc_volume(d):
    d.notes.append("two volumes (the Rav's answer 29): a chapter with two letters, \\milonvolume, a chapter with "
                   "two letters; volume 1 ends with a short letter (Q31's right column) and a footnote")
    d.chapter("ק")
    d.title()
    d.run_of_entries(70, fn_every=4)
    d.slave()
    d.run_of_entries(30, fn_every=5)
    d.entry(lines=2, fns={1: [3]}, label="vol1-end")
    d.volume()
    d.chapter("ר", "myintrochapter")   # no motto page: the blank page after the opening page (\milonvolblankpage)
    d.title()
    d.run_of_entries(60, fn_every=4)
    d.slave()
    d.run_of_entries(20, fn_every=5)


def sc_orphan(d):
    d.notes.append("a section of n lines (n = 10..70), \\myletterslave, then an entry whose first line has a "
                   "footnote of 30 or 15 lines: as n grows the footnote stops fitting under the heading, which "
                   "must then go to the next page with its lines (never alone at the bottom of a page)")
    for fn in (30, 15):
        for n in range(10, 71, 5):
            d.title()
            d.entry(lines=2, fns={1: [1]}, label=f"f{fn}n{n}")
            d.run_of_entries(n - 2, label=f"f{fn}n{n}")
            d.slave()
            d.entry(lines=3, fns={1: [fn]}, label=f"f{fn}n{n}-after")
            d.run_of_entries(12, label=f"f{fn}n{n}-after")


def sc_ends_multi(d):
    d.notes.append("several short sections on one page: 6 x (\\myletterslave + 3..5 lines with a footnote), x4")
    for g in range(4):
        d.title()
        d.entry(lines=3, fns={1: [1]}, label=f"g{g}")
        for k in range(6):
            d.slave()
            d.entry(lines=d.rng.randint(1, 3), fns={1: [d.rng.randint(1, 3)]}, label=f"g{g}s{k}")
            d.entry(lines=2, label=f"g{g}s{k}")


def sc_forced(d):
    d.notes.append("\\newpage after 5 lines, mid right column, in the left column, right after a footnote, "
                   "twice in a row, and just before a heading; footnotes before and after each")
    d.title()
    for where in (5, 25, 60, 61, 62):
        d.run_of_entries(where, label=f"before-np{where}", fn_every=3, fnsize=2)
        d.entry(lines=3, fns={2: [3]}, label=f"at-np{where}")
        d.newpage()
        d.entry(lines=3, fns={1: [2]}, label=f"after-np{where}")
        d.run_of_entries(20, label=f"after-np{where}", fn_every=3, fnsize=1)
    d.entry(lines=2, fns={-1: [2]}, label="fn-then-np")
    d.newpage()
    d.entry(lines=4, label="after-fn-np")
    d.newpage()
    d.newpage()
    d.entry(lines=4, fns={1: [1]}, label="after-double-np")
    d.run_of_entries(30, label="x", fn_every=4)
    d.newpage()
    d.title()
    d.entry(lines=4, fns={1: [1]}, label="after-np-title")
    d.run_of_entries(30, label="y")


def sc_blocks(d):
    d.notes.append("א: 90 two-line entries; ב: 60 two-line entries without gaps; ג: 150 one-line entries; "
                   "ד: one 55-line entry; ה: one 110-line entry with footnotes; ו: two-line entries with footnotes")
    d.title()
    for i in range(90):
        d.entry(lines=2, label=f"two{i}")
    d.title()
    for i in range(60):
        d.entry(lines=2, gap=False, label=f"two-nogap{i}")
    d.title()
    for i in range(150):
        d.entry(lines=1, label=f"one{i}")
    d.title()
    d.run_of_entries(10, label="pre55")
    d.entry(lines=55, label="long55")
    d.run_of_entries(30, label="post55")
    d.title()
    d.run_of_entries(10, label="pre110")
    d.entry(lines=110, fns={5: [2], 40: [3], 41: [1], 90: [2]}, label="long110")
    d.run_of_entries(30, label="post110")
    d.title()
    for i in range(80):
        d.entry(lines=2, fns={1: [d.rng.choice([1, 2, 4])]} if i % 5 == 0 else None, label=f"two-fn{i}")


def sc_empty(d):
    d.notes.append("heading right after heading: title+title, title+slave, slave+slave, and a heading at the end")
    d.title()
    d.title()
    d.run_of_entries(20, fn_every=3, label="a")
    d.title()
    d.slave()
    d.run_of_entries(20, fn_every=3, label="b")
    d.slave()
    d.slave()
    d.run_of_entries(20, fn_every=3, label="c")
    d.newpage()
    d.title()
    d.run_of_entries(10, label="d")
    d.title()


def make_random(seed):
    def sc(d):
        d.notes.append(f"random mixed content, seed {seed}")
        r = d.rng
        d.title()
        lines = 0
        while lines < 15 * 80:
            x = r.random()
            if x < 0.012:
                d.title()
            elif x < 0.025:
                d.slave()
            elif x < 0.03:
                d.newpage()
            n = r.choice([1, 1, 2, 2, 2, 3, 3, 4, 5, 6, 8, 10, 12])
            nitems = n * ITEMS_PER_LINE - 3
            fns = {}
            if r.random() < 0.3:
                ntok = nitems // 3 + 1
                for _ in range(r.choice([1, 1, 1, 2, 3])):
                    fns.setdefault(r.randint(0, ntok), []).append(r.choice([1, 1, 2, 2, 3, 4, 6, 9, 14]))
            d.entry(items=nitems, fns=fns, fnmode="free", gap=r.random() < 0.85, label=f"r{seed}")
            lines += n
    return sc


SCENARIOS = {"plain": (sc_plain, 11)}
for full in (False, True):
    for size in (1, 3, 8):
        SCENARIOS[f"sweep{'F' if full else 'H'}{size}"] = (make_sweep(full, size), 20 + size)
SCENARIOS.update({
    "sizes": (sc_sizes, 31),
    "giant": (make_giant([60]), 41),
    "giant-near": (make_giant([45, 50]), 42),
    # over two pages: the rest of the split is itself taller than a page (the real book has one of ~115 lines)
    "giant3": (make_giant([115, 130]), 43),
    "orphan": (sc_orphan, 54),
    "ends-title": (sc_ends_title, 51),
    "ends-slave": (sc_ends_slave, 52),
    "ends-multi": (sc_ends_multi, 53),
    "forced": (sc_forced, 61),
    "blocks": (sc_blocks, 71),
    "empty": (sc_empty, 81),
    # the Rav's answers of 16/11/2026 (questions 2, 3, 5)
    "club": (sc_club, 91),
    "gap": (make_gap([6, 14, 26]), 92),
    "giant-dense": (sc_giant_dense, 93),
    "gapfine": (sc_gapfine, 94),
    "longend": (sc_longend, 95),
    "splitlines": (sc_splitlines, 96),
    # the Rav's answers of 17/11/2026 (question 12)
    "widow": (sc_widow, 97),
    # the Rav's answers of 18/11/2026 (question 19)
    "pair": (sc_pair, 98),
    # the Rav's answer 29 (26/11/2026): two volumes
    "volume": (sc_volume, 99),
})
for s in range(1, 6):
    SCENARIOS[f"random{s}"] = (make_random(s), 1000 + s)


def generate(outdir, names=None):
    out = []
    for name, (fn, seed) in SCENARIOS.items():
        if names and name not in names:
            continue
        d = Doc(name, seed)
        fn(d)
        out.append(d.write(outdir))
    return out


if __name__ == "__main__":
    if "--list" in sys.argv:
        print("\n".join(SCENARIOS))
        sys.exit(0)
    only = sys.argv[sys.argv.index("--only") + 1].split(",") if "--only" in sys.argv else None
    for p in generate(sys.argv[1], only):
        print("written", p)
