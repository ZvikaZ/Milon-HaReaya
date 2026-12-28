"""A reference to the book's own pages, printed with the pages the entry and its note are on in this build (the Rav,
28/12/2026: "לציין את העמוד המדויק בהערה ביחס לר"י אביב"י במכתבים שבסוף הספר"; the DOCX keeps the old print's
pages, "רצא-רצג", which the one volume moved).

A reference reads "לעיל עמ׳ <pages>, במדור <section>, ״<headword>״" and may go on ", ובהערה <n> שם". texer's text
gets \\milonlabel{key} after that section's headword and at the end of its note n, and the pages become
\\milonpagerange{first}{last}{as written}: the headword's page, through the note's last page when it ends further on
(milon.tex reads them back from milon.aux on the next xelatex pass, the DOCX's pages until then). A reference whose
section or headword is not found stays as written, with a warning. qa/text_oracle.py accepts the pages it prints."""
import logging
import re

logger = logging.getLogger(__name__)

LET = re.compile(r"[^א-ת]")
REF = re.compile(r"(?:לעיל|להלן|לקמן) עמ׳ (?P<pages>[א-ת״׳]+(?:-[א-ת״׳]+)?), במדור (?P<section>[^,{}\\]+), "
                 r"״(?P<head>[^״{}\\]+)״(?:, ובהערה (?P<note>\d+) שם)?")
CHAPTER = re.compile(r"\\(?:mychapter|mymotochapter|myintrochapter|mypartchapter|mytitle|mybookname)(?:\[[^\]]*\])?\{")
HEADWORD = re.compile(r"\\צ?ערך\{([^}]*)\}")


def _arg_end(tex: str, i: int) -> int:
    """The index of the "}" closing the group whose "{" is at i."""
    depth = 0
    for j in range(i, len(tex)):
        if tex[j] == "{":
            depth += 1
        elif tex[j] == "}":
            depth -= 1
            if depth == 0:
                return j
    return -1


def _sections(tex: str):
    """(title's letters, start, end) of every section in the text."""
    found = []
    for m in CHAPTER.finditer(tex):
        end = _arg_end(tex, m.end() - 1)
        title = re.sub(r"\\[A-Za-z@]+|\\\\", " ", tex[m.end():end])
        found.append((LET.sub("", title), m.start()))
    return [(t, s, found[k + 1][1] if k + 1 < len(found) else len(tex)) for k, (t, s) in enumerate(found)]


def targets(tex: str):
    """[(reference match, headword's end, note's closing brace or None)] for every reference to the book's pages."""
    sections = _sections(tex)
    out = []
    for ref in REF.finditer(tex):
        where = [(s, e) for t, s, e in sections if t == LET.sub("", ref["section"])]
        if not where:
            logger.warning("pagerefs: no section %r for the reference %r", ref["section"], ref[0])
            continue
        start, end = where[0]
        head = next((h for h in HEADWORD.finditer(tex, start, end) if LET.sub("", h[1]) == LET.sub("", ref["head"])),
                    None)
        if not head:
            logger.warning("pagerefs: no headword %r in %r for the reference %r", ref["head"], ref["section"], ref[0])
            continue
        note = None
        if ref["note"]:
            m = re.compile(r"\\myfootnote\{%s\}\{" % ref["note"]).search(tex, head.end(), end)
            if m:
                note = _arg_end(tex, m.end() - 1)
            else:
                logger.warning("pagerefs: no note %s after %r for the reference %r", ref["note"], ref["head"], ref[0])
        out.append((ref, head.end(), note))
    return out


def resolve(tex: str) -> str:
    edits = []
    for k, (ref, head_end, note) in enumerate(targets(tex), 1):
        first, last = "pr%da" % k, ("pr%db" % k if note is not None else "pr%da" % k)
        edits.append((head_end, "\\milonlabel{%s}" % first))
        if note is not None:
            edits.append((note, "\\milonlabel{%s}" % last))
        s, e = ref.span("pages")
        edits.append((s, "\\milonpagerange{%s}{%s}{%s}" % (first, last, ref["pages"]), e))
    for edit in sorted(edits, key=lambda x: x[0], reverse=True):
        pos, text = edit[0], edit[1]
        tex = tex[:pos] + text + tex[edit[2] if len(edit) > 2 else pos:]
    if edits:
        logger.info("pagerefs: %d references to the book's pages", sum(len(e) > 2 for e in edits))
    return tex
