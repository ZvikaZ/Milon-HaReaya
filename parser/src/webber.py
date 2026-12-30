"""The web output: static files for the new site (docs/next-phase-web-apps.md, sections 3.1-3.4, 4.3-4.5).

build(pages) turns the parsed pages structure into files under webdata/ (wiped and recreated on every run; it holds
the full dictionary text, so it is gitignored):

    chunks/NNN.html     HTML fragments, one per letter of a section (a section without letters: one), split at
                        entry boundaries when a chunk is over LIMIT bytes
    toc.json            sections -> chunks, in book order (intros and approbations included); a section with
                        its own contents list has parts (sections[].parts: title, first chunk; chunks[].part)
    index/entries.json  one row per entry, in book order: [id, headword|null, chunk, section, snippet file]
    index/names.json    the parts' lists of names, each name with its entry's id (see "a section's parts")
    index/aliases.json  ids no longer live -> the live id each leads to, or null (F7: ids from the registry
                        web_ids.json, webids.py; toc.json's "ids" says whether this build's ids are recorded)
    search/             heads.json (headword index), <hex>.json (full-text shards by the first two letters of a
                        term), stop.json (stoplist), manifest.json (shard names), terms/<n>.json (the terms of n
                        letters, the most common first: "did you mean", #9) and terms/manifest.json (the lengths)
    snip/NNN.json       25 entries' text beginnings each (a search result's snippet)
    text/NNN.json       10 entries each: [text as printed after the headword, [[note number, note text], ...]]
                        (a search result's passage around its words, F8)
    pos/<hex>.json      word positions by term, the same shards as search/ (exact search ranks by how close the
                        words are; loaded only for it): {term: [[entry, first position, gaps...]]}
    report.txt          counts, sizes, the stoplist, unresolved circle references, warnings

Entries: the items between two new_line items of 2+ line breaks (what helpers.sectionize_in_pages calls a section),
and a heading ends an entry as well, and so does a real headword opening a line (split_page). Headings are structure, not entries. An entry's headword is the text of its
leading subject_* items; entries without one (intros, mottos, approbations) have headword null.

build() works on a deep copy: main.py runs --web before --pdf on the same data. qa/web_check.py checks the files
against debug.json (no text lost, every footnote, reference and chunk resolves).

The markup is semantic and short (see render_entry): behaviour comes from data-* attributes (data-fn, data-to).
The normalization of search terms (niqqud, bidi marks, punctuation, final letters, prefix letters) is the search
spike's (lab/search-spike): the client must normalize a query exactly as normalize() does.
"""
import collections
import copy
import csv
import datetime
import gzip
import hashlib
import html
import itertools
import json
import os
import re
import shutil
import urllib.parse

import dashes
import webids
import websources

OUT = "webdata"
LIMIT = 60000          # raw bytes of a chunk, beyond which it is split at an entry boundary
SNIP_ENTRIES = 25      # entries per snippet file
TEXT_ENTRIES = 10      # entries per text file (text/, F8: a search result's passage)
POS_GAP = 50           # word positions: the gap between an entry's fields (headword, text, footnotes, sources)
SNIP_CHARS = 120
STOP_COUNT = 40
FRONT_ID = "פתיחה"       # the front matter's entry ids: פתיחה/<section short name>/#n
FRONT_WEIGHT = 0.6     # its search postings count less than the dictionary's

# ---- normalization of search terms: the spike's (search.js normalizes a query the same way) ----------------------
PREF1 = "והבלמשכ"
PREF2 = ["וה", "וב", "ול", "ומ", "וש", "שה", "שב", "של", "מה", "בה", "לה", "כש", "וכ"]
PREFIXES = PREF2 + list(PREF1)
FINAL = {"ך": "כ", "ם": "מ", "ן": "נ", "ף": "פ", "ץ": "צ"}
SPACEY = {0x5BE, 0x5C0, 0x5C3, 0x5C6}
DROP = set('"\'׳״’‘“”⁦⁧⁨⁩‎‏')
MARKS = re.compile("[⁦-⁩]")     # bidi.py's LRI..PDI (U+2066-2069)

# very common function words: the stoplist is the STOP_COUNT of them most often found in the text
STOP_CANDIDATES = (
    "של את על אל כי לא הוא היא זה זו זאת גם עם אשר כל מה אם או אין יש בו לו לה בה הם הן אלא אבל כמו כך כן הזה הזאת "
    "אותו אותה אותם שם מן מי עוד רק אף כאשר בין אחר שלו שלה שהוא שהיא וגם אינו אינה הכל בכל מכל מאד עד אך אז הנה "
    "כמו כי לכן אלו אלה אנו אני אתה כדי כלל יותר ידי ידו להם להן בין בכל"
).split()

STOP_SET = set(STOP_CANDIDATES)
FOOT = ("footnote", "footnote_recurrence", "FootnoteReference")


def normalize(text):
    out = []
    for ch in text:
        c = ord(ch)
        if 0x5D0 <= c <= 0x5EA:
            out.append(FINAL.get(ch, ch))
        elif 0x591 <= c <= 0x5C7:
            out.append(" " if c in SPACEY else "")
        elif ch in DROP:
            continue
        elif ch.isalpha() and not ch.isdigit():
            out.append(ch.lower())
        else:
            out.append(" ")
    return "".join(out).split()


def variants(tok):
    res = []
    if len(tok) < 3:
        return res
    for p in PREFIXES:
        if tok.startswith(p) and len(tok) - len(p) >= 2:
            res.append(tok[len(p):])
    return list(dict.fromkeys(res))


def skeleton(tok):
    """The spelling skeleton: a term without its ו and י (full and defective spelling meet: תיקון, תקון)."""
    sk = tok.replace("ו", "").replace("י", "")
    return sk if sk != tok and len(sk) >= 2 else None


def strip_marks(text):
    return MARKS.sub("", text)


def idnorm(text):
    """A headword as an id: marks, points and quotes dropped, other characters (maqaf, space, punctuation) one
    hyphen, final letters kept."""
    out = []
    for ch in strip_marks(text):
        c = ord(ch)
        if 0x591 <= c <= 0x5C7 and c not in SPACEY:
            continue
        if ch in DROP:
            continue
        out.append(ch.lower() if ch.isalnum() else " ")
    return "-".join("".join(out).split())


def hex2(term):
    return "".join("%04x" % ord(c) for c in term[:2])


def esc(s):
    return html.escape(s, quote=False)


def attr(s):
    return html.escape(s, quote=True)


def entry_hash(eid):
    """The site's address of an entry (route.ts entryHash: encodeURIComponent, "/" kept)."""
    return "#/e/" + urllib.parse.quote(eid, safe="/-_.!~*'()")


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def gz(b):
    return len(gzip.compress(b, 6))


# ---- types ------------------------------------------------------------------------------------------------------
SIZES = (("_light", "t"), ("_small", "sm"), ("_tiny", "xs"))
ROLES = ("subject", "sub-subject", "lead_sub-subject", "definition", "bold_definition", "source")


NOBREAK_SOURCE = 22      # characters: a source this short is kept on one line (about half a phone's line)


def classify(typ):
    """type -> (role, fake, size class) or None. _light is Miriam (students' material), _small 9pt, _tiny 7-8pt. A
    type may carry two ("definition_tiny_light": the front matter's legend, Miriam at 8pt, "t xs")."""
    t = typ
    fake = t.startswith("fake_")
    if fake:
        t = t[5:]
    sizes = []
    found = True
    while found:
        found = False
        for suf, cls in SIZES:
            if t.endswith(suf):
                sizes.insert(0, cls)
                t, found = t[:-len(suf)], True
                break
    size = " ".join(sizes)
    if t.endswith("_normal"):
        t = t[:-7]
    if t == "unknown" and size == "t":      # unknown_light is printed as light text
        t = "definition"
    if t not in ROLES:
        return None
    return t, fake, size


# A letter's name opening a headword of section אותיות (אל"ף, וי"ו, "נו"ן", תּי"ו): what precedes the letter, the letter
# with its points, the rest. The section's other headwords (אותיות, תגים, אתוון זעירן: its introduction) aren't names.
LETTER_NAME = re.compile("([^א-ת]*)([א-ת][\u0591-\u05c7]*)(?=[א-ת]{0,3}[\"״][א-ת])(.*)", re.S)


def stam_head(text):
    """A letter's headword with its first letter in Stam, as the book prints it (texer's \\stamletter; the user,
    29/12/2026), escaped; None when the headword is no letter's name."""
    m = LETTER_NAME.match(text)
    return m and '%s<span class="stam l">%s</span>%s' % tuple(esc(x) for x in m.groups())


def wrap(role, fake, size):
    """The opening and closing tags of a typed item ("" when plain text is enough)."""
    def cls(*names):
        names = [n for n in names if n]
        return ' class="%s"' % " ".join(names) if names else ""

    if role == "subject":
        return ("<b%s>" % cls(None if fake else "hw", size)), "</b>"
    if role in ("sub-subject", "lead_sub-subject"):
        return ("<b%s>" % cls(None if fake else "ss", size)), "</b>"
    if role == "bold_definition":
        return "<b%s>" % cls(size), "</b>"
    if role == "source":
        return '<span%s>' % cls("src", size), "</span>"
    if size:       # definition
        return '<span class="%s">' % size, "</span>"
    return "", ""


def is_struct(typ):
    return "heading" in typ or typ == "section_title_secondary"


def has_content(items):
    return any(t != "new_line" and t not in FOOT and v.strip() for t, v in items)


def opens_entry(typ):
    """A real headword (subject_normal/_small/_light, not fake): at a line's start it opens an entry."""
    c = classify(typ)
    return c is not None and c[0] == "subject" and not c[1]


