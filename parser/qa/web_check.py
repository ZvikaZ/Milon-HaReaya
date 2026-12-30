"""Checks webdata/ (src/webber.py's output) against debug.json, the parsed pages it was built from.

    uv run python qa/web_check.py [--web webdata] [--debug debug.json]

Run from parser/ after `uv run src/main.py --web ...`. Exit code 1 on any failure; the full output is also written to
output/web_check.txt (utf-8: the console may not show Hebrew).

- No text lost: the text of every entry's <article> (footnote templates excluded, whitespace normalized) is the
  concatenation of the entry's items (footnote marks: the number shown), and every footnote template is its note's
  text. The entries are found again here from debug.json with a splitter of this file's own (the rule: a new_line
  of 2+ line breaks or a heading ends an entry), so the entry count and order are checked too. The headings
  (h1/h2/h3, the subtitles) are compared in order as well.
- A section made of parts (the appendices: webber, "a section's parts") is found again here from debug.json
  (expected_parts): its contents list, the lines naming its parts (an entry is cut there), its names list. The
  contents in the text link to the parts' chunks, which hold their headings; toc.json says so; every name links
  to an entry, and index/names.json is the text's list (check_parts).
- search/terms/ ("did you mean", #9) is exactly the shards' Hebrew terms, by length, the most common first
  (check_terms).
- Stable ids (F7): index/aliases.json leads only to live ids or null; a build whose toc.json says "registered" is
  recorded in web_ids.json, every live id as live (check_ids).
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
import html as htmllib
import json
import os
import re
import sys
import urllib.parse
from html.parser import HTMLParser

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
import parts as parts_mod  # noqa: E402
import webber  # noqa: E402  (its hex2 and LIMIT: the site's contract is webber's own)
import dashes  # noqa: E402

OUT = []

# raw bytes, the full book of 17/11/2026 + about 20% (the site's first load and a search's cost)
#   (17/11/2026: entries.json 502,475; heads.json 491,981; the largest shard 322,858; the largest snippet file 5,189;
#   18/11/2026: the largest positions file 182,000, pos/05d405de.json, the terms beginning המ)
BUDGET = {"index/entries.json": 603000, "search/heads.json": 590000, "largest shard": 388000,
          "largest snippet file": 6300, "largest positions file": 218000,
          "largest text file": 70600}    # text/ (F8), 19/11/2026: 58,871 + 20%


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
    """articles: [{id, text, sups: [(class, fn, text)], links}], templates {id: text}, headings [text]; a section's
    parts: nav [(href, text)] (its contents' links), names [(href|None, text, 1 for a sub-topic)], parts [the
    part headings' text]"""

    def __init__(self):
        super().__init__()
        self.articles, self.templates, self.headings = [], {}, []
        self.nav, self.names, self.parts = [], [], []
        self.art = None
        self.tpl = None
        self.sup = None
        self.head = None
        self.xref = None
        self.cap = None          # a link of the contents, or a line of a names list: [href, [text], level]
        self.where = None        # "nav" or "names" while inside one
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
            self.art = dict(id=a.get("id"), text=[], sups=[], links=[], plain=[], xrefs=[], spaced=[])
        elif tag == "sup" and self.art is not None:
            self.sup = [cls, a.get("data-fn"), []]
            self.art["sups"].append(self.sup)
            self.art["spaced"].append(" ")
        elif tag == "a" and self.art is not None:
            self.art["links"].append(a.get("data-to"))
            self.xref = [a.get("data-to"), []]
            self.art["xrefs"].append(self.xref)
        elif tag == "span" and "x0" in cls.split() and self.art is not None:
            self.xref = [None, []]          # a circle word that links nowhere
            self.art["xrefs"].append(self.xref)
        elif tag == "nav" and "parts" in cls.split():
            self.where = "nav"
        elif tag == "details" and "names" in cls.split():
            self.where = "names"
        elif tag == "a" and self.where == "nav":
            self.cap = [a.get("href"), [], 0]
        elif tag == "li" and self.where == "names":
            self.cap = [None, [], 1 if "sub" in cls.split() else 0]
        elif tag == "a" and self.where == "names" and self.cap is not None:
            self.cap[0] = a.get("href")
        elif (tag in ("h1", "h2", "h3") or (tag == "p" and "sec-sub" in cls.split())) and self.art is None:
            self.head = []
            self.is_part = tag == "h2" and "part" in cls.split()
        elif tag == "p":
            s = self.sink()
            if s is not None:
                s.append("\n")
            if self.art is not None and self.tpl is None:
                self.art["spaced"].append(" ")

    def handle_endtag(self, tag):
        if tag == "template":
            self.templates[self.tpl_id] = "".join(self.tpl)
            self.tpl = None
        elif tag == "article":
            self.art["text"] = "".join(self.art["text"])
            self.art["plain"] = "".join(self.art["plain"])      # without the footnote marks' numbers
            self.art["spaced"] = "".join(self.art["spaced"])    # the same, each mark a space (text/, F8)
            self.articles.append(self.art)
            self.art = None
        elif tag == "sup":
            self.sup = None
        elif tag in ("a", "span") and self.xref is not None:
            self.xref[1] = "".join(self.xref[1]).rstrip("°")
            self.xref = None
        elif tag in ("nav", "details"):
            self.where = None
        elif (tag == "a" and self.where == "nav") or (tag == "li" and self.where == "names"):
            (self.nav if self.where == "nav" else self.names).append((self.cap[0], ws("".join(self.cap[1])), self.cap[2]))
            self.cap = None
        elif self.head is not None and tag in ("h1", "h2", "h3", "p"):
            self.headings.append(ws("".join(self.head)))
            if self.is_part:
                self.parts.append(self.headings[-1])
            self.head = None
        elif tag == "p":
            s = self.sink()
            if s is not None:
                s.append("\n")
            if self.art is not None and self.tpl is None:
                self.art["spaced"].append(" ")

    def handle_data(self, data):
        s = self.sink()
        if s is not None:
            s.append(data)
            if self.art is not None and self.tpl is None and self.sup is None:
                self.art["plain"].append(data)
                self.art["spaced"].append(data)
        if self.sup is not None and self.tpl is None:
            self.sup[2].append(data)
        if self.xref is not None and self.tpl is None:
            self.xref[1].append(data)
        if self.head is not None:
            self.head.append(data)
        if self.cap is not None:
            self.cap[1].append(data)


def has_text(items):
    return any(t != "new_line" and t not in FOOT and v.strip() for t, v in items)


def expected_events(pages):
    """[("entry", page index, items) | ("head", page index, type, text)] in order: this file's own splitter. An
    entry ends at a blank line (a new_line of 2+ breaks), at a heading, and before a real headword
    (subject_normal/_small/_light: not fake_, not a sub-headword) that opens a line: the line break between them
    belongs to neither (webber.split_page, Nov 2026)."""
    events = []
    for pi, page in enumerate(pages):
        cur = []

        def end():
            if has_text(cur):
                events.append(("entry", pi, list(cur)))

        for t, v in page["items"]:
            if t == "new_line" and v.count("\n") > 1:
                end(); cur.clear()
            elif "heading" in t or t == "section_title_secondary":
                end(); cur.clear()
                events.append(("head", pi, t, v))
            elif t.startswith("subject_") and cur and cur[-1][0] == "new_line" and has_text(cur):
                cur.pop()
                end(); cur.clear()
                cur.append((t, v))
            else:
                cur.append((t, v))
        end()
    return events


def pn(s):
    """a line's text as a part title or a name: marks out, quotes plain, spaces one, no colon at the end"""
    return re.sub(r"\s+", " ", re.sub("[⁦-⁩]", "", s).replace("״", '"').replace("׳", "'")).strip(" :")


def text_of(items):
    return "".join(v for t, v in items if t != "new_line" and t not in FOOT)


def lines_nl(items):
    """[(a line's items, the new_line after it or None)]"""
    out, cur = [], []
    for t, v in items:
        if t == "new_line":
            out.append((cur, (t, v)))
            cur = []
        else:
            cur.append((t, v))
    out.append((cur, None))
    return out


def expected_parts(events, pages):
    """The sections made of parts (webber, "a section's parts"), found again here. A section whose entry "התוכן:"
    is followed by an entry of lines "- <title>" has parts: the two entries become ("contents", pi, titles); each
    title becomes ("part", pi, title) where a sub-section heading or a line of an entry is that title (the entry is
    cut there, the line and its line break out); "שמות הערכים:" and the entries after it without a real headword
    become ("names", pi, [line]); a letter heading after a part whose title holds a word of webber.LETTER_NAMES is
    that word's singular and the letter. Returns (events, {section name: titles})."""
    def sname(pi):
        n = pages[pi]["name"]
        return n if isinstance(n, str) else n[0]

    out, S = [], {}
    i = 0
    while i < len(events):
        e = events[i]
        sec = sname(e[1])
        s = S.get(sec)
        if s is None and e[0] == "entry" and pn(text_of(e[2])) == "התוכן" and i + 1 < len(events) \
                and events[i + 1][0] == "entry":
            ls = [x for x in (pn(text_of(li)) for li, _ in lines_nl(events[i + 1][2])) if x]
            if ls and all(x.startswith("-") for x in ls):
                titles = [pn(x.lstrip("-")) for x in ls]
                S[sec] = dict(titles=titles, pending={t: k for k, t in enumerate(titles)}, at=None)
                out.append(("contents", e[1], titles))
                i += 2
                continue
        if s is None:
            out.append(e)
            i += 1
            continue
        if e[0] == "head":
            # (by the title's words: one Word sets over two paragraphs has no comma between them, the contents'
            # has one; parts.letters)
            by_words = {parts_mod.letters(k): k for k in s["pending"]}
            key = pn(e[3]) if pn(e[3]) in s["pending"] else by_words.get(parts_mod.letters(e[3]))
            if e[2].startswith("heading_sub-section") and key in s["pending"]:
                s["at"] = s["pending"].pop(key)
                out.append(("part", e[1], s["titles"][s["at"]]))
            elif e[2] == "heading_letter" and s["at"] is not None and any(
                    w in s["titles"][s["at"]] for w, _ in webber.LETTER_NAMES):
                one = next(o for w, o in webber.LETTER_NAMES if w in s["titles"][s["at"]])
                out.append(("head", e[1], e[2], "%s %s" % (one, e[3].strip())))
            else:
                out.append(e)
            i += 1
            continue
        first = next((li for li, _ in lines_nl(e[2]) if pn(text_of(li))), [])
        if pn(text_of(first)) == "שמות הערכים":
            # (its other lines, the Rav's legend, an entry before the list: webber.take_names)
            rest, seen = [], False
            for li, nl in lines_nl(e[2]):
                if not seen and pn(text_of(li)):
                    seen = True
                    continue
                if seen:
                    rest += li + ([nl] if nl else [])
            if has_text(rest):
                out.append(("entry", e[1], rest))
            names = []
            i += 1
            while i < len(events) and events[i][0] == "entry" and not any(t.startswith("subject_") for t, _ in events[i][2]):
                names += [x for x in (pn(text_of(li)) for li, _ in lines_nl(events[i][2])) if x]
                i += 1
            out.append(("names", e[1], names))
            continue
        cur = []
        for li, nl in lines_nl(e[2]):
            if pn(text_of(li)) in s["pending"]:
                if has_text(cur):
                    out.append(("entry", e[1], cur))
                s["at"] = s["pending"].pop(pn(text_of(li)))
                out.append(("part", e[1], s["titles"][s["at"]]))
                cur = []
                continue
            cur = cur + li + ([nl] if nl else [])
        if has_text(cur):
            out.append(("entry", e[1], cur))
        i += 1
    return out, {k: v["titles"] for k, v in S.items()}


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
    # an edition's preface ("למהדורה ה...", a line of its own) opens a section of the contents (the user, 29/12/2026:
    # the seventh's had no row in front_sections.csv and was read as the end of the sixth's)
    heads = {nows(i[1]) for p in front["pages"] for i in p["items"][:3]}
    for d in paras:
        if re.fullmatch(r"למהדורהה?[א-ת]{4,9}", d) and d not in heads:
            fail("front matter: the heading %r opens no section: add it to front_sections.csv" % d)
    # an entry holds a paragraph's lines (a list's), or a list's item with the paragraphs that go on with it (front.py
    # since 30/12/2026): the paragraphs and the entries are both read on until their texts meet
    pos = si = 0
    acc_d = acc_e = ""
    for d in paras:
        if not acc_d and si < len(skipped) and d == skipped[si]:
            si += 1
            continue
        acc_d += d
        while len(acc_e) < len(acc_d) and pos < len(entries):
            acc_e += entries[pos]
            pos += 1
        if not acc_d.startswith(acc_e) and not acc_e.startswith(acc_d):
            fail("front matter: a DOCX paragraph is not in the web book: %s" % diff_at(acc_d, acc_e))
            return
        if acc_d == acc_e:
            acc_d = acc_e = ""
    if acc_d or acc_e:
        fail("front matter: the web book's last entry and the DOCX end apart: %s" % diff_at(acc_d, acc_e))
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


def check_stam(web, toc, fail, say):
    """The letters in Stam (the user, 29/12/2026), as the book prints them: in section אותיות every headword that is
    a letter's name (its first word: up to 4 letters, a gershayim, a letter) opens with that letter in span.stam.l,
    and no other headword of the book does. Read from the files' HTML, on its own."""
    marked = names = 0
    for s in toc["sections"]:
        for c in s["chunks"]:
            with open(os.path.join(web, c["file"]), encoding="utf-8") as f:
                for hw in re.findall(r'<b class="hw[^"]*">(.*?)</b>', f.read(), re.S):
                    text = htmllib.unescape(re.sub("<[^>]*>", "", hw))
                    first = re.sub("[\u0591-\u05c7]", "", text).strip().lstrip("\"״").split(" ")[0]
                    want = s["short"] == "אותיות" and bool(re.match("[א-ת]{1,4}[\"״][א-ת]", first))
                    m = re.match('[^<א-ת]*<span class="stam l">([א-ת][\u0591-\u05c7]*)</span>', hw)
                    names, marked = names + want, marked + bool(m)
                    if want != bool(m) or hw.count("stam l") != want or (m and m.group(1)[0] != first[0]):
                        fail("Stam: headword %r of %s: its first letter %s" % (
                            text, s["short"], "isn't in Stam" if want else "is in Stam"))
    if any(s["short"] == "אותיות" for s in toc["sections"]) and not names:
        fail("Stam: section אותיות has no letter's headword")
    say("Stam: %d letters' headwords, %d open with a Stam letter" % (names, marked))


def check_xref_cases(arts, fail):
    """qa/xref_cases.csv: circle references that must link to a given entry, or ("-") to none, or ("!X") not to
    the entry X (a wrong link a rule must not make: docs/plan-xref-zero.md). A case whose entry isn't in this build
    (the spec book) is skipped and counted."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xref_cases.csv")
    by_id = {a["id"]: a for a in arts}
    ok = skipped = 0
    with open(path, encoding="utf-8") as f:
        for case in csv.DictReader(f):
            a = by_id.get(case["entry"])
            if case["entry"].endswith("*"):
                # an id's start (a verse's id is the book's text: qa/text_guard.py), as xref_fixes.csv's: one entry
                hits = [x for i, x in by_id.items() if i.startswith(case["entry"][:-1])
                        and any(word == case["word"] for _, word in x["xrefs"])]
                if len(hits) > 1:
                    fail("xref case: %s matches %d entries" % (case["entry"], len(hits)))
                a = hits[0] if len(hits) == 1 else None
            if a is None:
                skipped += 1
                continue
            got = [to for to, word in a["xrefs"] if word == case["word"]]
            want = None if case["target"] == "-" else case["target"]
            if not got:
                fail("xref case: %s holds no circle word %r" % (case["entry"], case["word"]))
            elif want and want.startswith("!"):
                if want[1:] in got:
                    fail("xref case: %s: %r links to %s, which it must not (%s)" % (
                        case["entry"], case["word"], want[1:], case["note"]))
                else:
                    ok += 1
            elif any(to != want for to in got):
                fail("xref case: %s: %r links to %s, should be %s (%s)" % (
                    case["entry"], case["word"], got, want or "nothing", case["note"]))
            else:
                ok += 1
    say("circle reference cases (qa/xref_cases.csv): %d pass, %d skipped (their entry isn't in this build)" % (
        ok, skipped))


def check_abbreviations(arts, rows, fail):
    """abbreviations.csv (#25, docs/plan-xref-zero.md): no row whose abbreviation is itself a headword (exact
    wins), and no row that no linked circle of the book uses (unused, or its phrase links nowhere: dead)"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "abbreviations.csv")
    norm = webber.normalize
    # headwords that are abbreviations themselves (ע"ז must not meet the headword עז: quotes fall out in normalizing)
    heads = {" ".join(norm(r[1])) for r in rows if r[1] and webber.Builder.is_abbrev(r[1])}
    linked = {" ".join(norm(w)) for a in arts for to, w in a["xrefs"] if to}
    n = 0
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            n += 1
            k = " ".join(norm(row["abbreviation"]))
            if k in heads:
                fail("abbreviations.csv: %s is a headword itself (exact wins): drop the row" % row["abbreviation"])
            if not ({k} | {p + k for p in webber.PREFIXES}) & linked:
                fail("abbreviations.csv: no linked circle uses %s (unused, or %r links nowhere)" % (
                    row["abbreviation"], row["phrase"]))
    say("abbreviations.csv: %d rows checked" % n)


def check_readings(web, fail):
    """the full book (docs/plan-xref-nlp-build.md): every circle word's paragraph has the Hebrew model's reading (or
    its reason for none), so a deploy can't go out with links built without the model's current readings"""
    with open(os.path.join(web, "report.txt"), encoding="utf-8") as f:
        line = next((x for x in f.read().splitlines() if x.startswith("xref readings:")), None)
    if line is None:
        fail("report.txt has no 'xref readings:' line")
        return
    say(line)
    n = dict((k.strip(), int(v)) for k, v in re.findall(r"([a-z ]+) (\d+)", line.split(":", 1)[1]))
    if n.get("no readings file"):
        fail("built without parser/xref_readings.json: run `uv run --directory nlp python xref_read.py`, then "
             "`uv run src/main.py --web --load dict_100.pkl`")
    elif n.get("missing key"):
        fail("%d circle words have no reading of the model (a new or changed paragraph): run `uv run --directory nlp "
             "python xref_read.py`, then `uv run src/main.py --web --load dict_100.pkl`" % n["missing key"])


def check_fixes(arts, fail):
    """xref_fixes.csv: every row names a circle word of its entry (a dead row fails), and its link is the row's"""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "xref_fixes.csv")
    if not os.path.exists(path):
        return
    by_id = {a["id"]: a for a in arts}
    n = 0
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            # (an id ending in "*" stands for the ids starting with it, as in webber.read_fixes: a verse's id is the
            # book's text; until 13/12/2026 it was looked up whole, and the Rav's row of 6/12 read as dead)
            e = row["entry"]
            arts_of = [a for i, a in by_id.items() if i.startswith(e[:-1])] if e.endswith("*") else \
                [by_id[e]] if e in by_id else []
            got = [to for a in arts_of for to, word in a["xrefs"] if word == row["word"]]
            want = None if row["target"] == "-" else row["target"]
            if not got:
                fail("xref_fixes.csv: %s holds no circle word %r (a dead row)" % (row["entry"], row["word"]))
            elif any(to != want for to in got):
                fail("xref_fixes.csv: %s: %r links to %s, the row says %s" % (row["entry"], row["word"], got, want))
            else:
                n += 1
    say("circle links fixed by hand (xref_fixes.csv): %d rows, all used" % n)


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
    for f in shard_files(web):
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
        "largest shard": max(size("search", f) for f in shard_files(web)),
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


