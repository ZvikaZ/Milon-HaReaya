"""The titles of a section's parts that Word sets as plain 11pt bold: the appendices (נספחות) have four parts; the
first one's title is a heading in Word (22pt centered: heading_sub-section), the other three are a line of 11pt bold,
like a headword that isn't one (fake_subject_normal, printed \\מודגשגדול in mid-column).

The Rav's answer 26 (20/11/2026): every part opens with a heading, as the first does, the running header carries the
part's name, and "כללים להבנה נכונה..." and "פרושי מילים..." each start a new page ("שני מכתבים..." too, as Word has
it: a new page in the CSV). part_titles.csv lists each title's first words (at most 7: the repo is public and holds no
8 words of the book in a row, qa/text_guard.py): a paragraph of at most MAX_WORDS words that starts with them (quote
marks and spaces aside) becomes ("heading_sub-section", its text) or ("heading_sub-section-newpage", its text), without
a closing colon, and opens a new parse page, so the part's notes are numbered from 1 (Word restarts them there too).
The contents list's lines ("-  כללים...") and the references in the text ("ע' בנספחות, ...") don't start so.
"""
import csv
import re

CSV = "part_titles.csv"
NEWPAGE = "heading_sub-section-newpage"
MAX_WORDS = 14  # a title, not a paragraph of text (the longest title has 11)


def norm(text):
    return re.sub(r"\s+", " ", re.sub("[\"'״׳]", "", text)).strip().rstrip(":").strip()


class Parts:
    def __init__(self, path=CSV):
        self.titles = {}            # a title's first words, normalized -> (as written in the CSV, new page?)
        try:
            with open(path, encoding="utf-8-sig", newline="") as f:
                for row in csv.reader(f):
                    if row and row[0] != "Title starts with":
                        self.titles[norm(row[0])] = (row[0].strip(), len(row) > 1 and row[1].strip().lower() == "yes")
        except FileNotFoundError:
            pass
        self.found = set()

    def heading(self, paragraph_text):
        """The part heading's (type, text) when the paragraph is a part's title, else None."""
        text = norm(paragraph_text)
        if len(text.split()) > MAX_WORDS:
            return None
        key = next((k for k in self.titles if text == k or text.startswith(k + " ")), None)
        if key is None:
            return None
        self.found.add(key)
        _, new_page = self.titles[key]
        # the DOCX's own text (its quote marks: texer prints " as ״), without the closing colon
        return (NEWPAGE if new_page else "heading_sub-section"), re.sub(r"\s*:\s*$", "", paragraph_text.strip())

    def missing(self):
        return [t for k, (t, _) in self.titles.items() if k not in self.found]
