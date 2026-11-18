"""Checks webdata/ (src/webber.py's output) against debug.json, the parsed pages it was built from.

    uv run python qa/web_check.py [--web webdata] [--debug debug.json]

Run from parser/ after `uv run src/main.py --web ...`. Exit code 1 on any failure; the full output is also written to
output/web_check.txt (utf-8: the console may not show Hebrew).

- No text lost: the text of every entry's <article> (footnote templates excluded, whitespace normalized) is the
  concatenation of the entry's items (footnote marks: the number shown), and every footnote template is its note's
  text. The entries are found again here from debug.json with a splitter of this file's own (the rule: a new_line
  of 2+ line breaks or a heading ends an entry), so the entry count and order are checked too. The headings
  (h1/h2/h3, the subtitles) are compared in order as well.
- Every data-fn has its <template> in the same chunk, every data-to is an entry id, ids are unique and equal
  index/entries.json, every chunk of toc.json exists and holds the entries the index says. No source tag
  (<span class="src">) holds only marks: the site draws a source as a tag.
- The search files load, the headword index is sorted, postings point to real entries, snippets cover every entry.
- pos/ (exact search's word positions): each entry's words, position by position, are its printed text's, found
  again here from debug.json (check_positions). A word Word printed in two runs is one word.
- qa/xref_cases.csv: circle references that must link to a given entry, or to none (cases from the user and from
  wrong links found when webber.resolve's rules were written).
- The contract the site relies on (docs/site-tests.md, layer 1): each shard's file name is webber.hex2 of each of
  its terms (without "~"); toc.json has its build stamp, no empty section, entry numbers (e0) running on from chunk
  to chunk; the index's section numbers are toc.json's. Sizes within budget (BUDGET: today's + about 20%), every
  chunk within webber.LIMIT unless it is a single entry (listed).
- --xref-ceiling FILE (the full book: qa/xref_unlinked.txt): the circle references that link nowhere may not grow.
  The goal is none (the user, 17/11/2026): each is a rule missing in webber.resolve or an error of the DOCX.
"""
import argparse
import collections
import csv
import json
import os
import re
import sys
from html.parser import HTMLParser

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import webber  # noqa: E402  (its hex2 and LIMIT: the site's contract is webber's own)

OUT = []

# raw bytes, the full book of 17/11/2026 + about 20% (the site's first load and a search's cost)
#   (17/11/2026: entries.json 502,475; heads.json 491,981; the largest shard 322,858; the largest snippet file 5,189;
#   18/11/2026: the largest positions file 182,000, pos/05d405de.json, the terms beginning המ)
BUDGET = {"index/entries.json": 603000, "search/heads.json": 590000, "largest shard": 388000,
          "largest snippet file": 6300, "largest positions file": 218000}


def say(*a):
    s = " ".join(str(x) for x in a)
    OUT.append(s)
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("ascii", "backslashreplace").decode())


def ws(s):
    return re.sub(r"\s+", " ", s).strip()


def nows(s):
    return re.sub(r"\s+", "", s)


FOOT = ("footnote", "footnote_recurrence", "FootnoteReference")


