# TODO my rejects for 30%:
# TODO empty column before שמוש תלמידי חכמים - need to add patching mechanism: \setcounter{collectmore}{0} ; \interfootnotelinepenalty=0 % and \columnbreak / \clearpage near footnote 80

import csv
import os
import shutil
import subprocess
import re

import bidi
import dashes
import front as front_matter
import index_pdf
import notches
import sources_index
import layout_requests
import volume2
import widowmarks
import pagerefs
from logger_config import get_logger

logger = get_logger(__name__)

# a stretch Word prints left to right (bidi.py's marks, never across a command's braces)
SEVEN_STRETCH = re.compile(bidi.SEVEN + "([^" + bidi.SEVEN + bidi.SEVEN_END + "]*)" + bidi.SEVEN_END)  # edition.py
LTR_STRETCH = re.compile(bidi.LRI + r"([^" + bidi.LRI + bidi.PDI + r"{}\\]*)" + bidi.PDI)
# A source's last word tied to the word before it ("[עפ״י ע״א א א~ה]"), so a line never opens with a source's
# lone page number ("ה]." under "[עפ״י ע״א א א", entry אריה; 563 lines of the book of 24/11/2026, 49 of them one
# letter). The Rav's answer 30 (26/11/2026): option B.
SOURCE_TIE = True
# The book in two volumes (the Rav's answer 29, 26/11/2026): volume 2 opens with this section (its short name in
# sections_info.csv); milon.tex's \milonvolume, before its chapter command. create_pdf cuts milon.pdf there.
# Since 28/12/2026 one volume again (the Rav: "הולכים על כרך אחד", with thumb notches for the tabs): None. The split
# is kept whole behind this switch (the user: we may return to it): "פסוקים" makes two volumes again.
VOLUME2_FIRST = None
BOOK_PDF = "milon-book.pdf"   # one volume: milon.pdf with מפתח הערכים after the front (cut_volumes)
SOURCE_TAIL = re.compile(r"(\[[^\[\]]*\S) +([^ \[\]]+\][^ \[\]]*)$")
# a number range ("123-4", "30-32"): one unit, a line doesn't break after its hyphen
NUMBER_RANGE = re.compile(r"(?<![\w\\.,:/–-])(\d+(?:[-–]\d+)+)(?![\w–-])")


NOTE_TYPES = ("footnote", "FootnoteReference", "footnote_recurrence")  # a note's mark (parse.NOTE_TYPES)
COLHEAD_LINES = 3   # a column list's lines above its columns: at most so many before Word's empty line (ledger 15.5)
UNDER_WORDS = 12    # a part title's line (under_title): one printed line at most

VOLUME_PAGE = re.compile(r"\\gdef\s*\\milonvolumepage\{(\d+)\}")


def volume_page(aux):
    """the PDF page (1-based) where volume 2 starts, from milon.tex's \\milonvolume record in the .aux; None
    without a break (a slice before VOLUME2_FIRST)"""
    if not os.path.exists(aux):
        return None
    with open(aux, encoding="utf-8", errors="replace") as f:
        m = VOLUME_PAGE.findall(f.read())
    return int(m[-1]) if m else None


def cut_volumes(aux, pdf):
    """milon.pdf cut into milon-1.pdf and milon-2.pdf at volume 2's first page; milon.pdf stays (the checks read
    it). Without a break, no cut and no milon-N.pdf (stale ones removed). Volume 1 then gets מפתח הערכים, Word's
    PDF at the book's size, after its opening pages (index_pdf.py; the Rav, 3/12/2026, ledger 9.5, 9.6)."""
    import fitz
    base = os.path.splitext(pdf)[0]
    outs = [base + "-1.pdf", base + "-2.pdf"]
    book = os.path.join(os.path.dirname(pdf), BOOK_PDF)
    for o in outs + [book]:
        if os.path.exists(o):
            os.remove(o)
    first = volume_page(aux)
    index = index_pdf.source()
    if first is None:
        # one volume (VOLUME2_FIRST None): the whole book in BOOK_PDF, the index after its front
        logger.info("one volume: %s has no volume break: %s", pdf, BOOK_PDF)
        d = fitz.open()
        d.insert_pdf(fitz.open(pdf))
        d.save(book)
        added = index_pdf.add(book, index, index_pdf.front_pages(aux)) if index else 0
        # the bindery's sheet of thumb notches, the book file's pages (notches.py; the Rav, 28/12/2026)
        notches.make(aux, index_pdf.front_pages(aux), added, os.path.dirname(os.path.abspath(pdf)))
        return
    src = fitz.open(pdf)
    assert 1 < first <= src.page_count, "volume 2 at page %d of %d" % (first, src.page_count)
    for o, (a, b) in zip(outs, [(0, first - 2), (first - 1, src.page_count - 1)]):
        d = fitz.open()
        d.insert_pdf(src, from_page=a, to_page=b)
        d.save(o)
        logger.info("%s: PDF pages %d-%d", o, a + 1, b + 1)
    if index:
        # after volume 1's front (its title page and פתיחה's pages: \milonfrontpages; docs/plan-front-matter.md R7)
        index_pdf.add(outs[0], index, index_pdf.front_pages(aux))