def split_page(items, dropped):
    """events: ("struct", type, text) and ("entry", items), in order. An entry ends at a blank line (a new_line of
    2+ breaks), at a heading, and before a real headword that opens a line: the book prints such a line as an entry
    of its own, though the DOCX has no blank line before it. Until Nov 2026 only blank lines counted, and about 700
    blocks held several entries: the glossary of the appendices (פרושי מילים) was one entry of 54 terms, and
    headwords inside a block ("מגמתם ותעודתם של ישראל" in the block of ישראל) were not headwords to search or to
    the circle references. A group without text (only line breaks, or only footnote marks) is no entry: it goes to
    `dropped`."""
    events, cur = [], []

    def flush():
        nonlocal cur
        if cur and has_content(cur):
            events.append(("entry", cur))
        elif any(t != "new_line" for t, _ in cur):
            dropped.append(cur)
        cur = []

    for t, v in items:
        if t == "new_line" and v.count("\n") > 1:
            flush()
        elif is_struct(t):
            flush()
            events.append(("struct", t, v))
        else:
            if opens_entry(t) and cur and cur[-1][0] == "new_line" and has_content(cur):
                cur.pop()                 # the line break between the two entries
                flush()
            cur.append((t, v))
    flush()
    return events


# ---- a section's parts ----------------------------------------------------------------------------------------------
# A section that opens with its own contents ("התוכן:", then an entry of lines "- <title>": the appendices, נספחות)
# is made of parts. Each title becomes a heading where the text names it (a heading already, or a line of its own
# inside an entry: the DOCX has three of the four as bold lines, one at the end of the entry before it), and the
# table of contents lists the parts (toc.json: sections[].parts). Until Nov 2026 the site showed the appendices as
# "פתח, א, ב": its letters are the two letters (מכתבים) of its last part (the user, 17/11/2026).
# - The contents list itself is a list of links to the parts (no entry: "התוכן" and its lines were two entries
#   that the search found).
# - A part that opens with a list of its entries' names ("שמות הערכים:", then lines of names without text: the
#   first part, מחקרים) has the list folded in the text and beside it, in the table of contents (the user,
#   17/11/2026: "worth putting it at the side"); each name links to its entry. No entries either.
# - A part's letters (the DOCX's letter headings) are named by the word of its title: "מכתב א" (LETTER_NAMES).
CONTENTS = "התוכן"
NAMES = "שמות הערכים"
LETTER_NAMES = (("מכתבים", "מכתב"),)     # a part whose title holds the plural: its letters, by the singular
PART_LINK = re.compile(r"@P(\d+)\.(\d+)@")   # a link to a part's chunk, written once the chunks are numbered
# A part's short name, where the site names an entry's place (a search result, the history; the section's short name
# otherwise), by words of its title; and whether the web makes its list of names from its headwords (the book has
# none for it). The user, 20/11/2026: a result of Rav Tau's glossary is "his", not just "נספחות"; and "create a toc
# (for web only) for all the words there".
PART_SHORT = (("מחקרים", "מחקרים והשוואות", False),
              ("כללים להבנה", "כללים בקריאה", False),
              ("הרב צבי ישראל טאו", "פרושי הרב טאו", True),
              ("מכתבים", "שני מכתבים", False))


def part_short(title):
    """(short name, make its names list) of a part by its title; (None, False) for a title PART_SHORT doesn't know."""
    t = pnorm(title)
    return next(((short, made) for words, short, made in PART_SHORT if pnorm(words) in t), (None, False))


def pnorm(text):
    return re.sub(r"\s+", " ", strip_marks(text).replace("״", '"').replace("׳", "'")).strip(" :")


def text_of(items):
    return "".join(v for t, v in items if t != "new_line" and t not in FOOT)


def lines_of(items):
    """An entry's lines: [(items, the new_line after them or None)]."""
    out, cur = [], []
    for t, v in items:
        if t == "new_line":
            out.append((cur, (t, v)))
            cur = []
        else:
            cur.append((t, v))
    out.append((cur, None))
    return out


def take_contents(events):
    """(the part titles of a section's own contents list on this page, the events with the list's two entries
    made one ("struct", "part_contents", None)), or (None, events)."""
    for i, (a, b) in enumerate(zip(events, events[1:])):
        if a[0] != "entry" or b[0] != "entry" or pnorm(text_of(a[1])) != CONTENTS:
            continue
        lines = [pnorm(text_of(li)) for li, _ in lines_of(b[1])]
        lines = [x for x in lines if x]
        if lines and all(x.startswith("-") for x in lines):
            return [pnorm(x.lstrip("-")) for x in lines], events[:i] + [("struct", "part_contents", None)] + events[i + 2:]
    return None, events


def names_line(items):
    """A line of a names list: (its text, 1 for a sub-topic: a line whose first letters are in the tiny size, else
    0; a quote mark before them may be in another size: "הזרחה", under זריחה)."""
    sized = [t for t, v in items if t not in FOOT and any(ch.isalpha() for ch in v)]
    return pnorm(text_of(items)), 1 if sized and sized[0].endswith("_tiny") else 0


def take_names(events):
    """The entries of a names list ("שמות הערכים:", then entries without a real headword) made one ("struct",
    "part_names", [(name, level)])."""
    out, i = [], 0
    while i < len(events):
        ev = events[i]
        first = next((li for li, _ in lines_of(ev[1]) if pnorm(text_of(li))), []) if ev[0] == "entry" else []
        if ev[0] != "entry" or pnorm(text_of(first)) != NAMES:
            out.append(ev)
            i += 1
            continue
        # (the list's heading opens the entry; its other lines, the Rav's legend of 23/12/2026 "גופן זה מציין ערך
        # מחודש במהדורה השביעית", stay as text before the list)
        rest = []
        seen = False
        for li, nl in lines_of(ev[1]):
            if not seen and pnorm(text_of(li)):
                seen = True
                continue
            if seen:
                rest += li + ([nl] if nl else [])
        if any(pnorm(text_of(li)) for li, _ in lines_of(rest)):
            out.append(("entry", rest))
        lines = []
        i += 1
        while i < len(events) and events[i][0] == "entry" and not any(opens_entry(t) for t, _ in events[i][1]):
            lines += [names_line(li) for li, _ in lines_of(events[i][1]) if pnorm(text_of(li))]
            i += 1
        out.append(("struct", "part_names", lines))
    return out


def letter_word(title):
    return next((one for many, one in LETTER_NAMES if many in title), None)


def split_parts(events, pending):
    """Make the lines naming a part (pending: title -> part number, consumed here) headings: ("struct",
    "part_heading", k). An entry holding such a line is cut there."""
    out = []
    # (a heading names its part by the title's words: a title Word sets over two paragraphs has no comma between them,
    # the contents' has one: parts.letters)
    import parts as parts_mod
    by_words = {parts_mod.letters(k): k for k in pending}
    for ev in events:
        if ev[0] == "struct" and ev[1].startswith("heading_sub-section") and (
                pnorm(ev[2]) in pending or by_words.get(parts_mod.letters(ev[2])) in pending):
            key = pnorm(ev[2]) if pnorm(ev[2]) in pending else by_words[parts_mod.letters(ev[2])]
            out.append(("struct", "part_heading", pending.pop(key)))
            continue
        if ev[0] != "entry" or not any(pnorm(text_of(li)) in pending for li, _ in lines_of(ev[1])):
            out.append(ev)
            continue
        cur = []
        for li, nl in lines_of(ev[1]):
            key = pnorm(text_of(li))
            if key in pending:
                while cur and cur[-1][0] == "new_line":
                    cur.pop()
                if has_content(cur):
                    out.append(("entry", cur))
                out.append(("struct", "part_heading", pending.pop(key)))
                cur = []
                continue
            cur.extend(li)
            if nl:
                cur.append(nl)
        if has_content(cur):
            out.append(("entry", cur))
    return out


def squash(text):
    return re.sub(r"\s+", " ", strip_marks(text)).strip()


def plain(s):
    """text as the Hebrew model reads it: bidi.py's marks and the circle off"""
    return strip_marks(s).replace("°", "")


def reading_key(para, s, e):
    """the key of a circle word's reading by the Hebrew model (nlp/xref_read.py, docs/plan-xref-nlp-build.md): its
    paragraph as printed and its span there. Keyed by the content: a changed paragraph has no reading (today's rules)
    rather than a wrong one."""
    return hashlib.sha256(("%s|%d:%d" % (para, s, e)).encode("utf-8")).hexdigest()