class Chunk(HTMLParser):
    """articles: [{id, text, sups: [(class, fn, text)], links}], templates {id: text}, headings [text]"""

    def __init__(self):
        super().__init__()
        self.articles, self.templates, self.headings = [], {}, []
        self.art = None
        self.tpl = None
        self.sup = None
        self.head = None
        self.xref = None
        self.tags = []

    def sink(self):
        if self.tpl is not None:
            return self.tpl
        if self.art is not None:
            return self.art["text"]
        return None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        cls = a.get("class", "")
        self.tags.append(tag)
        if tag == "template":
            self.tpl = []
            self.tpl_id = a.get("id")
        elif tag == "article":
            self.art = dict(id=a.get("id"), text=[], sups=[], links=[], plain=[], xrefs=[])
        elif tag == "sup" and self.art is not None:
            self.sup = [cls, a.get("data-fn"), []]
            self.art["sups"].append(self.sup)
        elif tag == "a" and self.art is not None:
            self.art["links"].append(a.get("data-to"))
            self.xref = [a.get("data-to"), []]
            self.art["xrefs"].append(self.xref)
        elif tag == "span" and "x0" in cls.split() and self.art is not None:
            self.xref = [None, []]          # a circle word that links nowhere
            self.art["xrefs"].append(self.xref)
        elif (tag in ("h1", "h2", "h3") or (tag == "p" and "sec-sub" in cls.split())) and self.art is None:
            self.head = []
        elif tag == "p":
            s = self.sink()
            if s is not None:
                s.append("\n")

    def handle_endtag(self, tag):
        if tag == "template":
            self.templates[self.tpl_id] = "".join(self.tpl)
            self.tpl = None
        elif tag == "article":
            self.art["text"] = "".join(self.art["text"])
            self.art["plain"] = "".join(self.art["plain"])      # without the footnote marks' numbers
            self.articles.append(self.art)
            self.art = None
        elif tag == "sup":
            self.sup = None
        elif tag in ("a", "span") and self.xref is not None:
            self.xref[1] = "".join(self.xref[1]).rstrip("°")
            self.xref = None
        elif self.head is not None and tag in ("h1", "h2", "h3", "p"):
            self.headings.append(ws("".join(self.head)))
            self.head = None
        elif tag == "p":
            s = self.sink()
            if s is not None:
                s.append("\n")

    def handle_data(self, data):
        s = self.sink()
        if s is not None:
            s.append(data)
            if self.art is not None and self.tpl is None and self.sup is None:
                self.art["plain"].append(data)
        if self.sup is not None and self.tpl is None:
            self.sup[2].append(data)
        if self.xref is not None and self.tpl is None:
            self.xref[1].append(data)
        if self.head is not None:
            self.head.append(data)


def expected_entries(pages):
    """[(page index, items)] and the headings in order: this file's own splitter. An entry ends at a blank line
    (a new_line of 2+ breaks), at a heading, and before a real headword (subject_normal/_small/_light: not fake_,
    not a sub-headword) that opens a line: the line break between them belongs to neither (webber.split_page,
    Nov 2026)."""
    entries, heads = [], []

    def has_text(items):
        return any(t != "new_line" and t not in FOOT and v.strip() for t, v in items)

    for pi, page in enumerate(pages):
        cur = []

        def end():
            if has_text(cur):
                entries.append((pi, list(cur)))

        for t, v in page["items"]:
            if t == "new_line" and v.count("\n") > 1:
                end(); cur.clear()
            elif "heading" in t or t == "section_title_secondary":
                end(); cur.clear()
                heads.append(ws(v))
            elif t.startswith("subject_") and cur and cur[-1][0] == "new_line" and has_text(cur):
                cur.pop()
                end(); cur.clear()
                cur.append((t, v))
            else:
                cur.append((t, v))
        end()
    return entries, heads


W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
FRONT_ID = "פתיחה/"      # webber.FRONT_ID: the front matter's entry ids


def docx_texts(path):
    """(paragraphs, footnotes) of a DOCX, read from its XML with nothing of the parser's: the text of every
    non-empty paragraph of the body (w:t, hyperlinks included), and of every real footnote, whitespace removed."""
    import zipfile
    from lxml import etree

    def text(el):
        return nows("".join(t.text or "" for t in el.iter(W_NS + "t")))

    z = zipfile.ZipFile(path)
    body = etree.fromstring(z.read("word/document.xml")).find(W_NS + "body")
    notes = etree.fromstring(z.read("word/footnotes.xml"))
    paras = [text(p) for p in body.iter(W_NS + "p")]
    foots = [text(n) for n in notes.iter(W_NS + "footnote") if not n.get(W_NS + "type")]   # (not the separators)
    return [t for t in paras if t], foots