def check_sources(web, idset, fail, say):
    """S1 (docs/plan-source-abbreviations.md 6.2): index/sources.json, the abbreviation lists for the source cards.
    Every abbreviation of sources.csv's rows 2-59 (the two lists' own) is a list abbreviation or the start of one
    followed by a space ("מא\"ה" -> "מא\"ה א"); every alias leads to one; none twice; every id is an entry; the
    lists' footnote found."""
    path = os.path.join(web, "index", "sources.json")
    if not os.path.exists(path):
        fail("index/sources.json missing (the book has front matter)")
        return
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    abbrs = [r[0] for r in d["rows"]]
    dup = [a for a, n in collections.Counter(abbrs).items() if n > 1]
    if dup:
        fail("sources.json: abbreviations twice: %r" % dup)
    with open("sources.csv", encoding="utf-8-sig", newline="") as f:
        csv_abbrs = [r["abbreviation"] for r in csv.DictReader(f)][:58]
    missing = [a for a in csv_abbrs if a not in abbrs and not any(x.startswith(a + " ") for x in abbrs)]
    if missing:
        fail("sources.json: sources.csv's list abbreviations not in it: %r" % missing)
    bad = [a for a, to in d["aliases"].items() if to not in abbrs]
    if bad:
        fail("sources.json: aliases leading to no abbreviation: %r" % bad)
    noid = [r[0] for r in d["rows"] if r[4] not in idset]
    if noid:
        fail("sources.json: rows whose entry is not in the book: %r" % noid)
    if d.get("star") != "* ללא ציון שנת הוצאה.":
        fail("sources.json: the lists' footnote is %r" % d.get("star"))
    say("sources: %d abbreviations (%s), %d aliases" % (
        len(abbrs), ", ".join("%s %d" % (g, n) for g, n in collections.Counter(r[3] for r in d["rows"]).items()),
        len(d["aliases"])))


