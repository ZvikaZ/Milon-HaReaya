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

WORDS = ("… … … … … … … … … … … … … … … "
         "… … … … … … … … … … … … … … … … "
         "העליון הכחות הנפשיים התחתון שבגוף הגופניים השפלים שמורה אמנם היחש החזק והקדושה להתאחד ולהתקרב "
         "התשובה כח עז אור דרך לב רוח נפש עם יד חי קדש תורה אמונה ישראל שלום חכמה בינה דעת חסד גבורה "
         "תפארת נצח הוד יסוד מלכות הארציות השמימית המנצחתה שפעת החיים היציריים המשתפלת דרגה החמריות "
         "המאור השפעה הוית הישות האצילי השכלי והמוסרי המצוחצח").split()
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
              per_line_tokens=1):
        """One entry = one paragraph.
        lines: exact number of lines (lines mode); items: free mode, number of words+tokens.
        fns: {token_index: [size, ...]} footnotes glued after the token with that index (0 = headword token,
             -1 = the last token, the one in the source); several sizes = adjacent marks.
        """
        fns = dict(fns or {})
        pool = SHORT if short else MID
        segs = []  # list of lists of atoms ('t', n) / ('w', s)
        if lines is not None:
            for i in range(lines):
                seg = []
                if per_line_tokens == 1:
                    nw = 2 if i == 0 or i == lines - 1 else 3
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

    # ------------------------------------------------------------------ output
    def write(self, outdir):
        d = os.path.join(outdir, self.name)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "content.tex"), "w", encoding="utf-8", newline="\n") as f:
            f.write("\n\n".join(self.tex) + "\n")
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
