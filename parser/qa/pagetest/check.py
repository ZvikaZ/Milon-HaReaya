"""Check a milonpage build against the package's promises (properties P1..P11, see README.md).

    uv run python qa/pagetest/check.py <build dir> [--ref <dir of the reference build>] [--max N] [--json out]

The build dir holds milon.pdf, milon.log, milon.lay; optional: manifest.json (written by gen.py: synthetic
content with ids - then P1/P2/P7 are exact), build.json (written by run.py: exit code, timeout),
milon.lay.run1 (the lay file of an earlier identical run, for P6), and a reference build of the same
content with the committed template (default <dir>/ref) for P8.
Without a manifest (real book content) P1 is checked by footnote numbers (marks and labels) and P2/P7/P9 are
skipped (qa/structure_oracle.py checks the Rav's Q5 rule on the book). Exit code 1 if any property fails.
Places where the package could not keep one of the Rav's rules and says so in milon.lay are listed apart,
"for the Rav's decision": they are not failures.
"""
import collections
import difflib
import json
import re
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import glyphlines  # noqa: E402
import pdftext  # noqa: E402

# Bottom of the text block: 10.7in paper - 1.8cm bottom margin (milon.tex geometry).
TEXT_BOTTOM = 10.7 * 72 - 1.8 / 2.54 * 72
BASE_TOL = 0.5  # pt: "the same baseline"
BAND_MIN, BAND_MAX = 27.0, 41.0
LEADING = 14.0
STRETCH_MAX = 1.0  # pt per line: the package promises "a fraction of a point per line"
E_STRETCH_MAX = 0.3  # a page set at natural height (NATURAL kinds): its lines are not stretched
# milon.lay kinds whose columns are set at their natural height, balanced with the right column the longer:
# E end of a section, S short page (filling it would stretch too much), F \newpage, G a split long footnote,
# D the last footnote going on to the next page where full columns would stretch too much
NATURAL = ("E", "S", "F", "G", "D")
# kinds whose columns are stretched to one height, both ending on the page's last line (C: \milonsplitlong,
# like N with the last footnote going on to the next page)
FULL = ("N", "C")
# kinds that split a footnote: its rest opens the next page's footnotes
SPLITS = ("G", "C", "D")
# kinds that split the page's last footnote because keeping it whole would leave too much white (Rav Q2)
SPLITLAST = ("C", "D")
PARAGRAPHS = 4.47  # \paragraphs: 4.47pt plus 1.2pt minus 0.4pt, between entries
# \milonmaxbadness: a normal page whose columns would stretch more than this is made short (S). TeX's badness
# is about 100 r^3 (r = stretch used / stretch available), so the package allows r up to (B/100)^(1/3).
MAXBADNESS = 1500
R_MAX = (MAXBADNESS / 100) ** (1 / 3)
# between two entries the stretchable glue is \baselineskip's 0.2 + \paragraphs' 1.2 + \parskip's 0.1
GAP_STRETCH_MAX = 1.5 * R_MAX + 0.1  # (3.8pt at 1500) at most this much above nominal ...
GAP_SHRINK_MAX = 0.6  # ... and below it (the shrink allows 0.4 + 0.1)
# The Rav's answers of 16/11/2026 (review/2026-11-16-rav-answers/answers.md), as milonpage.sty sets them:
SPLITGAP = 35.0  # question 2: \milonsplitgap - up to two lines of white keep a long footnote whole, more split it
GAP_TOL = 5.0  # the white measured in the PDF vs the package's own figure
GIANT_LINES = 2  # question 3: \milongiantlines - text lines in each column atop a page of a long footnote
GIANT_MAX_AFTER = 2 * GIANT_LINES + 3  # ... and at most this many after its mark (lines that cannot be parted)
UNDER_ROOM = 80.0  # white on a short page that holds a footnote's line and two of its lines (P10)
FOOT_BASELINE = 11.955  # the footnotes' line distance (\myfootnotesize 9/12, as the PDF shows it)
SPLIT_LINES = 2  # a footnote that goes on to the next page: at least this many of its lines on each page
FOOT_STRUT = 8.4  # the height of a footnote's first line, at least (\myfootnotesize's strut: .7 of 12pt)
FOOT_DP = 3.6  # ... and the depth of its last line (.3 of 12pt)
ROOM_TOL = 0.5  # pt: a short page's white that would still hold its next line (P10, check_room)
PT = 72.27 / 72  # TeX points in a PDF point
WIDOW_WORDS = 4  # question 12 (17/11/2026): a paragraph's last line may open the left column with this many words
WORD_GAP = 1.2  # pt: characters further apart than this are in two words (a space is 1.7pt at the least)
WORD_RE = re.compile(r"[א-תA-Za-z0-9]")


def line_words(line):
    """The words of a printed line (marks aside): runs of characters parted by a space's width, holding a
    letter or a digit (a lone dash is not a word), as src/widowmarks.py counts them."""
    cs = sorted((c for c in line.chars if not c.c.isspace()), key=lambda c: c.x0)
    words, cur, x1 = [], "", None
    for c in cs:
        if x1 is not None and c.x0 - x1 > WORD_GAP:
            words.append(cur)
            cur = ""
        cur += c.c
        x1 = c.x1 if x1 is None or c.x0 - x1 > WORD_GAP else max(x1, c.x1)
    if cur:
        words.append(cur)
    return sum(1 for w in words if WORD_RE.search(w))
# milon.lay nosplit: why a footnote that left more than two lines of white could not go on to the next page
NOSPLIT_WHY = {1: "no room for the footnote's first two lines under the columns, or less than its last two lines "
                  "would go on",
               2: "the columns would stretch beyond \\milonmaxbadness (full, and balanced ones leave no room)",
               3: "\\milonsplitlongfalse",
               4: "the section ends with its lines (what follows would put its footnotes before the rest)",
               5: "the lines that would fill the page bring more footnotes than one split can hold",
               6: "it could be split under the line of its mark, but that line opens a paragraph and would stand "
                  "alone at the foot of this left-hand page (the rule of question 5), or its paragraph's last line "
                  "would open the next page alone (question 12), or it would part a two-line paragraph"}
PROPS = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8", "P9", "P10", "P11"]
NAMES = {"P1": "footnote on its mark's page, once, in order", "P2": "no body line lost/duplicated/reordered",
         "P3": "columns end together; fixed page bottom; no overfull", "P4": "small adjustment; band 27..41pt",
         "P5": "no errors, no plan warnings, terminates", "P6": "deterministic milon.lay",
         "P7": "no widow at a column top (but a 4-word one atop the left, Rav Q12)",
         "P8": "line identity with the committed template",
         "P9": "no paragraph's first line alone at the foot of a left-hand page (Rav Q5)",
         "P10": "a long footnote splits only where keeping it whole leaves > 2 lines (Rav Q2)",
         "P11": "text atop every page of a footnote longer than a page (Rav Q3)"}


class Result:
    def __init__(self):
        self.status = {p: "PASS" for p in PROPS}
        self.details = collections.defaultdict(list)
        self.info = collections.defaultdict(list)
        # places where the package could not keep a rule and said so (milon.lay): not failures, but a list
        # for the Rav's decision
        self.decisions = []

    def decide(self, p, msg):
        self.decisions.append(f"{p} {msg}")

    def fail(self, p, msg):
        self.status[p] = "FAIL"
        self.details[p].append(msg)

    def skip(self, p, why):
        self.status[p] = "SKIP"
        self.info[p].append(why)

    def note(self, p, msg):
        self.info[p].append(msg)


