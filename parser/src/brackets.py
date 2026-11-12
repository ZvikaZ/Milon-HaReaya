"""Is a [...] at the size of the text around it a source (citation) or part of the text?

Brackets that Word already prints smaller than the text are sources by the classifier; this decides the
ones Word leaves at the text's size. The book's legend (פתיחה.doc, "סימנים המצויים בספר"):
  [ ]  - נוסח אחר; או ציון מקור.
  original word in (round brackets) followed by a proposed correction in [square brackets].

  1. starts (after עפ"י / ע' / וכן ...) with a book from sources.csv  -> source
  2. right after a (...)                                              -> text (a proposed correction)
  3. otherwise: the user's answer in brackets.csv (decision = source / text). Unanswered brackets stay
     sources (the old behavior) and are added to brackets.csv with an empty decision, for the user.
"""
import csv
import logging
import os
import re

logger = logging.getLogger(__name__)

SOURCES_CSV = "sources.csv"
DECISIONS_CSV = "brackets.csv"
PREFIX = re.compile(r"^((עפ\"י|ע\"פ|עפי|ע'|ע\"ע|ר'|וכן|ושם|וראה|כעין|בשינוי|עולה|ו)\s*)+")
FIELDS = ["bracket", "before", "decision", "where"]


def _norm(s: str) -> str:
    return s.replace("''", '"').replace("״", '"').replace("׳", "'")


class Brackets:
    def __init__(self, sources=SOURCES_CSV, decisions=DECISIONS_CSV):
        with open(sources, encoding="utf-8-sig") as f:
            self.books = sorted({_norm(r["abbreviation"].strip()) for r in csv.DictReader(f)}, key=len, reverse=True)
        self.decisions_file = decisions
        self.rows = {}  # (bracket, before) -> row
        if os.path.exists(decisions):
            with open(decisions, encoding="utf-8-sig") as f:
                for r in csv.DictReader(f):
                    self.rows[(r["bracket"], r["before"])] = r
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
        key = (bracket, before.strip()[-40:])
        row = self.rows.get(key)
        if row is None:
            row = self.rows[key] = {"bracket": key[0], "before": key[1], "decision": "", "where": where}
        decision = row["decision"].strip().lower()
        if decision in ("source", "text"):
            return decision == "source"
        self.asked.add(key)
        return True

    def save(self):
        """Rewrite brackets.csv: answered rows, plus the unanswered ones this run met."""
        keep = [r for k, r in self.rows.items() if r["decision"].strip() or k in self.asked]
        with open(self.decisions_file, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            w.writeheader()
            w.writerows(sorted(keep, key=lambda r: (bool(r["decision"].strip()), r["where"])))
        if self.asked:
            logger.warning(f"{len(self.asked)} [...] brackets need a decision (source/text) in {self.decisions_file}")