def check_parts(web, toc, events, parted, navs, names_html, parts_html, idset, fail):
    """The sections made of parts (expected_parts): toc.json lists each part with its title and its chunk, which
    holds the part's heading, and every chunk from there on says it is in that part; the contents in the text link
    each title to that chunk; the names lists in the text are the book's lines, each linking to an entry, and
    index/names.json says the same."""
    secs = {s["title"]: s for s in toc["sections"]}
    for s in toc["sections"]:
        if s.get("parts") and s["title"] not in parted:
            fail("toc.json: section %r has parts, its text has no contents list" % s["title"])
    want_nav = []
    nparts = 0
    for name, titles in parted.items():
        s = secs.get(name) or {}
        got = [p["t"] for p in s.get("parts", [])]
        if got != titles:
            fail("toc.json: section %r: parts %r, the contents in its text %r" % (name, got, titles))
            continue
        nparts += len(titles)
        for p in s["parts"]:
            if p.get("n") is None or p["t"] not in parts_html.get(p["n"], []):
                fail("toc.json: part %r: chunk %s has no heading of it" % (p["t"], p.get("n")))
            want_nav.append(("#/c/%s" % p.get("n"), p["t"]))
        k = None
        for c in s["chunks"]:
            n = int(re.sub(r"\D", "", c["file"]))
            k = next((j for j in range(len(s["parts"]) - 1, -1, -1) if s["parts"][j]["n"] == n), k)
            if c.get("part") != k:
                fail("toc.json: %s is in part %s, it says %s" % (c["file"], k, c.get("part")))
    if [(h, t) for h, t, _ in navs] != want_nav:
        fail("the contents' links in the text %r, the parts %r" % ([(h, t) for h, t, _ in navs][:5], want_nav[:5]))
    want = [x for e in events if e[0] == "names" for x in e[2]]
    got = [t for _, t, _ in names_html]
    if got != want:
        i = next((i for i, (x, y) in enumerate(zip(want, got)) if x != y), min(len(want), len(got)))
        fail("names lists: %d lines in the text, %d in debug.json; #%d %r != %r" % (
            len(got), len(want), i, got[i] if i < len(got) else None, want[i] if i < len(want) else None))
    unlinked = [t for h, t, _ in names_html if not h]
    if unlinked:
        fail("%d names link to no entry: %r" % (len(unlinked), unlinked[:5]))
    bad = [h for h, _, _ in names_html if h and urllib.parse.unquote(h[len("#/e/"):]) not in idset]
    if bad:
        fail("%d names link to no entry id: %r" % (len(bad), bad[:3]))
    with open(os.path.join(web, "index", "names.json"), encoding="utf-8") as f:
        lists = json.load(f)
    # a list the web makes (webber.PART_SHORT: Rav Tau's glossary, the user 20/11/2026) is not in the text: it is
    # its part's headwords, in book order, each linking to its entry
    with open(os.path.join(web, "index", "entries.json"), encoding="utf-8") as f:
        rows_ix = json.load(f)
    made, flat = 0, []
    for key, rows in lists.items():
        si, k = map(int, key.split("."))
        sec = toc["sections"][si]
        if not webber.part_short(sec["parts"][k]["t"])[1]:
            flat += [(webber.entry_hash(i) if i else None, ws(x), lvl) for x, i, lvl in rows]
            continue
        in_part = {c["file"]: c.get("part") for c in sec["chunks"]}
        want_rows = [[r[1], r[0], 0] for r in rows_ix
                     if r[3] == si and r[1] and in_part.get("chunks/%03d.html" % r[2]) == k]
        if rows != want_rows or not rows:
            fail("index/names.json %s (%s): %d names, the part has %d headwords" % (
                key, sec["parts"][k]["t"], len(rows), len(want_rows)))
        if sec["parts"][k].get("short") != webber.part_short(sec["parts"][k]["t"])[0]:
            fail("toc.json: part %r has no short name" % sec["parts"][k]["t"])
        made += len(rows)
    to_make = ["%d.%d" % (si, k) for si, s in enumerate(toc["sections"]) for k, p in enumerate(s.get("parts", []))
               if webber.part_short(p["t"])[1]]
    missing = [key for key in to_make if key not in lists]
    if missing:
        fail("index/names.json: no list for %s, a part webber.PART_SHORT makes one for" % missing)
    if flat != names_html:
        fail("index/names.json differs from the names lists in the text")
    say("parts: %d sections, %d parts; names %d (sub-topics %d); made by the web %d" % (
        len(parted), nparts, len(names_html), sum(1 for x in names_html if x[2]), made))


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


