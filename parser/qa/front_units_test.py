"""Unit checks of round 10's small rules (docs/plan-round-10.md):

    uv run python qa/front_units_test.py

- front.page_marker: the editor's page markers in פתיחה ("(עמ' 2 )", "(עמ' 4", digits or letters with quote marks)
  are markers; a line of text is not;
- index_pdf.source: the Rav's own PDF of the index when present, never overwritten (ledger 10.9); else Word's export
  here; a warning when his DOCX is newer than his PDF.
- the front in print (docs/plan-front-matter.md): index_pdf.front_pages reads milon.aux's last \\milonfrontpages
  (OPENING_PAGES without it); index_pdf.add puts the index after page N (here 22), padded to an even count; the
  kind of a group of Word pages (front._kind) in its order: tab list, contents, short lines, running text, blank.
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

# the front in print (docs/plan-front-matter.md): the index after volume 1's front of N pages, from milon.aux
with tempfile.TemporaryDirectory() as d:
    aux = os.path.join(d, "milon.aux")
    if index_pdf.front_pages(aux) != index_pdf.OPENING_PAGES:
        bad.append("front_pages: without an aux, not OPENING_PAGES")
    with open(aux, "w", encoding="utf-8") as f:
        f.write("\\gdef\\milonfrontpages{2}\n\\gdef \\milonfrontpages{22}\n")
    if index_pdf.front_pages(aux) != 22:
        bad.append("front_pages: the aux's last \\milonfrontpages (22) not read")
    # the index goes after page N of the volume: a 30-page volume, a 3-page index after 22 pages
    import pymupdf
    vol, idx = os.path.join(d, "v.pdf"), os.path.join(d, "i.pdf")
    for path, n, tag in ((vol, 30, "v"), (idx, 3, "i")):
        doc = pymupdf.open()
        for k in range(n):
            doc.new_page(width=200, height=300).insert_text((20, 50), f"{tag}{k + 1}")
        doc.save(path)
        doc.close()
    added = index_pdf.add(vol, idx, 22)
    doc = pymupdf.open(vol)
    got = [doc[k].get_text("text").strip() for k in range(doc.page_count)]
    doc.close()
    want = [f"v{k}" for k in range(1, 23)] + ["i1", "i2", "i3", ""] + [f"v{k}" for k in range(23, 31)]
    if added != 4 or got != want:
        bad.append(f"add after 22: {added} added, pages {got[20:28]}")
    # an even index gets no blank page after it (the Rav, round 11, ledger 11.8: his index ends on 124, "הדף הזה הריק
    # הוא מיותר וצריך להתבטל")
    doc = pymupdf.open()
    for k in range(4):
        doc.new_page(width=200, height=300).insert_text((20, 50), f"j{k + 1}")
    doc.save(idx)
    doc.close()
    added = index_pdf.add(vol, idx, 2)
    doc = pymupdf.open(vol)
    got = [doc[k].get_text("text").strip() for k in range(6)]
    doc.close()
    if added != 4 or got != ["v1", "v2", "j1", "j2", "j3", "j4"]:
        bad.append(f"add an even index: {added} added, pages {got}")

# the kind of a group of Word pages, in order: a list of tab lines, a contents page, a page of short lines, running
# text (synthetic lines: no book text, qa/text_guard.py)
P = front.FPara
def para(text):
    return P([(text, 10.0, False, "")])
cases = [
    ("tabs", [para("שם:")] + [para(f"א{k}\tב{k}") for k in range(5)]),
    ("tabs", [para("שם:")] + [para(f"א{k}   -   ב{k} ג") for k in range(5)]),
    ("contents", [para("שם:")] + [para(f"– שם {k}") for k in range(5)]),
    # a preface's page listing sections with dashes is running text (round 11: Word's page 12)
    ("running", [para("שם:")] + [para(f"– שם {k}") for k in range(5)] + [para(" ".join(["מילה"] * 40))]),
    ("placed", [para("שורה קצרה"), para("עוד שורה")]),
    ("running", [para(" ".join(["מילה"] * 30))] * 5),
    ("blank", [para("   ")]),
]
# a paragraph cut where Word's next page starts (round 11, a Word page a page): at a word's start, the first part
# marked cut (its last line full width), the second without the indent; a footnote mark stays with its word
p = P([("אב גד", 10.0, False, ""), ("", 0, False, "", 3), (" הו זח", 10.0, False, "")], "j", 20.0, 6.0, 4.0, 1)
a, b = front._split(p, 4)
if a.text.strip() != "אב גד" or not a.cut or not any(len(pc) > 4 for pc in a.pieces) or a.after != 0 or \
        b.text != "הו זח" or b.indent != 0 or b.before != 0 or b.after != 4.0 or b.cut:
    bad.append(f"_split at 4: {a.text!r} cut {a.cut} | {b.text!r} indent {b.indent}")
a, b = front._split(p, 3)      # mid-word: back to the word's start
if a.text != "אב " or b.text != "גד הו זח":
    bad.append(f"_split at 3 (mid-word): {a.text!r} | {b.text!r}")

for want, paras in cases:
    if front._kind(paras) != want:
        bad.append(f"_kind: {front._kind(paras)}, want {want} ({paras[1].text if len(paras) > 1 else paras[0].text!r})")

for b in bad:
    print("  " + b)
print(f"front units: {len(bad)} failures")
sys.exit(1 if bad else 0)
