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
for t in ("(עמ' 2 )", "(עמ' 3)", "(עמ' 4", "    (עמ' 5)", "(עמ׳ י״ב)", "(עמ' י\"ב)", "(עמ' יב)", "עמ' 2 )"):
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
# marked cut (its last line full width), the second with the paragraph's indents but no first line's move (it goes
# on a line); a footnote mark stays with its word
p = P([("אב גד", 10.0, False, ""), ("", 0, False, "", 3), (" הו זח", 10.0, False, "")], "j", 20.0, 6.0, 4.0, 1,
      end=8.0, first=5.0)
a, b = front._split(p, 4)
if a.text.strip() != "אב גד" or not a.cut or not any(len(pc) > 4 for pc in a.pieces) or a.after != 0 or \
        a.first != 5.0 or b.text != "הו זח" or (b.indent, b.end, b.first) != (20.0, 8.0, 0.0) or b.before != 0 or \
        b.after != 4.0 or b.cut:
    bad.append(f"_split at 4: {a.text!r} cut {a.cut} | {b.text!r} indents {b.indent} {b.end} {b.first}")

# a paragraph's indents (11/12/2026, the user's screenshot of the approbations): every line at its start and end
# indent, the first line moved by its own (w:firstLine - w:hanging), measured from the indents of the paragraphs
# holding most of the page's letters (Word's w:left -383 on every paragraph of a page: no indent here; one paragraph
# 9pt further out than the rest: it sticks out 9pt; a short line's end indent -42: the others keep the full width)
def par_args(tex):
    import re
    return [tuple(float(x) for x in m) for m in re.findall(r"\\milonfrontpar\{\w\}\{[\d.]+\}\{[\d.]+\}\{[\d.]+\}\{[\d.]+\}"
                                                          r"\{(-?[\d.]+)\}\{(-?[\d.]+)\}\{(-?[\d.]+)\}", tex)]
g = front.FGroup("running", [P([("א " * 30, 10.0, False, "")], "j", -19.15), P([("ב " * 30, 10.0, False, "")], "j", -19.15)])
if par_args(front._running(g)) != [(0, 0, 0), (0, 0, 0)]:
    bad.append(f"indents, all -19.15: {par_args(front._running(g))}, want none")
g = front.FGroup("running", [P([("א " * 90, 10.0, False, "")], "j", 32.55, end=42.55),
                             P([("ב " * 30, 10.0, False, "")], "j", 23.4, end=42.55, first=7.1),
                             P([("ג " * 30, 10.0, False, "")], "j", 200.6, end=42.55, first=-184.3),
                             P([("ד ה", 10.0, False, "")], "j", 32.55, end=-42.3)])
if par_args(front._running(g)) != [(0, 0, 0), (-9.15, 0, 7.1), (168.05, 0, -184.3), (0, -84.85, 0)]:
    bad.append(f"indents, 32.55 / 23.4 first 7.1 / hanging / a short line's end -42.3: {par_args(front._running(g))}")
# an empty paragraph's height: its lines and its spacing before and after, as Word (the Rav's DOCX of 24/12/2026,
# page 8: two 9.5pt empty paragraphs, exact 12pt, 3pt after, before the "*" note; ledger 14.4)
g = front.FGroup("running", [P([("א " * 30, 10.0, False, "")]), P([], after=3.0, line=(True, 12.0)),
                             P([("\n", 0, False, "")], before=2.0, after=3.0, line=(True, 12.0)),
                             P([("ב " * 30, 10.0, False, "")])])
import re as _re
got = _re.findall(r"\\milonfrontskip\{([\d.]+)\}", front._running(g))
if got != ["15", "29"]:
    bad.append(f"an empty paragraph's skip: {got}, want ['15', '29'] (12+3; 2+12*2+3)")
# two Word sections on one page: each paragraph from its own section's margins (the approbations: margin 90, no
# indent; margin 106.25, w:left -19.15: 2.9pt further out)
g = front.FGroup("running", [P([("א " * 10, 10.0, False, "")], "j", 0.0, margins=(90.0, 90.0)),
                             P([("ב " * 60, 10.0, False, "")], "j", -19.15, margins=(106.25, 90.0))])
