"""Check a milonpage build against the package's promises (properties P1..P8, see README.md).

    uv run python qa/pagetest/check.py <build dir> [--ref <dir of the reference build>] [--max N] [--json out]

The build dir holds milon.pdf, milon.log, milon.lay; optional: manifest.json (written by gen.py: synthetic
content with ids - then P1/P2/P7 are exact), build.json (written by run.py: exit code, timeout),
milon.lay.run1 (the lay file of an earlier identical run, for P6), and a reference build of the same
content with the committed template (default <dir>/ref) for P8.
Without a manifest (real book content) P1 is checked by footnote numbers (marks and labels) and P2/P7 are
skipped. Exit code 1 if any property fails.
"""
import collections
import difflib
import json
import re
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
# E end of a section, S short page (filling it would stretch too much), F \newpage, G a split long footnote
NATURAL = ("E", "S", "F", "G")
# kinds whose columns are stretched to one height, both ending on the page's last line (C: \milonsplitlong,
# like N with the last footnote going on to the next page)
FULL = ("N", "C")
# kinds that split a footnote: its rest opens the next page's footnotes
SPLITS = ("G", "C")
PARAGRAPHS = 4.47  # \paragraphs: 4.47pt plus 1.2pt minus 0.4pt, between entries
# \milonmaxbadness: a normal page whose columns would stretch more than this is made short (S). TeX's badness
# is about 100 r^3 (r = stretch used / stretch available), so the package allows r up to (B/100)^(1/3).
MAXBADNESS = 1500
R_MAX = (MAXBADNESS / 100) ** (1 / 3)
# between two entries the stretchable glue is \baselineskip's 0.2 + \paragraphs' 1.2 + \parskip's 0.1
GAP_STRETCH_MAX = 1.5 * R_MAX + 0.1  # (3.8pt at 1500) at most this much above nominal ...
GAP_SHRINK_MAX = 0.6  # ... and below it (the shrink allows 0.4 + 0.1)
PROPS = ["P1", "P2", "P3", "P4", "P5", "P6", "P7", "P8"]
NAMES = {"P1": "footnote on its mark's page, once, in order", "P2": "no body line lost/duplicated/reordered",
         "P3": "columns end together; fixed page bottom; no overfull", "P4": "small adjustment; band 27..41pt",
         "P5": "no errors, no plan warnings, terminates", "P6": "deterministic milon.lay",
         "P7": "no widow at a column top", "P8": "line identity with the committed template"}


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
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        f = line.split()
        if len(f) not in (13, 14):
            rows.append(dict(odd=line))
            continue
        pt = lambda s: float(s[:-2])  # noqa: E731
        rows.append(dict(page=int(f[0]), kind=f[1], C=pt(f[2]), F=pt(f[3]), h=pt(f[4]), band=pt(f[5]),
                         HR=pt(f[6]), HL=pt(f[7]), first=int(f[8]), last=int(f[9]), trials=int(f[10]),
                         badR=int(f[11]), badL=int(f[12]),
                         # 1: the package could not make the right column the longer one (and says so)
                         gbal=int(f[13]) if len(f) == 14 else 0))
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
        if set(pages_of) != {mpage}:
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

    # ---------------- P7: widows (last line of a multi-line paragraph alone at the top of a column)
    colstart = {}  # (page, seg, col) -> first line baseline
    for f in found:
        if f["area"] == "B":
            k = (f["page"], f["seg"], f["col"])
            colstart[k] = min(colstart.get(k, 1e9), f["base"])
    order = sorted(colstart, key=lambda k: (k[0], k[1], k[2] != "R"))
    colidx = {k: i for i, k in enumerate(order)}
    nwid = 0
    for i, para in enumerate(man["paras"]):
        first, last = occ.get(para["tokens"][0]), occ.get(para["tokens"][-1])
        if not first or not last or len(first) != 1 or len(last) != 1:
            continue
        a, b = first[0], last[0]
        ka, kb = (a["page"], a["seg"], a["col"]), (b["page"], b["seg"], b["col"])
        if ka == kb or ka not in colidx or kb not in colidx:
            continue
        if abs(b["base"] - colstart[kb]) < 1.0:
            # the paragraph's last line opens column kb; is it the only line of the paragraph there?
            nwid += 1
            R.fail("P7", f"page {b['page']} column {b['col']}: widow - last line of paragraph {para['tokens'][0]}"
                         f" ({para['label']}, {para['lines'] or '~'} lines) starts the column")
    R.note("P7", f"{len(man['paras'])} paragraphs checked")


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
                            if kind in NATURAL and abs(g - LEADING) > E_STRETCH_MAX:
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
            if ends["R"] is not None and ends["L"] is not None and ends["L"] > ends["R"] + LEADING / 2:
                msg = (f"page {p.number} ({kind}): the left column ends {ends['L'] - ends['R']:.1f}pt "
                       f"below the right one (R {ends['R']:.2f}, L {ends['L']:.2f})")
                row = seg_row[s]
                if row["gbal"] and could_hold_all(row):
                    R.fail("P3", msg + " - reported as having no such cut, but the right column could hold "
                                       "all the lines")
                elif row["gbal"]:
                    # the package found no cut with the right column the longer (the right column's next
                    # lines cannot be parted and do not fit): reported, for the Rav
                    R.decide("P3", msg + " - no such cut, reported by the package")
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