def check_front(args, front, arts, rows, fail, say):
    """The front matter: every paragraph of its DOCX is an entry of the web book, in order, or is listed as left out
    (the title page, the contents); every footnote of the DOCX is a note; ids are the front's own."""
    ids = [a["id"] for a in arts if a["id"].startswith(FRONT_ID)]
    first = [i for i, r in enumerate(rows) if r[0].startswith(FRONT_ID)]
    if first != list(range(len(first))) or len(first) != len(ids):
        fail("the front matter's entries are not the first ones of the book")
    skipped = [nows(s) for s in front["skipped"]]
    if not front.get("docx") or not os.path.exists(os.path.join("input_dict", front["docx"])):
        fail("debug_front.json names no DOCX in input_dict/: %r" % front.get("docx"))
        return
    paras, notes = docx_texts(os.path.join("input_dict", front["docx"]))
    entries = [nows(a["plain"]) for a in arts[:len(ids)]]
    pos = si = 0
    for d in paras:
        if si < len(skipped) and d == skipped[si]:
            si += 1
            continue
        acc = ""
        while len(acc) < len(d) and pos < len(entries):
            acc += entries[pos]
            pos += 1
        if acc != d:
            fail("front matter: a DOCX paragraph is not in the web book: %s" % diff_at(d, acc))
            return
    if pos != len(entries):
        fail("front matter: %d entries are no paragraph of the DOCX" % (len(entries) - pos))
    if si != len(skipped):
        fail("front matter: %d paragraphs left out are not in the DOCX" % (len(skipped) - si))
    got = [nows(note_text(n)) for p in front["pages"] for _, n in sorted(p["footnotes"].items(), key=lambda x: int(x[0]))]
    if [n for n in notes if n] != got:
        fail("front matter: the DOCX's %d footnotes differ from the book's %d" % (len(notes), len(got)))
    ids_ok = len(set(ids)) == len(ids) and all(re.fullmatch(r"פתיחה/[^/]+/#\d+", i) for i in ids)
    if not ids_ok:
        fail("front matter: ids are not unique פתיחה/<section>/#n")
    say("front matter: %d DOCX paragraphs = %d entries + %d left out, %d footnotes" % (
        len(paras), pos, si, len(got)))


def check_xref_cases(arts, fail):
    """qa/xref_cases.csv: circle references that must link to a given entry, or ("-") to none. A case whose entry
    isn't in this build (the spec book) is skipped and counted."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xref_cases.csv")
    by_id = {a["id"]: a for a in arts}
    ok = skipped = 0
    with open(path, encoding="utf-8") as f:
        for case in csv.DictReader(f):
            a = by_id.get(case["entry"])
            if a is None:
                skipped += 1
                continue
            got = [to for to, word in a["xrefs"] if word == case["word"]]
            want = None if case["target"] == "-" else case["target"]
            if not got:
                fail("xref case: %s holds no circle word %r" % (case["entry"], case["word"]))
            elif any(to != want for to in got):
                fail("xref case: %s: %r links to %s, should be %s (%s)" % (
                    case["entry"], case["word"], got, want or "nothing", case["note"]))
            else:
                ok += 1
    say("circle reference cases (qa/xref_cases.csv): %d pass, %d skipped (their entry isn't in this build)" % (
        ok, skipped))


def check_unlinked(arts, ceiling_file, fail):
    """the circle references that link nowhere: at most the ceiling in the file; fewer: say to lower it"""
    total = sum(len(a["xrefs"]) for a in arts)
    unlinked = sum(1 for a in arts for to, _ in a["xrefs"] if to is None)
    say("circle references: %d, linking nowhere: %d" % (total, unlinked))
    if not ceiling_file:
        return
    with open(ceiling_file, encoding="utf-8") as f:
        ceiling = int(next(ln for ln in f if ln.strip() and not ln.startswith("#")).split()[0])
    if unlinked > ceiling:
        fail("circle references linking nowhere: %d, more than the ceiling %d (%s)" % (unlinked, ceiling, ceiling_file))
    elif unlinked < ceiling:
        say("lower the ceiling in %s from %d to %d" % (ceiling_file, ceiling, unlinked))


def check_contract(web, toc, rows, fail):
    """what the site relies on beyond the text: shard names, toc.json's numbering, sizes"""
    secs = toc["sections"]
    if not toc.get("built"):
        fail("toc.json has no build stamp (built)")
    for s in secs:
        if not s["chunks"]:
            fail("toc.json: section %r has no chunks" % s["title"])
    e = 0
    for s in secs:
        for c in s["chunks"]:
            if c["e0"] != e:
                fail("toc.json: %s starts at entry %d, the chunks before it end at %d" % (c["file"], c["e0"], e))
            e = c["e0"] + c["count"]
    if any(not (0 <= r[3] < len(secs)) for r in rows):
        fail("index/entries.json: a section number beyond toc.json's sections")
    for f in os.listdir(os.path.join(web, "search")):
        if f in ("heads.json", "manifest.json", "stop.json"):
            continue
        with open(os.path.join(web, "search", f), encoding="utf-8") as fh:
            terms = json.load(fh)
        bad = [t for t in terms if webber.hex2(t.lstrip("~")) + ".json" != f]
        if bad:
            fail("search/%s holds terms of other shards: %r" % (f, bad[:5]))

    def size(*p):
        return os.path.getsize(os.path.join(web, *p))
    sizes = {
        "index/entries.json": size("index", "entries.json"),
        "search/heads.json": size("search", "heads.json"),
        "largest shard": max(size("search", f) for f in os.listdir(os.path.join(web, "search"))
                             if f not in ("heads.json", "manifest.json", "stop.json")),
        "largest snippet file": max(size("snip", f) for f in os.listdir(os.path.join(web, "snip"))),
        "largest positions file": max(size("pos", f) for f in os.listdir(os.path.join(web, "pos"))),
    }
    say("sizes (raw bytes, budget): " + ", ".join("%s %d (%d)" % (k, v, BUDGET[k]) for k, v in sizes.items()))
    for k, v in sizes.items():
        if v > BUDGET[k]:
            fail("%s: %d bytes, over its budget of %d" % (k, v, BUDGET[k]))
    big = []
    for s in secs:
        for c in s["chunks"]:
            n = size(*c["file"].split("/"))
            if n > webber.LIMIT:
                if c["count"] == 1:
                    big.append("%s (%d bytes, one entry)" % (c["file"], n))
                else:
                    fail("%s: %d bytes, over webber.LIMIT %d with %d entries" % (c["file"], n, webber.LIMIT, c["count"]))
    if big:
        say("chunks over webber.LIMIT, each a single entry: %s" % ", ".join(big))


