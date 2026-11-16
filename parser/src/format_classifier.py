"""Classify DOCX runs by their effective formatting: what Word shows, not how Word stores it.

Replaces styles.csv + the legacy fallback chain (styles.py / fixers.py). Those keyed on raw run
attributes (style id, direct b/bCs/sz/szCs, rFonts hints...), so every invisible variation needed a
new row, and some rows depended on markers with no visual effect (rFonts w:hint="cs", which Word adds
by keyboard language). Here a run's font, size and weight are resolved the way Word resolves them
(run -> character style chain -> paragraph style chain -> document defaults) and looked up in
formats.csv, a table of ~20 rows. Context is left to parse.analyze_and_fix as before (real/fake
headwords, sources in [...], circles), plus one rule here:

  רצי"ה headword: a bold phrase smaller than 11pt at the start of a line, whose following text is
  9pt regular (רצי"ה text), is a headword of רצי"ה material -> subject_small (printed as a headword).

And a letter in a Stam font (section אותיות) is either the first letter of the word after it, a
headword (דל"ת: "ד" in Stam, "ל"ת" 11pt bold), and takes that word's type, or a letter of its own
("(ם)") -> stam_letter.
"""
import csv
import logging
import re
from typing import Dict, List, Optional, Tuple

from docx.oxml.ns import qn

logger = logging.getLogger(__name__)

HEB = re.compile(r"[א-ת]")
NIKUD_ONLY = re.compile(r"[֑-ׇ]+")
OPENERS = re.compile(r"[\[(<]")
GLUE = re.compile(r"[ \t,\"'°־״׳]*")  # what may sit inside a phrase without splitting it (not a dash)
FALSE = {"0", "false", "off", "none"}
FOOTNOTE_REFERENCE_STYLES = {"a3", "FootnoteReference"}
STAM = "Stam"  # a Stam font (Guttman Stam): the letters of section אותיות
WORD_GOES_ON = re.compile(r"[\"'״׳]?[א-ת]")  # a run that continues the word before it (ה + "א)
DEFAULT_SIZE = 10.0  # Word's size when no level of the style hierarchy sets szCs

Format = Tuple[str, float, bool]  # (font, size in pt, bold) as Word shows it for Hebrew text


class StyleResolver:
    """Effective complex-script size/bold/font of a run, following Word's inheritance."""

    def __init__(self, document):
        # python-docx's styles.get_by_id()/paragraph.style rescan all styles on every call (too slow for
        # a whole book), so work on the raw XML with one lookup table and a cache per (style, property)
        self.cache: Dict[Tuple[str, str], object] = {}
        root = document.styles.element
        self.default_rpr = root.find(qn("w:docDefaults") + "/" + qn("w:rPrDefault") + "/" + qn("w:rPr"))
        self.styles = {s.get(qn("w:styleId")): s for s in root.findall(qn("w:style"))}
        self.default_para_style = next((sid for sid, s in self.styles.items()
                                        if s.get(qn("w:type")) == "paragraph"
                                        and s.get(qn("w:default")) in ("1", "true")), None)

    @staticmethod
    def _prop(rpr, prop):
        """Value of one property in an rPr element, or None if it isn't set there."""
        if rpr is None:
            return None
        if prop == "size":
            # Hebrew text is sized by szCs only: a run with sz but no szCs shows at the inherited szCs
            # (verified against Word's own PDF export)
            el = rpr.find(qn("w:szCs"))
            return None if el is None else int(el.get(qn("w:val"))) / 2
        if prop == "bold":
            el = rpr.find(qn("w:bCs"))
            if el is None:
                return None
            v = el.get(qn("w:val"))
            return v is None or v.lower() not in FALSE
        if prop == "font":
            el = rpr.find(qn("w:rFonts"))
            return None if el is None else el.get(qn("w:cs"))
        raise KeyError(prop)

    def _style_value(self, style_id, prop):
        """Value from a style and its basedOn chain (None if the chain doesn't set it)."""
        key = (style_id, prop)
        if key not in self.cache:
            val, seen, sid = None, set(), style_id
            while sid and sid not in seen and sid in self.styles:
                seen.add(sid)
                st = self.styles[sid]
                val = self._prop(st.find(qn("w:rPr")), prop)
                if val is not None:
                    break
                based = st.find(qn("w:basedOn"))
                sid = based.get(qn("w:val")) if based is not None else None
            self.cache[key] = val
        return self.cache[key]

    def resolve(self, run, paragraph, prop):
        rpr = run._r.rPr
        val = self._prop(rpr, prop)
        if val is not None:
            return val
        rstyle = rpr.find(qn("w:rStyle")) if rpr is not None else None
        if rstyle is not None:
            val = self._style_value(rstyle.get(qn("w:val")), prop)
            if val is not None:
                return val
        ppr = paragraph._p.pPr
        pstyle = ppr.find(qn("w:pStyle")) if ppr is not None else None
        val = self._style_value(pstyle.get(qn("w:val")) if pstyle is not None else self.default_para_style, prop)
        if val is not None:
            return val
        return self._prop(self.default_rpr, prop)

    def format(self, run, paragraph) -> Format:
        return (self.resolve(run, paragraph, "font") or "?",
                self.resolve(run, paragraph, "size") or DEFAULT_SIZE,
                bool(self.resolve(run, paragraph, "bold")))


