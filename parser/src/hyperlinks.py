"""Hyperlinks: Word shows a hyperlink's text like any other, but python-docx's paragraph.runs doesn't give the runs
inside a w:hyperlink (both the patched python-docx and docx_fork_ludoo), so the parser lost their text: until Nov
2026 the book printed "[ספר האמונות ב, ד לרבי ]" for "... לרבי שם־טוב אבן שם־טוב (הראשון)]", a booklet's title in a
source on page קסח, and "לר" for "לרי ג'יקטיליה" in a footnote (qa/text_oracle.py found them; qa/check_content.py
read paragraph.text, which skips them too).

unwrap(root) puts every hyperlink's children in its place (a link has no meaning in print). parse.py calls it on
both readers' document and on the footnotes, so that their paragraphs and runs stay aligned; the checks that read
runs call it too.
"""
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


def unwrap_document(document) -> int:
    """A python-docx Document: its body (python-docx keeps the footnotes nowhere)."""
    return unwrap(document.element.body)


def unwrap_ludoo(document) -> int:
    """A docx_fork_ludoo Document: its body and its footnotes."""
    n = unwrap(document._document_part._element)
    try:
        n += unwrap(document.footnotes_part._element)
    except AttributeError:  # no footnotes part
        pass
    return n