def check_ids(web, rows, fail, registry="web_ids.json"):
    """F7 (docs/plan-stable-ids.md): index/aliases.json leads only to live ids or null, and no live id is in it;
    when toc.json says "registered", the registry holds every live id as live in this very build."""
    toc = json.load(open(os.path.join(web, "toc.json"), encoding="utf-8"))
    als = json.load(open(os.path.join(web, "index", "aliases.json"), encoding="utf-8"))
    live = set(r[0] for r in rows)
    dangling = sorted(k for k, v in als.items() if v is not None and v not in live)
    if dangling:
        fail("index/aliases.json: %d aliases lead to no live id: %r" % (len(dangling), dangling[:3]))
    both = sorted(k for k in als if k in live)
    if both:
        fail("index/aliases.json: %d live ids are aliased too: %r" % (len(both), both[:3]))
    state = toc.get("ids")
    if state == "registered":
        reg = json.load(open(registry, encoding="utf-8"))
        if reg["stamp"] != toc["built"]:
            fail("toc.json says registered, but %s was last written by another build (%s, toc %s)" % (
                registry, reg["stamp"], toc["built"]))
        missing = sorted(i for i in live if i not in reg["ids"] or reg["ids"][i]["last"] != reg["stamp"])
        if missing:
            fail("%s: %d live ids not recorded as live: %r" % (registry, len(missing), missing[:3]))
    say("ids: toc.json says %s; %d aliases (%d to nothing)" % (state, len(als), sum(1 for v in als.values() if v is None)))