if par_args(front._running(g)) != [(2.9, 0, 0), (0, 0, 0)]:
    bad.append(f"indents in two sections: {par_args(front._running(g))}")
# a list page's columns as Word's (11/12/2026): its start where its tab lines start (a heading 7pt further out aside),
# its text column at the continuation lines' start or a first line's indent (a paragraph 0.1pt in is no column), the
# dash's width the commonest hanging, else at most 18pt
g = front.FGroup("tabs", [P([("שם:", 11.0, False, "")], "r", 23.4, margins=(106.25, 90.0)),
                          P([("א\tב " * 5, 10.0, False, "")], "r", 30.5, first=77.95, margins=(106.25, 90.0)),
                          P([("ג\tד " * 9, 10.0, False, "")], "r", 30.6, margins=(106.25, 90.0)),
                          P([("ו\tז " * 9, 10.0, False, "")], "r", 30.6, first=-0.1, margins=(106.25, 90.0)),
                          P([("ה " * 9, 10.0, False, "")], "r", 108.45, margins=(106.25, 90.0))])
if front._list_start(g) != 136.85 or front._tab_widths(g) != (77.8, 18.0):
    bad.append(f"list columns, abbreviations: start {front._list_start(g)} widths {front._tab_widths(g)}")
g = front.FGroup("tabs", [P([("א\tב " * 5, 10.0, False, "")], "r", 0.0, margins=(106.25, 90.0)),
                          P([("–\tג " * 20, 10.0, False, "")], "r", 73.3, first=-36.0, margins=(106.25, 90.0)),
                          P([("–\tד " * 20, 10.0, False, "")], "r", 73.0, first=-35.7, margins=(106.25, 90.0))])
# (two hanging items of indents 73.3 and 73.0 share their first lines' place, 37.3: the dash's, not the column)
if front._list_start(g) != 106.25 or front._tab_widths(g) not in ((73.0, 36.0), (73.3, 36.0), (73.0, 35.7),
                                                                   (73.3, 35.7)):
    bad.append(f"list columns, signs (a hanging '–⇥' item, hanging 36): start {front._list_start(g)} "
               f"widths {front._tab_widths(g)}")
# a line ending in a line break is not stretched, in a justified paragraph too (the Rav, round 12, 23/12/2026, ledger
# 12.2: "במסך שלי בוורד זה לא נראה כך", "לרכז"; Word here stretched it, his Word doesn't); but a line whose long run of
# spaces sends a signature to its end still reaches the end
got = front._running(front.FGroup("running", [P([("אב גד", 10.0, False, ""), ("\n", 10.0, False, ""),
                                                 ("הו", 10.0, False, "")], "j")]))
if "\\linebreak" in got or "אב גד\\\\" not in got:
    bad.append(f"a justified paragraph's line break: {got}")
got = front._running(front.FGroup("running", [P([("אב" + " " * 19 + "גד", 10.0, False, ""), ("\n", 10.0, False, ""),
                                                 ("הו", 10.0, False, "")], "j")]))
if "plus 1fill}גד\\\\" not in got:
    bad.append(f"a signature line before a line break: {got}")
got = front._running(front.FGroup("running", [P([("אב גד", 10.0, False, ""), ("\n", 10.0, False, ""),
                                                 ("הו", 10.0, False, "")], "r")]))
if "\\linebreak" in got:
    bad.append(f"a ragged paragraph's line break: {got}")
# a run of five spaces or more between words sends what follows to the line's end (the signature after the date)
got = front._text([("אב גד" + " " * 19 + "הו זח", 10.0, False, "")], 10.0, {}, spaces=True)
if got != "אב גד\\hspace*{47.5pt plus 1fill}הו זח":
    bad.append(f"a long run of spaces before a signature: {got}")
# ... to the page's common end, though its paragraph's own end lies further out (w:right 0 among 42.55)
sig = front.FGroup("running", [P([("א " * 90, 10.0, False, "")], "j", 0.0, end=42.55),
                               P([("אב" + " " * 19 + "גד", 10.0, False, "")], "j", 0.0, end=0.0)])
