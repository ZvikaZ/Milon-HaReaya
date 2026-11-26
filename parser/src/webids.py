"""Stable entry ids for the site (F7, docs/plan-stable-ids.md).

Until Nov 2026 an entry's id was numbered in book order among the entries of its headword (`אהבה~3`), so an entry
added before it moved it, and a shared link, a saved entry or a tab opened another entry. Here the ids come from a
registry of every id ever issued (`web_ids.json`, gitignored: it holds headwords and text), matched by fingerprint:

- an entry keeps its id while it is recognizably the same entry: the same text (`full`), else (6 words or more on
  both sides) a close one (a word list ratio of 0.75);
- an id is never given to another entry: a new entry gets the base, if never issued, or one more than the highest
  number ever issued for it;
- an id whose entry is gone is retired; it leads to a new id only when that entry's text is the same, under another
  headword or section, and no other entry has that text. Otherwise to nothing (`aliases.json`: null), never a guess.

The ids live in the previous build are matched first, then the retired ones (an entry that comes back gets its old
id back). Everything iterates in sorted order: the same input gives the same ids on any machine and run.
"""
import difflib
import hashlib
import json
import os
import re
import shutil

FUZZY_MIN_WORDS = 6      # a shorter entry ("X ע' במדור תורה") matches exactly or not at all
FUZZY_RATIO = 0.75
BW_WORDS = 60            # the words kept for the fuzzy match: the start of the body and sources
GUARD = 0.9              # the share of the previous build's ids to match before the registry is written
FINAL = str.maketrans("ךםןףץ", "כמנפצ")
POINTS = re.compile("[֑-ׇ]")
QUOTES = re.compile("[\"'׳״“”‘’]")
MARKS = re.compile("[⁦-⁩]")


def words(text):
    """The text's words for a fingerprint: points, quote marks and bidi marks out, final letters folded, other
    punctuation a space; letters and digits stay. The maqaf goes with the points (U+05BE), so "כל־הארץ" is one word:
    unlike webber.normalize, but the same on both sides of a match, which is all a fingerprint needs."""
    t = MARKS.sub("", POINTS.sub("", text or "")).translate(FINAL)
    t = QUOTES.sub("", t)
    return re.sub(r"[^\w\s]|_", " ", t).split()


def _sha(parts):
    return hashlib.sha1("\x1f".join(" ".join(p) for p in parts).encode("utf-8")).hexdigest()[:20]


def prints(head, body, src, fn):
    """full: the whole entry; bodyhash: without its headword; bw: the start of its body and sources; bn: the
    number of words without the headword (a body of fewer than FUZZY_MIN_WORDS is no proof of identity)"""
    h, b, s, f = words(head), words(body), words(src), words(fn)
    return dict(full=_sha([h, b, s, f]), bodyhash=_sha([b, s, f]), bw=(b + s)[:BW_WORDS], bn=len(b) + len(s) + len(f))


def make_id(base, kind, k):
    """kind "hw": base, base~2, base~3...; kind "n" (headless, front matter): base/#1, base/#2..."""
    if kind == "hw":
        return base if k == 1 else "%s~%d" % (base, k)
    return "%s/#%d" % (base, k)


def number_of(id_, base, kind):
    if kind == "hw":
        if id_ == base:
            return 1
        m = re.match(re.escape(base) + r"~(\d+)$", id_)
    else:
        m = re.match(re.escape(base) + r"/#(\d+)$", id_)
    return int(m.group(1)) if m else 0


class Registry:
    """web_ids.json: {"stamp": the last build written, "ids": {id: row}}; a row: base, kind, full, bodyhash, bw,
    bn, pos (its entry's place in that build), last (the stamp of the last build it was live in), alias (retired:
    the live id it leads to, or null)."""

    def __init__(self, path, data=None):
        self.path = path
        data = data or {"stamp": None, "ids": {}}
        self.stamp = data["stamp"]
        self.rows = data["ids"]

    def copy(self):
        """for a build that may not be written: the matching records into the copy (its aliases.json comes from
        it), the file keeps the original"""
        return Registry(self.path, json.loads(json.dumps({"stamp": self.stamp, "ids": self.rows})))

    @classmethod
    def load(cls, path):
        if not os.path.exists(path):
            return None
        with open(path, encoding="utf-8") as f:
            return cls(path, json.load(f))

    def live(self, id_):
        return self.stamp is not None and self.rows[id_]["last"] == self.stamp

    def prev_path(self):
        return os.path.splitext(self.path)[0] + ".prev.json"

    def save(self):
        """atomically: the previous file copied to .prev first, then the new one put in its place in one step, so
        the file is never missing"""
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="\n") as f:
            json.dump({"stamp": self.stamp, "ids": {k: self.rows[k] for k in sorted(self.rows)}}, f,
                      ensure_ascii=False, separators=(",", ":"))
        if os.path.exists(self.path):
            shutil.copyfile(self.path, self.prev_path())
        os.replace(tmp, self.path)