def read_lay(path):
    """The rows of milon.lay: page kind C F h band HR HL firstfn lastfn trials badR badL gbal pageno gap club
    nosplit rid room (until Nov 2026 the first 13, 14 or 18 fields only: then pageno = page - 2, the rest 0)."""
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        f = line.split()
        if len(f) not in (13, 14, 18, 20):
            rows.append(dict(odd=line))
            continue
        pt = lambda s: float(s[:-2])  # noqa: E731
        new = len(f) >= 18
        rows.append(dict(page=int(f[0]), kind=f[1], C=pt(f[2]), F=pt(f[3]), h=pt(f[4]), band=pt(f[5]),
                         HR=pt(f[6]), HL=pt(f[7]), first=int(f[8]), last=int(f[9]), trials=int(f[10]),
                         badR=int(f[11]), badL=int(f[12]),
                         # no cut makes the right column the longer one: 1 it is stretched to end with the
                         # left one, 2 the left one stays the longer (the package says so)
                         gbal=int(f[13]) if len(f) >= 14 else 0,
                         # \c@page: odd = a left-hand page (the template: page 1 is PDF page 3)
                         pageno=int(f[14]) if new else int(f[0]) - 2,
                         gap=pt(f[15]) if new else None, club=int(f[16]) if new else 0,
                         nosplit=int(f[17]) if new else 0,
                         # nosplit 1/2 because of the room: the footnote kept whole and the room it had
                         rid=int(f[18]) if len(f) == 20 else 0, room=pt(f[19]) if len(f) == 20 else None))
    return rows


# ---------------------------------------------------------------------------------------------- tokens
def token_positions(pages):
    """Every token found, in reading order: list of dict(tok, page, area, col, seg, base, x0, x1, line)."""
    out, merged = [], []
    for p in pages:
        for li, ln in enumerate(p.lines):
            toks, bad = ln.tokens()
            for t, a, b in toks:
                out.append(dict(tok=t, page=p.number, area=ln.area, col=ln.col, seg=ln.seg, base=ln.base,
                                x0=a, x1=b, line=ln))
            for t in bad:
                merged.append((p.number, t))
    return out, merged