def printed_fields(items, notes):
    """An entry's words as printed, in the search's four fields (headword, text, footnotes, sources): the leading
    headword pieces; the other pieces side by side, a space only where something was taken out between two pieces of
    a field (a line break, a note mark, a piece of the other field); each footnote's text, its lines spaced."""
    head, fld, last, lead = [], {"body": [], "src": []}, None, True
    fns = []
    for t, v in items:
        if t == "new_line" or t in FOOT:
            m = re.fullmatch(r"\s*(\d+)\s*", v) if t == "footnote" else None
            if m and m.group(1) in notes:
                fns.append("".join(" " if c["style"] == "new_line" else c["text"] for c in notes[m.group(1)]["content"]))
            last = None
            continue
        v = re.sub("[⁦-⁩]", "", v)     # bidi.py's isolates
        if lead and t.startswith("subject"):
            head.append(v)
            continue
        if v.strip():
            lead = False
        k = "src" if t.startswith("source") else "body"
        fld[k].append(v if last == k else " " + v)
        last = k
    return ["".join(head), "".join(fld["body"]), " ".join(fns), "".join(fld["src"])]


def check_positions(web, exp, pages, stop, index_entries, fail):
    """pos/: for every entry, the word as written at each position (the longest term there: the others are it
    behind a prefix letter) is the entry's printed text, word by word, as the site's exact search counts it (every
    token, stop words too; the four fields apart by webber.POS_GAP; a word of one letter, or a stop word outside the
    headword, has its place but no term). One file for every shard of search/, its terms under their own shard,
    each term's entries those of its postings."""
    manifest = set(json.load(open(os.path.join(web, "search", "manifest.json"), encoding="utf-8")))
    files = set(f[:-5] for f in os.listdir(os.path.join(web, "pos")))
    if files != manifest:
        fail("pos/: %d files for %d shards of search/ (missing %r, extra %r)" % (
            len(files), len(manifest), sorted(manifest - files)[:3], sorted(files - manifest)[:3]))
    at = collections.defaultdict(dict)        # entry -> position -> the longest term there
    nrows = 0
    for code in sorted(files):
        d = json.load(open(os.path.join(web, "pos", code + ".json"), encoding="utf-8"))
        for term, rows in d.items():
            if webber.hex2(term) != code:
                fail("pos/%s.json holds %r, of another shard" % (code, term))
            if set(r[0] for r in rows) != index_entries.get(term, set()):
                fail("pos/%s.json: %r is in other entries than its postings" % (code, term))
            for r in rows:
                nrows += 1
                p = r[1]
                ps = [p]
                for g in r[2:]:
                    if g <= 0:
                        fail("pos/%s.json: %r in entry %d: positions not rising" % (code, term, r[0]))
                    p += g
                    ps.append(p)
                for p in ps:
                    cur = at[r[0]].get(p)
                    if cur is None or len(term) > len(cur):
                        at[r[0]][p] = term
    bad = []
    for idx, (pi, items) in enumerate(exp):
        want, p = {}, 0
        for fc, text in enumerate(printed_fields(items, pages[pi]["footnotes"])):
            for tok in webber.normalize(text):
                p += 1
                if len(tok) >= 2 and not (fc and tok in stop):
                    want[p] = tok
            p += webber.POS_GAP
        if want != at.get(idx, {}):
            got = at.get(idx, {})
            q = min((k for k in set(want) | set(got) if want.get(k) != got.get(k)), default=None)
            bad.append("entry %d at %s: printed %r, pos/ %r" % (idx, q, want.get(q), got.get(q)))
    say("positions: %d rows; entries whose words differ from their printed text: %d %s" % (nrows, len(bad), bad[:3]))
    if bad:
        fail("pos/: %d entries' words are not their printed text, e.g. %s" % (len(bad), bad[:3]))


