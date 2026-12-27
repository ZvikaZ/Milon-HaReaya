"""Which text Word prints left to right in a Hebrew paragraph, so that the book prints it the same way.

Word orders a paragraph's characters by Unicode's bidi algorithm, with one addition of its own (ECMA-376
17.3.2.30, rtl): in a run marked w:rtl, a character that has no direction of its own (a space, a comma, an
apostrophe, a hyphen, a digit) is right to left. Nearly every run of this DOCX is w:rtl; the runs of a Latin
phrase pasted from elsewhere are not. So in "ה- Ecce homo, ״הנה האיש״" the space inside "Ecce homo" belongs to
the phrase (its run isn't rtl), and the comma after it, in an rtl run, belongs to the Hebrew: Word prints it to
the left of the phrase. In "ero'Panth" the apostrophe sits in an rtl run: Word prints "Panth'ero".

XeTeX knows nothing of runs: it prints each word (whatever lies between two spaces) in one direction, so until
Nov 2026 the book printed "Ecce homo," with its comma on the phrase's right, before it for a reader of Hebrew,
and "ero׳Panth" (qa/text_oracle.py found 6 such places in the footnotes).

isolate() takes a paragraph's runs (text, rtl) and puts every stretch Word prints left to right between LRI and
PDI, Unicode's marks for it; texer prints such a stretch in \\LRE{...} (left to right, a line may break inside
it), db_updater drops the marks. Resolution, after Unicode's rules W1, W7 and N1, on what Word shows:
- a Latin letter (or any strong left-to-right character) is left to right, in any run;
- in a run that isn't rtl, a digit after a left-to-right letter (W7: "Vol. 2"), and a mark between two
  left-to-right characters (N1: the space of "Ecce homo", the hyphen of "Meta-thronos");
- in an rtl run nothing else is.
A mark at a stretch's end goes to the Hebrew (N1 with the paragraph's direction): never inside the stretch.
"""
import unicodedata
from typing import Dict, List, Optional, Sequence, Tuple

LRI, PDI = "⁦", "⁩"
# edition.py's mark of the 7th edition's text, from the same block (U+2067, U+2068), which isolate() leaves unused:
# every reader that drops U+2066-2069 drops it too
SEVEN, SEVEN_END = "\u2067", "\u2068"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
FALSE = ("0", "false", "off")


def strip(text: str) -> str:
    """The text without the marks isolate() and edition.py add."""
    return text.replace(LRI, "").replace(PDI, "").replace(SEVEN, "").replace(SEVEN_END, "")


class Directions:
    """w:rtl of a run as Word resolves it: the run's own rPr, its character style's chain, its paragraph
    style's chain, the document defaults. Works on the XML (python-docx's run._r and paragraph._p are lxml
    elements), so the parser and the checks that read the XML share it."""

    def __init__(self, styles_root):
        self.styles = {s.get(W + "styleId"): s for s in styles_root.iter(W + "style")}
        self.default_para_style = next((sid for sid, s in self.styles.items()
                                        if s.get(W + "type") == "paragraph"
                                        and (s.get(W + "default") or "").lower() in ("1", "true")), None)
        defaults = styles_root.find(f"{W}docDefaults/{W}rPrDefault/{W}rPr")
        self.default = self._own(defaults)
        self.cache: Dict[Optional[str], Optional[bool]] = {}

    @staticmethod
    def _own(rpr) -> Optional[bool]:
        el = rpr.find(W + "rtl") if rpr is not None else None
        if el is None:
            return None
        return (el.get(W + "val") or "true").lower() not in FALSE

    def _style(self, sid) -> Optional[bool]:
        if sid not in self.cache:
            val, seen, cur = None, set(), sid
            while cur and cur not in seen and cur in self.styles:
                seen.add(cur)
                st = self.styles[cur]
                val = self._own(st.find(W + "rPr"))
                if val is not None:
                    break
                based = st.find(W + "basedOn")
                cur = based.get(W + "val") if based is not None else None
            self.cache[sid] = val
        return self.cache[sid]

    def rtl(self, r, p) -> bool:
        """r: a w:r element, p: its w:p."""
        rpr = r.find(W + "rPr")
        val = self._own(rpr)
        if val is None and rpr is not None:
            rstyle = rpr.find(W + "rStyle")
            if rstyle is not None:
                val = self._style(rstyle.get(W + "val"))
        if val is None:
            ppr = p.find(W + "pPr")
            pstyle = ppr.find(W + "pStyle") if ppr is not None else None
            val = self._style(pstyle.get(W + "val") if pstyle is not None else self.default_para_style)
        if val is None:
            val = self.default
        return bool(val)


def ltr_flags(runs: Sequence[Tuple[str, bool]]) -> List[bool]:
    """For every character of the runs (text, rtl), in order: does Word print it left to right."""
    chars = [(ch, rtl) for text, rtl in runs for ch in text]
    n = len(chars)
    kind = []
    for ch, _ in chars:
        b = unicodedata.bidirectional(ch)
        kind.append("L" if b == "L" else "R" if b in ("R", "AL") else "EN" if b == "EN" else
                    "NSM" if b == "NSM" else "N")
    for k in range(n):  # W1: a combining mark is what it sits on
        if kind[k] == "NSM":
            kind[k] = kind[k - 1] if k else "R"
    strong: Optional[str] = None  # W7: a digit after a left-to-right letter, in a run that isn't rtl
    for k in range(n):
        if kind[k] in ("L", "R"):
            strong = kind[k]
        elif kind[k] == "EN" and strong == "L" and not chars[k][1]:
            kind[k] = "L"
    nxt = ["R"] * (n + 1)  # the next strong direction (the paragraph's, R, at its end), digits as R (N1)
    for k in range(n - 1, -1, -1):
        nxt[k] = kind[k] if kind[k] in ("L", "R") else "R" if kind[k] == "EN" else nxt[k + 1]
    out, prev = [], "R"
    for k in range(n):
        if kind[k] == "L":
            out.append(True)
            prev = "L"
            continue
        if kind[k] in ("R", "EN"):
            prev = "R"
        out.append(kind[k] == "N" and not chars[k][1] and prev == "L" and nxt[k + 1] == "L")
    return out


def isolate(runs: Sequence[Tuple[str, bool]]) -> List[str]:
    """The runs' texts with every left-to-right stretch between LRI and PDI (a stretch may span runs: LRI goes
    in the run of its first character, PDI in the run of its last)."""
    if not any(unicodedata.bidirectional(ch) == "L" for ch in {c for text, _ in runs for c in text}):
        return [text for text, _ in runs]  # (all Hebrew: the usual paragraph, skip the work)
    flags = ltr_flags(runs)
    n = len(flags)
    out, k = [], 0
    for text, _ in runs:
        piece = []
        for ch in text:
            if flags[k] and (k == 0 or not flags[k - 1]):
                piece.append(LRI)
            piece.append(ch)
            if flags[k] and (k == n - 1 or not flags[k + 1]):
                piece.append(PDI)
            k += 1
        out.append("".join(piece))
    return out


def isolate_paragraph(directions: Directions, p, runs) -> List[str]:
    """python-docx (or docx_fork_ludoo) runs of the paragraph p: their texts with the marks."""
    return isolate([(r.text, directions.rtl(r._r, p._p)) for r in runs])