def direction_commands(data: str) -> str:
    """bidi.py's marks -> \\LRE{...}: XeTeX prints a word in one direction with whatever is glued to it, so
    "Ecce homo," came out with its comma on the phrase's right, and a phrase with a plain space between its words
    in reverse order ("homo, Ecce"); \\LRE prints the stretch left to right and leaves the marks around it to the
    Hebrew, as Word does, and a line may still break inside it. A number range goes in \\mbox{\\LR{...}}, an
    unbreakable box (bidi's \\LR alone breaks like \\LRE): until Nov 2026 a line could end after "123-" with the
    "4" opening the next (qa/text_oracle.py). First edition.py's marks: the 7th edition's text in \\milonseven."""
    data = SEVEN_STRETCH.sub(r"\\milonseven{\1}", data)
    if bidi.SEVEN in data or bidi.SEVEN_END in data:
        logger.warning("7th-edition marks without their pair, printed as plain text")
        data = data.replace(bidi.SEVEN, "").replace(bidi.SEVEN_END, "")
    data = LTR_STRETCH.sub(r"\\LRE{\1}", data)
    left = data.count(bidi.LRI) + data.count(bidi.PDI)
    if left:
        # a stretch across two items of different types (half bold?): printed without \LRE
        at = min(i for i in (data.find(bidi.LRI), data.find(bidi.PDI)) if i >= 0)
        logger.warning(f"{left} left-to-right marks without their pair, printed as plain text: "
                       f"…{bidi.strip(data[max(0, at - 40):at + 40])}…")
        data = bidi.strip(data)
    return NUMBER_RANGE.sub(r"\\mbox{\\LR{\1}}", data)