def describe_diff(expected, found, where, limit):
    """Human-readable differences between two token sequences."""
    msgs = []
    sm = difflib.SequenceMatcher(None, expected, found, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        exp, got = expected[i1:i2], found[j1:j2]
        pages = sorted({where[t] for t in got if t in where}) or \
            sorted({where[t] for t in expected[max(0, i1 - 1):i2 + 1] if t in where})
        msgs.append(f"{tag}: expected {fmt(exp)} found {fmt(got)} (pages {pages})")
        if len(msgs) >= limit:
            break
    return msgs


def fmt(seq):
    seq = list(seq)
    if len(seq) <= 6:
        return str(seq)
    return f"[{seq[0]}..{seq[-1]} ({len(seq)})]"


# ---------------------------------------------------------------------------------------------- checks
def check_p1_p2_p7(R, pages, man, limit, lay=()):
    found, merged = token_positions(pages)
    rows = page_rows(lay)
    first_note = {}  # page -> the first token of its footnote area
    for f in found:
        if f["area"] == "F" and f["page"] not in first_note:
            first_note[f["page"]] = f["tok"]
    for page, t in merged:
        R.fail("P2", f"page {page}: digits printed glued into one number {t}")
    body_exp = [t for para in man["paras"] for t in para["tokens"]]
    fn_exp = [t for f in man["footnotes"] for t in f["tokens"]]
    para_of = {t: i for i, para in enumerate(man["paras"]) for t in para["tokens"]}
    fn_of = {t: i for i, f in enumerate(man["footnotes"]) for t in f["tokens"]}
    occ = collections.defaultdict(list)
    for f in found:
        occ[f["tok"]].append(f)

    # ---------------- P2: body tokens in reading order
    body_found = [f["tok"] for f in found if f["tok"] < 900000]
    where = {f["tok"]: f["page"] for f in found}
    for f in found:
        if f["tok"] < 900000 and f["area"] != "B":
            R.fail("P2", f"page {f['page']}: body token {f['tok']} printed in the footnote area")
        if f["tok"] not in para_of and f["tok"] not in fn_of:
            R.fail("P2", f"page {f['page']}: unknown token {f['tok']}")
    if body_found != body_exp:
        lost = [t for t in body_exp if t not in occ]
        dup = [t for t in body_exp if len(occ.get(t, [])) > 1]
        R.fail("P2", f"body sequence differs: {len(lost)} lost, {len(dup)} duplicated tokens")
        for m in describe_diff(body_exp, body_found, where, limit):
            R.fail("P2", m)
    heads = [h.visual for p in pages for h in p.headings]
    if heads != man["headings"]:
        R.fail("P2", f"headings printed {heads} expected {man['headings']}")
    R.note("P2", f"{len(body_exp)} body tokens, {len(man['paras'])} paragraphs, {len(heads)} headings")

    # ---------------- P1: footnotes
    fn_found = [f["tok"] for f in found if f["tok"] >= 900000]
    nbad = 0
    by_anchor = collections.defaultdict(list)
    for f in man["footnotes"]:
        by_anchor[f["anchor"]].append(f)
    for f in man["footnotes"]:
        lab = f"footnote {f['num']} (id {f['id']}, {f['lines'] or '~'} lines, {f['label']})"
        a = occ.get(f["anchor"], [])
        if len(a) != 1:
            R.fail("P1", f"{lab}: its anchor token {f['anchor']} printed {len(a)} times")
            nbad += 1
            continue
        mpage = a[0]["page"]
        pages_of = collections.Counter()
        problems = []
        for t in f["tokens"]:
            o = occ.get(t, [])
            if len(o) != 1:
                problems.append(f"token {t} printed {len(o)} times")
            for x in o:
                pages_of[x["page"]] += 1
                if x["area"] != "F":
                    problems.append(f"token {t} not in the footnote area (page {x['page']})")
        if not pages_of:
            problems.append("its text is not printed")
        elif set(pages_of) != {mpage}:
            # a footnote longer than a page's room is split (the package reports the page as G): its parts on
            # consecutive pages from the mark's page on, each continuation opening its page's footnotes
            ps = sorted(pages_of)
            split_ok = (ps[0] == mpage and ps == list(range(mpage, ps[-1] + 1))
                        and any(r["kind"] in SPLITS for r in rows.get(mpage, []))
                        and all(first_note.get(q) in f["tokens"] for q in ps[1:]))
            if split_ok:
                R.note("P1", f"{lab}: split over pages {ps} "
                             f"({'/'.join(sorted({r['kind'] for r in rows.get(mpage, [])} & set(SPLITS)))})")
            else:
                problems.append(f"mark on page {mpage}, text on pages {dict(sorted(pages_of.items()))}")
        # the footnote's number at the right edge of its first line
        first = occ.get(f["tokens"][0], [])
        if first and first[0]["area"] == "F":
            got = pdftext.label_of(first[0]["line"])
            if got != f["num"]:
                problems.append(f"its first line shows number {got}")
        if problems:
            nbad += 1
            R.fail("P1", f"{lab}: " + "; ".join(problems))
    # marks: the digits glued to the left of each anchor token (RTL: what follows the token is to its left)
    for anchor, fs in by_anchor.items():
        a = occ.get(anchor, [])
        if len(a) != 1:
            continue
        a = a[0]
        near = [c for c in a["line"].mark_clusters() if -1.0 <= a["x0"] - c[2] <= 6.0]
        nums = [str(f["num"]) for f in fs]
        want = {"".join(reversed(nums)), "".join(nums)}
        got = near[-1][0] if near else None
        if got not in want:
            R.fail("P1", f"page {a['page']}: mark after token {anchor} reads {got!r}, expected "
                         f"{' or '.join(sorted(want))} (footnotes {nums})")
    if fn_found != fn_exp:
        R.fail("P1", "footnote tokens not printed exactly once in order:")
        for m in describe_diff(fn_exp, fn_found, where, limit):
            R.fail("P1", "   " + m)
    R.note("P1", f"{len(man['footnotes'])} footnotes, {nbad} misplaced")

    # ---------------- P7: widows (last line of a multi-line paragraph alone at the top of a column). The Rav's
    # answer 12 (17/11/2026): it may open the left column, when it has four words or more (a source's counted);
    # never the right column, nor a page.
    colstart = {}  # (page, seg, col) -> first line baseline
    for f in found:
        if f["area"] == "B":
            k = (f["page"], f["seg"], f["col"])
            colstart[k] = min(colstart.get(k, 1e9), f["base"])
    order = sorted(colstart, key=lambda k: (k[0], k[1], k[2] != "R"))
    colidx = {k: i for i, k in enumerate(order)}
    nwid = nleft = 0
    for i, para in enumerate(man["paras"]):
        first, last = occ.get(para["tokens"][0]), occ.get(para["tokens"][-1])
        if not first or not last or len(first) != 1 or len(last) != 1:
            continue
        a, b = first[0], last[0]
        ka, kb = (a["page"], a["seg"], a["col"]), (b["page"], b["seg"], b["col"])
        if ka == kb or ka not in colidx or kb not in colidx:
            continue
        if abs(b["base"] - colstart[kb]) < 1.0:
            # the paragraph's last line opens column kb
            n = line_words(b["line"])
            lab = (f"page {b['page']} column {b['col']}: last line of paragraph {para['tokens'][0]} ({para['label']},"
                   f" {para['lines'] or '~'} lines, {n} words in it) starts the column")
            if kb[2] == "L" and (kb[0], kb[1], "R") in colidx and n >= WIDOW_WORDS:
                nleft += 1
                continue
            nwid += 1
            R.fail("P7", "widow - " + lab)
    R.note("P7", f"{len(man['paras'])} paragraphs checked, {nleft} last lines of {WIDOW_WORDS} words or more "
                 f"opening a left column (allowed)")


def decompose(s, cands):
    """Split a run of mark digits (adjacent marks print glued: '2722') into numbers, preferring known ones."""
    best = {len(s): (0, [])}
    for i in range(len(s) - 1, -1, -1):
        opts = []
        for j in range(i + 1, min(len(s), i + 3) + 1):
            if s[i] == "0" or j not in best:
                continue
            n = int(s[i:j])
            cost = (0 if n in cands else 10) + 1 + best[j][0]
            opts.append((cost, [n] + best[j][1]))
        if opts:
            best[i] = min(opts)
    return best.get(0, (99, [int(s)]))[1]


def check_p1_marks(R, pages, limit, content=None, lay=()):
    """Real content: a footnote's number printed under the rule must have its mark on the same page.
    content: the content.tex text, if available - its \\footnotemark[n] re-mentions are never split, and a
    mark with no footnote nearby is a failure unless its number is re-mentioned somewhere.
    lay: the milon.lay rows - a footnote continued after a G page (a footnote longer than a page, split by
    the package) is expected."""
    remention = {int(n) for n in re.findall(r"\\footnotemark\[(\d+)\]", content or "")}
    giant = {r["page"] for r in lay if r.get("kind") in SPLITS}
    labels, marks, cont = {}, {}, []
    for p in pages:
        labels[p.number] = [pdftext.label_of(ln) for ln in p.foot()]
        if p.foot() and labels[p.number][0] is None:
            cont.append(p.number)
        labels[p.number] = [n for n in labels[p.number] if n is not None]
    for p in pages:
        near = set()  # numbers printed under the rule on this and the neighbouring pages
        wide = set()
        for q in range(p.number - 2, p.number + 3):
            wide |= set(labels.get(q, []))
            if abs(q - p.number) <= 1:
                near |= set(labels.get(q, []))
        ms = []
        for ln in p.lines:
            if ln.area == "B":
                for t, a, b in ln.mark_clusters():
                    parts = [int(t)]
                    # two marks printed side by side read as one number ("27" + "22" = "2722"): split only
                    # into distinct numbers that are all footnotes nearby, and only when the whole is not one
                    # (a re-mention of an old footnote, e.g. "37", must stay whole)
                    if len(t) > 1 and int(t) not in wide and int(t) not in remention:
                        d = decompose(t, near)
                        if len(d) > 1 and len(set(d)) == len(d) and all(x in near for x in d):
                            parts = d
                    ms += parts
        marks[p.number] = ms
    n = 0
    for p in pages:
        for k in labels[p.number]:
            if k not in marks[p.number]:
                where = [q for q in (p.number + 1, p.number - 1, p.number + 2, p.number - 2)
                         if k in marks.get(q, [])]
                n += 1
                R.fail("P1", f"page {p.number}: footnote {k} printed without its mark on the page"
                             + (f" (mark on page {where[0]})" if where else " (no mark nearby: a recurrence?)"))
        for k in marks[p.number]:
            # a \footnotemark[k] re-mention points back to footnote k of its section, printed some pages
            # before; a footnote k on the next page is then another section's
            remention_here = k in remention and any(k in labels.get(q, []) for q in range(p.number - 30, p.number))
            if k not in labels[p.number] and any(k in labels.get(q, []) for q in (p.number + 1, p.number + 2)):
                if remention_here:
                    R.note("P1", f"p{p.number}: mark {k} taken as a \\footnotemark re-mention (footnote {k} is "
                                 f"on an earlier page too)")
                    continue
                n += 1
                R.fail("P1", f"page {p.number}: mark {k} - its footnote is printed on a later page")
            elif (content is not None and k not in remention
                  and not any(k in labels.get(q, []) for q in range(p.number - 2, p.number + 3))):
                n += 1
                R.fail("P1", f"page {p.number}: mark {k} - no footnote {k} printed on this page or near it")
    for pn in cont:
        if pn - 1 in giant:
            R.note("P1", f"p{pn}: continues the footnote split on page {pn - 1} (G/C)")
        else:
            R.fail("P1", f"page {pn}: the footnote area starts with a line without a number (a footnote "
                         f"continued from the previous page)")
    R.note("P1", "number-based check (no ids): limits - a recurrence mark (\\footnotemark) looks like a mark "
                 "without footnote; the same number twice near a page break can hide a misplacement")


HEADING_TOP_MAX = 180.0  # a letter title that opens a page: \vspace*{0.5cm} + \subsubsection put it at ~173.6
FN_DEPTH = 3.5  # the most a footnote block's last line goes below its baseline (\milon@fnmaxdepth)
BAND_NOM = 34.0  # \milonbandnom: the band where LaTeX finishes the page (E)


def could_hold_all(r):
    """A row at natural height (E, F, S): would all its lines fit in the right column, the left one empty?
    Then "no cut with the right column the longer" is not true. Counted with a full entry gap between the
    two columns' lines and the smallest room, so a doubtful case is never called false. (G: the columns of
    a page with a split footnote have a room of their own.)"""
    if r["kind"] not in ("E", "F", "S"):
        return False
    room = r["C"]
    if r["F"] > 0:
        room -= r["F"] + (FN_DEPTH + BAND_NOM if r["kind"] == "E" else BAND_MIN)
    return r["HR"] + r["HL"] + LEADING + PARAGRAPHS <= room


def page_rows(lay):
    out = collections.defaultdict(list)
    for r in lay:
        if "page" in r:
            out[r["page"]].append(r)
    return out


def check_p3_p4(R, pages, lay, log, man):
    rows = page_rows(lay)
    if any("odd" in r for r in lay):
        R.fail("P3", f"malformed lines in milon.lay: {[r['odd'] for r in lay if 'odd' in r][:3]}")
    n_over = log.count("Overfull \\vbox")
    if n_over:
        R.fail("P3", f"{n_over} 'Overfull \\vbox' in the log")
    bottoms = collections.Counter()
    adj, e_adj, gaps = [], [], []
    para_of = {t: i for i, para in enumerate(man["paras"]) for t in para["tokens"]} if man else {}
    for p in pages:
        rs = rows.get(p.number)
        if not rs:
            continue
        last = rs[-1]
        body = [ln for ln in p.lines if ln.area == "B"]
        # the lay rows of a page belong, in order, to its column segments that hold text (a heading in
        # mid-page closes one multicols and opens the next; an empty environment writes no row)
        segs = sorted({b.seg for b in body})
        seg_row = dict(zip(segs, rs)) if len(segs) == len(rs) else {}
        seg_kind = {s: r["kind"] for s, r in seg_row.items()}
        if len(segs) != len(rs):
            R.note("P3", f"p{p.number}: {len(rs)} lay rows for {len(segs)} column segments - E checks skipped")
        # ---- line spacing from the PDF (independent of the lay file), on every page with a lay row
        if man:
            for col in ("R", "L"):
                prev = None
                for ln in sorted([b for b in body if b.col == col], key=lambda b: (b.seg, b.base)):
                    toks, _ = ln.tokens()
                    pid = para_of.get(toks[0][0]) if toks else None
                    if prev and pid is not None and prev[0] is not None and prev[2] == ln.seg:
                        g = ln.base - prev[1]
                        kind = seg_kind.get(ln.seg)
                        if prev[0] == pid:  # two lines of one paragraph
                            if abs(g - LEADING) > STRETCH_MAX:
                                adj.append((p.number, col, g))
                            # (gbal 1: the right column is stretched to end with the left one, the Rav's
                            # answer to question 4; P4's limits apply)
                            stretched = col == "R" and seg_row.get(ln.seg, {}).get("gbal") == 1
                            if kind in NATURAL and abs(g - LEADING) > E_STRETCH_MAX and not stretched:
                                e_adj.append((p.number, col, g, kind))
                        elif pid == prev[0] + 1:  # the last line of one entry, the first of the next
                            nominal = LEADING + PARAGRAPHS if man["paras"][pid].get("gap", True) else LEADING
                            if not nominal - GAP_SHRINK_MAX <= g <= nominal + GAP_STRETCH_MAX:
                                gaps.append((p.number, col, g, nominal))
                    prev = (pid, ln.base, ln.seg)
        # ---- columns at their natural height (E end of a section, S short page, F \newpage, G split
        # footnote): the right column must not be the shorter one
        for s, kind in seg_kind.items():
            if kind not in NATURAL:
                continue
            ends = {c: max((b.base for b in body if b.col == c and b.seg == s), default=None) for c in "RL"}
            row = seg_row[s]
            if row["gbal"] == 1 and ends["R"] is not None and ends["L"] is not None \
                    and abs(ends["L"] - ends["R"]) > BASE_TOL:
                # no cut makes the right column the longer one: it is stretched to end with the left one (the
                # Rav's answer to question 4)
                R.fail("P3", f"page {p.number} ({kind}): gbal 1, but the right column does not end with the "
                             f"left one (R {ends['R']:.2f}, L {ends['L']:.2f})")
            elif ends["R"] is not None and ends["L"] is not None and ends["L"] > ends["R"] + LEADING / 2:
                msg = (f"page {p.number} ({kind}): the left column ends {ends['L'] - ends['R']:.1f}pt "
                       f"below the right one (R {ends['R']:.2f}, L {ends['L']:.2f})")
                if row["gbal"] and could_hold_all(row):
                    R.fail("P3", msg + " - reported as having no such cut, but the right column could hold "
                                       "all the lines")
                elif row["gbal"] == 2:
                    # no cut with the right column the longer (its next lines cannot be parted and do not
                    # fit), and stretching it to the left one's end is beyond \milonmaxbadness: for the Rav
                    R.decide("P3", msg + " - no such cut, and the right column cannot stretch that far")
                else:
                    R.fail("P3", msg)
            if ends["R"] is None and ends["L"] is not None:
                R.fail("P3", f"page {p.number} ({kind}): the right column is empty, the left one is not")
        for r in rs:  # every row, whatever its kind
            if r["kind"] in FULL and max(r["badR"], r["badL"]) > MAXBADNESS and max(r["badR"], r["badL"]) < 1000000:
                R.fail("P4", f"page {p.number}: a column stretched beyond \\milonmaxbadness ({r['badR']}/{r['badL']}"
                             f" > {MAXBADNESS})")
            if r["badR"] >= 1000000 or r["badL"] >= 1000000:
                R.fail("P3", f"page {p.number} ({r['kind']}): an overfull column (badness {r['badR']}/{r['badL']}; "
                             f"the package sets \\vfuzz=\\maxdimen, so TeX does not warn)")
            if r["h"] < 0:
                R.fail("P3", f"page {p.number} ({r['kind']}): negative column height h={r['h']}pt "
                             f"(footnotes {r['F']}pt on a {r['C']}pt page)")
            # columns + footnotes taller than the page: the footnotes run off its bottom (G: F is the whole
            # footnote before round B splits it; E: LaTeX finishes the page)
            if r["kind"] not in ("G", "E") and r["h"] + r["F"] > r["C"] + 0.5:
                R.fail("P3", f"page {p.number} ({r['kind']}): columns {r['h']}pt + footnotes {r['F']}pt do not fit "
                             f"the page's {r['C']}pt")
        # a heading alone at the bottom of a page: no line under it, while its lines open the next page (lines
        # before any heading there). A heading with nothing under it in the content itself is not flagged.
        nxt = next((q for q in pages if q.number == p.number + 1), None)
        if (p.headings and max((b.seg for b in body), default=0) < len(p.headings) and nxt is not None
                and any(ln.area == "B" and ln.seg == 0 for ln in nxt.lines)):
            R.fail("P3", f"page {p.number}: the heading {p.headings[-1].visual[:20]!r} is alone at the bottom of "
                         f"the page (its lines begin on the next page)")
        # a heading that opens a page without footnotes stands at the page's top: the white of a short page goes
        # below its columns. (Synthetic content only: there every heading that opens a page is a letter title;
        # until Nov 2026 such a page stretched the glue above it, and the heading came down to mid-page. With
        # footnotes \flushbottom takes a few points of the heading's glue to bring them down: as ever.)
        if man and p.headings and p.rule_y is None and not any(ln.area == "B" and ln.seg == 0 for ln in p.lines) \
                and p.headings[0].base > HEADING_TOP_MAX:
            R.fail("P3", f"page {p.number} ({last['kind']}): the heading that opens the page stands at "
                         f"{p.headings[0].base:.1f}, not at the top (at most {HEADING_TOP_MAX})")
        if last["kind"] == "E":
            continue  # LaTeX finishes the page: what follows the section decides its bottom
        seg = max((b.seg for b in body), default=0)
        cols = {c: max((b.base for b in body if b.col == c and b.seg == seg), default=None) for c in "RL"}
        foot = p.foot()
        if last["kind"] in FULL:
            if cols["R"] is None or cols["L"] is None:
                R.fail("P3", f"page {p.number}: a column is empty on a normal page (R {cols['R']}, L {cols['L']})")
            elif abs(cols["R"] - cols["L"]) > BASE_TOL:
                R.fail("P3", f"page {p.number}: columns end at different baselines R {cols['R']:.2f} "
                             f"L {cols['L']:.2f}")
        # the page bottom is fixed: the last footnote line, or on a normal page without footnotes the last
        # body line (a short page without footnotes ends where its text ends)
        if foot:
            bottom = max(ln.base for ln in foot)
        elif last["kind"] == "N":
            bottom = max((c for c in cols.values() if c), default=None)
        else:
            bottom = None
        if bottom is not None:
            bottoms[round(bottom, 1)] += 1
            if abs(bottom - TEXT_BOTTOM) > BASE_TOL:
                R.fail("P3", f"page {p.number} ({last['kind']}): last line ({'footnote' if foot else 'body'}) at "
                             f"{bottom:.2f}, page bottom is {TEXT_BOTTOM:.2f} ({bottom - TEXT_BOTTOM:+.2f}pt)")
        if last["kind"] not in FULL:
            R.note("P4", f"p{p.number} ({last['kind']}): band {last['band']:.1f} F {last['F']:.0f}")
            continue
        # ---- P4 from the lay file
        r = last
        dR = r["h"] - r["HR"]
        dL = r["h"] - r["HL"] if r["HL"] else 0.0
        R.note("P4", f"p{p.number}: stretch R {dR:+.1f} L {dL:+.1f} band {r['band']:.1f} F {r['F']:.0f}")
        if r["F"] > 0 and not BAND_MIN - 0.01 <= r["band"] <= BAND_MAX + 0.01:
            R.fail("P4", f"page {p.number}: band {r['band']:.2f}pt outside [{BAND_MIN}, {BAND_MAX}]")
        # PDF cross-check of the band: rule - last body baseline
        if r["F"] > 0 and p.rule_y and cols["R"] and cols["L"]:
            gap = p.rule_y - max(cols.values())
            R.note("P4", f"p{p.number}: PDF white from last body baseline to the rule {gap:.1f}pt")
    R.note("P3", f"page bottoms on normal pages (y: count): {dict(sorted(bottoms.items()))}; "
                 f"expected {TEXT_BOTTOM:.2f}")
    groups = collections.defaultdict(list)
    for pn, col, g in adj:  # in-paragraph gaps
        groups[(pn, col)].append(g)
    for (pn, col), gs in sorted(groups.items()):
        worst = max(gs, key=lambda g: abs(g - LEADING))
        R.fail("P4", f"page {pn} column {col}: {len(gs)} line gaps inside paragraphs off the {LEADING}pt leading "
                     f"by more than {STRETCH_MAX}pt, worst {worst:.2f}pt")
    groups = collections.defaultdict(list)
    for pn, col, g, kind in e_adj:
        groups[(pn, col, kind)].append(g)
    for (pn, col, kind), gs in sorted(groups.items()):
        worst = max(gs, key=lambda g: abs(g - LEADING))
        R.fail("P3", f"page {pn} column {col} ({kind}): natural-height columns stretched - {len(gs)} line gaps "
                     f"inside paragraphs off {LEADING}pt by more than {E_STRETCH_MAX}pt, worst {worst:.2f}pt")
    groups = collections.defaultdict(list)
    for pn, col, g, nominal in gaps:
        groups[(pn, col)].append((g, nominal))
    for (pn, col), gs in sorted(groups.items()):
        g, nominal = max(gs, key=lambda x: abs(x[0] - x[1]))
        R.fail("P4", f"page {pn} column {col}: {len(gs)} gaps between entries outside "
                     f"[nominal -{GAP_SHRINK_MAX}, +{GAP_STRETCH_MAX}], worst {g:.2f}pt (nominal {nominal:.2f})")
    if not man:
        R.note("P4", "line and entry spacing not checked (needs a manifest)")
    elif "gap" not in man["paras"][0]:
        R.note("P4", "manifest without 'gap': every entry assumed to follow \\paragraphs (regenerate with gen.py)")


def first_lines(byn, page, n=3):
    """The first n body lines after page `page`: the right column of the next page that holds lines, in its
    first part (None: there are none, or a heading comes first - what came before it ended there)."""
    q = page + 1
    while q in byn and not any(ln.area == "B" for ln in byn[q].lines) and not byn[q].headings:
        q += 1  # a page of footnotes only
    p = byn.get(q)
    if p is None:
        return None
    body = [ln for ln in p.lines if ln.area == "B"]
    if not body or (p.headings and min(b.seg for b in body) > 0):
        return None
    seg = min(b.seg for b in body)
    return sorted([b for b in body if b.seg == seg and b.col == "R"], key=lambda b: b.base)[:n]


def page_white(p):
    """The white above the footnote rule: from the last body line of the page's last part to the rule."""
    body = [ln for ln in p.lines if ln.area == "B"]
    if p.rule_y is None or not body:
        return None
    seg = max(b.seg for b in body)
    return p.rule_y - max(b.base for b in body if b.seg == seg)


def check_p9(R, pages, man, lay):
    """The Rav's answer to question 5: no paragraph's first line alone at the foot of the left column of a
    left-hand (odd-numbered) page, where the reader turns the leaf; at the foot of a right column or of a
    right-hand page it may stand. Where the package says the left column holds nothing else (milon.lay club 1)
    the page is listed for the Rav."""
    found, _ = token_positions(pages)
    occ = collections.defaultdict(list)
    for f in found:
        occ[f["tok"]].append(f)
    rows = page_rows(lay)
    ends = {}  # (page, seg, col) -> the column's last baseline
    for f in found:
        if f["area"] == "B":
            k = (f["page"], f["seg"], f["col"])
            ends[k] = max(ends.get(k, -1e9), f["base"])
    counts = collections.Counter()
    for para in man["paras"]:
        a, b = occ.get(para["tokens"][0]), occ.get(para["tokens"][-1])
        if not a or not b or len(a) != 1 or len(b) != 1:
            continue
        a, b = a[0], b[0]
        here = (a["page"], a["seg"], a["col"])
        if a["area"] != "B" or here == (b["page"], b["seg"], b["col"]) or abs(a["base"] - ends[here]) > 1.0:
            continue  # the paragraph is within one column, or its first line is not the column's last
        if a["col"] == "R":
            counts["right column"] += 1
            continue
        rs = rows.get(a["page"], [])
        pageno = rs[-1]["pageno"] if rs else a["page"] - 2
        if pageno % 2 == 0:
            counts["left column, right-hand page"] += 1
            continue
        counts["left column, left-hand page"] += 1
        msg = (f"page {a['page']} (number {pageno}, a left-hand page): the first line of paragraph "
               f"{para['tokens'][0]} ({para['label']}) alone at the foot of the left column")
        if rs and rs[-1]["club"]:
            R.decide("P9", msg + " - the column holds nothing else, says the package")
        else:
            R.fail("P9", msg)
    R.note("P9", f"first lines alone at a column foot: {dict(counts) or 'none'}")


def check_p10(R, pages, lay):
    """The Rav's answer to question 2: a long footnote that does not fit stays whole (the page short) when the
    white this leaves beyond the usual band is up to two lines (SPLITGAP: two and a half), and goes on to the
    next page (C, D) when it is more. C/D pages: by the package's figure (what keeping it whole would have left).
    S pages: by the white measured in the PDF (the rule's distance from the last line, less the constant that
    an N page shows between it and its band), which must also agree with the package's figure. A big gap that
    is not split: listed for the Rav when the package says no split was possible (nosplit, NOSPLIT_WHY), but for
    nosplit 1, two lines can't stay on each page, which his answer 11 settled (the whole note on the next page); a
    failure when the next page opens with a footnote mark (the line that went on with its footnote), and also
    despite a nosplit when that page splits the footnote anyway (G) and this page has room for the mark's line
    and two lines of it (UNDER_ROOM): the split belongs here, under the line of its mark - unless only the club
    rule forbids it (nosplit 6)."""
    rows = page_rows(lay)
    byn = {p.number: p for p in pages}
    offs = []
    for p in pages:
        rs = rows.get(p.number, [])
        w = page_white(p)
        if len(rs) == 1 and rs[0]["kind"] == "N" and rs[0]["F"] > 0 and w is not None:
            offs.append(w - rs[0]["band"])
    k = statistics.median(offs) if offs else None
    if k is not None:
        R.note("P10", f"the rule stands {k:.2f}pt off the band on N pages (median of {len(offs)}, spread "
                      f"{max(offs) - min(offs):.2f}pt)")
    n_c = n_s = 0
    for p in pages:
        rs = rows.get(p.number)
        if not rs:
            continue
        r = rs[-1]
        if r["kind"] in SPLITLAST:
            n_c += 1
            if r["gap"] is None:
                R.fail("P10", f"page {p.number} ({r['kind']}): milon.lay has no gap (the package before Nov 2026)")
            elif r["gap"] <= SPLITGAP:
                R.fail("P10", f"page {p.number} ({r['kind']}): the footnote goes on to the next page, but keeping "
                              f"it whole would leave only {r['gap']:.1f}pt of white (whole up to {SPLITGAP}pt)")
            continue
        if r["kind"] not in ("S", "X"):
            continue
        n_s += 1
        gap, how = r["gap"], "the package's figure"
        body = [ln for ln in p.lines if ln.area == "B"]
        if r["kind"] == "S" and body:
            last = max(b.base for b in body if b.seg == max(x.seg for x in body))
            if r["F"] > 0 and k is not None and page_white(p) is not None:
                gap, how = page_white(p) - k - BAND_NOM, "measured"
            elif r["F"] == 0 and not p.foot():
                # no footnotes (the long one went on with its line): the white down to the page bottom
                gap, how = TEXT_BOTTOM - last, "measured"
            if how == "measured" and r["gap"] is not None and abs(gap - r["gap"]) > GAP_TOL:
                R.fail("P10", f"page {p.number} (S): {gap:.1f}pt of white beyond the band in the PDF, the package "
                              f"says {r['gap']:.1f}pt")
        if gap is None or gap <= SPLITGAP + (GAP_TOL if how == "measured" else 0):
            continue
        first = first_lines(byn, p.number)
        cause = bool(first) and any(ln.marks for ln in first)
        msg = f"page {p.number} ({r['kind']}): {gap:.1f}pt of white beyond the band ({how})"
        if cause and gap > UNDER_ROOM and r["nosplit"] != 6 and \
                any(x["kind"] == "G" for x in rows.get(p.number + 1, [])):
            # the next page splits the footnote of its first lines anyway: the split belongs here, under the line
            # of its mark (\milon@splitunder; nosplit 6: but for the club rule, for the Rav). Until Nov 2026: the
            # book's page 197, two lines a column and 596pt
            R.fail("P10", msg + ", and the next page opens with the footnote's mark and splits it (G): it should "
                                "be split here, under that line")
            continue
        if r["nosplit"] == 1:
            # the Rav's answer 11 (17/11/2026, A: "עדיף"): a footnote that can't leave two lines on each page goes
            # whole to the next page, and the page stays short; for a longer one too, not cut a line earlier
            R.note("P10", msg + " - the footnote can't leave two lines on each page, so it goes whole to the next "
                                "page: the Rav's answer 11 (A)")
        elif r["nosplit"]:
            why = NOSPLIT_WHY.get(r["nosplit"], f"nosplit {r['nosplit']}")
            R.decide("P10", msg + f" - the footnote could not go on to the next page: {why}, says the package")
        elif cause:
            R.fail("P10", msg + ", more than two lines, and the next page opens with a footnote mark: the "
                                "footnote should have gone on to the next page")
        else:
            R.note("P10", f"p{p.number}: " + msg + ", not because of a footnote")
    R.note("P10", f"{n_c} pages with a footnote going on to the next (C/D), {n_s} short (S/X)")


def check_room(R, pages, lay, man):
    """Part of P10: a short page (S) holds every line that fits. The white it leaves beyond the band (the
    package's figure, which P10 checks against the PDF) must be less than what its next line takes: a line in
    the right column (the columns even: the right one a line longer, as \\milon@oddcut sets it; the right one
    a line longer already: none), its footnotes and the least band. Not where that line may not end the page:
    the last but one of its paragraph (its last would open the next page alone, a widow), or a paragraph's first
    line on a left-hand page (the club rule, question 5); nor where an entry's gap (\\paragraphs) moves with the
    lines (not modelled: counted). Until Nov 2026 the package grew a page by a line in each column only, and a
    page stayed short with room for the next line: qa/pagetest splitlines, four lines of white."""
    if not man:
        return
    rows = page_rows(lay)
    byn = {p.number: p for p in pages}
    found, _ = token_positions(pages)
    where = {}
    for f in found:
        if f["area"] == "B":
            where.setdefault(f["tok"], (f["page"], f["seg"], f["col"], round(f["base"], 1)))
    para_of, lines_of = {}, {}
    for i, para in enumerate(man["paras"]):
        keys = []
        for t in para["tokens"]:
            para_of[t] = i
            k = where.get(t)
            if k and (not keys or keys[-1] != k):
                keys.append(k)
        lines_of[i] = keys
    fn_at = collections.defaultdict(list)
    for fn in man["footnotes"]:
        fn_at[fn["anchor"]].append(fn["lines"])

    def place(ln):
        """(paragraph, its line number from 0, its lines, the line's tokens) or None"""
        toks = [t for t, _, _ in ln.tokens()[0]]
        ps = {para_of[t] for t in toks if t in para_of}
        key = (ln.page, ln.seg, ln.col, round(ln.base, 1))
        if len(ps) != 1:
            return None
        i = ps.pop()
        return (i, lines_of[i].index(key), len(lines_of[i]), toks) if key in lines_of[i] else None

    def gapped(pl):
        return pl[1] == 0 and man["paras"][pl[0]].get("gap", True)

    n_ok = n_skip = 0
    for p in pages:
        rs = rows.get(p.number)
        if not rs or rs[-1]["kind"] != "S" or rs[-1]["gap"] is None:
            continue
        r = rs[-1]
        first = first_lines(byn, p.number, 1)
        body = [ln for ln in p.lines if ln.area == "B"]
        if not first or not body:
            continue
        seg = max(b.seg for b in body)
        left = sorted([b for b in body if b.seg == seg and b.col == "L"], key=lambda b: b.base)
        x = place(first[0])
        tops = [place(b) for b in left[:2]]
        if x is None or None in tops or len(tops) < 2:
            n_skip += 1
            continue
        i, k, n, toks = x
        if (n >= 2 and k == n - 2) or (k == 0 and n >= 2 and r["pageno"] % 2 == 1):
            continue  # a widow, or the club rule: that line may not end the page
        sizes = [s for t in toks for s in fn_at.get(t, [])]
        if gapped(x) or any(gapped(t) for t in tops) or None in sizes:
            n_skip += 1
            continue
        if abs(r["HR"] - r["HL"]) < 1.0:
            dh = LEADING  # the left column's first line goes to the right one
        elif abs(r["HR"] - r["HL"] - LEADING) < 1.0:
            dh = 0.0  # the left column takes it
        else:
            n_skip += 1
            continue
        fn = sum(sizes) * FOOT_BASELINE * PT
        if not fn:
            need = dh
        elif r["F"] == 0:
            need = dh + fn - FOOT_DP + BAND_MIN  # (the package's gap has no band then)
        else:
            need = dh + fn + BAND_MIN - BAND_NOM
        n_ok += 1
        if r["gap"] - need > ROOM_TOL:
            R.fail("P10", f"page {p.number} (S): {r['gap']:.1f}pt of white beyond the band, and its next line "
                          f"(page {first[0].page}, line {k + 1} of {n} of entry {man['paras'][i]['label']}"
                          + (f", footnotes of {sizes} lines" if sizes else "") + f") takes {need:.1f}pt: it fits "
                          f"(the right column a line longer)")
    R.note("P10", f"{n_ok} short pages: their next line does not fit" +
           (f" ({n_skip} not checked: an entry's gap or an odd shape)" if n_skip else ""))


def check_fnl(R, pages, lay, d, synthetic=False):
    """Part of P10: a footnote goes on to the next page only with at least SPLIT_LINES of its lines on each
    page, and the package reads its lines right. From the PDF: a footnote opens at the line with its number
    (pdftext.label_of); lines above the first such line continue a footnote from the page before. From
    milon.fnl (the package, when it makes each footnote): id, lines, fa (the room the lines above its first cut
    that leaves two lines take), fb (the room from which less than its last two lines go on), ka kb (the lines,
    from its top, whose baselines fa and fb reach: 2 and lines-1 where TeX may cut below them; 0 0 when not
    read or not cut; a fnl of 4 fields, before Nov 2026: 2 and lines-1). Every footnote printed whole on one
    page is compared with it: the same number of lines, and fb - fa = the distance from its line ka's baseline
    to its line kb's (the page's footnotes are matched to the ids of milon.lay's first..last; a page where the
    count differs is skipped). Until Nov 2026 the package cut by \\milonsplitmin (24pt) against the whole
    height, which refused cuts that leave exactly two lines; and, until 17/11/2026, it took every gap between
    a footnote's lines for a cut: TeX may not cut before a paragraph's last line in a footnote (nowidow), and a
    footnote whose first paragraph has three lines went on with one line on its mark's page."""
    rows = page_rows(lay)
    feet = {}
    for p in pages:
        foot = sorted(p.foot(), key=lambda ln: ln.base)
        starts = [i for i, ln in enumerate(foot) if pdftext.label_of(ln) is not None]
        feet[p.number] = (foot, starts)
    # at least two lines of a footnote that goes on, on each page
    for p in pages:
        foot, starts = feet[p.number]
        nxt = feet.get(p.number + 1)
        if not nxt:
            continue
        nfoot, nstarts = nxt
        carried = nstarts[0] if nstarts else len(nfoot)
        if not carried:
            continue
        part = len(foot) - starts[-1] if starts else len(foot)
        if 0 < part < SPLIT_LINES:
            R.fail("P10", f"page {p.number}: a footnote goes on to the next page with only {part} line(s) here")
        if nstarts and carried < SPLIT_LINES:
            R.fail("P10", f"page {p.number + 1}: only {carried} line(s) of the footnote from page {p.number}")
    fnl = d / "milon.fnl"
    if not fnl.exists():
        R.note("P10", "no milon.fnl (the package before Nov 2026): the footnotes' lines not compared")
        return
    got = {}
    for line in fnl.read_text(encoding="utf-8").splitlines():
        f = line.split()
        if len(f) in (4, 6):
            n = int(f[1])
            ka, kb = (int(f[4]), int(f[5])) if len(f) == 6 else (2, n - 1)
            got[int(f[0])] = (n, float(f[2][:-2]), float(f[3][:-2]), ka, kb)
    guess = sum(1 for v in got.values() if v[0] == 0)
    if guess:
        # (a synthetic footnote holds nothing that could stop the reading; the book's may: noted)
        (R.fail if synthetic else R.note)("P10", f"{guess} footnotes the package could not read line by line "
                                                 f"(cut by their height)")
    n_cmp = n_skip = 0
    whole = {}  # id -> the baselines of a footnote printed whole on one page
    for p in pages:
        foot, starts = feet[p.number]
        ids = [i for r in rows.get(p.number, []) for i in range(r["first"], r["last"] + 1)]
        if not starts:
            continue
        if len(starts) != len(ids):
            n_skip += 1
            continue
        nxt = feet.get(p.number + 1)
        goes_on = bool(nxt) and bool(nxt[0]) and (not nxt[1] or nxt[1][0] > 0)
        for k, s in enumerate(starts):
            e = starts[k + 1] if k + 1 < len(starts) else len(foot)
            if k + 1 == len(starts) and goes_on:
                continue  # it goes on to the next page
            fid, lines = ids[k], foot[s:e]
            whole[fid] = [ln.base for ln in lines]
            if fid not in got or got[fid][0] == 0:
                continue
            n, fa, fb, ka, kb = got[fid]
            n_cmp += 1
            if n != len(lines):
                R.fail("P10", f"page {p.number}: footnote id {fid} has {len(lines)} lines, the package read {n}")
            elif n >= 4 and ka:
                printed = (lines[kb - 1].base - lines[ka - 1].base) * 72.27 / 72
                if abs((fb - fa) - printed) > 0.1:
                    R.fail("P10", f"page {p.number}: footnote id {fid}: the package puts its line {kb} "
                                  f"{fb - fa:.2f}pt below its line {ka}, the PDF {printed:.2f}pt")
    R.note("P10", f"the lines of {n_cmp} whole footnotes compared with the package's reading"
                  + (f" ({n_skip} pages skipped: numbers not matched)" if n_skip else ""))
    # a footnote kept whole for want of room (nosplit 1/2, milon.lay rid room): the room must hold less than its
    # first SPLIT_LINES lines, or all but less than SPLIT_LINES - by its lines in the PDF (it is printed whole
    # on a later page), from a first line FOOT_STRUT high (or as the package read it)
    n_ref = n_unk = 0
    for p in pages:
        for r in rows.get(p.number, []):
            if not r.get("rid") or r["nosplit"] not in (1, 2):
                continue
            base = whole.get(r["rid"])
            if base is None:
                n_unk += 1
                continue
            n_ref += 1
            n = len(base)
            if n < 2 * SPLIT_LINES:
                continue
            g = got.get(r["rid"])
            if g and g[0] and not g[3]:
                continue  # the package read no cut that leaves two lines on each page (TeX may not cut there)
            # (the lines TeX may cut below: as the package read them, else the second and the one before last)
            ka, kb = (g[3], g[4]) if g and g[0] and g[3] else (SPLIT_LINES, n - SPLIT_LINES + 1)
            ht1 = g[1] - (base[ka - 1] - base[0]) * PT if g and g[0] and g[3] else FOOT_STRUT
            lo = ht1 + (base[ka - 1] - base[0]) * PT
            hi = ht1 + (base[kb - 1] - base[0]) * PT
            if lo + 0.05 <= r["room"] < hi - 0.05:
                R.fail("P10", f"page {p.number}: footnote id {r['rid']} ({n} lines) kept whole (nosplit "
                              f"{r['nosplit']}), but the room under the columns, {r['room']:.1f}pt, holds its first "
                              f"{SPLIT_LINES} lines ({lo:.1f}pt) and leaves {SPLIT_LINES} or more for the next page "
                              f"(less than {hi:.1f}pt): the Rav's rule 2 splits it")
    if n_ref or n_unk:
        R.note("P10", f"{n_ref} footnotes kept whole for want of room checked against their lines"
                      + (f" ({n_unk} not printed whole: not checked)" if n_unk else ""))


def check_p11(R, pages, lay):
    """The Rav's answer to question 3: every page of a footnote longer than a page (G) opens with text lines,
    at least GIANT_LINES in each column (his note on page 682: no column of a single line). Fewer only where
    the next line holds a footnote mark of its own (its footnote would come after the long one's rest, on the
    next page: listed for the Rav) or the section ends."""
    rows = page_rows(lay)
    byn = {p.number: p for p in pages}
    n = 0
    for p in pages:
        if not any(r["kind"] == "G" for r in rows.get(p.number, [])):
            continue
        n += 1
        body = [ln for ln in p.lines if ln.area == "B"]
        seg = max((b.seg for b in body), default=0)
        cnt = {c: sum(1 for b in body if b.col == c and b.seg == seg) for c in "RL"}
        # no more text above it than the rule needs: the lines after the long footnote's mark (the page's last
        # mark: the lines atop may hold none after it), or all of them on a page that carries its rest. Until
        # Nov 2026 the package took the columns up to a third of the page (the book's page 198: 23 lines)
        order = [b for c in "RL" for b in body if b.col == c and b.seg == seg]
        marked = [i for i, b in enumerate(order) if b.marks]
        after = len(order) - 1 - marked[-1] if marked else len(order)
        if after > GIANT_MAX_AFTER:
            where = "after the long footnote's mark" if marked else "atop the rest of the long footnote"
            R.fail("P11", f"page {p.number} (G): {after} lines {where} (at most {GIANT_MAX_AFTER}: {GIANT_LINES} a "
                          f"column and what cannot be parted) - the footnote should start higher")
        if cnt["R"] >= GIANT_LINES and cnt["L"] >= GIANT_LINES:
            continue
        first = first_lines(byn, p.number, 1)
        msg = (f"page {p.number} (G): {cnt['R']} line(s) in the right column and {cnt['L']} in the left above "
               f"the long footnote (at least {GIANT_LINES} each)")
        # a page of the rest of a footnote taller than a page's room (no mark): did the page before split it
        # filling its columns (C, D) with lines after its mark? They were this page's text (until Nov 2026: the
        # book's page 679, D, 9 lines, and 680 all footnote). Its height: its lines on that page (from the line
        # with its number) and the rest the package carried (the row's F). A shorter footnote's rest alone on a
        # page is the case below: the next line's footnote does not fit after it
        prev = byn.get(p.number - 1)
        prow = (rows.get(p.number - 1) or [{}])[-1]
        if not marked and prev is not None and prow.get("kind") in SPLITLAST:
            pfoot = prev.foot()
            starts = [i for i, ln in enumerate(pfoot) if pdftext.label_of(ln) is not None]
            part = len(pfoot) - starts[-1] if starts else 0
            r0 = rows[p.number][-1]
            tall = part * FOOT_BASELINE + r0["F"] > r0["C"] - BAND_MIN
            pb = [ln for ln in prev.lines if ln.area == "B"]
            pseg = max((b.seg for b in pb), default=0)
            porder = [b for c in "RL" for b in pb if b.col == c and b.seg == pseg]
            pm = [i for i, b in enumerate(porder) if b.marks]
            pafter = len(porder) - 1 - pm[-1] if pm else 0
            if pafter and tall:
                R.fail("P11", msg + f" - page {p.number - 1} ({prow['kind']}) split the long footnote filling its "
                                    f"columns with {pafter} lines after its mark: they belong atop this page (G)")
                continue
        if not first:
            R.note("P11", f"p{p.number}: " + msg + " - the section ends")
        elif first[0].marks:
            R.decide("P11", msg + " - the next line holds a footnote mark of its own")
        else:
            R.fail("P11", msg)
    R.note("P11", f"{n} pages of a long footnote")


def check_p5(R, d, log):
    b = d / "build.json"
    if b.exists():
        info = json.loads(b.read_text())
        for run in info.get("runs", [info]):
            if run.get("timed_out"):
                R.fail("P5", f"xelatex did not finish within {run.get('timeout')}s (hang)")
            R.note("P5", f"xelatex exit {run.get('exit')} in {run.get('seconds', 0):.1f}s")
    if not (d / "milon.pdf").exists():
        R.fail("P5", "no milon.pdf")
    if not re.search(r"Output written on milon\.pdf", log):
        R.fail("P5", "the log has no 'Output written' line")
    errs = re.findall(r"^(?:! .*|\S+\.(?:tex|sty|cls):\d+: .*)$", log, re.M)
    for e in errs[:10]:
        R.fail("P5", f"LaTeX error: {e[:160]}")
    if len(errs) > 10:
        R.fail("P5", f"... {len(errs)} errors in all")
    # TeX wraps log lines at 79 characters anywhere, even inside a number ("92.400" / "18pt"): match the
    # words only, across line ends and the "(milonpage)" continuation prefix
    plan = re.findall(r"Footnotes\s+of\s+page\s+(\d+)\s+(?:\(milonpage\)\s+)?differ\s+from\s+the\s+plan", log)
    for w in plan[:10]:
        R.fail("P5", f"warning: the footnotes of page {w} differ from the plan")
    if len(plan) > 10:
        R.fail("P5", f"... {len(plan)} plan warnings in all")
    other = [w for w in re.findall(r"Package milonpage Warning: (.*)", log) if "differ from the plan" not in w]
    for w in other[:5]:
        R.note("P5", "milonpage warning: " + w)
    if "Emergency stop" in log or "Fatal error" in log:
        R.fail("P5", "emergency stop / fatal error")


def check_p6(R, d):
    a, b = d / "milon.lay.run1", d / "milon.lay"
    if not a.exists():
        R.skip("P6", "no milon.lay.run1 (built once)")
        return
    la, lb = a.read_text(encoding="utf-8").splitlines(), b.read_text(encoding="utf-8").splitlines()
    if la != lb:
        diff = [x for x in difflib.unified_diff(la, lb, "run1", "run2", lineterm="", n=0)][2:8]
        R.fail("P6", f"milon.lay differs between two runs ({len(la)} vs {len(lb)} lines): " + " | ".join(diff))


def check_p8(R, d, ref):
    if ref is None or not (ref / "milon.pdf").exists():
        R.skip("P8", "no reference build")
        return
    res = glyphlines.compare(ref / "milon.pdf", d / "milon.pdf")
    for kind, x in res.items():
        R.note("P8", f"{kind}: {x['nref']} lines (committed template) vs {x['ntest']}; "
                     f"{len(x['blocks'])} differing blocks, {len(x['shifted'])} lines with moved glyphs")
        for tag, rp, tp, na, nb in x["blocks"][:8]:
            R.fail("P8", f"{kind}: {tag} {na} line(s) of the committed build (pages {rp}) vs {nb} line(s) here "
                         f"(pages {tp})")
        if len(x["blocks"]) > 8:
            R.fail("P8", f"{kind}: ... {len(x['blocks'])} differing blocks in all")
        for rp, tp, w in x["shifted"][:8]:
            R.fail("P8", f"{kind}: same glyphs, spacing changed by up to {w:.2f}pt (committed page {rp}, "
                         f"here page {tp})")
        if len(x["shifted"]) > 8:
            R.fail("P8", f"{kind}: ... {len(x['shifted'])} lines with changed spacing in all")


def check(d, ref=None, limit=12):
    d = Path(d)
    R = Result()
    log = (d / "milon.log").read_text(encoding="utf-8", errors="replace") if (d / "milon.log").exists() else ""
    check_p5(R, d, log)
    if not (d / "milon.pdf").exists():
        for p in PROPS:
            if p != "P5":
                R.skip(p, "no PDF")
        return R
    pages = pdftext.load(str(d / "milon.pdf"))
    if (d / "milon.aux").exists():
        # the pages from another DOCX (the front, volume 2's opening) are not milonpage's: their footnotes are
        # LaTeX's own (round 11: a front page's notes under its text, in a minipage)
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        import pages as book_pages
        skip = book_pages.Book(str(d / "milon.pdf")).front_pages()
        pages = [p for p in pages if p.number not in skip]
    man = json.loads((d / "manifest.json").read_text(encoding="utf-8")) if (d / "manifest.json").exists() else None
    lay = read_lay(d / "milon.lay")
    if man:
        check_p1_p2_p7(R, pages, man, limit, lay)
    else:
        content = d / "content.tex"
        check_p1_marks(R, pages, limit, content.read_text(encoding="utf-8") if content.exists() else None, lay)
        R.skip("P2", "no manifest (real content)")
        R.skip("P7", "no manifest (real content)")
    if not lay:
        R.fail("P3", "no milon.lay")
    check_p3_p4(R, pages, lay, log, man)
    check_p6(R, d)
    check_p8(R, d, ref)
    if man:
        check_p9(R, pages, man, lay)
    else:
        R.skip("P9", "no manifest (real content)")
    check_p10(R, pages, lay)
    check_room(R, pages, lay, man)
    check_fnl(R, pages, lay, d, synthetic=bool(man))
    check_p11(R, pages, lay)
    return R


def main():
    d = Path(sys.argv[1])
    ref = Path(sys.argv[sys.argv.index("--ref") + 1]) if "--ref" in sys.argv else d / "ref"
    limit = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else 12
    R = check(d, ref, limit)
    for p in PROPS:
        print(f"{p} {R.status[p]:4}  {NAMES[p]}")
        for m in R.details[p][:limit]:
            print("      " + m)
        if len(R.details[p]) > limit:
            print(f"      ... {len(R.details[p])} findings in all")
        if "-v" in sys.argv:
            for m in R.info[p]:
                print("      (info) " + m)
        else:
            for m in [m for m in R.info[p] if not m.startswith("p")][:3]:
                print("      (info) " + m)
    if R.decisions:
        print(f"for the Rav's decision ({len(R.decisions)}):")
        for m in R.decisions[:limit]:
            print("      " + m)
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(
            json.dumps(dict(status=R.status, details=R.details, info=R.info, decisions=R.decisions),
                       ensure_ascii=False, indent=1),
            encoding="utf-8")
    sys.exit(1 if "FAIL" in R.status.values() else 0)


if __name__ == "__main__":
    main()
