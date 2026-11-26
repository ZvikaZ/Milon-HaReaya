"""The DOCX reader the parser uses (docs/plan-python-upgrade.md, 26/11/2026). Exit 1 on any failure. From parser/:
    uv run python qa/docx_reader_test.py
1. python-docx is the venv's (PyPI), not a checkout put first on sys.path: until 26/11/2026 parse.py and front.py
   put a 2015 copy (v0.8.5) there, so this imports them first, as every check does.
2. A Word page break reads as a line break ("\\n"), as it did with 0.8.5: python-docx 1.x reads it as "", and the
   "\\n" is what makes the parser's line (new_line items, a letter paragraph's text, front.py's lines).
   hyperlinks.unwrap_document makes it so; the spec (dict_check.docx) holds 6 page breaks.
Run by qa/check_all.py (the step "docx reader")."""
import os
import sys

sys.path.insert(0, "src")
import parse  # noqa: E402,F401  (first: what used to put the 2015 checkout on sys.path)
import front  # noqa: E402,F401
import docx  # noqa: E402
import hyperlinks  # noqa: E402

SPEC = os.path.join("input_dict", "dict_check.docx")
SPEC_BREAKS = 6


def main():
    bad = []
    where = os.path.normcase(os.path.abspath(docx.__file__))
    venv = os.path.normcase(os.path.abspath(sys.prefix))
    if not where.startswith(venv + os.sep):
        bad.append("python-docx comes from %s, not from the venv (%s)" % (docx.__file__, sys.prefix))

    document = docx.Document(SPEC)
    body = document.element.body
    page_runs = [br.getparent() for br in body.iter(hyperlinks.W_BR)
                 if br.get(hyperlinks.W_TYPE) in ("page", "column")]
    if len(page_runs) != SPEC_BREAKS:
        bad.append("the spec holds %d page breaks, the test expects %d" % (len(page_runs), SPEC_BREAKS))
    hyperlinks.unwrap_document(document)
    runs = {id(r._r): r for p in document.paragraphs for r in p.runs}
    texts = {id(p._p): p.text for p in document.paragraphs}
    for r_el in page_runs:
        run = runs.get(id(r_el))
        if run is None:
            bad.append("a run with a page break isn't among its paragraph's runs")
            continue
        breaks = sum(1 for _ in r_el.iter(hyperlinks.W_BR))
        if run.text.count("\n") < breaks:
            bad.append("a page break doesn't read as a line break: run text %r" % run.text[:60])
        if "\n" not in texts.get(id(r_el.getparent()), ""):
            bad.append("a page break doesn't read as a line break in its paragraph's text")
    for b in bad:
        print("FAIL:", b)
    print("docx reader: python-docx %s; %d page breaks in the spec: %s" % (
        getattr(docx, "__version__", "?"), len(page_runs), "FAIL" if bad else "OK"))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
