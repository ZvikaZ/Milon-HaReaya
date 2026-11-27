"""The Rav's requests about where a paragraph goes on the printed page (texer only: the web book keeps its order).

layout_requests.csv: a paragraph's first words (at most 7: the repo is public, qa/text_guard.py), what to do with it,
and the Rav's words. A paragraph matches when its text (letters and spaces only) equals the key, or, for a key of
three words or more, starts with it. Actions:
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


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^א-ת\s]", " ", text)).strip()


class LayoutRequests:
    def __init__(self, path=CSV):
        self.rows = []              # (key normalized, action, as written)
        try:
            with open(path, encoding="utf-8-sig", newline="") as f:
                for row in csv.reader(f):
                    if row and row[0] != "Paragraph starts with":
                        action = row[1].strip()
                        assert action in ACTIONS, f"{path}: unknown action {action!r}"
                        self.rows.append((norm(row[0]), action, row[0].strip()))
        except FileNotFoundError:
            pass
        self.found = set()

    def action(self, paragraph_text: str):
        """The action for a paragraph of this text, or None."""
        text = norm(paragraph_text)
        for key, action, written in self.rows:
            if text == key or (len(key.split()) >= 3 and text.startswith(key + " ")):
                self.found.add(written)
                return action
        return None

    def missing(self):
        """The rows no paragraph matched (a changed DOCX?)."""
        return [w for _, _, w in self.rows if w not in self.found]
