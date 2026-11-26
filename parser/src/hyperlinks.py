"""Hyperlinks: Word shows a hyperlink's text like any other, but python-docx's paragraph.runs doesn't give the runs
inside a w:hyperlink (both python-docx and docx_fork_ludoo), so the parser lost their text: until Nov
2026 the book printed "[ספר האמונות ב, ד לרבי ]" for "... לרבי שם־טוב אבן שם־טוב (הראשון)]", a booklet's title in a
source on page קסח, and "לר" for "לרי ג'יקטיליה" in a footnote (qa/text_oracle.py found them; qa/check_content.py
read paragraph.text, which skips them too).

unwrap(root) puts every hyperlink's children in its place (a link has no meaning in print). parse.py calls it on
both readers' document and on the footnotes, so that their paragraphs and runs stay aligned; the checks that read
runs call it too.
"""
import logging

W_HYPERLINK = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}hyperlink"


def unwrap(root) -> int:
    """Replace every w:hyperlink under root by its children, in order. The number of hyperlinks."""
    links = list(root.iter(W_HYPERLINK))
    for h in links:
        parent = h.getparent()
        at = parent.index(h)
        for k, child in enumerate(list(h)):
            parent.insert(at + k, child)
        parent.remove(h)
    return len(links)


W_BR = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}br"
W_TYPE = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}type"
W_NEW = ("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}noBreakHyphen",
         "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}ptab")


def breaks_as_lines(root) -> int:
    """Every page or column break (w:br w:type="page"/"column") made a plain line break, so python-docx 1.x reads it
    as "\\n" in run.text and paragraph.text, as 0.8.5 did (1.x reads it as ""). The parser read python-docx 0.8.5
    until 26/11/2026; the book has 40 page breaks, the spec 6, the front matter 10 (docs/plan-python-upgrade.md).
    Whether Word's page break should print otherwise is a question of the book, not of the reader. The number of
    breaks changed. Warns of w:noBreakHyphen and w:ptab, which 1.x reads as "-" and "\\t" and 0.8.5 dropped (no DOCX
    held one in Nov 2026)."""
    n = 0
    for br in root.iter(W_BR):
        if br.get(W_TYPE) in ("page", "column"):
            del br.attrib[W_TYPE]
            n += 1
    for tag in W_NEW:
        found = sum(1 for _ in root.iter(tag))
        if found:
            logging.getLogger(__name__).warning(
                "%d %s in the DOCX: python-docx 1.x reads it as text, 0.8.5 dropped it (hyperlinks.py)",
                found, tag.split("}")[1])
    return n


def unwrap_document(document) -> int:
    """A python-docx Document: its body (python-docx keeps the footnotes nowhere). Its page breaks are made line
    breaks too (breaks_as_lines): every reader of the body through python-docx calls this first."""
    n = unwrap(document.element.body)
    breaks_as_lines(document.element.body)
    return n


def unwrap_ludoo(document) -> int:
    """A docx_fork_ludoo Document: its body and its footnotes."""
    n = unwrap(document._document_part._element)
    try:
        n += unwrap(document.footnotes_part._element)
    except AttributeError:  # no footnotes part
        pass
    return n
