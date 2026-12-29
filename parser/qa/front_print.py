"""The front matter (input_dict/פתיחה.docx after its title page) in the printed book (docs/plan-front-matter.md).

    uv run python qa/front_print.py [tex/milon.pdf]

The Rav, 3/12/2026 (ledger 10.6, Q49): the front pages "כמו בהדפסה הקודמת"; with no photos of the old print (the
user, 4/12: "תסתדר בלי") they print by פתיחה's Word pages (src/front.py print_pages), for his marks. Checks, on the
PDF pages before the book's title page (milon.aux's \\milonfrontpages, N):
1. the text: every word, number and mark of פתיחה after its title page printed there, in order, and nothing else
   but the contents' dot leaders and page numbers (text_oracle's tokens and pairing; the footnotes apart);
2. every group of Word pages (front.FGroup: a Word page that opens after a break or after white) opens a PDF page,
   a blank Word page is a blank page;
3. a placed page's lines at Word's heights (each line's top, as a fraction of the text area, within a line);
4. a contents line naming a body section shows the page its section opens on (milon.aux's \\milonsecpage);
5. N even (the index and the book's title page then open on left-hand pages), the book's title page counted -1 and
   the body's first page 1 (א);
6. reported: the index's first printed number against N + 1 (10.7: the Rav renumbers his index);
7. no running header, page number, rule or tab on the front pages;
8. the front's footnotes are LaTeX's own: milonpage's milon.fnl holds a row for each of the body's notes only.
Without input_dict/פתיחה.docx: nothing to check. Exit 1 on any finding.
"""
import os
import re
import sys

import pymupdf

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, "src")
import front  # noqa: E402
import pages  # noqa: E402
import pdfmodel  # noqa: E402
import text_oracle  # noqa: E402

LET = re.compile(r"[^א-ת]")
LEADER = re.compile(r"^\.+$")
PAGE_NO = re.compile(r"^(\d+|[א-ת]{1,4})$")   # a contents line's page number: Arabic (the front's) or Hebrew letters
HEAD_Y = 90       # pt: a running header's words above it
FRONT_HEAD_Y = 64  # pt: the front's page number ends above it (its text starts at 75pt, ledger 13.3)
LINE = 14.0       # pt: "within a line"
PLACED_TOL = 1.5  # pt: a placed line from Word's place (until 5/12/2026 a line's third, and the dedication's lines
                  # with vowel points sat up to 3pt high, unevenly spaced)


def tokens(text):
    """A text's tokens as a Hebrew reader meets them (text_oracle.reading_tokens on text that carries bidi.py's
    marks already: front._segments isolates each paragraph as Word orders it)."""
    import bidi
    out = []
    for part in re.split(f"({bidi.LRI}[^{bidi.PDI}]*{bidi.PDI})", text):
        if part.startswith(bidi.LRI):
            out += text_oracle.tokens_of(text_oracle.clean(part[1:-1]))[::-1]
        else:
            out += text_oracle.tokens_of(text_oracle.clean(part))
    return out


def word_tokens(groups):
    """Word's tokens of the front after its title page: (body, notes), the editor's markers left out."""
    body, notes = [], []
    for g in groups:
        for p in g.paras:
            for ln in "".join(pc[0] for pc in p.pieces if len(pc) < 5).replace(front.BREAK, " ").split("\n"):
                if front.page_marker(ln):
                    continue
                body += [text_oracle.Tok(t, ("front", p.index)) for t in tokens(ln.replace("\t", " "))]
        for n in sorted(g.notes):
            # the note's runs joined (a pointed word comes letter by letter), its paragraphs apart
            notes += [text_oracle.Tok(t, ("note", n)) for t in tokens("".join(it["text"] for it in g.notes[n]))]
    return body, notes


def pdf_tokens(pdf, n_front):
    """The front pages' tokens (PDF pages 2..N): (body, notes, [(page, its body tokens)])."""
    body, notes, per_page = [], [], []
    for page in pdfmodel.load(pdf, front=True):
        if not 2 <= page.number <= n_front:
            continue
        # (a footnote's mark is no text: footnote numbers are compared as notes, by order)
        spans = [s for ln in page.lines for s in ln.spans if not s.is_mark] + \
            [s for s in page.headings if not s.is_mark]
        mine, rows = [], []
        for ln in text_oracle.group_lines(spans):
            row = [text_oracle.Tok(t, (page.number, None)) for t in text_oracle.line_tokens(ln)]
            mine += row
            rows.append(row)
        body += mine
        per_page.append((page.number, mine, rows))
        for ln in text_oracle.group_lines(page.footnote_spans):
            toks = text_oracle.line_tokens(ln, note=True)
            # (a note's number opens its first line, as Word's (\milonfrontmp, since 11/12/2026): no text; until then
            # it hung in the margin, right of the text, where line_tokens leaves the body's out)
            if toks and toks[0].isdigit():
                toks = toks[1:]
            notes += [text_oracle.Tok(t, (page.number, None)) for t in toks]
    return body, notes, per_page


