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
Rules only (word_pages.introductions, the Rav's 2/12/2026, ledger 8.7, 8.8, 8.13, 8.15, 8.16):
    intro      (a section's title) its introduction fits a page: printed on the title page's back, a clean page (no
               running header, number, rule or tab: 9.9), in two balanced columns, centered (\\milonintrobegin).
    intro1     the same in one column, a block of the body's column width in the page's middle
               (\\milonintrobegin[1]; word_pages.Intro.one_column, the Rav, 3/12/2026, ledger 9.8).
    introlong  (a section's title) a longer introduction: from the title page's back, under the running header
               "<title>, הגדרות מבוא" (\\myintrochapter).
    introend   the paragraph after an introduction: the entries open a new page, under the section's title.
    colheading the heading of a Word section of more columns (the list of the entries' names): above both columns,
               which start level under it; the running header of its pages up to the next newpage
               (\\miloncolheading; the Rav, 2/12/2026, ledger 8.23, 8.24).
    end        a line of a paragraph Word aligns to its end (word_pages.end_lines): flush left (\\milonalignend;
               the Rav, round 11, 7/12/2026, ledger 11.13, on the letters' signatures: "להזיח לצד השמאלי").
    backline   (a back page's line, with its word_pages.WLine) the line at Word's place on the back: its height and
               start indent as fractions of the text area, or centered (\\milonbackline; the Rav, 2/12/2026, ledger
               8.20, 8.22).
Checked on the PDF by qa/title_pages.py (back, chapter, under) and qa/page_breaks.py (newpage, and Word's breaks).
"""
import csv
import re

CSV = "layout_requests.csv"
ACTIONS = ("back", "chapter", "newpage", "under")
INTRO_KINDS = ("intro", "intro1", "introlong")   # rules only (word_pages.introductions), with "introend"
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
        self.rules = [(norm(r[0]), r[1]) for r in rules if norm(r[0]) and r[1] != "backline"]
        # a back page's lines, Word's place of each (word_pages.WLine), in order
        self.backlines = [(norm(r[0]), r[3]) for r in rules if r[1] == "backline" and norm(r[0])]
        # a column list's exact line pitch in Word, by its heading (word_pages.column_lists, ledger 15.5)
        self.pitches = {norm(r[0]): r[3] for r in rules if r[1] == "colheading" and len(r) > 3}
        self.found = set()

    def back_line(self, paragraph_text: str):
        """Word's place (word_pages.WLine) of a back page's line of this text, or None; each line once, in order."""
        first = norm(paragraph_text).split()[:SAME_WORDS]
        for k, (key, line) in enumerate(self.backlines):
            if first and key.split()[:SAME_WORDS] == first:
                del self.backlines[k]
                return line
        return None

    def list_pitch(self, heading_text: str):
        """Word's exact line pitch (pt) of the column list under this heading, or None."""
        return self.pitches.get(norm(heading_text))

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
            if action in INTRO_KINDS:
                continue        # (intro_kind: by the section's title)
            if action == "introend":
                if key.split()[:SAME_WORDS] == first:   # a paragraph or a heading (a letter's)
                    return action
            elif action == "chapter":
                if heading and (text == key or key.startswith(text + " ")):
                    return action
            elif action in ("colheading", "end"):
                if text == key:
                    return action
            elif not heading and key.split()[:SAME_WORDS] == first:
                return action
        return None

    def intro_kind(self, title: str):
        """"intro" (one page: on the title page's back), "intro1" (the same, one column), "introlong", or None: the
        introduction of the section of
        this title (word_pages.introductions)."""
        text = norm(title)
        return next((a for key, a in self.rules if a in INTRO_KINDS and key == text), None)

    def missing(self):
        """The CSV's rows no paragraph matched (a changed DOCX?)."""
        return [w for _, _, w in self.rows if w not in self.found]
