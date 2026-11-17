"""Is a [...] at the size of the text around it a source (citation) or part of the text?

Brackets that Word already prints smaller than the text are sources by the classifier; this decides the
ones Word leaves at the text's size. The book's legend (פתיחה.doc, "סימנים המצויים בספר"):
  [ ]  - נוסח אחר; או ציון מקור.
  original word in (round brackets) followed by a proposed correction in [square brackets].

  1. starts (after עפ"י / ע' / וכן ...) with a book from sources.csv  -> source
  2. right after a (...)                                              -> text (a proposed correction)
  3. otherwise: the user's answer (decision = source / text). Unanswered brackets stay sources (the old behavior).

The answers are in brackets.csv (in git), each under a key: a hash of the bracket and the 40 characters before it,
with only the bracket's first words beside it. The repo is public and the book's text must not be in it
(qa/text_guard.py): until Nov 2026 the file held every bracket and its context in full. A bracket without an
answer goes to brackets_open.csv (gitignored) with its full text and place: write source or text in its
decision column, and the next run moves the answer into brackets.csv.
"""
import csv
import hashlib
import logging
import os
import re

logger = logging.getLogger(__name__)

SOURCES_CSV = "sources.csv"
DECISIONS_CSV = "brackets.csv"
OPEN_CSV = "brackets_open.csv"
PREFIX = re.compile(r"^((עפ\"י|ע\"פ|עפי|ע'|ע\"ע|ר'|וכן|ושם|וראה|כעין|בשינוי|עולה|ו)\s*)+")
FIELDS = ["key", "excerpt", "decision"]
OPEN_FIELDS = ["key", "bracket", "before", "decision", "where"]


def _norm(s: str) -> str:
    return s.replace("''", '"').replace("״", '"').replace("׳", "'")


def key_of(bracket: str, before: str) -> str:
    return hashlib.sha1((bracket + "\x1f" + before).encode("utf-8")).hexdigest()[:12]


def excerpt(bracket: str) -> str:
    words = bracket.split()
    return " ".join(words[:3]) + (" …" if len(words) > 3 else "")


class Brackets:
    def __init__(self, sources=SOURCES_CSV, decisions=DECISIONS_CSV, open_file=OPEN_CSV):
        with open(sources, encoding="utf-8-sig") as f:
            self.books = sorted({_norm(r["abbreviation"].strip()) for r in csv.DictReader(f)}, key=len, reverse=True)
        self.decisions_file, self.open_file = decisions, open_file
        self.rows = {}  # key -> {key, excerpt, decision} (+ bracket, before, where while this run knows them)
        for path in (decisions, open_file):
            if not os.path.exists(path):
                continue
            with open(path, encoding="utf-8-sig") as f:
                for r in csv.DictReader(f):
                    if "bracket" in r:      # the open file, or brackets.csv as it was until Nov 2026
                        r = dict(r, key=r.get("key") or key_of(r["bracket"], r["before"]),
                                 excerpt=excerpt(r["bracket"]))
                    old = self.rows.get(r["key"])
                    if old is None or (r["decision"].strip() and not old["decision"].strip()):
                        self.rows[r["key"]] = dict(old or {}, **r)
        self.asked = set()

    def is_book(self, bracket: str) -> bool:
        body = PREFIX.sub("", _norm(bracket.strip("[] ")))
        for body in (body, body[1:] if body.startswith("ל") else None):  # [למ"ר 402]
            if body and any(body == b or body.startswith(b + " ") or body.startswith(b + ",") for b in self.books):
                return True
        return False

    def is_source(self, bracket: str, before: str, where: str = "") -> bool:
        if self.is_book(bracket):
            return True
        if re.search(r"\)\s*$", before):
            return False
        before = before.strip()[-40:]
        key = key_of(bracket, before)
        row = self.rows.get(key)
        if row is None:
            row = self.rows[key] = {"key": key, "excerpt": excerpt(bracket), "decision": ""}
        row.update(bracket=bracket, before=before, where=where)
        decision = row["decision"].strip().lower()
        if decision in ("source", "text"):
            return decision == "source"
        self.asked.add(key)
        return True

    def save(self):
        """brackets.csv: every answer; brackets_open.csv: the brackets this run met without one, in full."""
        answered = [r for r in self.rows.values() if r["decision"].strip()]
        with open(self.decisions_file, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
            w.writeheader()
            w.writerows(sorted(answered, key=lambda r: r["key"]))
        open_rows = [self.rows[k] for k in self.asked]
        if open_rows:
            with open(self.open_file, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=OPEN_FIELDS, extrasaction="ignore")
                w.writeheader()
                w.writerows(sorted(open_rows, key=lambda r: r.get("where", "")))
            logger.warning(f"{len(open_rows)} [...] brackets need a decision (source/text) in {self.open_file}")
        elif os.path.exists(self.open_file):
            os.remove(self.open_file)