if par_args(front._running(sig))[1][1] != 0:
    bad.append(f"a signature line's end: {par_args(front._running(sig))}")
# a list line whose dash opens the part after the tab: the dash in its own column
got = front._list_lines(P([("אב (א־ד) \t    -         גד הו", 10.0, False, "")]), {})
if not got or not got[0].startswith("\\milonfronttab{10}{11.5}{אב (א־ד)") or "}{-}{גד הו}" not in got[0]:
    bad.append(f"a dash opening the text after the tab: {got}")
# a paragraph Word starts in the text column is a continuation, a spaced dash in it no list dash; a hanging one's first
# line (in the dash's place) is cut at its tab
got = front._list_lines(P([("אב גד - הו זח", 10.0, False, "")]), {}, (73.0, 73.0))
if got != ["\\milonfronttabcont{10}{11.5}{אב גד - הו זח}"]:
    bad.append(f"a line in the text column: {got}")
got = front._list_lines(P([("–", 10.0, False, ""), ("\t", 10.0, False, ""), ("אב גד", 10.0, False, "")],
                          first=-36.0), {}, (73.3, 73.0))
if not got or not got[0].startswith("\\milonfronttab{"):
    bad.append(f"a hanging item in a list: {got}")
if "\\setlength{\\milonfronttabwidth}" not in front._running(g, tabs=True):
    bad.append("a list page sets Word's column width")
# Word's line spacing (13/12/2026, found on the sixth review of questions file 11: every page set at 1.2 of its size,
# Word's running text at an exact 16pt): exact / at least in pt, else a multiple of the single line, 1.15 of the size;
# an empty paragraph is a line of its mark's size; one that holds a continuous section break has no height in Word
for line, want in (((True, 16.0), 16.0), ((False, 1.15), 13.225), ((False, 1.0), 11.5)):
    if abs(P([("אב", 10.0, False, "")], line=line).pitch() - want) > 0.001:
        bad.append(f"pitch of {line}: {P([('אב', 10.0, False, '')], line=line).pitch()}, want {want}")
got = front._running(front.FGroup("running", [P([("אב", 11.0, False, "")], line=(True, 16.0)), P([], mark=5.0),
                                              P([], mark=5.0, section_end=True),
                                              P([("גד", 11.0, False, "")], line=(True, 16.0))]))
if got.count("\\milonfrontpar{j}{11}{16}") != 2 or got.count("\\milonfrontskip{5.75}") != 1 or \
        got.count("\\milonfrontskip") != 1:
    bad.append(f"line spacing and empty paragraphs: {got}")
# an empty paragraph with line breaks: a line more for each
got = front._running(front.FGroup("running", [P([("אב", 11.0, False, "")]), P([("\n", 0, False, "")] * 3, line=(True, 12.0))]))
if "\\milonfrontskip{48}" not in got:
    bad.append(f"an empty paragraph with three line breaks: {got}")
# a list's heading Word starts at the list's start, though the list itself is indented: there, not in the text column
got = front._list_lines(P([("שם הרשימה:", 11.0, False, "")], "r", 30.6), {}, (0.0, 77.8))
if not got or not got[0].startswith("\\milonfrontpar{r}{11}"):
    bad.append(f"a list's heading: {got}")
# a list's empty lines (inside its paragraphs, or a line break at a paragraph's end) are lines of white too
got = front._list_lines(P([("אב", 10.0, False, ""), ("\n", 0, False, ""), ("  ", 10.0, False, ""), ("\n", 0, False, ""),
                           ("גד", 10.0, False, ""), ("\n", 0, False, "")], line=(True, 14.0)), {})
if [x.split("{")[0] for x in got] != ["\\milonfrontpar", "\\milonfrontskip", "\\milonfronttabcont", "\\milonfrontskip"]:
    bad.append(f"a list's empty lines: {got}")