def contents_findings(found, content):
    """The contents page's differences (text_oracle.contents_rule: Word's "–" before a line, the PDF's dot leader and
    page number after it), accepted while Word's dashes are at most the contents' lines (\\milonfrontconline) and the
    leaders at most those lines and the index's (\\milonfrontconnum); the rest, and all when the counts are off."""
    lines = nums = 0
    if os.path.exists(content):
        with open(content, encoding="utf-8") as f:
            t = f.read()
        lines, nums = t.count("\\milonfrontconline"), t.count("\\milonfrontconnum")
    rule = [(f, text_oracle.contents_rule(f.__class__("body", f.lost, f.added, f.before, f.page)))
            for f in found if f.part == "front"]
    rule = [(f, c) for f, c in rule if c is not None]
    dashes, leaders = sum(c[0] for _, c in rule), sum(c[1] for _, c in rule)
    print(f"contents: {lines} lines and {nums} with the index's number; Word's dashes {dashes}, the PDF's leaders "
          f"{leaders}")
    if dashes <= lines and leaders <= lines + nums:
        ids = {id(f) for f, _ in rule}
        return [f for f in found if id(f) not in ids]
    return found


def rows(page):
    """The page's lettered rows, (x0, x1) each: the pieces of one baseline joined (Word's PDF splits a Hebrew line in
    pieces, read as lines of their own); the header (the page number) left out."""
    by = {}
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", ()):
            _, y0, _, y1 = ln["bbox"]
            chars = [c for s in ln["spans"] for c in s["chars"]]
            if y0 <= HEAD_Y or not LET.sub("", "".join(c["c"] for c in chars)):
                continue
            # (from the first printed character to the last: Word's PDF holds the spaces opening a line too, 11pt)
            x0, x1 = (f(c["bbox"][i] for c in chars if c["c"].strip()) for f, i in ((min, 0), (max, 2)))
            # (one row: boxes overlapping by half the smaller's height; a row of two sizes, a signature beside a date,
            # has two baselines)
            key = next((k for k in by if min(k[1], y1) - max(k[0], y0) >= min(k[1] - k[0], y1 - y0) / 2), (y0, y1))
            a, c = by.get(key, (x0, x1))
            by[key] = (min(a, x0), max(c, x1))
    return list(by.values())


def line_starts(page):
    """Where each row starts (a Hebrew line's right edge), from the paper's right, pt, and the commonest. (None, None):
    no rows."""
    starts = [round(page.rect.width - x1) for _, x1 in rows(page)]
    if not starts:
        return None, None
    return starts, max(set(starts), key=starts.count)


def start_spread(page):
    """How far the outermost line start is beyond the commonest one, pt; None: no lines."""
    starts, common = line_starts(page)
    return None if starts is None else common - min(starts)


def end_flush(page):
    """How many short lines (under a third of the common line's width) end at the page's common line end (a Hebrew line's
    left edge): a signature set at the end."""
    rs = rows(page)
    if not rs:
        return 0
    lefts = [round(x0) for x0, _ in rs]
    common_left = max(set(lefts), key=lefts.count)
    starts, common = line_starts(page)
    width = page.rect.width - common - common_left
    # (a third: a verse beside a deep indent, half the measure, is no signature)
    return sum(1 for x0, x1 in rs if abs(x0 - common_left) <= 6 and x1 - x0 < width / 3)


def run_start(page, run):
    """A stretch of letters' start (its right edge) from the paper's right, pt, and its letters."""
    return page.rect.width - max(c["bbox"][2] for c in run), len(run)


def list_column(page):
    """A list page's text column: the commonest start of the stretches of letters (pymupdf's spans, a span's run of
    words up to a wide gap: the text after a dash or a tab is one of its own) starting 10pt or more in from the
    outermost start, pt from it, by letters; None: none."""
    starts = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", ()):
            if ln["bbox"][1] <= HEAD_Y:
                continue
            for s in ln["spans"]:
                # right to left: a new stretch where a letter starts more than 12pt left of the last one's left edge
                chars = sorted(s["chars"], key=lambda c: -c["bbox"][2])
                run, left = [], None
                for c in chars:
                    if left is not None and left - c["bbox"][2] > 12:
                        if run:
                            starts.append(run_start(page, run))
                        run = []
                    if LET.sub("", c["c"]):
                        run.append(c)
                    left = c["bbox"][0]
                if run:
                    starts.append(run_start(page, run))
    if not starts:
        return None
    edge = min(s for s, _ in starts)
    weight = {}
    for s, n in starts:
        if s - edge >= 10:
            weight[round(s - edge)] = weight.get(round(s - edge), 0) + n
    return max(weight, key=weight.get) if weight else None


def after_spaces(groups):
    """{page: [letters]}: the words a run of front.FILL_SPACES spaces or more sends to the line's end, Word's page by
    page (the editor's signature after the date)."""
    out = {}
    for g in groups:
        if g.kind != "running":
            continue
        for p in g.paras:
            for line in front._line_pieces(p):
                text = "".join(pc[0] for pc in line if len(pc) < 5)
                m = re.search(r"\S( {%d,})(\S.*)$" % front.FILL_SPACES, text)
                words = [LET.sub("", w) for w in m.group(2).split()] if m else []
                if words and words[-1]:
                    out.setdefault(g.page, []).append(words[-1])
    return out


