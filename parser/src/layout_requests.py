"""Where a paragraph goes on the printed page (texer only: the web book keeps its order).

The rules come from Word's pages (src/word_pages.py: a title page, the page of notes after it, a change of the
number of columns), and texer's own (a short line under a part title, texer.UNDER_WORDS). layout_requests.csv,
if present, holds requests no rule covers, by text: a last resort (the Rav's next DOCX may change the text, and the
same case elsewhere stays unfixed); none since 27/11/2026, when round 7's five requests became rules.

The CSV: a paragraph's first words (at most 7: the repo is public, qa/text_guard.py), the action, the Rav's words.
A CSV row matches when the paragraph's text (letters and spaces only) equals the key, or, for a key of three words or
more, starts with it. A rule's row matches the paragraph whose first words are the same (a "chapter" row: the heading
whose text opens the title page's text). Actions:
    back     on the back of the title page before it (a chapter's or a part's: \\part's blank back is skipped), with
             the paragraphs after it up to the next heading or an entry's headword (11pt). Round 7, 7.3 and 7.7.
    chapter  a heading printed as a chapter opens: alone on its page, the back blank (\\mypartchapter; no tab of its
             own). Round 7, 7.8.
    newpage  the paragraph opens a new page. Round 7, 7.10.
    under    a part title's line: set centered under the title, the columns start two lines below it
             (\\mypartsubsection[line]{title}). Round 7, 7.14.
Checked on the PDF by qa/title_pages.py (back, chapter, under) and qa/page_breaks.py (newpage, and Word's breaks).
"""
import csv
import re

CSV = "layout_requests.csv"
ACTIONS = ("back", "chapter", "newpage", "under")
SAME_WORDS = 8      # a rule's paragraph: the same first words as Word's


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^א-ת\s]", " ", text)).strip()


class LayoutRequests:
    def __init__(self, path=CSV, rules=()):
        self.rows = []              # (key normalized, action, as written): the CSV's
        try:
            with open(path, encoding="utf-8-sig", newline="") as f:
                for row in csv.reader(f):
                    if row and row[0] != "Paragraph starts with":
                        action = row[1].strip()
                        assert action in ACTIONS, f"{path}: unknown action {action!r}"
                        self.rows.append((norm(row[0]), action, row[0].strip()))
        except FileNotFoundError:
            pass
        self.rules = [(norm(t), a) for t, a, _ in rules if norm(t)]
        self.found = set()

    def action(self, paragraph_text: str, heading: bool = False):
        """The action for a paragraph of this text (heading: the paragraph is a heading), or None."""
        text = norm(paragraph_text)
        if not text:
            return None
        for key, action, written in self.rows:
            if text == key or (len(key.split()) >= 3 and text.startswith(key + " ")):
                self.found.add(written)
                return action
        first = text.split()[:SAME_WORDS]
        for key, action in self.rules:
            if action == "chapter":
                if heading and (text == key or key.startswith(text + " ")):
                    return action
            elif not heading and key.split()[:SAME_WORDS] == first:
                return action
        return None

    def missing(self):
        """The CSV's rows no paragraph matched (a changed DOCX?)."""
        return [w for _, _, w in self.rows if w not in self.found]