def lead_head(items):
    """the entry's headword as webber's new_entry takes it, read from debug.json's items: the subject pieces before
    the first piece of anything else that holds a letter or digit (line breaks and note marks aside)"""
    head = []
    for t, v in items:
        if t == "new_line" or t in FOOT:
            continue
        if t.startswith("subject"):
            head.append(v)
            continue
        if v.strip():
            break
    return "".join(head)


def check_text(web, exp, arts, fail):
    """text/ (F8, docs/plan-result-text.md): one file per webber.TEXT_ENTRIES entries; per entry [text, notes]. The
    article's words (each note mark a space) are the headword's then the text's; the notes are the article's own
    marks (sup.fn), in order, with their numbers and their templates' words."""
    N = webber.TEXT_ENTRIES
    files = sorted(os.listdir(os.path.join(web, "text")))
    want_files = ["%03d.json" % n for n in range((len(arts) + N - 1) // N)]
    if files != want_files:
        fail("text/: %d files, %d expected" % (len(files), len(want_files)))
        return
    rows = []
    for f in files:
        part = json.load(open(os.path.join(web, "text", f), encoding="utf-8"))
        if len(part) != N and f != files[-1]:
            fail("text/%s: %d entries, not %d" % (f, len(part), N))
        rows += part
    if len(rows) != len(arts):
        fail("text/: %d entries, the files have %d articles" % (len(rows), len(arts)))
        return
    norm = webber.normalize
    bad, badn = [], []
    for (pi, items), a, (text, notes) in zip(exp, arts, rows):
        if norm(a["spaced"]) != norm(lead_head(items)) + norm(text):
            bad.append(a["id"])
        sups = [s for s in a["sups"] if s[0] == "fn" and s[1] is not None]
        want = [(ws("".join(s[2])), norm(a["tpl"]["fn-" + s[1]])) for s in sups]
        got = [(n, norm(t)) for n, t in notes]
        if want != got:
            badn.append(a["id"])
    if bad:
        fail("text/: %d entries whose text is not the article's after its headword, e.g. %r" % (len(bad), bad[:3]))
    if badn:
        fail("text/: %d entries whose notes are not the article's, e.g. %r" % (len(badn), badn[:3]))
    big = max(os.path.getsize(os.path.join(web, "text", f)) for f in files)
    if big > BUDGET["largest text file"]:
        fail("text/: the largest file is %d bytes, over the budget %d" % (big, BUDGET["largest text file"]))
    say("text/: %d files, %d entries, %d notes; the largest file %d bytes (%d)" % (
        len(files), len(rows), sum(len(r[1]) for r in rows), big, BUDGET["largest text file"]))


def shard_files(web):
    """search/'s full-text shards: its files but heads, manifest and stop (and the terms/ folder)"""
    d = os.path.join(web, "search")
    return [f for f in os.listdir(d) if os.path.isfile(os.path.join(d, f))
            and f not in ("heads.json", "manifest.json", "stop.json")]


def check_terms(web, index_entries, fail):
    """search/terms/ ("did you mean", #9): exactly the shards' terms that are not skeletons and hold a Hebrew letter,
    each once, in the file of its length (in code points), each file ordered by the entries holding the term (most
    first), then alphabetically; terms/manifest.json lists exactly the files."""
    d = os.path.join(web, "search", "terms")
    lens = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
    files = sorted(int(f[:-5]) for f in os.listdir(d) if f != "manifest.json")
    if sorted(lens) != files:
        fail("search/terms/manifest.json lists %r, the files are %r" % (sorted(lens), files))
    want = set(t for t in index_entries if re.search("[א-ת]", t))
    seen = collections.Counter()
    for n in files:
        ts = json.load(open(os.path.join(d, "%d.json" % n), encoding="utf-8"))
        seen.update(ts)
        wrong = [t for t in ts if len(t) != n]
        if wrong:
            fail("search/terms/%d.json holds terms of another length: %r" % (n, wrong[:3]))
        key = [(-len(index_entries.get(t, ())), t) for t in ts]
        if key != sorted(key):
            fail("search/terms/%d.json is not ordered by its terms' entries, then alphabetically" % n)
    if set(seen) != want:
        fail("search/terms/: %d terms, the shards have %d (missing %r, extra %r)" % (
            len(seen), len(want), sorted(want - set(seen))[:3], sorted(set(seen) - want)[:3]))
    twice = [t for t, k in seen.items() if k > 1]
    if twice:
        fail("search/terms/: terms listed twice: %r" % twice[:3])
    say("did you mean: %d terms in %d files" % (len(seen), len(files)))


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
    # the book prints the dash after a headword "-" (src/dashes.py, the Rav's 2/12/2026), the site too: the
    # expected text is the parse's with that rule
    for pg in pages:
        pg["items"] = [list(x) for x in dashes.headword_dashes([tuple(x) for x in pg["items"]])]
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
    check_ids(args.web, rows, fail)

    # chunks, in the book's order
    files = sorted(os.listdir(os.path.join(args.web, "chunks")))
    toc_files = [c["file"] for s in toc["sections"] for c in s["chunks"]]
    if toc_files != ["chunks/" + f for f in files]:
        fail("toc.json's chunks are not the chunk files, in order: %d vs %d" % (len(toc_files), len(files)))
    arts, heads_html, chunk_of = [], [], {}
    marks_only = []
    navs, names_html, parts_html = [], [], {}     # a section's parts: per chunk number
    for n, f in enumerate(files):
        p = Chunk()
        src = open(os.path.join(args.web, "chunks", f), encoding="utf-8").read()
        if re.search(r"@P\d", src):
            fail("chunks/%s: a link to a part left unwritten (webber.PART_LINK)" % f)
        # a source is drawn as a tag: one holding no letter or digit (a dash, a period, a quote mark) showed as a
        # grey tag around nothing (the user, 17/11/2026, the list of names opening מחקרים)
        marks_only += [(f, m) for m in re.findall(r'<span class="src[^"]*">(.*?)</span>', src, re.S)
                       if not any(ch.isalnum() for ch in re.sub(r"<[^>]+>", "", m))]
        p.feed(src)
        p.close()
        heads_html += p.headings
        navs += p.nav
        names_html += p.names
        parts_html[int(f[:-5])] = p.parts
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
        check_sources(args.web, idset, fail, say)

    check_stam(args.web, toc, fail, say)
    check_xref_cases(arts, fail)
    check_unlinked(arts, args.xref_ceiling, fail)
    if args.xref_ceiling:           # the full book: every row of the table is used there
        check_abbreviations(arts, rows, fail)
        check_readings(args.web, fail)
        check_fixes(arts, fail)
    check_contract(args.web, toc, rows, fail)

    # text
    events, parted = expected_parts(expected_events(pages), pages)
    exp = [(e[1], e[2]) for e in events if e[0] == "entry"]
    exp_heads = [ws(e[3]) if e[0] == "head" else e[2] for e in events if e[0] in ("head", "part")]
    check_parts(args.web, toc, events, parted, navs, names_html, parts_html, idset, fail)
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
    check_text(args.web, exp, arts, fail)

    # search files
    N = len(rows)
    heads = load("search", "heads.json")
    if heads != sorted(heads, key=lambda r: (r[0], r[3], r[2])):
        fail("search/heads.json is not sorted")
    if any(not (0 <= r[2] < N) for r in heads):
        fail("search/heads.json points beyond the entries")
    nshard = npost = 0
    index_entries = {}
    for f in shard_files(args.web):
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
    check_terms(args.web, index_entries, fail)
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