class IdsError(Exception):
    pass


def mode(registry_exists, prev_exists, seed, percent, default_file):
    """What a main.py --web run does with the registry (docs/plan-stable-ids.md, section 4):
    "none": no registry, ids in book order (another --file: the spec); "seed": create it from this build, which
    must equal the live site's ids; "read": match against it, write nothing (a slice: toc says partial); "write":
    match and, when GUARD of the previous build's ids are kept, write it (toc: registered, else partial).
    Raises IdsError where a run could harm the registry."""
    if not default_file:
        if seed:
            raise IdsError("--seed-ids seeds from the whole book: not with --file")
        return "none"
    if seed:
        if registry_exists or prev_exists:
            raise IdsError("--seed-ids: a registry is already there (web_ids.json or its .prev). Seeding again "
                           "would number the ids in book order again, the bug the registry exists to prevent")
        if percent != 100:
            raise IdsError("--seed-ids seeds from the whole book: not with --percent")
        return "seed"
    if not registry_exists:
        raise IdsError("no web_ids.json: seed it with --seed-ids <the live site's index/entries.json>")
    return "write" if percent == 100 else "read"


def section_renames(path="section_renames.csv"):
    """(old, new) section short names, from the CSV (columns old, new, date); none without it"""
    import csv
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8-sig", newline="") as f:
        return [(r["old"], r["new"]) for r in csv.DictReader(f)]


def _ratio(a, b):
    m = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if m.real_quick_ratio() < FUZZY_RATIO or m.quick_ratio() < FUZZY_RATIO:
        return 0.0
    return m.ratio()


class Assignment:
    """The outcome of matching one build against the registry (nothing written yet)."""

    def __init__(self):
        self.ids = []          # per entry, its id
        self.how = []          # per entry: "exact", "fuzzy", "back", "back-fuzzy", "fresh"
        self.retired = {}      # id -> alias (a live id) or None, the ids this build retired
        self.prev_live = 0     # ids live in the previous build
        self.kept = 0          # of them, matched (or led to their entry's new id)
        self.fuzzy = []        # (id, its old first words, its new first words, ratio) for an eye check