class LatexProcessor:
    def __init__(self, rules=()):
        self.sections_csv_file = "sections_info.csv"
        self.current_section = {
            "section": None,
            "moto": False,
            "intro": False,
            "end_of_intro:type": "",
            "end_of_intro:text": "",
        }
        self.latex_data = ""
        self.prev_line = ""
        self.num_of_heading_titles = 0
        self.volume_break = False
        self.in_section_intro = False
        self.section_title = ""         # the current section's heading as Word has it
        self.intro_due = False          # a one-page introduction opens at the section's first paragraph
        self.in_intro = False           # printing it (on the title page's back)
        self.intro_one_column = False   # it prints in one column (word_pages.Intro.one_column)
        self.next_define_is_moto = False
        self.next_define_ends_moto = False
        self.moto_line_is_left = False
        self.moto_line_was_left = False
        self.meuyan_note_open = False   # a centered ◊ with a note: its paragraph waits for the note
        # the layout the book takes from Word's pages (word_pages.layout_rules), and requests no rule covers
        # (layout_requests.csv, if any)
        self.requests = layout_requests.LayoutRequests(rules=rules)
        self.in_back = False            # printing a title page's back (layout_requests "back")
        self.back_contents = None       # under a back's contents heading ("...:"): its indent (ledger 10.15)
        self.back_first = 0
        self.heading_as_chapter = False
        self.skip_items = set()

    def is_bold(self, para):
        return "subject" in para["style"]

    def get_bool_from_csv(self, cell):
        if cell == "" or cell.lower() == "no":
            return False
        elif cell.lower() == "yes":
            return True
        else:
            print("Illegal value in CSV: ", cell)
            assert False

    def get_section_short_name(self, section):
        # TODO is it still true?? I assume not...
        # I'd prefer to use 'csv' package, but it doesn't behave well with Unicode...
        # with open(sections_csv_file, 'r') as csvfile:

        # the output is 'reversed' due to some bug in 'fancytabs' that shows the words reversed in the string
        # TODO: report this bug...
        def reverse_words(s):
            w1 = s.split()
            w2 = reversed(w1)
            return " ".join(w2)

        def remove_quotes_and_spaces(s):
            return s.replace('"', "").strip().replace(" ", "")

        # the "-sig" is required to ignore BOM (=some sort of Unicode white space)
        # csv reads quoted cells (Nov 2026): until then each line was split at every comma, so a comma inside a
        # quoted cell (a section name with a comma) would have shifted the columns. Same values for every row.
        with open(self.sections_csv_file, encoding="utf-8-sig", newline="") as csvfile:
            rows = [s for s in csv.reader(csvfile) if s]
        for s in rows:
            if remove_quotes_and_spaces(s[0]) == remove_quotes_and_spaces(section):
                self.current_section["section"] = s[1].strip()
                self.current_section["moto"] = self.get_bool_from_csv(s[2].strip())
                self.current_section["intro"] = self.get_bool_from_csv(s[3].strip())
                self.current_section["end_of_intro:type"] = s[4].strip()
                self.current_section["end_of_intro:text"] = s[5].strip()
                print("CSV found: ", s[1], self.current_section)
                return reverse_words(self.current_section["section"])
        print("CSV failed search for: ", section)
        self.current_section["section"] = section
        self.current_section["moto"] = False
        self.current_section["intro"] = False
        self.current_section["end_of_intro:type"] = ""
        self.current_section["end_of_intro:text"] = ""
        return reverse_words(self.current_section["section"])

    def open_latex(self):
        os.chdir("input_tex")
        for f in (
                "milon.tex",
                "polythumbs.sty",
                "milonpage.sty",    # the page cutting: footnotes on the page of their mark (qa/pagetest)
                #  "hebrew-gymatria-fix.sty",     # Rav Kalner asked not to do it. Leaving it here for future reference...
        ):
            shutil.copyfile(f, os.path.join("../tex", f))
        os.chdir("../")

    def latex_type(self, type):
        if type == "subject_normal":
            return "ערך"
        elif type == "subject_small":
            # a רצי"ה headword: set like a normal headword (the Rav's request, Oct 2025; was \משנה)
            return "צערך"
        elif type in (
                "sub-subject_normal",
                "fake_sub-subject_normal",
        ):
            return "משנה"
        elif type == "fake_subject_normal":
            # 11pt bold in Word that isn't a headword (a phrase in mid-text, or a line of its own like "הגדרות
            # מבוא:"): 11pt bold as in Word (the Rav's answer, 16/11/2026; until then 10pt bold, \הגדרהמודגשת)
            return "מודגשגדול"
        elif type in (
                "fake_subject_small",
                "fake_subject_small_normal",
                "bold_definition_normal"
        ):
            return "הגדרהמודגשת"
        elif type == "definition_normal":
            return "הגדרה"
        elif type == "source_normal":
            return "מקור"
        elif type in ("sub-subject_small", "lead_sub-subject_small", "fake_lead_sub-subject_small"):
            # (fake_)lead_sub-subject_small: Word's 10pt bold between a רצי"ה headword and its text, 9pt bold (the Rav's
            # answer 14, 17/11/2026; parse.small_subheading). (Its name must not hold "heading": texer and parse
            # take every such type for a heading, and the phrase was lost)
            return "צמשנה"
        elif type in "fake_sub-subject_small":
            return "צהגדרהמודגשת"
        elif type in ("definition_small"):
            return "צהגדרה"
        elif type == "source_small":
            return "צמקור"
        elif type in ("sub-subject_tiny", "fake_sub-subject_tiny"):
            return "צצמשנה"  # 8pt bold, as in Word (the Rav's answer, 16/11/2026; was 9pt bold)
        elif type == "source_tiny":
            return "צצמקור"  # 7pt, as in Word (the Rav's answer, 16/11/2026; was 8pt)
        elif type == "stam_letter":
            # a letter Word sets in Stam on its own, in section אותיות: "(ם)" after מ"ם סתומה. In Stam (until Nov
            # 2026 in Times, by its size and weight), at 11pt, the headword's size (the Rav's answer 16,
            # 17/11/2026; it was at \stamletter's 14pt, like a headword's first letter)
            return "stamletterinline"
        elif type == "subject_light":
            return "תערך"
        elif type == "sub-subject_light":
            return "תמשנה"
        elif type in ("definition_light", "unknown_light"):
            return "תהגדרה"
        elif type in ("bold_definition_light", "fake_sub-subject_light"):
            return "תהגדרהמודגשת"
        elif type == "source_light":
            return "תמקור"
        elif type == "s02Symbol":
            return "מעוין"
        elif type == "centered_meuyan":
            return "מעויןמרכזי"
        elif type == "section_title_secondary":
            return "my_section_title_secondary"
        else:
            if (
                    type
                    not in (
                    "new_line",
                    "footnote",
                    "footnote_recurrence",
                    "FootnoteReference",
            )
                    and "heading" not in type
            ):
                print("unknown latex_type: ", type)
            return "תקלה" + type

    def unite_lines(
            self, data, r_prev_line, r_line, prefix_to_new_line="", suffix_to_new_line=""
    ):
        print("unite_lines. removing: ", self.prev_line)

        # remove 'prev_line'
        self.latex_data = self.latex_data.replace(self.prev_line, "")
        data = data.replace(self.prev_line, "")

        # create united line
        if r_prev_line is not None:
            name = (
                    r_prev_line.group(2)
                    + " \\protect\\\\ "
                    + prefix_to_new_line
                    + r_line.group(2)
                    + suffix_to_new_line
            )
            simple_name = r_prev_line.group(2) + " " + r_line.group(2)
            line = "\\my%s{%s}{%s}" % (
                r_prev_line.group(1),
                name,
                self.get_section_short_name(simple_name),
            )
        else:
            r_prev_line = re.compile(r"\\my(\w+)\{(.*)\{(.*)\}\}(.*)").match(
                self.prev_line
            )
            line = r"\my%s{%s{%s}}%s" % (
                r_prev_line.group(1),
                r_prev_line.group(2),
                r_prev_line.group(3) + " \\protect\\\\ " + r_line.group(2),
                r_prev_line.group(4),
            )

        print("unite_lines. adding: ", line)

        return data, line

    def add_line_to_data(self, data, line):
        # this matches things of either kind:
        # \mychapter{a}{b}    # .group(1) = 'chapter'      , .group(2) = 'a', group(3) = '{b}', group(4) = 'b'
        # \mysubsection{a}    # .group(1) = 'mysubsection' , .group(2) = 'a', group(3) is None, group(4) is None
        if line.startswith(r"\my_section_title_secondary"):
            return self.add_subtitle(data, line)

        # (a chapter command may carry a subtitle as its optional argument, see add_subtitle)
        r = re.compile(r"\\my(\w+)(?:\[[^\]]*\])?\{([^{}]+)\}({([^{}]+)\})?", re.UNICODE)
        r_line = r.match(line)
        r_prev_line = r.match(self.prev_line)

        if (
                line.startswith("\\my")
                and self.prev_line.startswith("\\my")
                and line.split("{")[0] == self.prev_line.split("{")[0]
        ):
            if (
                    r_line.group(1) == r_prev_line.group(1)
                    and r_prev_line.group(2) != "מדורים"
            ):
                # we need to unite prev_line and line
                (data, line) = self.unite_lines(data, r_prev_line, r_line)

        if "°" in line:
            line = line.replace("°", "\\mycircle{°}")

        data += line
        self.prev_line = line
        return data

    def add_subtitle(self, data, line):
        """A section's subtitle (section_title_secondary: in Word 16pt, centered under the section heading -
        "הוראת האותיות / וענין התגים, הנקודות והטעמים" under "אותיות") becomes the optional argument of the
        chapter command just before it: milon.tex sets it on the chapter page, under the title, and keeps it
        out of the running header and the thumb. A second subtitle line joins the first.
        (Until Nov 2026 unite_lines merged it into the title itself, header and thumb included, and looked
        the merged name up in sections_info.csv, which reset the section's moto/intro flags; and the parser
        typed this text as a subject, printed as 10pt bold body text on the next page.)"""
        sub = re.match(r"\\my_section_title_secondary\{(.*)\}$", line, re.S).group(1).strip()
        chap = re.match(r"(\\my\w*chapter)(?:\[(.*?)\])?(\{.*)$", self.prev_line, re.S)
        assert chap, "a subtitle must follow a chapter heading: %r, after %r" % (line, self.prev_line)
        subs = (chap.group(2) + r" \protect\\ " if chap.group(2) else "") + sub
        new = "%s[%s]%s" % (chap.group(1), subs, chap.group(3))
        if self.prev_line in data:
            data = data.replace(self.prev_line, new)
        else:  # the heading was emitted with an earlier page
            assert self.prev_line in self.latex_data, self.prev_line
            self.latex_data = self.latex_data.replace(self.prev_line, new)
        self.prev_line = new
        return data

    def intro_heading(self, items, i):
        """A two-column introduction's opening heading line: the paragraph at items[i] when it is bold throughout (a
        subject-like type), at most 4 words and ends in ":" ("הגדרות מבוא:"); its TeX, its items (and the line
        breaks after it) skipped. None otherwise. The Rav, 3/12/2026, ledger 10.13: the left column "שתתחיל בגובה
        השורה של אישיות - מימין", the first entry under the heading."""
        js, line, text = [], "", ""
        for j in range(i, len(items)):
            t, x = items[j]
            if t == "new_line" or "heading" in t:
                break
            if t in NOTE_TYPES or "subject" not in t:
                return None
            js.append(j)
            line += "\\%s{%s}" % (self.latex_type(t), x)
            text += x
        text = text.strip()
        if not js or not text.endswith(":") or len(text.split()) > 4:
            return None
        self.skip_items.update(js)
        j = js[-1] + 1
        while j < len(items) and items[j][0] == "new_line":
            self.skip_items.add(j)
            j += 1
        return line

    def begin_moto(self):
        return """
        \\end{multicols}
        \\thispagestyle{empty}
        \\vspace*{\\dimexpr0.2cm+2\\milonpitch\\relax}
        \\begin{adjustbox}{minipage=8cm,margin=0pt \\smallskipamount,center}
        \\linespread{1.15}\\selectfont
        """
        # 3/12/2026, the Rav's round 10 (ledger 10.14, on פסוקים' motto): "להנמיך בשתי שורות ולהגדיל קצת את הרווח
        # בין השורות (שיהיה דומה יותר לעמוד המקביל בספר בהדפסה הקודמת)": two body lines lower, leading ×1.15

    def end_moto(self):
        return """
        \\end{adjustbox} 
        \\clearpage
        \\begin{multicols}{2}
        """

    def begin_moto_left_line(self):
        self.moto_line_is_left = True
        self.moto_line_was_left = True
        return "\\leftline{"

    def end_moto_left_line(self):
        self.moto_line_is_left = False
        return "}"

    def paragraph_text(self, items, i):
        """The text of the paragraph that opens at items[i] (a heading: its own text), or None when no paragraph
        opens there."""
        if i and items[i - 1][0] != "new_line" and "heading" not in items[i - 1][0]:
            return None
        if "heading" in items[i][0]:
            return items[i][1]
        out = []
        for t, x in items[i:]:
            if t == "new_line" or "heading" in t:
                break
            if t not in NOTE_TYPES:
                out.append(x)
        return "".join(out)

    def mark_part_back(self, data):
        """\\milonpartbacktrue before the last \\part-made title (\\mytitle, \\mychapter): its blank back is skipped,
        the back page holds what texer puts after it (layout_requests "back")."""
        for where in ("data", "latex"):
            s = data if where == "data" else self.latex_data
            at = max(s.rfind(c) for c in ("\\mytitle{", "\\mychapter{", "\\mychapter[", "\\mypartchapter{"))
            if at >= 0:
                # (global: it is set inside the columns' group, which the title's command ends)
                s = s[:at] + "\\global\\milonpartbacktrue\n" + s[at:]
                if where == "data":
                    return s
                self.latex_data = s
                return data
        raise AssertionError("a back page with no title page before it")

    def under_title(self, items, i):
        """Is the paragraph at items[i] a part title's line (layout "under")? The first paragraph after a part's title
        (heading_sub-section-newpage, parts.py), short (UNDER_WORDS), no headword in it, and an entry after it. The
        Rav's round 7, 7.14, of "ליקט את רובם הרב דוד לנדאו" under the third part's title: "לעמד שורה זו מתחת
        לשורה הקודמת במרכז, להתחיל את העמודות בשתי שורות למטה מזה"."""
        before = [t for t, _ in items[:i]]
        if "heading_sub-section-newpage" not in before or any(
                t != "new_line" and "heading" not in t for t in before):
            return False
        para = []
        j = i
        while j < len(items) and items[j][0] != "new_line" and "heading" not in items[j][0]:
            para.append(items[j])
            j += 1
        if any("subject" in t and not t.startswith("fake_") for t, _ in para):
            return False
        if len(" ".join(x for t, x in para if t not in NOTE_TYPES).split()) > UNDER_WORDS:
            return False
        nxt = next((t for t, x in items[j:] if t != "new_line" and x.strip()), "")
        return nxt.startswith("subject")

    def layout_request(self, data, items, i):
        """The Rav's layout requests (layout_requests.csv) at a paragraph's start: returns data."""
        type = items[i][0]
        if self.in_back and ("heading" in type or type in ("subject_normal", "subject_light")):
            # the back page ends at the next heading (whose command needs the columns closed) or entry
            data += "\n\\milonbackend\n" + ("" if "heading" in type else "\\milonbackcols\n")
            self.in_back = False
        text = self.paragraph_text(items, i)
        action = self.requests.action(text, heading="heading" in type) if text and text.strip() else None
        if self.in_intro and "heading" in type and action != "introend":
            logger.warning("an introduction ends at a heading, not at its page break: %r", text)
            action = "introend"
        if action == "introend":
            # the entries after an introduction open a page, under the section's title (the Rav, 2/12/2026, ledger
            # 8.7: "כן כך." to a new page after it; 8.15: "מכאן מתחיל עמוד חדש, והכותרת מעל העמוד: מצוות...")
            if self.in_intro:
                data = data.rstrip() + "\n\n\\milonintroend{%s}\n" % self.section_title
            elif self.in_section_intro:
                data += "\\newpage\\setfancyheadtitleboth{%s}\\resetfootnotecounter\n" % self.section_title
            self.in_intro = self.in_section_intro = False
            action = None
        elif self.intro_due and text and text.strip() and "heading" not in type \
                and type != "section_title_secondary":
            # a one-page introduction: on the title page's back, a clean page in two balanced columns, centered (the
            # Rav, 2/12/2026, ledger 8.8: "העמודים האלה אמורים להיות נקיים, בלא קווים מעל ובלא מספר לעמוד"; 8.13:
            # "לעמד את הגדרות המבוא בשני טורים"; 8.16: "לעמד אותו במרכזו. (כמו בעימוד בוורד. כמו בספר המודפס)");
            # a short one in one column (3/12/2026, ledger 9.8: "לעמד במרכז העמוד בעמודה אחת"), no tab (9.9)
            data = self.mark_part_back(data)
            head = None if self.intro_one_column else self.intro_heading(items, i)
            if head:
                # its opening heading line above the two columns (ledger 10.13)
                data += "\n\\milonintrobeginhead{%s}{%s}\n" % (self.section_title, head)
            else:
                data += "\n\\milonintrobegin%s{%s}\n" % ("[1]" if self.intro_one_column else "", self.section_title)
            self.intro_due, self.in_intro = False, True
        if action == "chapter" and type not in ("heading_sub-section", "heading_sub-section-bigger"):
            action = None       # a chapter's or a title's own heading: a title page already
        if action == "back" and (self.next_define_is_moto or self.next_define_ends_moto):
            action = None       # a motto: its own page already (the motto page)
        if action is None and text and self.under_title(items, i):
            action = "under"
        if action == "back":
            data = self.mark_part_back(data)
            data += "\n\\milonbackbegin\n"
            self.in_back = True
        elif action == "newpage":
            data = data.rstrip() + "\n\n\\milonnewpage\n"
        elif action == "end" and not (self.next_define_is_moto or self.next_define_ends_moto):
            # a line Word aligns to its end: flush left (ledger 11.13; a motto's lines have their own \leftline)
            data = data.rstrip() + "\n\n\\milonalignend "
        elif action == "chapter":
            self.heading_as_chapter = True
        elif action == "colheading":
            # the heading of Word's two-column list: above both columns, which start level under it, and the
            # running header of its pages up to the next newpage (the Rav, 2/12/2026, ledger 8.23: "להנמיך לגובה
            # השורה המקבילה בעמודה הימנית שיראה כמו בוורד"; 8.24: "רק כאן צ"ל: שמות הערכים")
            # Its lines up to Word's first empty paragraph go above the columns (the Rav's PDF of the list, round 15,
            # ledger 15.5: "שמות הערכים:", the legend "גופן זה מציין...", the empty line, then both columns level),
            # up to COLHEAD_LINES; with no empty paragraph so soon, the heading's line alone (as until 27/12/2026)
            lines, ends, nls = [], [], []
            j = i
            while j < len(items) and len(lines) < COLHEAD_LINES:
                line, k = "", j
                while k < len(items) and items[k][0] != "new_line" and "heading" not in items[k][0]:
                    if items[k][0] not in NOTE_TYPES:
                        line += "\\%s{%s}" % (self.latex_type(items[k][0]), items[k][1])
                    k += 1
                nl = 0
                while k < len(items) and items[k][0] == "new_line":
                    nl += items[k][1].count("\n")
                    k += 1
                lines.append(line)
                ends.append(k)
                nls.append(nl)
                if nl > 1 or k >= len(items) or "heading" in items[k][0]:
                    break
                j = k
            take = len(lines) if nl > 1 else 1
            nl = nls[take - 1]
            for k in range(i, ends[take - 1]):
                self.skip_items.add(k)      # its blank lines too: the command's own space (both columns level)
            pitch = self.requests.list_pitch(text)
            if pitch:
                data = data.rstrip() + "\n\n\\milonlistpitch{%gpt}" % pitch
            # (the white under it only where Word has a blank line after it: the Rav's DOCX of 23/12/2026 puts his
            # legend "גופן זה מציין..." right under "שמות הערכים:", the blank line after the legend)
            data = data.rstrip() + "\n\n\\miloncolheading[%d]{%s}{%s}\n\n" % (
                1 if nl > 1 else 0, "\\par\\noindent ".join(lines[:take]), text.strip().rstrip(":").strip())
        elif action == "under":
            # the paragraph goes into the part title's optional argument; its items are not printed here
            line = ""
            for j in range(i, len(items)):
                t, x = items[j]
                if t == "new_line" or "heading" in t:
                    break
                self.skip_items.add(j)
                if t not in NOTE_TYPES:
                    line += "\\%s{%s}" % (self.latex_type(t), x)
            m = re.match(r"\\mypartsubsection\{", self.prev_line)
            assert m, "a line under a part title must follow it: %r, after %r" % (text, self.prev_line)
            new = "\\mypartsubsection[{%s}]%s" % (line, self.prev_line[len("\\mypartsubsection"):])
            if self.prev_line in data:
                data = data.replace(self.prev_line, new)
            else:
                self.latex_data = self.latex_data.replace(self.prev_line, new)
            self.prev_line = new
        if self.in_back and text and text.strip():
            # a back page's line at Word's place (word_pages.back_layouts; the Rav, 2/12/2026, ledger 8.20, 8.22)
            line = self.requests.back_line(text)
            stripped = text.strip()
            if self.back_contents is not None and stripped[:1] in "-–":
                # a contents list under its heading ("התוכן:" then "- <title>" lines): a contents page's lines, a dot
                # leader and the part's page, two lines under the heading (the Rav, 3/12/2026, ledger 10.15: "להגביה
                # את זה ולקרב ל- התוכן: (שהמרווח ביניהם יהיה כשורה שתיים) גם כאן שיצויינו מספרי העמודים")
                js, _, _ = self.line_items(items, i)
                self.skip_items.update(js)
                name = stripped.lstrip("-–").strip()
                data = data.rstrip() + "\n\n\\milonbackconline{%.4f}{%d}{%s}{%s}\n" % (
                    self.back_contents, self.back_first, name, volume2.key(name))
                self.back_first = 0
                return data
            self.back_contents = None
            if line is not None:
                data = data.rstrip() + "\n\n\\milonbackline{%.4f}{%.4f}{%d}" % (line.top, line.indent,
                                                                                line.centered)
                if line.size > 11.5 and len(set(self.line_items(items, i)[1])) == 1:
                    # a line Word sets larger than the body's types (11pt and less: the parser's sizes) and in one
                    # look, at Word's size (ledger 10.16, on "התוכן:": "להגדיל את הגופן (בוורד הוא 12 לעומת המילה
                    # הערה: שהיא 10)")
                    js, types, plain = self.line_items(items, i)
                    self.skip_items.update(js)
                    bold = any("subject" in t or "bold" in t for t in types)
                    data += "\\milonsized{%g}{%d}{%s}\n" % (line.size, bold, plain.strip())
                if stripped.endswith(":"):
                    self.back_contents, self.back_first = line.indent, 1
        return data

    @staticmethod
    def line_items(items, i):
        """(the indexes, types and joined text of the items from items[i] to the next line break or heading), the
        footnote marks aside."""
        js, types, plain = [], [], ""
        for j in range(i, len(items)):
            t, x = items[j]
            if t == "new_line" or "heading" in t:
                break
            js.append(j)
            if t not in NOTE_TYPES:
                types.append(t)
                plain += x
        return js, types, plain

    def add_to_latex(self, para):
        data = ""
        self.skip_items = set()
        # the dash after a headword prints "-" (dashes.py, the Rav's 2/12/2026); the same items, one for one
        para = dict(para, items=dashes.headword_dashes(para["items"]))
        for i, (type, text) in enumerate(para["items"]):
            data = self.layout_request(data, para["items"], i)
            if i in self.skip_items:
                continue
            data = self.handle_moto(data, text, type)
            data = self.handle_intro(data, text, type)

            if "heading" in type and text.strip():
                data += '\n'
                clean_text = text.strip().replace("\n", " ")
                text = text.replace('\n', r'\\ ')
                if type == "heading_title":
                    self.get_section_short_name(clean_text)
                    if self.num_of_heading_titles == 0:
                        command = "\\mybookname"
                        # volume 1's own title page and its back before it (פתיחה's first page; the Rav, 3/12/2026,
                        # ledger 10.11); without input_dict/פתיחה.docx: none
                        title1 = volume2.volume1_title()
                        if title1:
                            data += "\n\\milonvolumeonefront{%s}\n" % title1
                            # the rest of פתיחה after its title page (docs/plan-front-matter.md; ledger 10.6)
                            data += front_matter.tex(front_matter.print_pages(),
                                                     index_pdf.first_number(index_pdf.source())) + "\n"
                    else:
                        command = "\\mytitle"
                    data = self.add_line_to_data(
                        data + "\n",
                        "%s{%s}{%s}" % (command, text, self.current_section["section"]),
                    )
                    self.num_of_heading_titles += 1
                elif type == "heading_section":
                    self.get_section_short_name(clean_text)
                    assert not (
                            self.current_section["moto"] and self.current_section["intro"]
                    )
                    self.section_title = text  # Word's heading, for the running header after an introduction
                    self.next_define_is_moto = self.current_section["moto"]
                    # the introduction, by Word's pages (word_pages.introductions; until 2/12/2026 by
                    # sections_info.csv's Intro? and End-of-intro columns, now unused: קבלה and אותיות only)
                    intro = None if self.next_define_is_moto else self.requests.intro_kind(clean_text)
                    if self.next_define_is_moto:
                        chapter_command = "mymotochapter"
                    elif intro == "introlong":
                        self.in_section_intro = True
                        chapter_command = "myintrochapter"
                    else:
                        self.intro_due = intro in ("intro", "intro1")
                        self.intro_one_column = intro == "intro1"
                        chapter_command = "mychapter"
                    if self.current_section["section"] == VOLUME2_FIRST and not self.volume_break:
                        # volume 2 starts here (milon.tex's \milonvolume): on its own line, outside the chapter
                        # command's (add_subtitle and unite_lines read that line)
                        self.volume_break = True
                        data += "\\milonvolume\n"
                        # its title page and contents, each with a blank back (volume2.py; the Rav's answer 32,
                        # 2/12/2026: as the old print). Without input_dict/שער לכרך ב.docx: none.
                        front = volume2.front()
                        if front:
                            data += "\\milonvolumefront{%s}{%s}\n" % front
                    data = self.add_line_to_data(
                        data,
                        "\\%s{%s}{%s}"
                        % (chapter_command, text, self.current_section["section"]),
                    )
                elif type in ("heading_sub-section", "heading_sub-section-bigger") and self.heading_as_chapter:
                    # a part's title printed as a chapter opens (layout_requests "chapter")
                    self.heading_as_chapter = False
                    data = self.add_line_to_data(data, "\\mypartchapter{%s}" % text.replace(r"\\ ", r"\protect\\ "))
                elif type in ("heading_sub-section", "heading_sub-section-bigger") \
                        and re.match(r"\\my\w*chapter\b", self.prev_line):
                    # right after a chapter's title: its subtitle, on the chapter page under the title, out of the
                    # running header (as Word has it: "עניינם, ונמשליהם" under "בעלי חיים"). The Rav, round 7
                    # (26/11/2026): "צריך לעבור לעמוד שנא מתחת לכותרת הראשית", and of the running header "צ"ל:
                    # בעלי חיים". Until then \mysubsection atop the first body page, and in the header.
                    data = self.add_subtitle(
                        data, "\\my_section_title_secondary{%s}" % text.replace(r"\\ ", r"\protect\\ "))
                elif type == "heading_sub-section-bigger":
                    data = self.add_line_to_data(data, "\\mysubsection{%s}" % (text))
                elif type == "heading_sub-section":
                    data = self.add_line_to_data(data, "\\mysubsection{%s}" % (text))
                elif type == "heading_sub-section-newpage":
                    # a part's title that opens a new page (parts.py, the Rav's answer 26)
                    # (its title over two lines when Word's is over two paragraphs: parts.Parts.continues)
                    data = self.add_line_to_data(data, "\\mypartsubsection{%s}" % text.replace("\n", r" \protect\\ "))
                elif type == "heading_letter":
                    if self.current_section["section"] == "מילון הראיה":
                        data = self.add_line_to_data(
                            data, "\\mylettertitle{%s}" % (text)
                        )
                    elif self.current_section["section"] == "פסוקים":
                        data = self.add_line_to_data(
                            data, "\\myletterweaktitle{%s}" % (text)
                        )
                    else:
                        data = self.add_line_to_data(
                            data, "\\myletterslave{%s}" % (text)
                        )

                data += "\n"

            elif type == "new_line":
                if (
                        self.next_define_ends_moto
                        and self.moto_line_is_left
                        and type == "new_line"
                ):
                    data += self.end_moto_left_line()

                data = data.strip() + "\n\n"
                if text.count("\n") > 1:
                    data += "\\paragraphs\n\n"

                if (
                        self.next_define_ends_moto
                        and not self.moto_line_is_left
                        and not self.moto_line_was_left
                        and type == "new_line"
                ):
                    # inside Moto - got to Left section
                    data += self.begin_moto_left_line()

            elif (
                    self.current_section["section"] == "אותיות"
                    and not self.in_section_intro
                    and type in ("subject_normal", "subject_small")
                    and re.search("[א-ת]", text)
            ):
                # every headword of the section opens with its first letter in Stam (\stamletter), the רצי"ה ones
                # too (subject_small prints as a headword, \צערך). The letter keeps its points (תּי״ו: the dagesh),
                # and a quote mark before it stays in the headword's font (״נו״ן״). Until Nov 2026 the Stam letter
                # was text[0] (the quote; a ת without its dagesh), only for subject_normal, and not for a headword
                # that repeated the one before it (the second אל״ף, בי״ת, יו״ד).
                before, letter, rest = re.match(
                    "([^א-ת]*)([א-ת][֑-ׇֽֿׁׂׅׄ]*)(.*)", text, re.S).groups()
                command = self.latex_type(type)
                if before:
                    data = self.add_line_to_data(data, "\\%s{%s}" % (command, before))
                data += "\\stamletter{%s}" % letter
                data = self.add_line_to_data(data, "\\%s{%s}" % (command, rest))

            elif type == "footnote":
                id = int(text)
                footnote = para["footnotes"][id]
                assert footnote["number_relative"] == id

                all_runs_list = []
                for foot_para in footnote["content"]:
                    foot_text = ""
                    if self.is_bold(foot_para):
                        foot_text += "\\%s{%s}" % ("textbf", foot_para["text"])
                    elif foot_para["style"] == "new_line":
                        foot_text += "\n\n\\noindent "
                    else:
                        foot_text += foot_para["text"]
                    all_runs_list.append(foot_text)

                # all_runs_text = "\\newline\n".join(all_runs_list)     #TODO when do we need newline?
                all_runs_text = "".join(all_runs_list)  # TODO is it good?
                # No empty line in a footnote: paragraph breaks at its end (new_line runs) and a space at the end
                # of the footnote or of one of its paragraphs. Until Nov 2026 the book's footnote 6 of "האבות"
                # ended with two empty lines, and footnote 28 on page תריח (whose text ends with a space and fills
                # its line) with one: white the PDF shows, found by qa/pagetest/check.py's line count (the
                # package reads every footnote's lines, milon.fnl)
                all_runs_text = re.sub(r"[ \t]+(?=\n\n\\noindent )", "", all_runs_text).rstrip()
                while all_runs_text.endswith("\\noindent"):
                    all_runs_text = all_runs_text[:-len("\\noindent")].rstrip()
                data = self.add_line_to_data(
                    data,
                    f"\\myfootnote{{{footnote['number_relative']}}}{{{all_runs_text}}}",
                )

            elif type in ("footnote_recurrence", "FootnoteReference"):
                if text.strip().isdigit():
                    data = self.add_line_to_data(data, f"\\footnotemark[{text.strip()}]")
                else:  # e.g. a lone space styled as a footnote reference: keep it as plain text
                    data = self.add_line_to_data(data, text)

            # elif is_subject(para, i):
            #     if not is_prev_subject(para, i):
            #         # tags.p()
            #         #tags.br()
            #         pass
            #     subject(html_doc, type, text)
            elif type == "centered_meuyan" and i + 1 < len(para["items"]) \
                    and para["items"][i + 1][0] in NOTE_TYPES:
                # a centered ◊ with a note on it (parse.py keeps the note with it): one centered paragraph, closed
                # after its notes (\מעויןמרכזיסוף, below). The Rav, round 7 (26/11/2026): "במרכז השורה ולא בצד".
                data = self.add_line_to_data(data, "\\מעויןמרכזיהערה{%s}" % text)
                self.meuyan_note_open = True

            else:
                # regular(type, text)
                if SOURCE_TIE and type.startswith("source"):
                    text = SOURCE_TAIL.sub(r"\1~\2", text.rstrip()) + text[len(text.rstrip()):]
                data = self.add_line_to_data(
                    data, "\\%s{%s}" % (self.latex_type(type), text)
                )

            if self.meuyan_note_open and (i + 1 == len(para["items"]) or para["items"][i + 1][0] not in NOTE_TYPES):
                data += "\\מעויןמרכזיסוף\n"
                self.meuyan_note_open = False

        if self.moto_line_is_left and "leftline" not in data:
            data += self.end_moto_left_line()

        self.latex_data += data

    def handle_moto(self, data, text, type):
        if (self.next_define_is_moto and type not in ("new_line", "section_title_secondary")
                and "heading" not in type and text.strip()):
            # starting Moto: the first content after a moto chapter heading, whatever its type
            # (until Oct 2025 the motto was a subject; in the current DOCX it is plain text)
            data += self.begin_moto()
            self.next_define_is_moto = False
            self.next_define_ends_moto = True
            self.moto_line_is_left = False
            self.moto_line_was_left = False
        elif (
                ("heading" in type and text.strip()) or self.latex_type(type) in ("ערך", "צערך")
        ) and self.next_define_ends_moto:
            # ending Moto (close a pending \leftline first: its closing new_line may have been the
            # trailing new_line that merge_paras strips from the end of the previous page)
            if self.moto_line_is_left:
                data += self.end_moto_left_line()
            data += self.end_moto()
            self.next_define_is_moto = False
            self.next_define_ends_moto = False
            self.moto_line_is_left = False
            self.moto_line_was_left = False
        return data

    # CSV has too many layers of " protection - it's better just to strip them of...
    def csv_text_compare(self, a, b):
        return a.strip().replace('"', "") == b.strip().replace('"', "")

    def handle_intro(self, data, text, type):
        # The end of an introduction is layout_request's "introend" (word_pages.introductions, 2/12/2026). Until then
        # here, by sections_info.csv's End-of-intro columns (קבלה and אותיות only). The header after it is the
        # section's full title, as the chapter command's own (\setfancyheadtitleboth{#2}): the Rav, 2/12/2026 (ledger
        # 8.9), of the header after קבלה's introduction: "צ"ל: מונחי קבלה ונסתר". Until then the csv's short name
        # ("קבלה"), the name of its tab.
        return data

    def run_xelatex(self, f, check=True):
        subprocess.run(
            [
                "xelatex",
                "-file-line-error",
                "-max-print-line=200",
                "-interaction=nonstopmode",
                f,
            ],
            check=check,
        )

    def close_latex(self):
        for m in self.requests.missing():
            logger.warning(f"layout_requests.csv: no paragraph starts with {m!r} (the DOCX changed? the Rav's "
                           f"request is not applied)")
        self.latex_data = self.latex_data.replace('"', "״")
        self.latex_data = self.latex_data.replace("'", "׳")
        self.latex_data = re.sub(r"־+", r"\\hebrewmakaf ", self.latex_data)
        self.latex_data = direction_commands(self.latex_data)
        # every body paragraph's fourth word from the end, for milonpage's widow rule (the Rav's answer 12,
        # 17/11/2026: a paragraph's last line may open the left column when it has four words or more)
        self.latex_data = widowmarks.mark_all(self.latex_data)
        # every section's title writes its page to milon.aux, for volume 2's contents (volume2.add_keys)
        self.latex_data = volume2.add_keys(self.latex_data)
        # a reference to the book's own pages prints this build's (pagerefs.py; the Rav, 28/12/2026)
        self.latex_data = pagerefs.resolve(self.latex_data)
        # the sources index after the appendices: the old print's pages (sources_index.py), its quote marks as the
        # book's; after the widow marks, which are the body's
        if getattr(self, "sources", False):
            if sources_index.ensure():
                src = sources_index.tex(sources_index.read())
                self.latex_data += "\n" + src.replace('"', "״").replace("'", "׳")
            else:
                logger.warning("no sources index: neither %s nor %s", sources_index.TSV, sources_index.RAV_PDF)

        os.chdir("tex")
        with open("content.tex", "a", encoding="utf-8") as latex_file:
            latex_file.write(self.latex_data)

        assert "\\תקלה" not in self.latex_data, "there is a תקלה in the tex file"

        # twice because of thumb-indices
        self.run_xelatex("milon.tex", check=False)
        self.run_xelatex("milon.tex")
        cut_volumes("milon.aux", "milon.pdf")
        #        os.startfile("milon.pdf")
        #        os.startfile("milon.tex")
        os.chdir("..")


def create_pdf(parsed_data, rules=(), sources=False):
    """rules: word_pages.layout_rules of the DOCX (the layout the book takes from Word's pages). sources: the book's
    end is here: its sources index after the appendices (sources_index.py; the Rav's round 15, ledger 15.2)."""
    processor = LatexProcessor(rules)
    processor.open_latex()
    for para in parsed_data:
        processor.add_to_latex(para)
    processor.sources = sources
    processor.close_latex()