def end_edge_misses(page, tails):
    """The tails' last words (after_spaces) whose leftmost print on the page is not within 6pt of the page's common
    line end (a Hebrew line's left edge)."""
    rs = rows(page)
    lefts = [round(x0) for x0, _ in rs]
    if not lefts:
        return list(tails)
    common_left = max(set(lefts), key=lefts.count)
    found = {}
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", ()):
            t = LET.sub("", "".join(s["text"] for s in ln["spans"]))
            for tail in tails:
                if tail in t or tail[::-1] in t:
                    found.setdefault(tail, []).append(ln["bbox"][0])
    return [t for t in tails if not any(abs(x - common_left) <= 6 for x in found.get(t, []))]


def rows_of(page):      # (main has a local name `rows`)
    return rows(page)


def row_starts(page):
    """{a row's letters, sorted (the two PDFs order a line's characters differently): (where its first letter starts,
    pt from the paper's right, its text)}, rows of three letters or more, each once on the page."""
    got = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", ()):
            if ln["bbox"][1] <= HEAD_Y * 0.65:
                continue
            for s in ln["spans"]:
                for c in s["chars"]:
                    if not LET.sub("", c["c"]):
                        continue
                    row = next((r for r in got if abs(r[0] - c["origin"][1]) <= ROW), None)
                    if row is None:
                        got.append([c["origin"][1], c["bbox"][2], c["c"]])
                    else:
                        row[1] = max(row[1], c["bbox"][2])
                        row[2] += c["c"]
    keys = ["".join(sorted(t)) for _, _, t in got]
    return {k: (page.rect.width - x1, t) for k, (_, x1, t) in zip(keys, got) if len(k) >= 3 and keys.count(k) == 1}


def text_rows(page):
    """The page's rows of text above its notes' rule, top to bottom, each as its letters sorted (the two PDFs order a
    line's characters differently); rows without letters left out."""
    rule = min((d["rect"].y0 for d in page.get_drawings() if d["rect"].height < 2 and 40 < d["rect"].width < 250 and
                d["rect"].y0 > page.rect.height / 3), default=page.rect.height)
    got = []
    for b in page.get_text("rawdict")["blocks"]:
        for ln in b.get("lines", ()):
            for s in ln["spans"]:
                for c in s["chars"]:
                    y = c["origin"][1]
                    if LET.sub("", c["c"]) and y < rule:
                        row = next((r for r in got if abs(r[0] - y) <= ROW), None)
                        if row is None:
                            got.append([y, c["c"]])
                        else:
                            row[1] += c["c"]
    return ["".join(sorted(t)) for _, t in sorted(got)]


def moved_rows(word, ours):
    """The rows of Word's that hold other words here. The text is the same on both sides (check 1), so a word on another
    line changes two neighbouring rows at least: one row differing between two that match is a letter the PDFs read
    apart (a pointed one), and passes."""
    import difflib
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, word, ours, autojunk=False).get_opcodes():
        if tag != "equal" and not (i2 - i1 == j2 - j1 == 1):
            out += list(range(i1, max(i2, i1 + 1)))
    return out


def first_baseline(page):
    """The first lettered row's baseline (the header and the page number left out), pt; None."""
    ys = [max(s["origin"][1] for s in ln["spans"]) for b in page.get_text("dict")["blocks"] for ln in b.get("lines", ())
          if ln["bbox"][1] > HEAD_Y * 0.65 and re.search("[א-ת*◊]", "".join(s["text"] for s in ln["spans"]))]
    return min(ys) if ys else None


def white_above_below(page):
    """The white above the page's first lettered row and below its last (its notes too), pt; (None, None) when none.
    The header and the page number left out."""
    rows = [ln["bbox"] for b in page.get_text("dict")["blocks"] for ln in b.get("lines", ())
            if ln["bbox"][1] > HEAD_Y * 0.65 and re.search("[א-ת*◊]", "".join(
                s["text"] for s in ln["spans"] if s["color"] != 0xFFFFFF))]
    if not rows:
        return None, None
    return min(r[1] for r in rows), page.rect.height - max(r[3] for r in rows)


def rule_sides(page):
    """The page's short horizontal rules, top to bottom: (width, "r" when its middle is right of the page's middle
    else "l")."""
    return [(round(d["rect"].width), "r" if (d["rect"].x0 + d["rect"].x1) / 2 > page.rect.width / 2 else "l")
            for d in sorted(page.get_drawings(), key=lambda d: d["rect"].y0)
            if d["rect"].height < 2 and 30 < d["rect"].width < page.rect.width * 0.8]


def word_top_margin():
    """Word's top margin, pt (פתיחה's last section)."""
    import docx
    from docx.oxml.ns import qn
    mar = docx.Document(front.PATH).element.body.find(qn("w:sectPr")).find(qn("w:pgMar"))
    return int(mar.get(qn("w:top"))) / 20


def baselines(page):
    """The baselines of the page's text rows, the header and the notes left out (the notes: under a short rule in the
    page's lower half, else the rows under 9.6pt below the last larger one)."""
    rule = min((d["rect"].y0 for d in page.get_drawings() if d["rect"].height < 2 and 40 < d["rect"].width < 250 and
                d["rect"].y0 > page.rect.height / 3), default=page.rect.height)
    got = {}
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", ()):
            spans = [s for s in ln["spans"] if re.search("[א-ת◊*]", s["text"]) and s["color"] != 0xFFFFFF]
            if not spans or front.page_marker("".join(s["text"] for s in ln["spans"])):
                continue
            y = max(s["origin"][1] for s in spans)
            if y < rule:
                key = next((k for k in got if abs(k - y) <= 3), y)
                got[key] = max(got.get(key, 0), max(s["size"] for s in spans))
    return sorted(got)