# Miriam (the book's light font) where Word has it: the signs page shows it as an example (13/12/2026)
if front._piece(("אב", 8.0, False, "Miriam"), 10.0).count("\\hebrewfonttt") != 1:
    bad.append(f"a Miriam run: {front._piece(('אב', 8.0, False, 'Miriam'), 10.0)}")
# the empty lines Word shows above a page's first line: taken from the empty paragraphs before it, by their lines
# (not across a page break: the lines before it are the page before's; the empty line a break leaves after it, which
# the reading drops, is kept on the piece after it, `opened`)
E = lambda n=0: P([("\n", 0, False, "")] * n)
x, y = P([("אב", 10.0, False, "")]), P([("גד", 10.0, False, "")])
e0, e1, e2 = E(), E(1), E()
pieces = [(x, False), (e0, False), (e1, False), (e2, False), (y, False)]
for blanks, want in ((0, []), (1, [e2]), (3, [e1, e2]), (4, [e0, e1, e2]), (9, [e0, e1, e2])):
    if front._lead_paras(pieces, 4, blanks) != want:
        bad.append(f"_lead_paras with {blanks} blank rows: {len(front._lead_paras(pieces, 4, blanks))} paragraphs")
after = E()
y2 = P([("גד", 10.0, False, "")], opened=after)
pieces = [(x, False), (e0, False), (e1, False), (y2, True)]
for blanks, want in ((0, []), (1, [after]), (3, [after])):
    if front._lead_paras(pieces, 3, blanks) != want:
        bad.append(f"_lead_paras after a break, {blanks} blank rows: {len(front._lead_paras(pieces, 3, blanks))}")
# Word's own line breaks (13/12/2026, file 11's ninth review: 37% of the front's lines held other words than Word's):
# a page's rows of letters from Word's PDF mark where each paragraph breaks (BREAK at the space after the row's last
# word, punctuation kept); a page whose rows don't match its letters keeps TeX's breaks
q1, q2 = P([("אב גד, הו", 10.0, False, "")]), P([("זח ", 10.0, False, ""), ("טי כל", 10.0, True, "")])
if not front._mark_breaks([q1, q2], ["אבגד", "הו", "זחטי", "כל"]) or q1.text != "אב גד," + front.BREAK + "הו" or \
        q2.text != "זח טי" + front.BREAK + "כל":
    bad.append(f"Word's line breaks: {q1.text!r} {q2.text!r}")
# (no break where the line ends anyway: before a line break, or before the paragraph's trailing spaces)
q4, q5 = P([("אב גד. \nהו", 10.0, False, "")]), P([("זח טי ", 10.0, False, "")])
if not front._mark_breaks([q4, q5], ["אבגד", "הו", "זחטי"]) or front.BREAK in q4.text + q5.text:
    bad.append(f"a break before a line break or at the end: {q4.text!r} {q5.text!r}")
# (a row without letters, a ◊ or a * between two parts, is no end of the page's rows)
q6, q7 = P([("אב גד", 10.0, False, "")]), P([("הו זח טי", 10.0, False, "")])
if not front._mark_breaks([q6, P([("◊", 10.0, False, "")]), q7], ["אבגד", "", "הוזח", "טי"]) or \
        q7.text != "הו זח" + front.BREAK + "טי":
    bad.append(f"a row without letters ended the page's breaks: {q7.text!r}")
# (a token without letters after the row's last word, "..." or a dash, stays on its line, as Word keeps it)
q8 = P([("אב גד ... - הו זח", 10.0, False, "")])
if not front._mark_breaks([q8], ["אבגד", "הוזח"]) or q8.text != "אב גד ... -" + front.BREAK + "הו זח":
    bad.append(f"a letterless token after a row's last word: {q8.text!r}")
# a list paragraph's own alignment and end indent (14/12/2026: "ד״ל" on Word's page 20 runs further than the rest)
got = front._running(front.FGroup("tabs", [P([("אב\tגד " * 9, 10.0, False, "")], "r", 0.0, end=40.0),
                                          P([("הו\tזח", 10.0, False, "")], "r", 0.0, end=10.0)]), tabs=True)
if "\\milonfrontlist{1}{0}" not in got or "\\milonfrontlist{1}{-30}" not in got:
    bad.append(f"a list paragraph's end: {got[:200]}")
