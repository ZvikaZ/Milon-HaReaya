"""The dash after a headword prints as the standard "-" (the Rav, 2/12/2026, ledger 8.12): "אולי אפשר לתת הוראה גורפת
שלעולם אחרי מושג במקף יהיה הסטנדרטי כאן, ולא הארוך הזה (שיש בוורד נטייה להקפיץ אותו בלא שבקשו זאת)". Word's
AutoFormat turns a typed "-" between spaces into "–" (U+2013), and the DOCX holds both after headwords.

The rule: an en or em dash (U+2013, U+2014) that follows a headword's text (an item whose type holds "subject": a
headword, a sub-headword, their fake_/lead_ forms), with only spaces between, in the same paragraph, becomes "-".
Only that first dash: in "headword – phrase – text" the second one stays as Word has it. Not the makaf (U+05BE).

The parse keeps Word's text (debug.json = Word); texer and webber apply this to what they print.
"""
import re

LONG = "–—"
NOTE_TYPES = ("footnote", "FootnoteReference", "footnote_recurrence")
_LEAD = re.compile(r"^(\s*)[%s]" % LONG)
_TAIL = re.compile(r"[%s](\s*)$" % LONG)


def is_headword(type: str) -> bool:
    return "subject" in type and "heading" not in type


def headword_dashes(items):
    """A copy of a page's items [(type, text), ...] with the dash after every headword made "-"."""
    out = list(items)
    for i, (type, text) in enumerate(out):
        if not is_headword(type) or not text.strip():
            continue
        if _TAIL.search(text):  # the dash inside the headword's own run ("אורות –")
            out[i] = (type, _TAIL.sub(r"-\1", text))
            continue
        # the next item that holds more than spaces, in this paragraph (a note's mark on the headword aside)
        for j in range(i + 1, len(out)):
            ntype, ntext = out[j]
            if ntype == "new_line":
                break
            if not ntext.strip() or ntype in NOTE_TYPES:
                continue
            if not is_headword(ntype) and _LEAD.match(ntext):
                out[j] = (ntype, _LEAD.sub(r"\1-", ntext, count=1))
            break
    return out