def assign(entries, reg, renames=()):
    """entries: dicts with base, kind, full, bodyhash, bw, bn, in book order. Their ids by the registry `reg` (a
    Registry, maybe empty). Nothing is written. renames: (old, new) section short names (section_renames.csv): a
    retired id of the old section that its text leads nowhere leads to the same id in the new one, when that is
    live (the Rav renamed "מדרגות אישיות" on 26/11/2026: 27 of its 255 ids had a text too short or repeated).

    The work is per (kind, base): a headword "ד" and the headless entries under the letter ד of the same section
    share the base string ("שמות אלהיים/ד") but are numbered apart, as webber always did."""
    out = Assignment()
    n = len(entries)
    out.ids = [None] * n
    out.how = [None] * n
    by_base = {}
    for i, e in enumerate(entries):
        by_base.setdefault((e["kind"], e["base"]), []).append(i)
    old_by_base = {}
    for id_ in sorted(reg.rows):
        r = reg.rows[id_]
        old_by_base.setdefault((r["kind"], r["base"]), []).append(id_)
    taken = set()
    for kind, base in sorted(by_base):
        new = by_base[(kind, base)]
        olds = old_by_base.get((kind, base), [])
        live = [o for o in olds if reg.live(o)]
        gone = [o for o in olds if not reg.live(o)]
        free = list(new)

        def exact(cands, how):
            groups = {}
            for o in sorted(cands, key=lambda o: (reg.rows[o]["pos"], o)):
                if o not in taken:
                    groups.setdefault(reg.rows[o]["full"], []).append(o)
            for i in list(free):
                g = groups.get(entries[i]["full"])
                if g:
                    o = g.pop(0)
                    out.ids[i], out.how[i] = o, how
                    taken.add(o)
                    free.remove(i)

        def fuzzy(cands, how):
            pairs = []
            for i in free:
                a = entries[i]["bw"]
                if len(a) < FUZZY_MIN_WORDS:
                    continue
                for o in cands:
                    b = reg.rows[o]["bw"]
                    if o in taken or len(b) < FUZZY_MIN_WORDS:
                        continue
                    r = _ratio(b, a)
                    if r >= FUZZY_RATIO:
                        pairs.append((-r, i, reg.rows[o]["pos"], o))
            for negr, i, _, o in sorted(pairs):
                if i in free and o not in taken:
                    out.ids[i], out.how[i] = o, how
                    taken.add(o)
                    free.remove(i)
                    out.fuzzy.append((o, " ".join(reg.rows[o]["bw"][:12]), " ".join(entries[i]["bw"][:12]), -negr))

        exact(live, "exact")
        exact(gone, "back")
        fuzzy(live, "fuzzy")
        fuzzy(gone, "back-fuzzy")
        high = max([number_of(o, base, kind) for o in olds] or [0])
        for i in free:
            high += 1
            out.ids[i], out.how[i] = make_id(base, kind, high), "fresh"
    # The previous build's ids left over are retired. An alias only to an entry that is new to this build (a fresh
    # id, or an old id come back: a rename undone) with the same text, the only entry of the build with it; by the
    # text without the headword only when that text has FUZZY_MIN_WORDS words or more ("ע' במדור משכן ומקדש." under
    # a new headword is no proof).
    count_full, count_body = {}, {}
    for e in entries:
        count_full[e["full"]] = count_full.get(e["full"], 0) + 1
        count_body[e["bodyhash"]] = count_body.get(e["bodyhash"], 0) + 1
    new_here = [i for i in range(n) if out.how[i] in ("fresh", "back", "back-fuzzy")]
    by_full = {entries[i]["full"]: i for i in new_here}
    by_body = {entries[i]["bodyhash"]: i for i in new_here}
    live_now = set(out.ids)
    led_to = set()

    def renamed(o):
        for old, new in renames:
            if o.startswith(old + "/"):
                t = new + o[len(old):]
                if t in live_now and t not in taken and t not in led_to:
                    return t
        return None
    for o in sorted(reg.rows):
        if reg.live(o):
            out.prev_live += 1
            if o in taken:
                out.kept += 1
                continue
            r = reg.rows[o]
            i = None
            if r["full"] in by_full and count_full[r["full"]] == 1:
                i = by_full[r["full"]]
            elif r["bodyhash"] in by_body and count_body[r["bodyhash"]] == 1 and r["bn"] >= FUZZY_MIN_WORDS:
                i = by_body[r["bodyhash"]]
            t = out.ids[i] if i is not None else renamed(o)
            out.retired[o] = t
            if t is not None:
                led_to.add(t)
                out.kept += 1
    return out


def record(reg, entries, a, stamp):
    """Write the assignment into the registry (in memory): every live id's fingerprint and place refreshed, the
    fresh ones added, the retired ones given their alias, every alias led to a live id or null."""
    for i, e in enumerate(entries):
        id_ = a.ids[i]
        reg.rows[id_] = dict(base=e["base"], kind=e["kind"], full=e["full"], bodyhash=e["bodyhash"], bw=e["bw"],
                             bn=e["bn"], pos=i, last=stamp, alias=None)
    for o, alias in a.retired.items():
        reg.rows[o]["alias"] = alias
    reg.stamp = stamp
    live = set(a.ids)
    for o in sorted(reg.rows):
        if o in live:
            continue
        t, seen = reg.rows[o]["alias"], {o}
        while t is not None and t not in live and t not in seen:
            seen.add(t)
            t = reg.rows[t]["alias"] if t in reg.rows else None
        reg.rows[o]["alias"] = t if t in live else None


def aliases(reg, live_ids):
    """aliases.json: every id of the registry not live in this build -> its alias (live) or null"""
    live = set(live_ids)
    return {o: reg.rows[o]["alias"] for o in sorted(reg.rows) if o not in live}