# a list's cells by its text, whatever the sizes of its pieces (14/12/2026, the signs page beside Word's)
T = ("\t", 0, False, "")
for what, pieces, first, want in (
        ("a dash and spaces, hanging", [("–", 10.0, False, ""), ("           אב גד", 10.0, False, "")], -36.0,
         "\\milonfronttab{10}{11.5}{}{–}{אב גד}"),
        ("a dash of another size than its line", [("–", 9.0, False, ""), (" ", 9.0, False, ""), T, ("אב", 10.0, False, "")],
         -14.0, "\\milonfronttab{10}{11.5}{}{–}{אב}"),
        ("a dash after a sign and spaces", [(" [ ]", 10.0, False, ""), ("     ", 10.0, False, ""), ("-", 10.0, False, ""),
         T, ("אב", 10.0, False, "")], 0.0, "\\milonfronttab{10}{11.5}{[ ]}{-}{אב}"),
        ("a dash after one space, before four", [("אב (א, ב) -    גד", 10.0, False, "")], 0.0,
         "\\milonfronttab{10}{11.5}{אב (א, ב)}{-}{גד}"),
        ("a line opening with tabs", [T, T, ("אב גד", 10.0, False, "")], 0.0, "\\milonfronttabcont{10}{11.5}{אב גד}")):
    got = front._list_lines(P(pieces, "r", first=first), {}, (36.0, 73.0))
    if got != [want]:
        bad.append(f"{what}: {got}")
q3 = P([("אב גד הו", 10.0, False, "")])
if front._mark_breaks([q3], ["אבגה", "דו"]) or q3.text != "אב גד הו":
    bad.append(f"Word's rows not matching the letters: {q3.text!r}")
if "\\linebreak" not in front._running(front.FGroup("running", [q1])):
    bad.append("a marked break is no \\linebreak")
# a paragraph's bottom border: one rule under the paragraphs in a row that share it, across their measure (ledger
# 12.9: two bordered empty paragraphs, Word's one line above the "*" note)
got = front._running(front.FGroup("running", [P([("אב", 11.0, False, "")]),
                                              P([], line=(True, 16.0), border=(0.75, 1.0), end=200.0),
                                              P([], line=(True, 16.0), border=(0.75, 1.0), end=200.0),
                                              P([("גד", 11.0, False, "")])]))
if got.count("\\milonfrontrule") != 1 or "\\milonfrontrule{0}{200}{0.75}{1}" not in got or \
        got.index("\\milonfrontrule") < got.rindex("\\milonfrontskip"):
    bad.append(f"a bottom border under two empty paragraphs: {got}")
# a line break that ends a paragraph adds no line, as in the Rav's Word (round 13, ledger 13.4-13.6: "לבטל את שורת
# הרווח"); one inside it stays, and so do an empty paragraph's
NL = ("\n", 0, False, "")
for what, pieces, want in (
        ("a break ending the paragraph", [("אב גד", 11.0, False, ""), NL], "אב גד"),
        ("a break and a space ending it", [("אב", 11.0, False, ""), NL, (" ", 11.0, False, "")], "אב "),
        ("a break inside it", [("אב", 11.0, False, ""), NL, ("גד", 11.0, False, "")], "אב\nגד"),
        ("an empty paragraph's break", [NL], "\n")):
    q4 = P(list(pieces))
    front._drop_final_break(q4)
    if q4.text != want:
        bad.append(f"{what}: {q4.text!r}, want {want!r}")
# ... and _final_breaks takes it out only where Word's page shows no line for it (rows: (top, letters))
for what, gap, empties, want in (("no line for it in Word", 16.0, 0, "אב"), ("a line for it in Word", 32.0, 0, "אב\n"),
                                  ("an empty paragraph's line only", 32.0, 1, "אב"),
                                  ("its line and an empty paragraph's", 48.0, 1, "אב\n")):
    ps = [P([("אב", 11.0, False, ""), NL], line=(True, 16.0))] + [P([], line=(True, 16.0))] * empties + \
        [P([("גד", 11.0, False, "")], line=(True, 16.0))]
    front._final_breaks(ps, [(100.0, "אב"), (100.0 + gap, "גד")])
    if ps[0].text != want:
        bad.append(f"_final_breaks, {what}: {ps[0].text!r}, want {want!r}")