def note_text(note):
    return "".join("\n" if c["style"] == "new_line" else c["text"] for c in note["content"])


def diff_at(a, b):
    i = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    return "at %d: %r != %r" % (i, a[max(0, i - 25):i + 25], b[max(0, i - 25):i + 25])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--web", default="webdata")
    ap.add_argument("--debug", default="debug.json")
    ap.add_argument("--front", default="debug_front.json", help="what main.py built the front matter from")
    ap.add_argument("--xref-ceiling", help="the full book: qa/xref_unlinked.txt, the most circle references that may "
                                           "link nowhere")
    args = ap.parse_args()
    fails = []

    def fail(msg):
        fails.append(msg)
        if len(fails) <= 40:
            say("FAIL:", msg)

    def load(*p):
        with open(os.path.join(args.web, *p), encoding="utf-8") as f:
            return json.load(f)

    pages = json.load(open(args.debug, encoding="utf-8"))
    toc = load("toc.json")
    front = None
    if any(s["kind"] == "front" for s in toc["sections"]):
        front = json.load(open(args.front, encoding="utf-8"))
        pages = front["pages"] + pages      # the book's pages: the front matter first (main.py)
        if [s["title"] for s in toc["sections"][:len(front["pages"])]] != [p["name"] for p in front["pages"]]:
            fail("toc.json: the front matter's sections are not the first ones")
    rows = load("index", "entries.json")
    ids = [r[0] for r in rows]
    if len(set(ids)) != len(ids):
        fail("entry ids are not unique: %r" % [i for i, n in collections.Counter(ids).items() if n > 1][:5])
    idset = set(ids)

    # chunks, in the book's order
    files = sorted(os.listdir(os.path.join(args.web, "chunks")))
    toc_files = [c["file"] for s in toc["sections"] for c in s["chunks"]]
    if toc_files != ["chunks/" + f for f in files]:
        fail("toc.json's chunks are not the chunk files, in order: %d vs %d" % (len(toc_files), len(files)))
    arts, heads_html, chunk_of = [], [], {}
    marks_only = []
    for n, f in enumerate(files):
        p = Chunk()
        src = open(os.path.join(args.web, "chunks", f), encoding="utf-8").read()
        # a source is drawn as a tag: one holding no letter or digit (a dash, a period, a quote mark) showed as a
        # grey tag around nothing (the user, 17/11/2026, the list of names opening מחקרים)
        marks_only += [(f, m) for m in re.findall(r'<span class="src[^"]*">(.*?)</span>', src, re.S)
                       if not any(ch.isalnum() for ch in re.sub(r"<[^>]+>", "", m))]
        p.feed(src)
        p.close()
        heads_html += p.headings
        for a in p.articles:
            a["tpl"] = p.templates
            arts.append(a)
            chunk_of[a["id"]] = n
            for s in a["sups"]:
                if s[1] is None:
                    continue
                if "fn-" + s[1] not in p.templates:
                    fail("%s: data-fn %s has no template in chunk %s" % (a["id"], s[1], f))
            for to in a["links"]:
                if to not in idset:
                    fail("%s: data-to %r is no entry id" % (a["id"], to))
    if marks_only:
        fail("%d source tags hold no letter or digit, e.g. %r" % (len(marks_only), marks_only[:3]))
    if [a["id"] for a in arts] != ids:
        fail("the articles' ids, in order, differ from index/entries.json (%d vs %d)" % (len(arts), len(ids)))
    for r in rows:
        if chunk_of.get(r[0]) != r[2]:
            fail("%s: index says chunk %s, found in %s" % (r[0], r[2], chunk_of.get(r[0])))
    cnt = sum(c["count"] for s in toc["sections"] for c in s["chunks"])
    if cnt != len(rows):
        fail("toc.json counts %d entries, the index has %d" % (cnt, len(rows)))

    if front is not None:
        check_front(args, front, arts, rows, fail, say)

    check_xref_cases(arts, fail)
    check_unlinked(arts, args.xref_ceiling, fail)
    check_contract(args.web, toc, rows, fail)

    # text
    exp, exp_heads = expected_entries(pages)
    say("entries: %d expected, %d in the files; %d headings expected, %d in the files" % (
        len(exp), len(arts), len(exp_heads), len(heads_html)))
    if len(exp) != len(arts):
        fail("entry count differs: debug.json gives %d, the files %d" % (len(exp), len(arts)))
    if exp_heads != heads_html:
        i = next((i for i, (x, y) in enumerate(zip(exp_heads, heads_html)) if x != y), None)
        fail("headings differ (%d vs %d)%s" % (len(exp_heads), len(heads_html),
                                               "" if i is None else ": #%d %r != %r" % (i, exp_heads[i], heads_html[i])))
    wsonly = []
    nfoot = 0
    for (pi, items), a in zip(exp, arts):
        notes = pages[pi]["footnotes"]
        want = "".join("\n" if t == "new_line" else v for t, v in items)
        got = a["text"]
        if ws(want) != ws(got):
            if nows(want) == nows(got):
                wsonly.append(a["id"] + " " + diff_at(ws(want), ws(got)))
            else:
                fail("%s: text differs %s" % (a["id"], diff_at(ws(want), ws(got))))
        # footnotes: the marks, in order, and each template
        marks = []
        for t, v in items:
            if t in FOOT:
                m = re.fullmatch(r"\s*(\d+)\s*", v)
                if m and m.group(1) in notes:
                    marks.append(notes[m.group(1)])
                elif t == "footnote":
                    fail("%s: footnote %r has no note in debug.json" % (a["id"], v))
        sups = [s for s in a["sups"] if s[1] is not None]
        if len(sups) != len(marks):
            fail("%s: %d footnote marks in the files, %d expected" % (a["id"], len(sups), len(marks)))
            continue
        for s, note in zip(sups, marks):
            nfoot += 1
            w, g = ws(note_text(note)), ws(a["tpl"]["fn-" + s[1]])
            if w != g:
                if nows(w) == nows(g):
                    wsonly.append(a["id"] + " (note)")
                else:
                    fail("%s: footnote %s differs %s" % (a["id"], s[1], diff_at(w, g)))
    say("footnote marks checked: %d; entries whose text differs only in whitespace: %d %s" % (
        nfoot, len(wsonly), wsonly[:5]))

    # search files
    N = len(rows)
    heads = load("search", "heads.json")
    if heads != sorted(heads, key=lambda r: (r[0], r[3], r[2])):
        fail("search/heads.json is not sorted")
    if any(not (0 <= r[2] < N) for r in heads):
        fail("search/heads.json points beyond the entries")
    nshard = npost = 0
    index_entries = {}
    for f in os.listdir(os.path.join(args.web, "search")):
        if f in ("heads.json", "manifest.json", "stop.json"):
            continue
        d = load("search", f)
        nshard += 1
        if list(d) != sorted(d):
            fail("search/%s: terms are not sorted" % f)
        for term, ps in d.items():
            if term[0] != "~":
                index_entries[term] = set(p[0] for p in ps)
            for i, fld, w in ps:
                npost += 1
                if not (0 <= i < N and 0 <= fld <= 3 and 0 < w <= 1):
                    fail("search/%s: bad posting %r %r" % (f, term, [i, fld, w]))
    say("search: %d shards, %d postings, %d headword rows" % (nshard, npost, len(heads)))
    if len(exp) == N:
        check_positions(args.web, exp, pages, set(load("search", "stop.json")), index_entries, fail)
    snips = sum(len(load("snip", f)) for f in sorted(os.listdir(os.path.join(args.web, "snip"))))
    if snips != N:
        fail("snippets: %d for %d entries" % (snips, N))
    if any(r[4] != i // 25 for i, r in enumerate(rows)):
        fail("index/entries.json: a snippet file index is not entry // 25")

    os.makedirs("output", exist_ok=True)
    with open(os.path.join("output", "web_check.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(OUT) + "\n")
    if fails:
        say("FAILED: %d problems" % len(fails))
        sys.exit(1)
    say("OK")


if __name__ == "__main__":
    main()