def load_readings(path):
    """{key: reading | reason} from nlp/xref_read.py's file, or None when there is none or it can't be read"""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)["readings"]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def load_fixes(path):
    """xref_fixes.csv: {(entry id, word): target id or None (no link), note}: links the user or the Rav corrected
    where the model's reading is wrong (docs/plan-xref-nlp-build.md). An entry id ending in "*" stands for the ids
    that start with it (a verse's id is the book's text, qa/text_guard.py)."""
    out = {}
    with open(path, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            out[(row["entry"], row["word"])] = None if row["target"] == "-" else row["target"]
    return out


class Builder:
    def __init__(self, pages, ids=None, readings=None, fixes=None):
        self.pages = pages
        # the Hebrew model's readings of the circle words (docs/plan-xref-nlp-build.md): a path or None. Only
        # main.py --web passes one, so fixtures and tests never depend on a developer's local file.
        self.readings_path = readings
        self.readings = load_readings(readings) if readings else None
        self.fixes = load_fixes(fixes) if fixes else {}
        self.fixes_used = set()
        self._reading = None
        self._note = None                    # (page index, note number) while note_html linkifies a note
        self._place_ptr = {}
        self.requests = []                   # [key, para, s, e, word] of every placed circle word, for nlp/xref_read.py
        self.reading_counts = collections.Counter()
        self.nlp_changed = []                # (entry id, word, target id today, target id with the reading)
        # the id registry (F7, webids.py): None, or dict(mode="seed"|"read"|"write", path=registry file,
        # live=the live site's index/entries.json for a seed)
        self.ids = ids
        self.ids_state = "none"      # toc.json's "ids": none / partial / registered (set after the registry is saved)
        self.ids_save = None         # the registry to save once the build has passed its checks
        self.ids_work = None         # the registry with this build recorded (aliases.json comes from it)
        self.ids_report = []
        self.built = datetime.datetime.now().isoformat(timespec="seconds")
        self.warn = []
        self.unmapped = collections.Counter()
        self.sections = []          # dict(name, short, kind, id)
        self.entries = []           # dict(idx, id, hw, sec, page, letter, items, ...)
        self.pagelist = []          # dict(idx, sec, letter, events)
        self.dropped_empty = 0
        self.xref = [0, 0]
        self.xrule = collections.Counter()   # resolved circle references by the rule that found them
        self.loose = []                      # (rule, entry id, word, target id) of those found by a loose rule
        self.unresolved = []
        self.footrefs = 0
        self.note_cache = {}
        self.defined_fn = set()
        self.chunks = []

    # ---- sections_info.csv -----------------------------------------------------------------------------------
    def section_info(self):
        def key(s):
            return s.replace('"', "").strip().replace(" ", "")

        info = {}
        try:
            with open("sections_info.csv", encoding="utf-8-sig", newline="") as f:
                for r in csv.reader(f):
                    if r and r[0] != "Section Long name":
                        info[key(r[0])] = (r[1].strip(), r[2].strip().lower() == "yes", r[3].strip().lower() == "yes")
        except FileNotFoundError:
            self.warn.append("sections_info.csv not found: section short names are the page names")
        return info, key

    # ---- pass 1: sections, entries, ids ------------------------------------------------------------------------
    def pass1(self):
        info, key = self.section_info()
        sec_by_name = {}
        hw_seen = collections.Counter()           # (section, id base) -> count
        headless_n = collections.Counter()        # (section, letter) -> count
        for pi, page in enumerate(self.pages):
            name = page["name"]
            if isinstance(name, str):
                front = bool(page.get("front"))     # the front matter (front.py): not in sections_info.csv
                if front:
                    short, moto, intro = page["short"], False, False
                else:
                    short, moto, intro = info.get(key(name), (name, False, False))
                if not short:
                    short = name
                sec = len(self.sections)
                self.sections.append(dict(name=name, short=short, chunks=[], parts=[], pending={}, at=None,
                                          kind="front" if front else "moto" if moto else "intro" if intro else "main"))
                sec_by_name[name] = sec
                letter = None
            else:
                sname, letter = name
                if sname not in sec_by_name:
                    raise ValueError("a letter page of no section: %r" % (name,))
                sec = sec_by_name[sname]
            s = self.sections[sec]
            short = s["short"]
            events = []
            group = []

            def flush_group():
                nonlocal group
                if group:
                    # rendered in pass 2 (header_html): a names list links to entries further on
                    events.append(("hdr", group, letter))
                    group = []

            dropped = []
            # the dash after a headword shows "-", as in print (dashes.py, the Rav's 2/12/2026)
            evs = split_page(dashes.headword_dashes(page["items"]), dropped)
            if not s["parts"]:
                titles, evs = take_contents(evs)
                if titles:
                    s["parts"] = [dict(t=t, lw=letter_word(t), short=part_short(t)[0], made=part_short(t)[1])
                                  for t in titles]
                    s["pending"] = {pnorm(t): k for k, t in enumerate(titles)}
            if s["pending"]:
                evs = split_parts(evs, s["pending"])
            if s["parts"]:
                evs = take_names(evs)
            for ev in evs:
                if ev[0] == "struct":
                    t, v = ev[1], ev[2]
                    if t == "part_heading":
                        s["at"] = v
                    elif t == "part_names":
                        k = s["at"] if s["at"] is not None else 0
                        s["parts"][k]["names"] = [[x, None, lvl] for x, lvl in v]
                        v = k
                    elif t == "heading_letter" and s["at"] is not None and s["parts"][s["at"]]["lw"]:
                        t, v = "part_letter", "%s %s" % (s["parts"][s["at"]]["lw"], v.strip())
                    group.append((t, v))
                    continue
                flush_group()
                items = ev[1]
                e = self.new_entry(items, sec, pi, letter)
                e["part"] = s["at"]
                e["front"] = self.sections[sec]["kind"] == "front"
                # the id in book order; with a registry (F7, webids.py) assign_ids() replaces it after the loop,
                # by (kind, base)
                if e["front"]:
                    headless_n[(sec, letter)] += 1
                    e["headless"] = True
                    e["kind"], e["base"] = "n", "%s/%s" % (FRONT_ID, re.sub(r"\s+", "-", short))
                    e["id"] = webids.make_id(e["base"], "n", headless_n[(sec, letter)])
                elif e["hw_text"] and idnorm(e["hw_text"]):
                    base = "%s/%s" % (short, idnorm(e["hw_text"]))
                    hw_seen[(sec, base)] += 1
                    e["kind"], e["base"] = "hw", base
                    e["id"] = webids.make_id(base, "hw", hw_seen[(sec, base)])
                else:
                    e["headless"] = True
                    headless_n[(sec, letter)] += 1
                    e["kind"], e["base"] = "n", "%s/%s" % (short, letter or "_")
                    e["id"] = webids.make_id(e["base"], "n", headless_n[(sec, letter)])
                e["idx"] = len(self.entries)
                self.entries.append(e)
                events.append(("entry", e))
            flush_group()
            self.dropped_empty += len(dropped)
            for d in dropped:
                self.warn.append("a group without text dropped in page %r: %r" % (name, d[:3]))
            self.pagelist.append(dict(idx=pi, sec=sec, letter=letter, events=events))
        for s in self.sections:
            if s["pending"]:
                self.warn.append("%s: parts of its contents not found in the text: %s" % (s["name"], list(s["pending"])))
        self.assign_ids()
        ids = [e["id"] for e in self.entries]
        self.collisions = [i for i, n in collections.Counter(ids).items() if n > 1]
        self.repeats = sum(1 for e in self.entries if "~" in e["id"])
        # headword -> entries, for the circle references
        self.hwmap = collections.defaultdict(list)
        self.hwskel = collections.defaultdict(list)     # the same by spelling skeleton (ו/י dropped from each word)
        for e in self.entries:
            e["key"] = None
            if e["hw_text"]:
                toks = normalize(e["hw_text"])
                k = " ".join(toks)
                if k:
                    e["key"] = k
                    self.hwmap[k].append(e["idx"])
                    self.hwskel[" ".join(skeleton(t) or t for t in toks)].append(e["idx"])
        self.general = next((i for i, s in enumerate(self.sections) if s["name"] == "ערכים כלליים"), -1)
        self.link_names()

    def link_names(self):
        """Each name of a part's names list -> the entry of its part it names: the headword whose words are the
        name's, else those of its longest beginning (the list adds to a name what the entry says after its
        headword: "אהבה ויראה - ..."). A name listed twice (עז והדר) goes to the next entry of
        that headword. A sub-topic (a line in the tiny size) goes where its name above goes. self.unnamed: those
        that go nowhere."""
        self.unnamed = []
        for si, s in enumerate(self.sections):
            for k, p in enumerate(s["parts"]):
                if p.get("made") and "names" not in p:
                    # a list the book has not: its headwords in book order (PART_SHORT), linked already
                    p["names"] = [[e["hw"], e["id"], 0] for e in self.entries
                                  if e["sec"] == si and e["part"] == k and e["hw"]]
                    continue
                if "names" not in p:
                    continue
                keys, used = collections.defaultdict(list), collections.Counter()
                for e in self.entries:
                    if e["sec"] == si and e["part"] == k and e["key"]:
                        keys[e["key"]].append(e["id"])
                last = None
                for row in p["names"]:
                    if row[2] and last:
                        row[1] = last
                        continue
                    toks = normalize(row[0])
                    key = next((" ".join(toks[:i]) for i in range(len(toks), 0, -1) if " ".join(toks[:i]) in keys), None)
                    if key:
                        ids = keys[key]
                        row[1] = ids[min(used[key], len(ids) - 1)]
                        used[key] += 1
                    else:
                        row[1] = None
                        self.unnamed.append("%s / %s" % (s["short"], row[0]))
                    last = row[1]

    def assign_ids(self):
        """F7 (docs/plan-stable-ids.md): with a registry, each entry's id from it (webids.assign); a seed keeps the
        book-order ids, and only when they equal the live site's. Without one, the book-order ids stand."""
        if not self.ids:
            return
        mode, path = self.ids["mode"], self.ids["path"]
        fps = []
        for e in self.entries:
            p = webids.prints(e["head"], e["body"], e["src"], e["fn"])
            p.update(kind=e["kind"], base=e["base"])
            fps.append(p)
        stamp = self.built
        if mode == "seed":
            with open(self.ids["live"], encoding="utf-8") as f:
                live = [row[0] for row in json.load(f)]
            mine = [e["id"] for e in self.entries]
            if live != mine:
                diff = [(i, a, b) for i, (a, b) in enumerate(itertools.zip_longest(live, mine)) if a != b]
                raise webids.IdsError("--seed-ids: this build's ids differ from the live site's at %d places, e.g. "
                                      "%s; the registry is not seeded" % (len(diff), diff[:5]))
            a = webids.Assignment()
            a.ids, a.how = mine, ["seed"] * len(mine)
            reg = webids.Registry(path)
            webids.record(reg, fps, a, stamp)
            self.ids_work = self.ids_save = reg
            self.ids_report.append("ids: seeded from the live site's %d ids" % len(mine))
            return
        reg = webids.Registry.load(path)
        if reg.stamp == stamp:      # two builds in one second: the stamp must tell them apart
            stamp = self.built = stamp + "+1"
        a = webids.assign(fps, reg, webids.section_renames())
        for e, id_ in zip(self.entries, a.ids):
            e["id"] = id_
        work = reg.copy()
        webids.record(work, fps, a, stamp)
        self.ids_work = work
        kept = a.kept / a.prev_live if a.prev_live else 1.0
        how = collections.Counter(a.how)
        gone = [o for o, t in sorted(a.retired.items()) if t is None]
        led = [(o, t) for o, t in sorted(a.retired.items()) if t is not None]
        R = self.ids_report
        R.append("ids (%s): of the previous build's %d, %.1f%% kept; exact %d, fuzzy %d, back %d, back-fuzzy %d, "
                 "fresh %d; retired %d (led to a new id %d, to nothing %d)" % (
                     mode, a.prev_live, 100 * kept, how["exact"], how["fuzzy"], how["back"], how["back-fuzzy"],
                     how["fresh"], len(a.retired), len(led), len(gone)))
        for o, old, new, r in a.fuzzy:
            R.append("  kept by a close match (%.2f): %s: %s | %s" % (r, o, old, new))
        for i, h in enumerate(a.how):
            if h in ("back", "back-fuzzy", "fresh"):
                R.append("  %s: %s" % (h, a.ids[i]))
        for o, t in led:
            R.append("  retired, leads to: %s -> %s" % (o, t))
        for o in gone:
            R.append("  retired, gone: %s" % o)
        if mode == "write" and kept >= webids.GUARD:
            self.ids_save = work
        elif mode == "write":
            R.append("WARNING: only %.1f%% of the previous build's ids kept (less than %d%%): a partial build? "
                     "%s not updated, toc.json says partial" % (100 * kept, 100 * webids.GUARD, path))

    def new_entry(self, items, sec, pi, letter):
        notes = self.pages[pi]["footnotes"]
        head, body, srcs, fns = [], [], [], []
        leading = True
        # A piece glues to the one before it in the same field, as printed; a space only where something was taken
        # out between them (a line break, a note mark, a piece of the other field). Until Nov 2026 the pieces were
        # joined with a space, and a word Word printed in two runs was two words to the search: "ה" + "אידיאה"
        # (האידיאה), "ולישר" + "י" (ולישרי), in 274 of the book's 7399 entries (lab/scripts/join_diff.py); the
        # positions of exact search counted them as two.
        last = None
        # F8 (docs/plan-result-text.md): the text as printed after the headword, body and sources in their order
        # (text/NNN.json, a search result's passage), and the entry's own notes with their marks' numbers. A piece
        # glues to the one before it as above; a line break or a note mark is a space.
        printed, note_list, glued = [], [], False
        for t, v in items:
            if t == "new_line" or t in FOOT:
                if t == "footnote":
                    note = notes.get(self.rel(v))
                    if note:
                        ntext = "".join(" " if c["style"] == "new_line" else c["text"] for c in note["content"])
                        fns.append(ntext)
                        note_list.append([v.strip(), squash(strip_marks(ntext))])
                last = None
                glued = False
                continue
            v = strip_marks(v)
            if leading and t.startswith("subject"):
                head.append(v)
                continue
            if v.strip():
                leading = False
            field = srcs if t.startswith("source") else body
            field.append(v if last is field else " " + v)
            last = field
            printed.append(v if glued else " " + v)
            glued = True
        hw_text = "".join(head).strip()
        text = re.sub(r"^[-–־\s]+", "", squash("".join(printed)))
        return dict(sec=sec, page=pi, letter=letter, items=items, hw_text=hw_text, headless=False,
                    head=hw_text, body="".join(body).strip(), src="".join(srcs).strip(), fn=" ".join(fns),
                    text=text, notes=note_list,
                    hw=re.sub(r"\s+", " ", hw_text).strip(" -:.,") or None)

    @staticmethod
    def rel(value):
        try:
            return int(value.strip())
        except ValueError:
            return -1

    def header_html(self, group, sec, letter):
        short = self.sections[sec]["short"]
        sid = re.sub(r"\s+", "-", short.replace('"', ""))
        out, top = [], False
        for t, v in group:
            if t == "heading_title":
                out.append('<h1 class="sec-t bk">%s</h1>' % esc(v)); top = True
            elif t == "heading_section":
                out.append('<h1 class="sec-t">%s</h1>' % esc(v)); top = True
            elif t == "section_title_secondary":
                out.append('<p class="sec-sub">%s</p>' % esc(v))
            elif t == "heading_sub-section":
                out.append('<h3 class="sub-sec">%s</h3>' % esc(v))
            elif t == "heading_sub-section-bigger":
                out.append('<h3 class="sub-sec big">%s</h3>' % esc(v))
            elif t == "heading_letter":
                out.append('<h2 class="let" id="%s">%s</h2>' % (attr("l-%s-%s" % (sid, letter or v.strip())), esc(v)))
            elif t == "part_heading":
                out.append('<h2 class="part" id="%s">%s</h2>' % (
                    attr("p-%s-%d" % (sid, v + 1)), esc(self.sections[sec]["parts"][v]["t"])))
            elif t == "part_contents":
                lis = "".join('<li><a href="#/c/@P%d.%d@">%s</a></li>' % (sec, k, esc(p["t"]))
                              for k, p in enumerate(self.sections[sec]["parts"]))
                out.append('<nav class="parts" aria-label="%s"><p class="pt">%s:</p><ul>%s</ul></nav>' % (
                    CONTENTS, CONTENTS, lis))
            elif t == "part_names":
                lis = "".join('<li%s>%s</li>' % (
                    ' class="sub"' if lvl else "", '<a href="%s">%s</a>' % (attr(entry_hash(i)), esc(x)) if i else esc(x))
                    for x, i, lvl in self.sections[sec]["parts"][v]["names"])
                out.append('<details class="names"><summary>%s</summary><ul>%s</ul></details>' % (NAMES, lis))
            elif t == "part_letter":
                out.append('<h3 class="part-let" id="%s">%s</h3>' % (attr("l-%s-%s" % (sid, letter or v)), esc(v)))
            else:
                self.unmapped[t] += 1
                out.append('<h3 class="u-%s">%s</h3>' % (attr(t), esc(v)))
        s = "".join(out)
        if top:
            s = '<section class="sec" data-sec="%s">%s</section>' % (attr(short), s)
        return s

    # ---- circle cross-references ----------------------------------------------------------------------------------
    def lookup(self, key, cur):
        lst = self.hwmap.get(key)
        if not lst:
            return None
        cands = [i for i in lst if i != cur["idx"]] or lst
        for pred in (lambda i: self.entries[i]["sec"] == cur["sec"], lambda i: self.entries[i]["sec"] == self.general):
            hit = [i for i in cands if pred(i)]
            if hit:
                return hit[0]
        return cands[0]

    def resolve(self, word, before, cur):
        """The entry a circle word names, and the rule that found it (None, None when none does): today's rules
        (resolve_today), then, only where they find nothing, those of #25 (resolve_more, docs/plan-xref-zero.md)."""
        r, rule = self.resolve_today(word, before, cur)
        if r is not None:
            return r, rule
        return self.resolve_more(word, before, cur)

    def resolve_today(self, word, before, cur):
        """The entry a circle word names, and the rule that found it (None, None when none does). The rules, from
        the safest: the phrase as written; with the word(s) before it (a headword of 2-3 words whose last word
        carries the circle); with a prefix letter off its first word or the article off a later one, or a word's
        inflection undone (טהרת, גבורתה, הגיונים, רוחניים, עולמית → טהרה, גבורה, הגיון, רוחני, עולמי); the same
        across ו/י spellings; last, the phrase shortened from its end (הרשעה־העולמית → רשעה)."""
        toks = normalize(word)
        if not toks:
            return None, None
        r = self.lookup(" ".join(toks), cur)
        if r is not None:
            return r, "exact"
        prev = normalize(before[-80:])
        for n in (3, 2):
            need = n - len(toks)
            if need > 0 and len(prev) >= need:
                r = self.lookup(" ".join(prev[-need:] + toks), cur)
                if r is not None:
                    return r, "context"
        # an abbreviation or a word in quotes (כנס"י, היצה"ר, ד') is taken as written: its letters aren't a prefix
        # and an ending
        frozen = set()
        for piece in re.split(r"[\s־]+", word):
            if self.QUOTES & set(piece):
                frozen.update(normalize(piece))
        keys = self.loose_keys(toks, frozen=frozen)
        for key, rule in keys:
            r = self.lookup(key, cur)
            if r is not None:
                return r, rule
        for key, rule in keys:
            for i in self.hwskel.get(" ".join(skeleton(t) or t for t in key.split()), ()):
                r = self.lookup(self.entries[i]["key"], cur)
                if r is not None:
                    return r, rule + "+spelling"
        for n in range(len(toks) - 1, 0, -1):
            for key, rule in self.loose_keys(toks[:n], exact=True, frozen=frozen):
                r = self.lookup(key, cur)
                if r is not None:
                    return r, "shortened" + ("" if rule == "exact" else "+" + rule)
        return None, None

    # inflection endings (normalized: final letters folded), longest first, each with what may stand in its place,
    # most likely first (מצותיה → מצות, מצוה before מצה; הפנימית → פנימי before פנים)
    _PL_F = ("ות", "וה", "ה")
    _POSS_F = ("ה", "ת")
    SUFFIXES = (
        ("ותיהמ", _PL_F), ("ותיהנ", _PL_F), ("ותיכמ", _PL_F), ("ותינו", _PL_F), ("ותיה", _PL_F), ("ותיו", _PL_F),
        ("ותי", _PL_F), ("ותמ", _PL_F), ("ותנ", _PL_F), ("ות", ("וה", "ה")),
        ("יימ", ("י",)), ("ימ", ("", "ה")),
        ("יהמ", ("", "ה")), ("יהנ", ("", "ה")), ("ינו", ("", "ה")), ("יה", ("", "ה")), ("יו", ("", "ה")),
        ("תנו", _POSS_F), ("תה", _POSS_F), ("תו", _POSS_F), ("תמ", _POSS_F), ("תנ", _POSS_F), ("תי", _POSS_F),
        ("תכ", _POSS_F),
        ("ית", ("י", "ה", "ות")), ("נו", ("",)), ("הו", ("",)),
        ("ת", ("ה",)), ("י", ("", "ה")),
        ("ו", ("",)), ("ה", ("",)), ("מ", ("",)), ("נ", ("",)), ("כ", ("",)),
    )
    QUOTES = set('"\'׳״')

    def lemmas(self, t):
        """forms a word may come from, by undoing one inflection ending. A form of 2 letters only from an ending of
        2 or more (אביהם → אב, but not שני → שן); a final י only off a stem of 3 letters or more. Until Nov 2026 a
        three-letter word ending in י became another word: "שני־היו"דין" (the two yods) linked to שנה (a year),
        חיי־אמת to חיה (a beast), פרי־השפתיים to פרה (a cow). A three-letter construct in ת keeps its ה (עצת → עצה)."""
        out = []
        for s, reps in self.SUFFIXES:
            if not t.endswith(s):
                continue
            stem = t[:-len(s)]
            if s == "י" and len(stem) < 3:
                continue
            for rep in reps:
                f = stem + rep
                if f != t and f not in out and len(f) >= (2 if len(s) >= 2 else 3):
                    out.append(f)
        return out

    # the cost of a form the model's reading speaks against: after every allowed form, never dropped (an allowed form
    # costs at most 3 a word)
    LATE = 100

    def loose_keys(self, toks, exact=False, frozen=()):
        """the phrase's other forms, ordered by how far each is from the text, with the rule's name: a prefix letter
        off the first word, the article off a later one, one inflection undone per word (none for a frozen word).

        The Hebrew model's reading of the circle word being resolved (self._reading, set by linkify; DictaBERT,
        docs/plan-xref-nlp.md and plan-xref-nlp-build.md) reorders the forms, never removes one (version 1 of the
        experiment dropped the forms against the model and lost 308 links, nearly all good: בירושלים, בטל־חיים, באמת,
        read by the model as one word or an adverb):
        - it reads no prefix on the first word: its prefix forms go after the inflected ones (שכלי: שכל before כלי);
        - it reads prefix X: the forms that take off X, or X and the article (ב+הגודל → גודל), cost 1, the other
          prefix forms and the word as written (only tried shortened) go last; but not for the article ה alone: a
          headword may hold it (הרשעה, qa/xref_cases.csv);
        - its lemma (ו/י folded) chooses among the forms its prefix reading allows, only where no form the rules
          reach without undoing an inflection is a headword (the experiment's version 1 took גבור for בגבורה, חכם
          for בחכמים, though גבורה and חכמים are headwords).
        With no reading the list is exactly the rules' own (qa/xref_nlp_test.py pins it)."""
        rd = self._reading
        pre = rd["prefix"] if rd else None
        forms = []
        for j, t in enumerate(toks):
            f = [(t, 0, None)]
            if t in frozen:
                forms.append(f)
                continue
            if j == 0:
                if pre and pre != "ה":
                    f = [(t, self.LATE, None)]
                for v in variants(t):
                    c = 1
                    if pre == "":
                        c = self.LATE
                    elif pre and t not in (pre + v, pre + "ה" + v):
                        c = self.LATE
                    f.append((v, c, "prefix"))
            elif t.startswith("ה") and len(t) >= 4:
                f.append((t[1:], 1, "article"))
            f += [(m, c + 2, "inflection") for (b, c, _) in list(f) for m in self.lemmas(b)]
            forms.append(f[:16])
        combos = []
        for combo in itertools.islice(itertools.product(*forms), 1500):
            cost = sum(c for _, c, _ in combo)
            # the phrase as written is "exact", tried before; with no reading it is the one combination of cost 0
            if not exact and all(x == t for (x, _, _), t in zip(combo, toks)):
                continue
            rules = sorted(set(r for _, _, r in combo if r))
            combos.append((cost, " ".join(x for x, _, _ in combo), "+".join(rules) or "exact"))
        combos.sort(key=lambda x: x[0])
        seen, out = set(), []
        for cost, key, rule in combos:
            if key not in seen:
                seen.add(key)
                out.append((key, rule, cost))
        lem = rd["lemmas"] if rd else None
        if lem and any(x is not None for x in lem[:len(toks)]):
            fold = lambda t: skeleton(t) or t   # noqa: E731

            def hits(key):
                kt = key.split()
                pairs = [(kt[j], lem[j]) for j in range(min(len(kt), len(lem))) if lem[j] is not None]
                return pairs and all(fold(a) == fold(b) for a, b in pairs) and key in self.hwmap
            surface = any(k in self.hwmap and "inflection" not in r and c < self.LATE for k, r, c in out)
            # only forms the model's own prefix reading allows: for שכלי it reads no prefix but gives the lemma כלי
            first = [x for x in out if hits(x[0]) and x[2] < self.LATE]
            if first and not surface:
                out = first + [x for x in out if x not in first]
        return [(k, r) for k, r, _ in out]

    # ---- #25: circle words today's rules don't link (docs/plan-xref-zero.md) -------------------------------------
    QUOTATION = '"״'          # a quotation's marks; a geresh (׳ ') marks an abbreviation (ד', ושד') and stays
    ABBREV_FILE = "abbreviations.csv"
    _abbrev = None

    def abbreviations(self):
        """abbreviations.csv: the book's general abbreviations (not sources': sources.csv), by the abbreviation's
        letters (normalized) -> its phrase"""
        if self._abbrev is None:
            self._abbrev = {}
            if os.path.exists(self.ABBREV_FILE):
                with open(self.ABBREV_FILE, encoding="utf-8") as f:
                    for row in csv.DictReader(f):
                        self._abbrev[" ".join(normalize(row["abbreviation"]))] = row["phrase"]
        return self._abbrev

    @staticmethod
    def is_abbrev(text):
        """a quote mark between two letters (יצה"ר, קב"ה): an abbreviation, not a quotation"""
        return re.search(r"[א-ת][\"'׳״][א-ת]", text) is not None

    @classmethod
    def edges(cls, word):
        """rule 1: a quotation's marks at the start or end of a word, or right after its prefix letters when it
        ends in one too (ה"כל", כ"טביעת־עין"), dropped; brackets inside a word dropped, their letters kept
        ((כ)חטיבה -> כחטיבה)"""
        w = re.sub(r"[()\[\]]", "", word)
        m = re.match("^([והבכלמש]{1,3})[%s](.+)[%s]$" % (cls.QUOTATION, cls.QUOTATION), w)
        if m:
            w = m.group(1) + m.group(2)
        return "".join(p if re.fullmatch(r"[\s־]+", p) else p.strip(cls.QUOTATION)
                       for p in re.split(r"([\s־]+)", w) if p)

    @staticmethod
    def quoted_ok(toks, forms):
        """rule 1: a quoted word's form: as written, the article or ה off, a prefix leaving 3 letters or more, or
        an inflection leaving 4 or more"""
        for t, f in zip(toks, forms):
            if f == t or (t.startswith("ה") and f == t[1:]):
                continue
            if t.endswith(f) and t[:len(t) - len(f)] in PREFIXES:
                if len(f) < 3:
                    return False
            elif len(f) < 4:
                return False
        return True

    @staticmethod
    def narrow_spelling(a, b):
        """rule 3: a and b differ only by ו/י inserted inside the shorter (not as the longer's first or last
        letter), at most 2, the shorter of 4 letters or more"""
        s, l = (a, b) if len(a) <= len(b) else (b, a)
        if len(s) < 4 or not 1 <= len(l) - len(s) <= 2:
            return False
        i = j = 0
        while i < len(l):
            if j < len(s) and l[i] == s[j]:
                i += 1
                j += 1
            elif l[i] in "וי" and 0 < i < len(l) - 1:
                i += 1
            else:
                return False
        return j == len(s)

    # rule 5: derivation endings the inflection rules lack, by sub-rule (the result keeps 3 letters or more)
    @staticmethod
    def derivations(t):
        out = []
        if t.endswith("יות") and len(t) >= 6:
            out += [("yut", t[:-3] + "י"), ("yut", t[:-3])]           # חומריות -> חומרי, חומר
        if t.endswith("תית") and len(t) >= 6:
            out.append(("tit", t[:-3] + "ה"))                          # נשמתית -> נשמה
        elif t.endswith("תי") and len(t) >= 5:
            out.append(("ti", t[:-2] + "ה"))
        if t.endswith("ית") and len(t) >= 5:
            out.append(("it", t[:-2]))                                 # גשמית -> גשם
        if t.endswith("א") and len(t) >= 4:
            out += [("aramaic-a", t[:-1] + "ה"), ("aramaic-a", t[:-1])]  # שכינתא, פלפולא
        if t.endswith("ה") and len(t) >= 4:
            out.append(("he-alef", t[:-1] + "א"))                      # הרמוניה -> הרמוניא
        if "אלק" in t:
            out.append(("elk", t.replace("אלק", "אלה")))               # האלקות -> האלהות
        return [(n, f) for n, f in out if f != t and len(f) >= 3]

    def lookup_general(self, key, cur):
        """rule 5's preference: the general entries, then the circle's own section, then the first"""
        lst = self.hwmap.get(key)
        if not lst:
            return None
        cands = [i for i in lst if i != cur["idx"]] or lst
        for pred in (lambda i: self.entries[i]["sec"] == self.general, lambda i: self.entries[i]["sec"] == cur["sec"]):
            hit = [i for i in cands if pred(i)]
            if hit:
                return hit[0]
        return cands[0]

    def lookup_among(self, ids, cur):
        """today's preference (own section, general, first) among the given entries"""
        cands = [i for i in ids if i != cur["idx"]] or list(ids)
        for pred in (lambda i: self.entries[i]["sec"] == cur["sec"], lambda i: self.entries[i]["sec"] == self.general):
            hit = [i for i in cands if pred(i)]
            if hit:
                return hit[0]
        return cands[0] if cands else None

    def resolve_more(self, word, before, cur):
        """#25's rules, in order: 1 a quotation's marks, 2 abbreviations, 3 spelling of the word as written, 4 the
        article a headword has, 5 derivation endings (docs/plan-xref-zero.md)"""
        w = self.edges(word)
        if not normalize(w):
            return None, None
        if w != word and not self.is_abbrev(w):                                   # 1
            toks = normalize(w)
            r = self.lookup(" ".join(toks), cur)
            if r is not None:
                return r, "edge"
            for key, rule in self.loose_keys(toks):
                if self.quoted_ok(toks, key.split()):
                    r = self.lookup(key, cur)
                    if r is not None:
                        return r, "edge+" + rule
            return None, None
        if self.is_abbrev(w):                                                     # 2
            k = " ".join(normalize(w))
            table = self.abbreviations()
            cands = [(k, "")] + [(v, "+prefix") for v in variants(k)]
            for cand, how in cands:
                if cand in table:
                    r, _ = self.resolve_today(table[cand], before, cur)
                    if r is not None:
                        return r, "abbrev" + how
            for cand, how in cands[1:]:
                ids = [i for i in self.hwmap.get(cand, ()) if self.is_abbrev(self.entries[i]["hw_text"])]
                if ids:
                    return self.lookup_among(ids, cur), "abbrev-prefix"
            return None, None
        toks = normalize(w)
        prev = normalize(before[-80:])
        # an Aramaic word (a final א) by rule 5's Aramaic step first: its spelling isn't Hebrew's (עקבא -> עקב, not
        # the name עקיבא by rule 3)
        if any(t.endswith("א") for t in toks):
            r, rule = self.derive(toks, prev, cur, only="aramaic-a")
            if r is not None:
                return r, rule
        for i in self.hwskel.get(" ".join(skeleton(t) or t for t in toks), ()):   # 3
            hk = self.entries[i]["key"].split()
            if len(hk) == len(toks) and all(a == b or (self.narrow_spelling(a, b) and not (
                    len(toks) == 1 and a.startswith("ה") and b.startswith("ה"))) for a, b in zip(toks, hk)):
                # (a one-word circle and a headword both opening with ה: the article on one side may be a root
                # letter on the other, האצילה ≠ האצלה; in a phrase both carry the article: פרי־השפתיים)
                r = self.lookup(self.entries[i]["key"], cur)
                if r is not None:
                    return r, "spelling"
        if len(toks) == 1:                                                        # 4
            r = self.lookup("ה" + toks[0], cur)
            if r is not None:
                return r, "add-article"
        return self.derive(toks, prev, cur)                                       # 5

    def derive(self, toks, prev, cur, only=None):
        """rule 5 on one word of the phrase: a derivation ending undone (then one inflection; never the spelling
        skeleton), the phrase tried first with the 1-2 words before it (ההויה האלקית -> ההויה האלהית), as today's
        context rule"""
        for j, t in enumerate(toks):
            bases = [t] + (variants(t) if j == 0 else []) + ([t[1:]] if j > 0 and t.startswith("ה") and len(t) >= 4 else [])
            for b0 in bases:
                for sub, f in self.derivations(b0):
                    if only and sub != only:
                        continue
                    for g in [f] + self.lemmas(f):
                        if len(g) < 3:
                            continue
                        key = toks[:j] + [g] + toks[j + 1:]
                        for n in (2, 1, 0):
                            if n and (j > 0 or len(prev) < n):
                                continue
                            r = self.lookup_general(" ".join(prev[len(prev) - n:] + key if n else key), cur)
                            if r is not None:
                                return r, "derivation:" + sub + ("+context" if n else "")
        return None, None

    CIRC = re.compile(r"[^\s°]+°")

    def circle_place(self, text, cur):
        """the paragraph holding this text, as printed (the open note's content or the entry's items, between line
        breaks, footnote marks left out, bidi marks and ° off), and where the text starts in it; (None, 0) when the
        text isn't found. Items are matched in order by a pointer per entry or note. The Hebrew model reads a circle
        word in this paragraph (docs/plan-xref-nlp-build.md; moved from nlp/xref_experiment.py's Recorder)."""
        if self._note is not None:
            pi, rel = self._note
            items = [(c["style"], c["text"]) for c in self.pages[pi]["footnotes"][rel]["content"]]
            key = ("n", pi, rel)
        else:
            items = cur["items"]
            key = ("e", cur["idx"])
        start = self._place_ptr.get(key, 0)
        for i in range(start, len(items)):
            t, v = items[i]
            if v == text and t != "new_line" and t not in FOOT:
                self._place_ptr[key] = i + 1
                break
        else:
            return None, 0
        lo = i
        while lo > 0 and items[lo - 1][0] != "new_line":
            lo -= 1
        hi = i
        while hi + 1 < len(items) and items[hi + 1][0] != "new_line":
            hi += 1
        para, off = [], 0
        for j in range(lo, hi + 1):
            t, v = items[j]
            if t in FOOT:
                continue
            if j == i:
                off = sum(len(x) for x in para)
            para.append(plain(v))
        return "".join(para), off

    def reading_for(self, para, off, text, start, word):
        """the model's reading of the circle word at text[start:] (None: none), and its request recorded"""
        if para is None:
            self.reading_counts["no paragraph"] += 1
            return None
        s = off + len(plain(text[:start]))
        e = s + len(plain(word))
        key = reading_key(para, s, e)
        self.requests.append([key, para, s, e, word])
        if self.readings is None:
            self.reading_counts["no readings file"] += 1
            return None
        v = self.readings.get(key)
        if v is None:
            self.reading_counts["missing key"] += 1
            return None
        if isinstance(v, dict):
            self.reading_counts["with"] += 1
            return v
        self.reading_counts[v] += 1          # unmapped / misaligned
        return None

    def linkify(self, text, cur):
        """escaped text, with every word that ends in ° a link to its entry (or a span when none is found)"""
        out, pos = [], 0
        para, off = self.circle_place(text, cur) if self.CIRC.search(text) else (None, 0)
        for m in self.CIRC.finditer(text):
            w = m.group(0)
            k = next((i for i, ch in enumerate(w) if ch.isalpha()), None)
            if k is None:
                continue
            start = m.start() + k
            word = w[k:-1]
            reading = self.reading_for(para, off, text, start, word)
            fix = (cur["id"], word)
            if fix not in self.fixes:
                # an entry given by its id's start and "*" (a verse's id is the book's text: qa/text_guard.py)
                fix = next((k for k in self.fixes if k[1] == word and k[0].endswith("*")
                            and cur["id"].startswith(k[0][:-1])), fix)
            if fix in self.fixes:
                self.fixes_used.add(fix)
                to = self.fixes[fix]
                r, rule = (None, None) if to is None else (self.entry_index(to), "fixed")
            else:
                self._reading = reading
                try:
                    r, rule = self.resolve(word, text[:start], cur)
                finally:
                    self._reading = None
                if reading is not None:
                    r0, _ = self.resolve(word, text[:start], cur)
                    if r0 != r:
                        self.nlp_changed.append((cur["id"], word, self.entries[r0]["id"] if r0 is not None else "-",
                                                 self.entries[r]["id"] if r is not None else "-"))
            out.append(esc(text[pos:start]))
            if r is None:
                self.xref[1] += 1
                self.unresolved.append((cur["id"], word))
                out.append('<span class="x0">%s°</span>' % esc(word))
            else:
                self.xref[0] += 1
                self.xrule[rule] += 1
                if rule not in ("exact", "context", "fixed"):
                    self.loose.append((rule, cur["id"], word, self.entries[r]["id"]))
                out.append('<a class="x" data-to="%s">%s°</a>' % (attr(self.entries[r]["id"]), esc(word)))
            pos = m.end()
        out.append(esc(text[pos:]))
        return "".join(out)

    # ---- pass 2: HTML -----------------------------------------------------------------------------------------------
    def note_html(self, pi, rel, cur):
        ck = (pi, rel)
        if ck in self.note_cache:
            return self.note_cache[ck]
        note = self.pages[pi]["footnotes"].get(rel)
        if note is None:
            self.warn.append("footnote %d of page %d (%r) not found" % (rel, pi, self.pages[pi]["name"]))
            self.note_cache[ck] = None
            return None
        paras, texts = [[]], [[]]
        outer, self._note = self._note, (pi, rel)
        try:
            h = self.note_paras(note, cur, paras, texts)
        finally:
            self._note = outer
        self.note_cache[ck] = h
        return h

    def note_paras(self, note, cur, paras, texts):
        """note_html's loop: the note's paragraphs as HTML (its circle words placed in the note: self._note)"""
        for c in note["content"]:
            if c["style"] == "new_line":
                paras.append([]); texts.append([])
                continue
            s = self.linkify(c["text"], cur)
            if c["style"].startswith("sub-subject"):
                s = "<b>%s</b>" % s if c["text"] else s
            elif c["style"] != "definition_small":
                self.unmapped["footnote:" + c["style"]] += 1
            paras[-1].append(s); texts[-1].append(c["text"])
        return "".join("<p>%s</p>" % "".join(p) for p, t in zip(paras, texts) if "".join(t).strip())

    def entry_index(self, id_):
        """the index of the entry with this id (xref_fixes.csv's targets); an unknown id fails the build"""
        if not hasattr(self, "_by_id"):
            self._by_id = {e["id"]: e["idx"] for e in self.entries}
        if id_ not in self._by_id:
            raise ValueError("xref_fixes.csv: no entry %r" % id_)
        return self._by_id[id_]

    def render_entry(self, e):
        """(article html, {footnote key: template inner html}); footnote keys are "<page>-<number>"."""
        pi = e["page"]
        notes = self.pages[pi]["footnotes"]
        paras = [[[], False]]               # [fragments, has text]
        tpl = {}

        def add(s, text=True):
            paras[-1][0].append(s)
            if text:
                paras[-1][1] = True

        def mark(cls, value, rel):
            """a footnote mark: whitespace stays outside the <sup>"""
            m = re.fullmatch(r"(\s*)(\d+)(\s*)", value)
            if not m or rel not in notes:
                return False
            body = self.note_html(pi, rel, e)
            if body is None:
                return False
            key = "%d-%d" % (pi, rel)
            tpl[key] = body
            add('%s<sup class="%s" data-fn="%s">%s</sup>%s' % (m.group(1), cls, key, m.group(2), m.group(3)))
            return True

        for t, v in e["items"]:
            if t == "new_line":
                paras.append([[], False])
            elif t == "centered_meuyan":
                paras.append([['<p class="dia-c">%s</p>' % esc(v)], "centered"])
                paras.append([[], False])
            elif t == "footnote":
                self.footrefs += 1
                rel = self.rel(v)
                if not mark("fn", v, rel):
                    self.warn.append("footnote mark %r of %s has no note" % (v, e["id"]))
                    add(esc(v), v.strip() != "")
            elif t in ("footnote_recurrence", "FootnoteReference"):
                if not mark("fnr", v, self.rel(v)):
                    add(esc(v), v.strip() != "")
            elif t == "s02Symbol":
                add('<span class="dia">%s</span>' % esc(v), v.strip() != "")
            elif t == "stam_letter":
                add('<span class="stam">%s</span>' % esc(v), v.strip() != "")
            else:
                c = classify(t)
                if c is None:
                    self.unmapped[t] += 1
                    add('<span class="u-%s">%s</span>' % (attr(t), esc(v)), v.strip() != "")
                    continue
                role, fake, size = c
                # a source with no letter or digit (a dash, a period, a quote mark, a space in a source's size,
                # between bold words: 38 in the book, 26 of them in the list of names opening מחקרים) is text: the
                # site draws a source as a tag, and until Nov 2026 they showed as grey tags holding a dash or nothing
                # (the user, 17/11). The book prints them at their size either way.
                if role == "source" and not any(ch.isalnum() for ch in v):
                    role = "definition"
                o, cl = wrap(role, fake, size)
                # a short source stays on one line (class nb): drawn as a tag, one broken over two lines ("[ר"מ" /
                # "קיז]") looked like two tags (the site's screenshots, 17/11/2026). A long one may still break, or
                # it would stick out of a phone's line.
                if role == "source" and len(v.strip()) <= NOBREAK_SOURCE:
                    o = o.replace('class="src', 'class="src nb', 1)
                if role == "subject" and not fake:
                    s = self.sections[e["sec"]]["short"] == "אותיות" and stam_head(v) or esc(v)
                else:
                    s = self.linkify(v, e)
                add(o + s + cl, v.strip() != "")
        out = []
        for frags, has in paras:
            if has == "centered":
                out.append(frags[0])
            elif has:
                out.append("<p>%s</p>" % "".join(frags))
        return '<article class="e" id="%s">%s</article>' % (attr(e["id"]), "".join(out)), tpl

    def new_chunk(self, sec, letter, part=None):
        # part: the section's part the chunk is in; opens: the parts whose heading it holds
        return dict(sec=sec, letter=letter, parts=[], entries=[], size=0, tpl={}, part=part, opens=[])

    def flush(self, ch):
        n = len(self.chunks)
        used = []
        for _, _, keys in ch["entries"]:
            for k in keys:
                if k not in used:
                    used.append(k)
        rename = {}
        for k in used:
            if k in self.defined_fn:
                rename[k] = "%s.%d" % (k, n)       # the same note again in another chunk: keep DOM ids unique
            else:
                self.defined_fn.add(k)
                rename[k] = k
        parts = []
        for p in ch["parts"]:
            if isinstance(p, tuple):               # an entry: (html, keys)
                s = p[0]
                for k in p[1]:
                    if rename[k] != k:
                        s = s.replace('data-fn="%s"' % k, 'data-fn="%s"' % rename[k])
                parts.append(s)
            else:
                parts.append(p)
        tpls = "".join('<template id="fn-%s">%s</template>' % (attr(rename[k]), ch["tpl"][k]) for k in used)
        name = "%03d.html" % n
        ents = [e for e, _, _ in ch["entries"]]
        for e in ents:
            e["chunk"] = n
        hws = [e["hw"] for e in ents if e["hw"]]
        info = dict(file="chunks/" + name, letter=ch["letter"], first=hws[0] if hws else None,
                    last=hws[-1] if hws else None, count=len(ents), e0=ents[0]["idx"] if ents else None)
        if ch["part"] is not None:
            info["part"] = ch["part"]
        s = self.sections[ch["sec"]]
        s["chunks"].append(info)
        for k in ch["opens"]:
            s["parts"][k]["n"] = n
        # written by write_chunks, once every part has its chunk (the contents' links)
        self.chunks.append(dict(name=name, html="".join(parts) + tpls, size=0, entries=len(ents), sec=ch["sec"]))

    def write_chunks(self):
        def link(m):
            return str(self.sections[int(m.group(1))]["parts"][int(m.group(2))]["n"])
        for c in self.chunks:
            data = PART_LINK.sub(link, c.pop("html")).encode("utf-8")
            c["size"] = len(data)
            with open(os.path.join(OUT, "chunks", c["name"]), "wb") as f:
                f.write(data)

    def pass2(self):
        cur = None
        at = {}         # section -> the part its chunks are in so far
        for pg in self.pagelist:
            if cur is not None and (cur["entries"] or cur["sec"] != pg["sec"]):
                self.flush(cur)
                cur = None
            if cur is None:
                cur = self.new_chunk(pg["sec"], pg["letter"], at.get(pg["sec"]))
            else:
                cur["letter"] = pg["letter"]
            for ev in pg["events"]:
                if ev[0] == "hdr":
                    group, letter = ev[1], ev[2]
                    # a part starts a chunk: the table of contents goes to a chunk's start
                    opens = [v for t, v in group if t == "part_heading"]
                    if opens and cur["entries"]:
                        self.flush(cur)
                        cur = self.new_chunk(pg["sec"], pg["letter"])
                    if opens:
                        cur["opens"] += opens
                        cur["part"] = at[pg["sec"]] = opens[-1]
                    h = self.header_html(group, pg["sec"], letter)
                    cur["parts"].append(h)
                    cur["size"] += len(h.encode("utf-8"))
                    continue
                e = ev[1]
                h, tpl = self.render_entry(e)
                size = len(h.encode("utf-8")) + sum(len(x.encode("utf-8")) + 40 for x in tpl.values())
                if cur["entries"] and cur["size"] + size > LIMIT:
                    self.flush(cur)
                    cur = self.new_chunk(pg["sec"], pg["letter"], at.get(pg["sec"]))
                cur["parts"].append((h, list(tpl)))
                cur["entries"].append((e, h, list(tpl)))
                cur["tpl"].update(tpl)
                cur["size"] += size
        if cur is not None:
            self.flush(cur)

    # ---- search ---------------------------------------------------------------------------------------------------
    def snippet(self, e):
        s = squash(e["body"])
        s = re.sub(r"^[-–־\s]+", "", s)
        if len(s) > SNIP_CHARS:
            cut = s.rfind(" ", int(SNIP_CHARS * 0.7), SNIP_CHARS)
            s = s[:cut if cut > 0 else SNIP_CHARS].rstrip(" ,.;:-") + "…"
        return s

    def search(self):
        E = self.entries
        fields = []     # per entry: [(field, tokens)]
        df = collections.Counter()
        for e in E:
            fs = []
            for fc, text in ((0, e["head"]), (1, e["body"]), (2, e["fn"]), (3, e["src"])):
                fs.append((fc, normalize(text)))
            fields.append(fs)
            seen = set()
            for fc, toks in fs[1:]:
                seen.update(toks)
            for t in seen:
                if t in STOP_SET:
                    df[t] += 1
        self.stop = [t for t, _ in sorted(((t, n) for t, n in df.items()), key=lambda x: (-x[1], x[0]))[:STOP_COUNT]]
        self.stop_df = {t: df[t] for t in self.stop}
        stop = set(self.stop)

        index = collections.defaultdict(dict)
        # word positions, for exact search (the user, 17/11/2026: "לשם רמחל", the closer the two words the better):
        # term -> entry -> the positions of the words it stands for (the word as written, or behind a prefix
        # letter: the same words as its postings). An entry's words are numbered in its fields' order (headword,
        # text, footnotes, sources), stop words counted, POS_GAP between fields.
        pos = collections.defaultdict(lambda: collections.defaultdict(list))

        def add(term, key, w):
            d = index[term]
            if d.get(key, 0) < w:
                d[key] = w

        for e, fs in zip(E, fields):
            p = 0
            for fc, toks in fs:
                k = (e["idx"], fc)
                f = FRONT_WEIGHT if e["front"] else 1
                for tok in toks:
                    p += 1
                    if len(tok) < 2 or (fc and tok in stop):
                        continue
                    add(tok, k, f)
                    pos[tok][e["idx"]].append(p)
                    for v in variants(tok):
                        if not (fc and v in stop):
                            add(v, k, 0.5 * f)
                            pos[v][e["idx"]].append(p)
                        # the spelling behind a prefix letter too: הרושם under ~רשמ, so "רשם" finds it (until Nov
                        # 2026 only the word as written had its skeleton, ~הרשמ: "רשם" missed 28 of the 72 entries
                        # of רושם, site/test/search.test.ts)
                        skv = skeleton(v)
                        if skv:
                            add("~" + skv, k, 0.2 * f)
                    sk = skeleton(tok)
                    if sk:
                        add("~" + sk, k, 0.4 * f)
                p += POS_GAP
        shards = collections.defaultdict(dict)
        for term in sorted(index):
            shards[hex2(term.lstrip("~"))][term] = [[i, f, w] for (i, f), w in sorted(index[term].items())]
        self.nterms = len(index)
        self.nskel = sum(1 for t in index if t[0] == "~")
        # pos/<shard>.json: {term: [[entry, first position, the gaps to the next ones...], ...]} (gaps: smaller files)
        pshards = collections.defaultdict(dict)
        for term in sorted(pos):
            rows = []
            for i, ps in sorted(pos[term].items()):
                ps = sorted(set(ps))
                rows.append([i, ps[0]] + [b - a for a, b in zip(ps, ps[1:])])
            pshards[hex2(term)][term] = rows

        heads = {}
        for e in E:
            toks = normalize(e["head"])
            if not toks:
                continue
            disp = e["hw"] or " ".join(toks)
            heads[(" ".join(toks), e["idx"])] = [" ".join(toks), disp, e["idx"], 0]
            for v in variants(toks[0]):
                k2 = " ".join([v] + toks[1:])
                heads.setdefault((k2, e["idx"]), [k2, disp, e["idx"], 1])
        heads_list = sorted(heads.values(), key=lambda r: (r[0], r[3], r[2]))
        self.nheadkeys = len(set(r[0] for r in heads_list if r[3] == 0))

        os.makedirs(os.path.join(OUT, "search"))
        with open(os.path.join(OUT, "search", "heads.json"), "wb") as f:
            f.write(dump(heads_list))
        for code, d in shards.items():
            with open(os.path.join(OUT, "search", code + ".json"), "wb") as f:
                f.write(dump(d))
        with open(os.path.join(OUT, "search", "manifest.json"), "wb") as f:
            f.write(dump(sorted(shards)))
        with open(os.path.join(OUT, "search", "stop.json"), "wb") as f:
            f.write(dump(self.stop))
        self.nshards = len(shards)
        # search/terms/<n>.json: the terms of n letters, for "did you mean" (#9, docs/plan-typos.md) when a search
        # finds nothing: the shards' terms (as written, and behind a prefix letter; no skeletons) that hold a Hebrew
        # letter, the most entries first, so the order is the ranking. The site fetches the lengths beside the word's.
        by_len = collections.defaultdict(list)
        for term, d in index.items():
            if term[0] != "~" and re.search("[א-ת]", term):
                by_len[len(term)].append((-len(set(i for i, _ in d)), term))
        os.makedirs(os.path.join(OUT, "search", "terms"))
        for n, ts in by_len.items():
            with open(os.path.join(OUT, "search", "terms", "%d.json" % n), "wb") as f:
                f.write(dump([t for _, t in sorted(ts)]))
        with open(os.path.join(OUT, "search", "terms", "manifest.json"), "wb") as f:
            f.write(dump(sorted(by_len)))
        self.nterm_lists = sum(len(ts) for ts in by_len.values())
        # one for every shard of search/ (manifest.json), an empty one where its terms are all skeletons: the site
        # fetches pos/<code> only for a code the manifest lists, and finds it
        os.makedirs(os.path.join(OUT, "pos"))
        for code in shards:
            with open(os.path.join(OUT, "pos", code + ".json"), "wb") as f:
                f.write(dump(pshards.get(code, {})))

        os.makedirs(os.path.join(OUT, "snip"))
        for n in range((len(E) + SNIP_ENTRIES - 1) // SNIP_ENTRIES):
            with open(os.path.join(OUT, "snip", "%03d.json" % n), "wb") as f:
                f.write(dump([self.snippet(e) for e in E[n * SNIP_ENTRIES:(n + 1) * SNIP_ENTRIES]]))
        # text/NNN.json (F8, docs/plan-result-text.md): per entry [text as printed after the headword, [[note's
        # number, note's text], ...]], TEXT_ENTRIES a file; the site fetches only its visible results' files
        os.makedirs(os.path.join(OUT, "text"))
        for n in range((len(E) + TEXT_ENTRIES - 1) // TEXT_ENTRIES):
            with open(os.path.join(OUT, "text", "%03d.json" % n), "wb") as f:
                f.write(dump([[e["text"], e["notes"]] for e in E[n * TEXT_ENTRIES:(n + 1) * TEXT_ENTRIES]]))

    # ---- files ------------------------------------------------------------------------------------------------------
    def write_toc(self):
        def section(i, s):
            d = dict(sec=i, title=s["name"], short=s["short"], kind=s["kind"], chunks=s["chunks"])
            if s["parts"]:
                # each part: its title, its first chunk, the word for its letters, its short name, how many names
                # it lists
                d["parts"] = [dict(t=p["t"], n=p.get("n"), **({"lw": p["lw"]} if p["lw"] else {}),
                                   **({"short": p["short"]} if p.get("short") else {}),
                                   **({"names": len(p["names"])} if "names" in p else {})) for p in s["parts"]]
            return d
        toc = dict(built=self.built, ids=self.ids_state, sections=[section(i, s) for i, s in enumerate(self.sections)])
        with open(os.path.join(OUT, "toc.json"), "wb") as f:
            f.write(dump(toc))

    def write_index(self):
        os.makedirs(os.path.join(OUT, "index"))
        rows = [[e["id"], e["hw"], e["chunk"], e["sec"], e["idx"] // SNIP_ENTRIES] for e in self.entries]
        with open(os.path.join(OUT, "index", "entries.json"), "wb") as f:
            f.write(dump(rows))
        # ids: "partial" until the registry is saved (build() then rewrites it "registered"), "none" without one
        self.ids_state = "partial" if self.ids else "none"
        self.write_toc()
        # the ids retired in this or an earlier build: the live id each leads to, or null (F7)
        als = webids.aliases(self.ids_work, [e["id"] for e in self.entries]) if self.ids_work else {}
        with open(os.path.join(OUT, "index", "aliases.json"), "wb") as f:
            f.write(dump(als))
        # the parts' names lists (the table of contents loads it when a part with names is shown):
        # {"<section>.<part>": [[name, entry id or null, 1 for a sub-topic else 0]]}
        names = {"%d.%d" % (i, k): p["names"] for i, s in enumerate(self.sections)
                 for k, p in enumerate(s["parts"]) if "names" in p}
        with open(os.path.join(OUT, "index", "names.json"), "wb") as f:
            f.write(dump(names))
        # the abbreviation lists, for the source cards (S1, websources.py); none in a book without front matter
        lists = []
        for short, group in websources.LISTS:
            lines = []
            for e in self.entries:
                if e["front"] and self.sections[e["sec"]]["short"] == short:
                    parts = [(t, v) for t, v in e["items"] if t not in FOOT and t != "new_line" and v.strip()]
                    lines.append((e["id"], "".join(v for _, v in parts),
                                  bool(parts) and all(t.startswith("bold") for t, _ in parts)))
            if lines:
                lists.append((group, lines))
        self.sources = websources.parse_lists(lists) if lists else None
        if self.sources:
            with open(os.path.join(OUT, "index", "sources.json"), "wb") as f:
                f.write(dump(self.sources))

    def sizes(self):
        groups = {}
        for g in ("chunks", "index", "search", "search/terms", "snip", "text", "pos", "toc.json"):
            path = os.path.join(OUT, g)
            files = [path] if os.path.isfile(path) else [os.path.join(path, n) for n in sorted(os.listdir(path))
                                                         if os.path.isfile(os.path.join(path, n))]
            raw = zipd = 0
            for fn in files:
                b = open(fn, "rb").read()
                raw += len(b)
                zipd += gz(b)
            groups[g] = (len(files), raw, zipd)
        return groups

    def report(self, groups):
        E = self.entries
        headless = sum(1 for e in E if e["headless"])
        nohw = sum(1 for e in E if not e["hw"])
        tmpl = len(self.defined_fn)
        L = []
        L.append("webdata report, %s" % datetime.datetime.now().isoformat(timespec="seconds"))
        L.append("sections %d, chunks %d (largest %d bytes), entries %d (headless %d, no headword text %d)" % (
            len(self.sections), len(self.chunks), max(c["size"] for c in self.chunks), len(E), headless, nohw))
        L.append("empty groups dropped: %d" % self.dropped_empty)
        L.append("footnote marks %d, footnote templates %d (distinct notes)" % (self.footrefs, tmpl))
        L.append("circle references: resolved %d, unresolved %d" % tuple(self.xref))
        L.append("id collisions: %d %s; repeated headwords (~n): %d" % (len(self.collisions), self.collisions[:5],
                                                                          self.repeats))
        L += self.ids_report or ["ids: book order, no registry"]
        L.append("unmapped types: %s" % (dict(self.unmapped) or "none"))
        L.append("search: %d terms (%d spelling skeletons), %d shards, %d headword keys" % (
            self.nterms, self.nskel, self.nshards, self.nheadkeys))
        L.append("sizes (files, raw bytes, gzip bytes, each file gzipped alone):")
        for g, (n, raw, z) in groups.items():
            L.append("  %-10s %5d files %10d raw %10d gzip" % (g, n, raw, z))
        L.append("  total raw %d, gzip %d" % (sum(v[1] for v in groups.values()), sum(v[2] for v in groups.values())))
        L.append("stoplist (%d, documents with the word): %s" % (
            len(self.stop), " ".join("%s:%d" % (t, self.stop_df[t]) for t in self.stop)))
        L.append("sections: " + "; ".join("%d %s [%s] %s" % (i, s["short"], s["kind"], len(s["chunks"]))
                                         for i, s in enumerate(self.sections)))
        for s in self.sections:
            for k, p in enumerate(s["parts"]):
                L.append("part %s %d: %s (chunk %s)%s" % (s["short"], k + 1, p["t"], p.get("n"), (
                    ", names %d, linked %d" % (len(p["names"]), sum(1 for r in p["names"] if r[1]))
                    if "names" in p else "")))
        L.append("names that name no entry (%d): %s" % (len(self.unnamed), "; ".join(self.unnamed)))
        if self.warn:
            L.append("warnings (%d):" % len(self.warn))
            L += ["  " + w for w in self.warn[:200]]
        rc = self.reading_counts
        # one line, read by qa/web_check.py's guard (docs/plan-xref-nlp-build.md): keep its shape
        L.append("xref readings: with %d, missing key %d, no readings file %d, unmapped %d, misaligned %d, "
                 "no paragraph %d" % (rc["with"], rc["missing key"], 1 if self.readings_path and self.readings is None
                                      else 0, rc["unmapped"], rc["misaligned"], rc["no paragraph"]))
        L.append("circle references the model's reading changed (%d), entry id: word: today -> with the model" %
                 len(self.nlp_changed))
        L += ["  %s: %s: %s -> %s" % u for u in self.nlp_changed]
        L.append("circle references fixed by xref_fixes.csv (%d)" % len(self.fixes_used))
        L.append("circle references by rule: %s" % ", ".join("%s %d" % kv for kv in self.xrule.most_common()))
        L.append("circle references found by a loose rule (%d), rule: entry id: word -> target id" % len(self.loose))
        L += ["  %s: %s: %s -> %s" % u for u in sorted(self.loose)]
        L.append("unresolved circle references (%d), entry id: word" % len(self.unresolved))
        L += ["  %s: %s" % u for u in self.unresolved]
        text = "\n".join(L) + "\n"
        with open(os.path.join(OUT, "report.txt"), "w", encoding="utf-8") as f:
            f.write(text)
        # (the console may not show Hebrew: the lists with Hebrew stay in the report)
        print("\n".join(x for x in L if not x.startswith(("sections: ", "stoplist")) and x.isascii()
                        and not x.startswith("unresolved")))
        print("(the stoplist, the sections and the unresolved references: %s)" % os.path.join(OUT, "report.txt"))


def build(pages, ids=None, readings=None, fixes=None):
    """Write webdata/ from the parsed pages. Does not change `pages`.

    readings, fixes: paths of the Hebrew model's readings of the circle words (nlp/xref_read.py) and of
    xref_fixes.csv, or None: only main.py --web passes them (docs/plan-xref-nlp-build.md).

    ids: None (ids in book order, toc.json says "none"), or the registry's use (F7, docs/plan-stable-ids.md):
    dict(mode="seed"|"read"|"write" from webids.mode, path=the registry file, live=the live site's
    index/entries.json for a seed). toc.json says "partial" until the whole build has passed its checks and the
    registry is saved; only then "registered", which the site's deploy build requires (vite.config.ts)."""
    b = Builder(copy.deepcopy(pages), ids, readings=readings, fixes=fixes)
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(os.path.join(OUT, "chunks"))
    b.pass1()
    b.pass2()
    b.write_chunks()
    b.write_index()
    b.search()
    b.report(b.sizes())
    if b.collisions:
        raise AssertionError("duplicate entry ids: %s" % b.collisions[:10])
    if b.unmapped:
        print("WARNING: unmapped types:", dict(b.unmapped))
    if b.ids_save is not None:
        b.ids_save.save()
        b.ids_state = "registered"
        b.write_toc()
    print("ids: toc.json says %s" % b.ids_state)
    return b
