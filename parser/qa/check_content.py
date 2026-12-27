"""Content preservation: every non-empty DOCX paragraph must appear, in order, in the parse output.

Catches text the parser silently loses (the dropped last page, runs typed None that analyze_and_fix
drops, ...). Run from parser/ after a parse (use the project venv):

    .venv/Scripts/python.exe qa/check_content.py [docx name in input_dict/] [debug.json] [percent]
"""
import json
import os
import re
import sys

sys.path.insert(0, "src")
import parse  # noqa: E402,F401  (the parser's modules as it loads them; until 26/11/2026 it also put a 2015 python-docx on sys.path)
import docx  # noqa: E402
import hyperlinks  # noqa: E402
from parts import Parts  # noqa: E402

# what the pipeline legitimately changes: whitespace, '@' (stripped by analyze_and_fix),
# footnote numbers (become separate items), bidi.py's left-to-right marks (added)
NORM = re.compile(r"[\s\d@\u2066-\u2069]")   # (and edition.py's 7th-edition marks, U+2067-2068)


def norm(s: str) -> str:
    return NORM.sub("", s)


def main(docx_name="מילון הראיה.docx", debug_json="debug.json", percent=100):
    document = docx.Document(os.path.join("input_dict", docx_name))
    hyperlinks.unwrap_document(document)  # paragraph.text skips a hyperlink's text, as the parser did until Nov 2026
    paragraphs = document.paragraphs
    limit = (len(paragraphs) * percent) // 100 + 1  # same cut as parse()
    expected = [p.text for p in paragraphs[:limit + 1] if p.text.strip()]
    # a part's title is a heading without its closing colon (src/parts.py, the Rav's answer 26)
    # (the titles as the section's contents list names them: learned in order, as parse() does)
    titles = Parts()
    expected = [titles.learn(t) or (titles.heading(t, []) or (None, t))[1] for t in expected]
    pages = json.load(open(debug_json, encoding="utf-8"))
    flat = norm("".join(text for page in pages for kind, text in page["items"]
                        if "footnote" not in kind and kind != "FootnoteReference"))
    missing, pos = [], 0
    for text in expected:
        n = norm(text)
        found = flat.find(n, pos)
        if found < 0:
            missing.append(text)
        else:
            pos = found + len(n)
    print(f"{len(expected)} DOCX paragraphs, {len(missing)} not found intact (in order) in {debug_json}")
    for text in missing[:30]:
        print("   MISSING:", text[:100])
    return 1 if missing else 0


if __name__ == "__main__":
    args = sys.argv[1:]
    sys.exit(main(*(args[:2]), *([int(args[2])] if len(args) > 2 else [])))
