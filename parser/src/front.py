"""The book's front matter (פתיחה.doc: title page, dedication, approbations, prefaces, abbreviations lists) as pages
for webber.py.

The dictionary's classifier is tuned for the dictionary (headwords, sources, sizes of its own), and chokes on this
document (sizes it has no row for, empty paragraphs), so this is a simpler reader: every paragraph's text, bold runs
bold, footnotes, nothing else. A line break inside a paragraph (w:cr) is a line break.

The document is cut into sections by front_sections.csv (start of the section's first paragraph -> title, short
name, keep/skip, lines). A new version of the front matter needs a new .doc -> .docx (qa/doc2docx.py) and, when its
headings changed, a look at that file: parse_front() lists the paragraphs it skipped and warns of a row that
matched nothing.

Pages have the shape parse.py gives, plus "front": True and "short". Types used: heading_section, definition_normal,
bold_definition_normal, footnote, new_line. Returns (pages, skipped paragraph texts).
"""
import csv
import logging
import os
import re

import docx  # noqa: E402  (python-docx from PyPI; page breaks read as parse.py does, hyperlinks.unwrap_document)
import docx_fork_ludoo  # noqa: E402
import footer  # noqa: E402
import hyperlinks  # noqa: E402
from format_classifier import StyleResolver  # noqa: E402

logger = logging.getLogger(__name__)

SECTIONS_CSV = "front_sections.csv"
PATH = os.path.join("input_dict", "פתיחה.docx")

# the editor's page markers, "(עמ' 2 )", "(עמ' 4" (the old print's page, a note to himself): a bracketed עמ' and a
# number (digits, or letters with or without quote marks), alone on its line; the closing bracket may be missing
_MARKER = re.compile(r"^\(\s*עמ['׳]\s*[\dא-ת\"״'׳]+\s*\)?$")


def page_marker(text: str) -> bool:
    """A line that is only an editor's page marker (not printed on a title page: volume2.py)."""
    return bool(_MARKER.match(text.strip()))


def key(text):
    """text as compared with a section's start: no whitespace, no quote marks"""
    return re.sub(r"[\s\"'״׳“”‘’]+", "", text)


def read_sections(path=SECTIONS_CSV):
    rows = []
    with open(path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            rows.append(dict(start=key(r["start"]), title=r["title"].strip(), short=r["short"].strip(),
                             skip=r["action"].strip().lower() == "skip", lines=r["lines"].strip().lower() == "yes",
                             used=False))
    return rows


def new_page(row):
    return {"name": row["title"], "short": row["short"], "front": True, "items": [], "appear_in_toc": True,
            "footnotes": {}, "lines": row["lines"], "_first_abs": None}


def parse_front(doc_file_name, sections_csv=SECTIONS_CSV):
    path = os.path.join("input_dict", doc_file_name)
    word_doc = docx.Document(path)
    notes_doc = docx_fork_ludoo.Document(path)
    hyperlinks.unwrap_document(word_doc)
    hyperlinks.unwrap_ludoo(notes_doc)
    resolver = StyleResolver(word_doc)

    rows = read_sections(sections_csv)
    if not rows or rows[0]["start"]:
        raise ValueError("%s: the first row must have an empty start (what precedes the first heading)" % sections_csv)
    rows[0]["used"] = True
    cur, pages, skipped = rows[0], [], []
    page = new_page(cur)
    pages.append((cur, page))

    for paragraph, note_paragraph in zip(word_doc.paragraphs, notes_doc.paragraphs):
        text = paragraph.text
        if not text.strip():
            continue
        k = key(text)
        for row in rows:
            if row["start"] and not row["used"] and k.startswith(row["start"]):
                row["used"] = True
                cur = row
                page = new_page(cur)
                pages.append((cur, page))
                break
        if cur["skip"]:
            skipped.append(text.strip())
            continue
        add_paragraph(page, paragraph, note_paragraph, resolver, notes_doc)

    for row in rows:
        if not row["used"]:
            logger.warning("%s: no paragraph starts with %r (%s)", sections_csv, row["start"], row["title"])
    out = []
    for row, page in pages:
        if row["skip"]:
            continue
        page.pop("_first_abs")
        page.pop("lines")
        if not page["items"]:
            logger.warning("front matter section %r is empty", row["title"])
            continue
        page["items"].insert(0, ("heading_section", row["title"]))
        out.append(page)
    return out, skipped


def add_paragraph(page, paragraph, note_paragraph, resolver, notes_doc):
    items = page["items"]
    lines = page["lines"]

    def put(typ, text):
        if items and items[-1][0] == typ and typ != "new_line":
            items[-1] = (typ, items[-1][1] + text)
        else:
            items.append((typ, text))

    pending = False      # text of the current line seen (a line break after nothing is dropped)
    for run, note_run in zip(paragraph.runs, note_paragraph.runs):
        typ = "bold_definition_normal" if resolver.resolve(run, paragraph, "bold") else "definition_normal"
        for k, piece in enumerate(run.text.split("\n")):
            if k:
                if pending:
                    items.append(("new_line", "\n\n" if lines else "\n"))
                    pending = False
            if piece.strip() or (piece and pending):
                put(typ, piece)
                pending = pending or bool(piece.strip())
        try:
            refs = note_run.footnote_references
        except Exception:
            refs = []
        for note in refs or []:
            if page["_first_abs"] is None:
                page["_first_abs"] = note.id
            rel = len(page["footnotes"]) + 1
            page["footnotes"][rel] = {
                "number_relative": rel,
                "number_abs": note.id,
                "content": footer.analyze_footnote(notes_doc.footnotes_part.notes[note.id + 1], resolver),
            }
            items.append(("footnote", str(rel)))
            pending = True
    if items and items[-1][0] == "new_line":
        items.pop()
    items.append(("new_line", "\n\n"))
