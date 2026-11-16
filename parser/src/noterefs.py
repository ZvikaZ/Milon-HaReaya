"""Footnote cross references: a note's number mentioned again in the text, as a superscript number.

In the DOCX such a mark is a NOTEREF field (Word shows the number of the note inside the field's bookmark) or, twice,
a number typed by hand. Its digits are the note's number in Word's numbering, which restarts at every Word section
(settings.xml: numRestart eachSect). The book numbers notes per parser page (a chapter or a letter: parse.py), so
the mark must print its note's number in the book. Until Nov 2026 texer printed Word's digits (\\footnotemark[n]):
17 of the 90 marks named another note of their page, or none (Word's 44 for the book's 1, after a letter).

Usage: NoteRefs(document) before the paragraph loop; marker(run) gives the text of a recurrence item (a marker
naming the note), resolve(pages) replaces the markers by the book's numbers once every page holds its notes (a
mark can come before its note). qa/footnote_refs.py checks the printed numbers against the DOCX.
"""
import logging
import re
from typing import Dict, List, Optional

from docx.oxml.ns import qn

log = logging.getLogger(__name__)

MARKER = re.compile(r"⟦(-?\d+):(\d+)⟧")  # ⟦note id:Word's digits⟧, in a footnote_recurrence item's text


class NoteRefs:
    def __init__(self, document):
        body = document.element.body
        bookmarks: Dict[str, str] = {}      # open bookmark id -> name
        notes_of: Dict[str, List[int]] = {}  # bookmark name -> the note ids referenced inside it
        fields: List[list] = []              # open fields: [instruction, in its result, its number]
        field_run: Dict[object, tuple] = {}  # a run of a NOTEREF field's result -> (the field's number, its bookmark)
        self.field_digits: Dict[int, str] = {}  # a field's number -> Word's digits (its result can be two runs)
        count = 0
        self.section_of: Dict[object, int] = {}  # body paragraph -> its Word section
        self.section_notes: Dict[int, List[int]] = {}
        section, ends_here = 0, False
        for child in body.iterchildren(qn("w:p")):
            if ends_here:
                section, ends_here = section + 1, False
            self.section_of[child] = section
            for el in child.iter():
                tag = el.tag
                if tag == qn("w:bookmarkStart"):
                    bookmarks[el.get(qn("w:id"))] = el.get(qn("w:name"))
                elif tag == qn("w:bookmarkEnd"):
                    bookmarks.pop(el.get(qn("w:id")), None)
                elif tag == qn("w:footnoteReference"):
                    note = int(el.get(qn("w:id")))
                    self.section_notes.setdefault(section, []).append(note)
                    for name in bookmarks.values():
                        notes_of.setdefault(name, []).append(note)
                elif tag == qn("w:fldChar"):
                    kind = el.get(qn("w:fldCharType"))
                    if kind == "begin":
                        count += 1
                        fields.append(["", False, count])
                    elif kind == "separate" and fields:
                        fields[-1][1] = True
                    elif kind == "end" and fields:
                        fields.pop()
                elif tag == qn("w:instrText") and fields and not fields[-1][1]:
                    fields[-1][0] += el.text or ""
                elif tag == qn("w:r") and fields and fields[-1][1]:
                    instr = fields[-1][0].split()
                    if len(instr) > 1 and instr[0] == "NOTEREF":
                        fid = fields[-1][2]
                        field_run[el] = (fid, instr[1])
                        self.field_digits[fid] = self.field_digits.get(fid, "") + "".join(
                            t.text or "" for t in el.iter(qn("w:t"))).strip()
                elif tag == qn("w:sectPr"):
                    ends_here = True  # a section ends with the paragraph whose properties hold its sectPr
        # (the elements are the dict's keys: lxml keeps one proxy per node while it lives, so python-docx's runs
        # find them)
        self.field_of = {r: fid for r, (fid, _) in field_run.items()}
        self.field_target = {r: notes_of[name][0] for r, (_, name) in field_run.items() if notes_of.get(name)}
        self.marked = set()  # the fields whose marker is made: a field gets one, on its first run

    def target(self, run) -> Optional[int]:
        """The id of the note a recurrence run names: the field's, or for digits typed by hand the note with that
        number in Word's numbering of the run's section."""
        if run.element in self.field_of:
            return self.field_target.get(run.element)
        p = run.element.getparent()
        while p is not None and p not in self.section_of:
            p = p.getparent()
        notes = self.section_notes.get(self.section_of.get(p), [])
        n = int(run.text.strip())
        return notes[n - 1] if 0 < n <= len(notes) else None

    def marker(self, run) -> str:
        """The text of a recurrence item: a marker naming the note, or Word's digits when no note is found. A
        field's number can be split over runs ("2", "4"): its first run carries the marker of the whole, the
        others nothing (until this was so, they were two markers, "2424")."""
        digits = run.text.strip()
        fid = self.field_of.get(run.element)
        if fid is not None:
            if fid in self.marked:
                return ""
            self.marked.add(fid)
            digits = self.field_digits[fid]
        note = self.target(run)
        if note is None:
            log.warning("footnote cross reference %r: no note found, printed as Word shows it", digits)
            return digits
        return f"⟦{note}:{digits}⟧"

    @staticmethod
    def resolve(pages) -> None:
        """Replace every marker by its note's number in the book (the page's footnotes: number_abs -> its
        number). A note in another parser page can't be named by its number: Word's digits stay, and a warning."""
        changed = total = 0
        for page in pages:
            number = {fn["number_abs"]: rel for rel, fn in page["footnotes"].items()}

            def book_number(m):
                nonlocal changed, total
                note, word = int(m.group(1)), m.group(2)
                total += 1
                if note not in number:
                    log.warning("footnote cross reference %s in %r names note %d of another chapter or letter: "
                                "printed as Word shows it", word, page["name"], note)
                    return word
                changed += str(number[note]) != word
                return str(number[note])

            page["items"] = [(t, MARKER.sub(book_number, x) if t in ("footnote_recurrence", "FootnoteReference")
                              else x) for t, x in page["items"]]
        log.info("%d footnote cross references, %d of them numbered otherwise than in Word", total, changed)
