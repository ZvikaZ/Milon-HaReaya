"""Unit checks of round 10's small rules (docs/plan-round-10.md):

    uv run python qa/front_units_test.py

- front.page_marker: the editor's page markers in פתיחה ("(עמ' 2 )", "(עמ' 4", digits or letters with quote marks)
  are markers; a line of text is not;
- index_pdf.source: the Rav's own PDF of the index when present, never overwritten (ledger 10.9); else Word's export
  here; a warning when his DOCX is newer than his PDF.
Exit 1 on any failure.
"""
import os
import sys
import tempfile
import time

sys.path.insert(0, "src")
import front  # noqa: E402
import index_pdf  # noqa: E402

bad = []
for t in ("(עמ' 2 )", "(עמ' 3)", "(עמ' 4", "    (עמ' 5)", "(עמ׳ י״ב)", "(עמ' י\"ב)", "(עמ' יב)"):
    if not front.page_marker(t):
        bad.append(f"page_marker({t!r}) is False")
for t in ("מילון הראיה", "(עמ' 2) מילון", "עמ' 2", "(ראה עמ' 2)", ""):
    if front.page_marker(t):
        bad.append(f"page_marker({t!r}) is True")

with tempfile.TemporaryDirectory() as d:
    docx_, pdf, rav = (os.path.join(d, n) for n in ("i.docx", "i.pdf", "i.rav.pdf"))
    for p in (docx_, pdf):
        open(p, "w").close()
    # only the DOCX and an up-to-date export: the export
    os.utime(docx_, (1000, 1000))
    os.utime(pdf, (2000, 2000))
    if index_pdf.source(docx_, pdf, rav) != pdf:
        bad.append("source: without his PDF, not the export")
    # his PDF, newer than the DOCX: his
    open(rav, "w").close()
    os.utime(rav, (3000, 3000))
    if index_pdf.source(docx_, pdf, rav) != rav:
        bad.append("source: his newer PDF is not used")
    # his PDF, older than the DOCX: still his (a warning), untouched
    os.utime(docx_, (time.time(), time.time()))
    before = os.path.getmtime(rav)
    if index_pdf.source(docx_, pdf, rav) != rav or os.path.getmtime(rav) != before:
        bad.append("source: his older PDF not used, or touched")

for b in bad:
    print("  " + b)
print(f"front units: {len(bad)} failures")
sys.exit(1 if bad else 0)