def _rstyle(run) -> Optional[str]:
    rpr = run._r.rPr
    el = rpr.find(qn("w:rStyle")) if rpr is not None else None
    return el.get(qn("w:val")) if el is not None else None


class FormatClassifier:
    def __init__(self, document, table: str = "formats.csv"):
        self.resolver = StyleResolver(document)
        self.rows = []  # (kind, font|None, size, bold|None, centered)
        with open(table, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                self.rows.append((r["kind"], None if r["font"] == "*" else r["font"], float(r["size"]),
                                  None if r["bold"] == "*" else r["bold"] == "1", r["centered"] == "1"))
        self.misses: Dict[Format, List[str]] = {}

    def kind(self, fmt: Format, centered: bool, text: str) -> str:
        font, size, bold = fmt
        for want_centered in ((True, False) if centered else (False,)):
            for kind, f, s, b, c in self.rows:
                if c == want_centered and s == size and (b is None or b == bold) and (f is None or f == font):
                    if f is None and font == "Miriam" and not kind.startswith("heading"):
                        continue  # Miriam (תלמידים) has its own rows
                    return kind
        return self._fallback(fmt, text)

    def _fallback(self, fmt: Format, text: str) -> str:
        """A format the table doesn't know: the nearest body type by size, and remember it for the report."""
        font, size, bold = fmt
        if HEB.search(text):
            samples = self.misses.setdefault(fmt, [])
            if len(samples) < 5:
                samples.append(text.strip()[:40])
        if font == "Miriam":
            if bold:
                return "subject_light" if size >= 9 else "sub-subject_light"
            return "definition_light" if size >= 8 else "source_light"
        if bold:
            return "subject_normal" if size >= 11 else "sub-subject_normal" if size >= 10 else "sub-subject_small"
        return "definition_normal" if size >= 10 else "definition_small" if size >= 9 else "source_small"

    def classify(self, paragraph) -> List[str]:
        runs = paragraph.runs
        centered = paragraph.alignment is not None and int(paragraph.alignment) == 1
        fmts = [self.resolver.format(r, paragraph) for r in runs]
        kinds = []
        prev = None  # index of the last run with visible text
        in_source = False  # inside an open [...]
        for k, (run, fmt) in enumerate(zip(runs, fmts)):
            text = run.text
            if _rstyle(run) in FOOTNOTE_REFERENCE_STYLES:
                kinds.append("FootnoteReference")
            elif STAM in fmt[0] and HEB.search(text):
                kinds.append("stam_letter")  # see _stam()
            elif prev is not None and NIKUD_ONLY.fullmatch(text):
                kinds.append(kinds[prev])  # a vowel point drawn on the previous run's letter
            elif (in_source and prev is not None and not HEB.search(text) and text.strip()
                  and "\n" not in text and "[" not in text and fmt[2] == fmts[prev][2]
                  and (fmt[0] == "Miriam") == (fmts[prev][0] == "Miriam")
                  and kinds[prev] != "FootnoteReference"):
                # digits/punctuation inside a [...] source belong to it, even when set smaller
                # ("[רצי"ה א"ש יא הערה 18]" with an 8pt "18" in a 9pt source)
                kinds.append(kinds[prev])
            else:
                kinds.append(self.kind(fmt, centered, text))
            if text.strip():
                prev = k
            if "[" in text or "]" in text:
                in_source = text.rfind("[") > text.rfind("]")
        self._stam(runs, kinds)
        self._sandwiched(runs, kinds)
        self._rzia_headword(runs, fmts, kinds)
        return kinds

    @staticmethod
    def _stam(runs, kinds) -> None:
        """A Stam letter that opens the word after it is part of that word: in section אותיות the DOCX sets a
        headword's first letter in Guttman Stam ("ד" 11pt, "ל"ת" 11pt bold), and the letter takes the
        headword's type, so the headword stays whole and texer gives it its Stam letter (\\stamletter) like
        every headword of the section. Until Nov 2026 a Stam letter was typed by its size and weight: an 11pt
        regular one became text, and 24 of the 27 letter headwords (from דל"ת on) printed a plain 10pt letter
        and the rest of the headword as bold text. A Stam letter on its own ("(ם)") stays stam_letter."""
        for k in range(len(runs) - 1, -1, -1):  # from the end: a Stam letter before another takes its new type
            if kinds[k] != "stam_letter":
                continue
            nxt = next((j for j in range(k + 1, len(runs)) if runs[j].text), None)
            last = NIKUD_ONLY.sub("", runs[k].text)[-1:]  # the letter, without its points
            if (nxt is not None and HEB.search(last) and WORD_GOES_ON.match(runs[nxt].text)
                    and kinds[nxt] != "FootnoteReference"):
                kinds[k] = kinds[nxt]

    @staticmethod
    def _sandwiched(runs, kinds) -> None:
        """Spaces and punctuation between two runs of one type take that type ("גשמים¹, הבאים מיסוד
        המים": the comma, footnote and space don't split the headword)."""
        lettered = [k for k, r in enumerate(runs) if HEB.search(r.text)]
        for a, b in zip(lettered, lettered[1:]):
            if b - a > 1 and kinds[a] == kinds[b]:
                for k in range(a + 1, b):
                    if GLUE.fullmatch(runs[k].text) and kinds[k] != "FootnoteReference":
                        kinds[k] = kinds[a]

    @classmethod
    def _rzia_headword(cls, runs, fmts, kinds) -> None:
        """A 10pt bold phrase opening a line, whose text goes on in 9pt regular, is the headword of a
        רצי"ה entry. (9pt bold at a line start is a numbered sub-item - "ב. ריהטא" - not a headword.)"""
        start = 0
        for k, r in enumerate(runs):
            if "\n" in r.text:
                cls._rzia_line(runs, fmts, kinds, start, k)
                start = k + 1
        cls._rzia_line(runs, fmts, kinds, start, len(runs))

    @staticmethod
    def _rzia_line(runs, fmts, kinds, lo, hi) -> None:
        lettered = [k for k in range(lo, hi) if HEB.search(runs[k].text)]
        if not lettered:
            return
        first = lettered[0]
        font, size, bold = fmts[first]
        if not (bold and size == 10 and font != "Miriam" and kinds[first] == "sub-subject_normal"):
            return
        # the head: the lettered runs set like the first one, up to the first run set otherwise
        end = next((k for k in lettered if fmts[k] != fmts[first]), None)
        if end is None:
            return
        # the entry's text: the first regular (non-bold) lettered run after the head; a bold
        # sub-headword in between ("אורות" - (עניינו של ספר אורות) - ...) doesn't count
        text = next((k for k in lettered if k >= end and not fmts[k][2]), None)
        if text is None or fmts[text][1:] != (9.0, False) or kinds[text] != "definition_small":
            return
        for k in range(lo, end):  # including an opening quote, vowel points, punctuation in the head
            if kinds[k] == "sub-subject_normal":
                kinds[k] = "subject_small"

    def report(self) -> None:
        for fmt, samples in sorted(self.misses.items()):
            logger.warning(f"formats.csv has no row for {fmt}: e.g. {samples}")