# ... and _word_white the empty paragraphs Word's page shows no line for (round 13: page 8's four, one line fewer)
for what, gap, want in (("all shown", 16.0 + 16 * 3 + 12, 4), ("one 12pt line fewer", 16.0 + 16 * 3, 3),
                        ("two 16pt lines fewer", 16.0 + 16 + 12, 2)):
    ps = [P([("אב", 11.0, False, "")], line=(True, 16.0))] + [P([], line=(True, 16.0)) for _ in range(3)] + \
        [P([], line=(True, 12.0)), P([("גד", 9.5, False, "")], line=(True, 16.0))]
    kept = front._word_white(ps, [(100.0, "אב"), (100.0 + gap, "גד")])
    if sum(1 for q in kept if q.empty) != want:
        bad.append(f"_word_white, {what}: {sum(1 for q in kept if q.empty)} empty paragraphs kept, want {want}")
a, b = front._split(p, 3)      # mid-word: back to the word's start
if a.text != "אב " or b.text != "גד הו זח":
    bad.append(f"_split at 3 (mid-word): {a.text!r} | {b.text!r}")

# Word's layout spaces (11/12/2026): spaces opening a line after a line break and a run of two or more inside a line
# print as wide as Word's (0.25 of the size each); those opening a paragraph Word drops; one space between words stays
line = [("     אב גד", 10.0, False, ""), ("    ", 10.0, True, ""), ("הו", 10.0, True, "")]
got = front._text(line, 10.0, {}, spaces=True, lead=True)
if got != "\\hspace*{12.5pt}אב גד\\hspace*{10pt plus 4\\fontdimen3\\font minus 4\\fontdimen4\\font}\\textbf{הו}":
    bad.append(f"layout spaces after a line break: {got!r}")
# (and those opening a paragraph, 13/12/2026: a signature's w:ind lies 11pt out, its five spaces bring it back)
got = front._running(front.FGroup("running", [P(line)]))
if "{\\hspace*{12.5pt}אב גד" not in got:
    bad.append(f"layout spaces opening a paragraph, running text: {got!r}")
got = front._text(line, 10.0, {}, spaces=True)
if got != "אב גד\\hspace*{10pt plus 4\\fontdimen3\\font minus 4\\fontdimen4\\font}\\textbf{הו}":
    bad.append(f"layout spaces opening a paragraph: {got!r}")
if front._text([("  אב", 10.0, False, "")], 10.0, {}) != "אב":
    bad.append("layout spaces outside running text: kept")

# a Word page opening with a row without letters (the "*" between two passages) opens with that paragraph, across
# the empty paragraphs between them (the Rav's PDF of 24/12/2026, page 14, ledger 14.4: until then the "*" stayed at
# the foot of the page before); one with no such row opens at its letters
A, B = "אבגד הוזח טיכל", "מנסע פצקר שתאב"
segs = [(para(A), False), (para(""), False), (para("*"), False), (para(""), False), (para(B), False)]
let = lambda s: s.replace(" ", "")
got = front._starts(segs, [[(0, let(A))], [(0, ""), (10, let(B))]])
if got != [(0, False), (2, False)]:
    bad.append(f"_starts: a page opening with a '*' row: {got}, want [(0, False), (2, False)]")
got = front._starts(segs, [[(0, let(A))], [(10, let(B))]])
if got != [(0, False), (4, False)]:
    bad.append(f"_starts: a page opening at its letters: {got}, want [(0, False), (4, False)]")

for want, paras in cases:
    if front._kind(paras) != want:
        bad.append(f"_kind: {front._kind(paras)}, want {want} ({paras[1].text if len(paras) > 1 else paras[0].text!r})")

for b in bad:
    print("  " + b)
print(f"front units: {len(bad)} failures")
sys.exit(1 if bad else 0)