def line_gaps(page):
    """(the commonest distance between the page's lines, the wider ones, blank lines between, in order), pt."""
    ys = baselines(page)
    gaps = [b - a for a, b in zip(ys, ys[1:])]
    if not gaps:
        return 0.0, []
    tenths = [round(g) for g in gaps]
    common = max(set(tenths), key=tenths.count)
    common = sorted(g for g in gaps if round(g) == common)[0]
    return common, [g for g in gaps if g > 1.3 * common]


ROW = 4         # pt: characters this close in height are one row
INNER = 25      # pt: a line starting this far in from the page's common start or less is an indent, not centred
STEP = 4        # pt: offsets this close are one


def inner_offsets(page):
    """The offsets (in STEPs) of the lines starting a little in from the common start: a paragraph's indent."""
    starts, common = line_starts(page)
    if starts is None:
        return set()
    return {round((s - common) / STEP) for s in starts if STEP <= s - common <= INNER}


def main(argv=None):
    pdf = (argv or sys.argv[1:] or ["tex/milon.pdf"])[0]
    if not os.path.exists(front.PATH):
        print(f"{front.PATH} is not here: no front matter to check")
        return 0
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass
    book = pages.Book(pdf)
    n = book.front
    groups = front.print_pages()
    bad = []
    doc = pymupdf.open(pdf)

    # 5. the count and the numbers after it
    if n % 2:
        bad.append(f"milon.aux: {n} front pages (title page included): odd, the index would open on a right-hand page")
    if n < 1 + len(groups):
        bad.append(f"milon.aux: {n} front pages, fewer than the title page and {len(groups)} groups of Word pages")
    if book.number(n + 1) != (1, -1) or book.number(n + 3) != (1, 1):
        bad.append(f"the book's title page (PDF page {n + 1}) counted {book.number(n + 1)}, the body's first page "
                   f"{book.number(n + 3)}: want -1 and 1")
    # (the counts above come from milon.aux; the PDF itself: the book's title right after the front, then a blank page.
    # Until 4/12/2026 LaTeX's \clearpage marker left after the front made a stray page first: the title on N+3)
    # (its thumb notch, white on brown, aside: א's, the Rav's answer 69, 29/12/2026; nothing else)
    at = [s for b in doc[n].get_text("dict")["blocks"] for ln in b.get("lines", ()) for s in ln["spans"]] \
        if n < doc.page_count else []
    title_at = LET.sub("", "".join(s["text"] for s in at if s["color"] != 0xFFFFFF))
    if LET.sub("", "".join(s["text"] for s in at if s["color"] == 0xFFFFFF)) not in ("", "א"):
        bad.append(f"PDF page {n + 1}: white text on the book's title page beside א's notch")
    blank_after = n + 1 < doc.page_count and not LET.sub("", doc[n + 1].get_text("text"))
    if title_at not in ("מילוןהראיה", "מילוןהראיה"[::-1]) or not blank_after:
        bad.append(f"PDF page {n + 1}: not the book's title page followed by a blank page ({title_at[:20]!r})")

    # 1. the text
    wb, wn = word_tokens(groups)
    pb, pn, per_page = pdf_tokens(pdf, n)
    found = text_oracle.findings("front", wb, pb) + text_oracle.findings("front notes", wn, pn)
    found = contents_findings(found, os.path.join(os.path.dirname(pdf), "content.tex"))
    # (a body paragraph Word prints under a rule, the Rav's "*" note under his bordered paragraphs, ledger 12.9, reads
    # as a footnote here: the same words missing from the body and added to the notes are one paragraph, in place)
    moved = [(a, b) for a in found for b in found if a.part == "front" and b.part == "front notes" and not a.added
             and not b.lost and [t.word for t in a.lost] == [t.word for t in b.added]]
    for a, b in moved:
        found = [f for f in found if f is not a and f is not b]
    bad += [f"text: {f.describe()}" for f in found[:30]]
    if len(found) > 30:
        bad.append(f"text: and {len(found) - 30} more")

    # 2. each group opens a PDF page: its first tokens open a front page, in order
    firsts = []
    for g in groups:
        toks = []
        for p in g.paras:
            toks += [t for ln in p.text.split("\n") if not front.page_marker(ln)
                     for t in tokens(ln.replace("\t", " ")) if LET.sub("", t)]
            if len(toks) >= 3:
                break
        firsts.append((g.kind, toks[:3]))
    k = 0
    starts = []
    for kind, toks in firsts:
        while k < len(per_page):
            page_toks = [t.word for t in per_page[k][1] if LET.sub("", t.word)]
            if kind == "blank" and not page_toks:
                break
            if toks and page_toks[:len(toks)] == toks:
                break
            k += 1
        if k == len(per_page):
            bad.append(f"no front page opens with the {kind} group {' '.join(toks)!r}")
            break
        starts.append((kind, k))
        k += 1
    # a contents page or a page of short lines is one Word page: one page here too (until 5/12/2026 the contents
    # went on to a second page)
    for (kind, a), (_, b) in zip(starts, starts[1:]):
        if kind in ("contents", "placed") and b - a > 1:
            bad.append(f"PDF page {per_page[a][0]}: the {kind} group takes {b - a} pages, Word's one")

    # 3. a placed page's lines at Word's heights
    area_top, area_h = 3.5 * 72 / 2.54, doc[0].rect.height - (3.5 + 1.8) * 72 / 2.54
    for g in groups:
        if g.kind != "placed" or not g.tops:
            continue
        toks = [t for p in g.paras for ln in p.text.split("\n") if not front.page_marker(ln)
                for t in tokens(ln) if LET.sub("", t)][:2]
        hit = next((num for num, pt, _ in per_page if [t.word for t in pt if LET.sub("", t.word)][:2] == toks), None)
        if hit is None:
            continue
        # a line's place: its baseline less its size, as front._pdf_pages measures Word's (a box's top rises with
        # vowel points)
        rows = sorted({round(max(s["origin"][1] for s in ln["spans"]) - max(s["size"] for s in ln["spans"]), 1)
                       for b in doc[hit - 1].get_text("dict")["blocks"]
                       for ln in b.get("lines", ()) if "".join(s["text"] for s in ln["spans"]).strip()})
        merged = []
        for y in rows:
            if not merged or y - merged[-1] > 2:
                merged.append(y)
        if len(merged) != len(g.tops):
            bad.append(f"PDF page {hit}: {len(merged)} lines, Word's page {len(g.tops)}")
            continue
        # each line where Word has it, relative to the first line (whose top sits a line's height under its place)
        shift = merged[0] - (area_top + g.tops[0] * area_h)
        if abs(shift) > 2 * LINE:
            bad.append(f"PDF page {hit}: its first line {shift:.0f}pt from Word's place")
        for y, t in zip(merged, g.tops):
            want = area_top + t * area_h + shift
            if abs(y - want) > PLACED_TOL:
                bad.append(f"PDF page {hit}: a line at {y:.0f}pt, Word's place {want:.0f}pt")

    # 4. the contents' numbers: every line with a leader shows its key's page (milon.aux)
    aux = os.path.splitext(pdf)[0] + ".aux"
    secs = {}
    if os.path.exists(aux):
        with open(aux, encoding="utf-8", errors="replace") as f:
            for key, num in re.findall(r"\\milonsecpage\{([^}]*)\}\{(-?\d+)\}", f.read()):
                secs[key] = int(num)
    content = os.path.join(os.path.dirname(pdf), "content.tex")
    lines = []
    if os.path.exists(content):
        with open(content, encoding="utf-8") as f:
            lines = re.findall(r"\\milonfrontconline\{[^}]*\}\{([^}]*)\}\{([^}]*)\}", f.read())
    import volumes
    # (a contents row: words, then its page number last, a dot leader between them until round 12, ledger 12.6)
    leader_rows = [[t.word for t in row if not LEADER.match(t.word)] for _, _, rows in per_page for row in rows
                   if len(row) > 1 and PAGE_NO.match(row[-1].word) and LET.sub("", "".join(t.word for t in row[:-1]))]
    for name, key in lines:
        if not key:
            continue
        if key not in secs:
            if book.start:      # the whole book (a slice before volume 2 lacks most sections)
                bad.append(f"contents: '{name}' (key {key}): no section of the book writes that key")
            continue
        want = secs[key]
        # the line with a dot leader that names it: its number is the token after the leader
        shown = None
        letters = LET.sub("", name)
        for words in leader_rows:
            if letters and LET.sub("", "".join(words)).startswith(letters):
                shown = words[-1]
                break
        if shown is None or volumes.numeral(LET.sub("", shown)) != want:
            bad.append(f"contents: '{name}' shows {shown!r}, its section opens on page {want}")

    # 4b. a contents line naming a front section (\\milonfrontconlinenum, \\milonfrontconnum but the index's) shows the
    # page its heading prints on (ledger 11.3; the front's page k is PDF page k)
    named = []
    if os.path.exists(content):
        with open(content, encoding="utf-8") as f:
            t = f.read()
        named = re.findall(r"\\milonfrontconlinenum\{[^}]*\}\{([^}]*)\}\{(\d+)\}", t) + \
            [(a, b) for a, b in re.findall(r"\\milonfrontconnum\{[^}]*\}\{\d\}\{([^}]*)\}\{(\d+)\}", t)
             if int(b) <= n]
    for name, num in named:
        letters = LET.sub("", name)
        row = next((w for w in leader_rows if letters and LET.sub("", "".join(w)).startswith(letters)), None)
        shown = row[-1] if row else None
        if shown != num:
            bad.append(f"contents: '{name}' shows {shown!r}, want {num}")
        on = [LET.sub("", "".join(w.word for w in r)) for r in per_page[int(num) - 2][2]] \
            if 2 <= int(num) <= n else []
        import difflib       # (or 85% alike, as front.front_page_of takes it: a heading worded otherwise, logged)
        if not any(r.startswith(letters) or r.startswith(letters[::-1]) or
                   difflib.SequenceMatcher(None, letters, r[:len(letters) + 4]).ratio() >= 0.85 or
                   difflib.SequenceMatcher(None, letters[::-1], r[-len(letters) - 4:]).ratio() >= 0.85 for r in on):
            bad.append(f"contents: '{name}' says page {num}, which has no line starting with it")

    # 6. the index's first printed number (reported)
    import index_pdf
    src = index_pdf.RAV_PDF if os.path.exists(index_pdf.RAV_PDF) else index_pdf.PDF
    if os.path.exists(src):
        num = index_pdf.first_number(src)
        print(f"(the index's first page is numbered {num} in its PDF; the front takes {n} pages, so it opens on "
              f"page {n + 1}{'' if num == n + 1 else ': for the Rav (10.7)'})")

    # 8. the front's footnotes are LaTeX's own (\milonfrontnote): milonpage's record (milon.fnl) holds the body's only
    fnl = os.path.join(os.path.dirname(pdf), "milon.fnl")
    if os.path.exists(fnl) and os.path.exists(content):
        with open(fnl, encoding="utf-8", errors="replace") as f:
            rows = sum(1 for ln in f if ln.strip())
        with open(content, encoding="utf-8") as f:
            body_notes = f.read().count("\\myfootnote{")
        if rows != body_notes:
            bad.append(f"milon.fnl: {rows} rows, the body's \\myfootnote {body_notes}")

    # 7. no header, rule or tab; the page number (Arabic, at the outer edge) from the contents page on, none on a
    # blank page (the Rav, round 11, ledger 11.3: "עמוד התוכן הוא הראשון הממוספר וצ"ל: 5  22 הוא דף ריק שאינו ממוספר")
    first = next((g.page for g in groups if g.kind == "contents"), None)
    by_page = {g.page: g for g in groups}
    for num in range(2, n + 1):
        p = doc[num - 1]
        # (the header's band: above the front's text, which since round 13 starts 75pt from the paper's top, the
        # white above and below it equal: ledger 13.3)
        top = [w for w in p.get_text("words") if w[3] < FRONT_HEAD_Y]
        white = [s for b in p.get_text("dict")["blocks"] for ln in b.get("lines", ()) for s in ln["spans"]
                 if s["color"] == 0xFFFFFF and s["text"].strip()]
        rules = [d for d in p.get_drawings() if d["rect"].y1 < FRONT_HEAD_Y]
        g = by_page.get(num)
        want = str(num) if first and g is not None and num >= first and g.kind != "blank" else None
        words = [w[4] for w in top]
        outer = all((w[0] < p.rect.width / 2) == bool(num % 2) for w in top)
        if want is not None and (words != [want] or not outer):
            bad.append(f"PDF page {num}: the header {' '.join(words)[:30]!r}, want the number {want} at the outer "
                       f"edge")
        if (want is None and top) or white or rules:
            bad.append(f"PDF page {num}: a header ({' '.join(words)[:30]!r}), a tab or a rule")

    # 9. one Word page, one page here (ledger 11.1: "בצורה שצריכה להשאר בדיוק כך"): Word's page k on PDF page k, the
    # front Word's pages and a blank to an even count; pages set smaller to fit, listed for the Rav
    word_n = len(front._pdf_pages(front.oracle_pdf())) if os.path.exists(front.oracle_pdf()) else None
    if word_n and n != word_n + word_n % 2:
        bad.append(f"milon.aux: {n} front pages, Word's {word_n} (and a blank to an even count): "
                   f"{word_n + word_n % 2}")
    for (kind, k), g in zip(starts, groups):
        if per_page[k][0] != g.page:
            bad.append(f"Word's page {g.page} ({kind}) prints on PDF page {per_page[k][0]}")
    if os.path.exists(aux):
        with open(aux, encoding="utf-8", errors="replace") as f:
            scaled = re.findall(r"\\milonfrontscale\{(\d+)\}\{([\d.]+)\}", f.read())
        for page, factor in scaled:
            print(f"(PDF page {page}: set at {float(factor):.0%} to fit as Word's page: for the Rav)")

    # 11. the lines' spacing, Word's (13/12/2026, questions file 11's sixth review: every page at 1.2 of its size, where
    # Word has an exact 16pt): the commonest, and each wider gap (blank lines), times the page's own factor when it was
    # set tighter to fit (\\milonfrontlead, listed)
    if os.path.exists(front.oracle_pdf()):
        lead = {}
        if os.path.exists(aux):
            with open(aux, encoding="utf-8", errors="replace") as f:
                lead = {int(a): int(b) / 100 for a, b in re.findall(r"\\milonfrontlead\{(\d+)\}\{(\d+)\}", f.read())}
        for page, factor in sorted(lead.items()):
            print(f"(PDF page {page}: its lines at {factor:.0%} of Word's spacing, to fit; the letters at Word's size)")
        wdoc = pymupdf.open(front.oracle_pdf())
        for g in groups:
            if g.kind not in ("running", "tabs") or g.page > min(doc.page_count, wdoc.page_count):
                continue
            k = lead.get(g.page, 1.0)
            (oc, ow), (wc, ww) = line_gaps(doc[g.page - 1]), line_gaps(wdoc[g.page - 1])
            if abs(oc - wc * k) > 0.5:
                bad.append(f"PDF page {g.page}: lines {oc:.1f}pt apart, Word's {wc:.1f} (at {k:.0%}: {wc * k:.1f})")
            if len(ow) != len(ww) or any(abs(a - b * k) > 3.5 for a, b in zip(ow, ww)):
                bad.append(f"PDF page {g.page}: blank gaps {[round(x) for x in ow]}pt, Word's (at {k:.0%}) "
                           f"{[round(x * k) for x in ww]}")

    # 14. each line of a running or a list page holds Word's words (13/12/2026: 37% of them did not; ours broke where TeX chose):
    # the text's rows, the notes' left out (9pt here, 9.5 in Word: the stated exception), moved_rows
    if os.path.exists(front.oracle_pdf()):
        for g in groups:
            if g.kind not in ("running", "tabs") or g.page > min(doc.page_count, wdoc.page_count):
                continue
            w, o = text_rows(wdoc[g.page - 1]), text_rows(doc[g.page - 1])
            miss = moved_rows(w, o)
            if miss:
                bad.append(f"PDF page {g.page}: {len(miss)} of Word's {len(w)} lines hold other words here: rows "
                           f"{[k + 1 for k in miss][:12]}")

    # 15. Word's rules: as many short horizontal lines on each running or list page as on Word's (a paragraph's bottom
    # border, joined over the paragraphs that share it, and a footnote's separator; 23/12/2026, ledger 12.9: the Rav
    # drew a rule above his "*" note with two bordered empty paragraphs, which we didn't print)
    if os.path.exists(front.oracle_pdf()):
        def hrules(page):
            return sorted(round(d["rect"].width) for d in page.get_drawings()
                          if d["rect"].height < 2 and 30 < d["rect"].width < page.rect.width * 0.8)
        for g in groups:
            if g.kind not in ("running", "tabs") or g.page > min(doc.page_count, wdoc.page_count):
                continue
            o, w_ = hrules(doc[g.page - 1]), hrules(wdoc[g.page - 1])
            if len(o) != len(w_):
                bad.append(f"PDF page {g.page}: {len(o)} short rules, Word's page {len(w_)} ({o} / {w_})")
            # (each on Word's side of the page: the Rav, round 13, ledger 13.2, "הקו צריך להיות מצד ימין": ours ran
            # from the left, \milonfrontrule's box being right to left)
            elif [s for _, s in rule_sides(doc[g.page - 1])] != [s for _, s in rule_sides(wdoc[g.page - 1])]:
                bad.append(f"PDF page {g.page}: the short rules' sides {rule_sides(doc[g.page - 1])}, Word's "
                           f"{rule_sides(wdoc[g.page - 1])}")

    # 16. the white above and below a full page's text about equal, as Word's (its margins 1440/1440): the Rav, round
    # 12 and 13 (ledger 12.12, 13.3), "השוליים העליונות והתחתונות אמורים להיות שווים פחות או יותר גם בעמודים הבאים";
    # the front sat in the body's text area, 110pt from the top and 52 from the foot. Pages Word fills only (its white
    # below at most 1.5 its margin); the margins: the white above less the empty lines Word's page opens with (its
    # white above beyond its margin, at the page's spacing: his Word shows them too, page 8's two), within 12pt
    if os.path.exists(front.oracle_pdf()):
        lead_k = {}
        if os.path.exists(aux):
            with open(aux, encoding="utf-8", errors="replace") as f:
                lead_k = {int(a): int(b) / 100 for a, b in re.findall(r"\\milonfrontlead\{(\d+)\}\{(\d+)\}", f.read())}
        margin = word_top_margin()
        for g in groups:
            if g.kind not in ("running", "tabs") or g.page > min(doc.page_count, wdoc.page_count):
                continue
            w_top, w_bot = white_above_below(wdoc[g.page - 1])
            o_top, o_bot = white_above_below(doc[g.page - 1])
            if None in (w_top, o_top) or w_bot > 1.5 * margin:
                continue
            lead_lines = max(w_top - margin, 0.0) * lead_k.get(g.page, 1.0)
            if abs(o_top - lead_lines - o_bot) > 12:
                bad.append(f"PDF page {g.page}: {o_top - lead_lines:.0f}pt margin above its text (its first "
                           f"{lead_lines:.0f}pt of empty lines aside), {o_bot:.0f} below; Word's {w_top:.0f}, {w_bot:.0f}")

    # 13. the white above a page's first line, Word's (13/12/2026, file 11's seventh review: Word shows the empty lines
    # that open a page, a full page's last ones too; 8 pages started up to 52pt higher than Word's), within 6pt
    lead = {}
    if os.path.exists(aux):
        with open(aux, encoding="utf-8", errors="replace") as f:
            lead = {int(a): int(b) / 100 for a, b in re.findall(r"\\milonfrontlead\{(\d+)\}\{(\d+)\}", f.read())}
    if os.path.exists(front.oracle_pdf()):
        top = word_top_margin()
        for g in groups:
            # (a contents page too: the Rav's rule of equal white is for every page of the front, round 13, 13.3;
            # until 25/12/2026 it sat in the body's area, its first line 27pt under the running pages')
            if g.kind not in ("running", "tabs", "contents") or g.page > min(doc.page_count, wdoc.page_count):
                continue
            o, w_ = first_baseline(doc[g.page - 1]), first_baseline(wdoc[g.page - 1])
            if o is None or w_ is None:
                continue
            # (times the page's own factor when its spacing was tightened to fit, \\milonfrontlead)
            # (our text's top: the body's text height with the white above and below it equal, as Word's margins
            # 1440/1440, \milonfrontarea; the body's area top until round 13)
            front_top = (doc[g.page - 1].rect.height - area_h) / 2
            o, w_ = o - front_top, (w_ - top) * lead.get(g.page, 1.0)
            if abs(o - w_) > 6:
                bad.append(f"PDF page {g.page}: its first line {o:.0f}pt under the text's top, on Word's page {w_:.0f}")

    # 12. a contents page's headings ("התוכן:", a volume's name) where Word has them: at the line's start or centred
    # (13/12/2026: centred here, at the start in Word: the centring of the page before)
    if os.path.exists(front.oracle_pdf()):
        for g in groups:
            if g.kind != "contents" or g.page > min(doc.page_count, wdoc.page_count):
                continue
            def centred(page):
                w = page.rect.width
                return sum(1 for x0, x1 in rows_of(page) if abs((x0 + x1) / 2 - w / 2) < 12 and x1 - x0 < w / 2)
            o, w = centred(doc[g.page - 1]), centred(wdoc[g.page - 1])
            if o != w:
                bad.append(f"PDF page {g.page}: {o} centred headings on the contents page, on Word's {w}")

    # 10. a running page's lines start where Word's do: how far its outermost line start (the right edge) sticks out
    # beyond the page's common one, as on Word's page (11/12/2026, the user's screenshot of the approbations: Word's
    # paragraph indent, w:left -383 = every line 19pt out, printed as the first line's only, a hanging first line)
    if os.path.exists(front.oracle_pdf()):
        wdoc = pymupdf.open(front.oracle_pdf())
        tails = after_spaces(groups)
        for g in groups:
            if g.page > doc.page_count or g.page > wdoc.page_count:
                continue
            if g.kind in ("tabs", "running"):
                # each row that prints the same words as a row of Word's page starts where it does (a list's heading
                # and closing note printed in its text column, 46pt in, until 13/12/2026)
                ours, word = row_starts(doc[g.page - 1]), row_starts(wdoc[g.page - 1])
                ratio = doc[g.page - 1].rect.width / wdoc[g.page - 1].rect.width
                off = [k for k in ours if k in word and abs(ours[k][0] - word[k][0] * ratio) > 6]
                for k in off[:5]:
                    bad.append(f"PDF page {g.page}: the row {ours[k][1][:30]!r} starts {ours[k][0]:.0f}pt in, on Word's "
                               f"page {word[k][0] * ratio:.0f}")
            if g.kind == "tabs":
                # a list's text column where Word's is (11/12/2026: the template's 9.5em, then the hanging items'
                # first lines, 37pt, taken for it; Word's 73), on our paper's width
                oc, wc = list_column(doc[g.page - 1]), list_column(wdoc[g.page - 1])
                if wc is not None:
                    wc *= doc[g.page - 1].rect.width / wdoc[g.page - 1].rect.width
                if oc is None or wc is None or abs(oc - wc) > 4:
                    bad.append(f"PDF page {g.page}: the list's text column {oc}pt in, on Word's page "
                               f"{None if wc is None else round(wc)}")
                continue
            if g.kind != "running":
                continue
            ours, word = start_spread(doc[g.page - 1]), start_spread(wdoc[g.page - 1])
            if ours is not None and word is not None and abs(ours - word) > 3:
                bad.append(f"PDF page {g.page}: a line starts {ours:.0f}pt beyond the page's common line start, "
                           f"on Word's page {word:.0f}pt")
            # and the lines a little in (up to INNER): the same indents as Word's page (the approbations' first
            # section started 18pt in, as if its margin were the second's, until the sections' margins were read)
            oi, wi = inner_offsets(doc[g.page - 1]), inner_offsets(wdoc[g.page - 1])
            near = lambda o, s: any(abs(o - x) <= 1 for x in s)
            extra = sorted(o * STEP for o in oi if not near(o, wi))
            if extra:
                bad.append(f"PDF page {g.page}: lines start {extra}pt in from the page's common line start; on "
                           f"Word's page {sorted(o * STEP for o in wi)}")
            # and the short lines set at the end (w:jc "right" = the end: the approbations' signatures printed at the
            # start until 11/12/2026)
            oe, we = end_flush(doc[g.page - 1]), end_flush(wdoc[g.page - 1])
            if oe != we:
                bad.append(f"PDF page {g.page}: {oe} short lines at the end (left) edge, on Word's page {we}")
            # and the words a long run of spaces sends to the line's end, there (the signature after the date: 11pt
            # short on page 16 until 13/12/2026)
            for miss in end_edge_misses(doc[g.page - 1], tails.get(g.page, [])):
                bad.append(f"PDF page {g.page}: {miss!r}, after a long run of spaces in Word, not at the line's end")

    kinds = {}
    for g in groups:
        kinds[g.kind] = kinds.get(g.kind, 0) + 1
    print(f"{pdf}: the front = PDF pages 1-{n} (title page included); Word's groups {kinds}; "
          f"{len(wb)} words and marks, {len(wn)} in notes; {len(bad)} findings")
    for b in bad:
        print("  " + b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
