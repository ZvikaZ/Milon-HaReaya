"""The titles of a section's parts: the appendices (נספחות) have four parts; the first one's title is a heading in
Word (22pt centered: heading_sub-section), the other three are a line of 11pt bold, like a headword that isn't one
(fake_subject_normal, printed \\מודגשגדול in mid-column).

The Rav's answer 26 (20/11/2026): every part opens with a heading, as the first does, the running header carries the
part's name, and "כללים להבנה נכונה..." and "פרושי מילים..." each start a new page ("שני מכתבים..." too, as Word has
it). Which paragraphs are part titles: the section says it in its own contents ("התוכן:", then a line "- <title>" for
each part; webber reads it the same way, webber.take_contents). A paragraph of at most MAX_WORDS words that is not a
heading already and starts with a listed title (quote marks and spaces aside) becomes ("heading_sub-section-newpage",
its text), without a closing colon, and opens a new parse page, so the part's notes are numbered from 1 (Word restarts
them there too). The contents list's lines ("-  כללים...") and the references in the text ("ע' בנספחות, ...") don't
start so. Until 27/11/2026 the titles were a list, part_titles.csv: a part the Rav added or renamed would have been
missed (the user, 27/11: generalize the Rav's notes).
"""
import re

CONTENTS = "התוכן"      # the contents' opening line (webber.CONTENTS)
NEWPAGE = "heading_sub-section-newpage"
MAX_WORDS = 14  # a title, not a paragraph of text (the longest title has 11)
MIN_START = 3   # a title's first paragraph holds this many of its words at least (a title split over two paragraphs)


def norm(text):
    return re.sub(r"\s+", " ", re.sub("[\"'״׳]", "", text)).strip().rstrip(":").strip()


def letters(text):
    """A title's words without punctuation (the contents' "הרב, מהרב" against the heading's two paragraphs)."""
    return " ".join(re.sub(r"[^\w\s]", " ", norm(text)).split())


class Parts:
    def __init__(self):
        self.titles = []            # the listed titles, normalized
        self.reading = False        # inside a contents list
        self.found = set()
        self.rest = None            # (a split title, the words its next paragraph holds)

    def learn(self, paragraph_text):
        """Read a contents list: its opening line, then its "- <title>" lines (in this paragraph and the next)."""
        lines = [ln.strip() for ln in paragraph_text.split("\n") if ln.strip()]
        if not lines:
            return
        if norm(lines[0]) == CONTENTS:
            self.reading = True
            lines = lines[1:]
        elif not lines[0].startswith("-"):
            self.reading = False
        if self.reading:
            for ln in lines:
                if not ln.startswith("-"):
                    self.reading = False
                    break
                self.titles.append(norm(ln.lstrip("-")))

    def heading(self, paragraph_text, para):
        """The part heading's (type, text) when the paragraph is a part's title, else None (para: its items)."""
        text = norm(paragraph_text)
        if not text or len(text.split()) > MAX_WORDS:
            return None
        if any("heading" in t for t, _ in para):
            # a heading in Word already (the first part's: Word sets its title over two heading paragraphs)
            self.found.update(k for k in self.titles if k == text or k.startswith(text + " "))
            return None
        key = next((k for k in self.titles if text == k or text.startswith(k + " ")), None)
        if key is None:
            # a title split over two paragraphs (the Rav's DOCX of 23/12/2026: "פרושי מילים והגדרות בכתבי הרב" then
            # "מהרב צבי ישראל טאו"; the contents list has the title whole, a comma between the two): this paragraph
            # opens the heading, the next one continues it (continues)
            words = letters(text).split()
            key = next((k for k in self.titles if len(words) >= MIN_START and
                        letters(k).split()[:len(words)] == words and len(letters(k).split()) > len(words)), None)
            if key is None:
                return None
            self.rest = (key, " ".join(letters(key).split()[len(words):]))
            return NEWPAGE, re.sub(r"\s*:\s*$", "", paragraph_text.strip())
        self.found.add(key)
        # the DOCX's own text (its quote marks: texer prints " as ״), without the closing colon
        return NEWPAGE, re.sub(r"\s*:\s*$", "", paragraph_text.strip())

    def continues(self, paragraph_text):
        """True when the paragraph holds the rest of the title the paragraph before opened (heading): it belongs to
        that heading, as its second line."""
        if self.rest and letters(paragraph_text) == self.rest[1]:
            self.found.add(self.rest[0])
            self.rest = None
            return True
        self.rest = None
        return False

    def missing(self):
        """The contents' titles no paragraph started with (the DOCX changed?)."""
        return [t for t in self.titles if t not in self.found]
