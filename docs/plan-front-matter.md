# Plan: the front matter (פתיחה) in the printed book

4/12/2026. Ledger 10.6 (the Rav, Q49: the front pages "כמו בהדפסה הקודמת"; he offered photos of the old print; the
user: "אין צורך לצלם. תסתדר בלי") and 10.7 (מפתח הערכים' page numbers will move once the front matter is in). The
result goes to the Rav in questions file 10 for his marks. Review 1: REJECT (11 points); this version answers them.

## What we know

- `input_dict/פתיחה.docx` (3/12): Word paginates it into 16 A4 pages (`review/2026-12-03-rav-answers-9/פתיחה.word.pdf`),
  one column, text width 416pt, Times New Roman 9-11pt (headings up to 18pt), 7 paragraphs with footnotes.
  Word's pages: 1 title (printed today), 2 "©" + "כל הזכויות שמורות לעורך", 3 the dedication, 4 blank, 5 "התוכן:"
  (both volumes, no page numbers), 6 the approbations, 7- אקדמות מילין, the prefaces of the 2nd, 4th, 7th editions,
  the abbreviation lists (tab lines), the signs. Pages 2→3 and 4→5 have no explicit break: Word's pages end there by
  overflow (empty paragraphs), so `word_pages.word_pages()` (explicit breaks only) cannot find them.
- **Page numbers (settled, review point 10):** the last section has `pgNumType hebrew1` and two header references;
  the `default` header is empty (the PAGE field is in the `even` one, unused: Word's PDF prints no number on any
  page). The front prints no numbers.
- The editor's hidden markers (white): "(עמ' 2 )" on the title page, "(עמ' 5)" on the dedication. They do not agree
  with Word's own pages (title 1, dedication 3) nor with a left-hand title page (2 is a right-hand page): not
  built; a question for the Rav (file 10). Not printed (`front.page_marker`).
- מפתח הערכים' Word numbers its first page 23 (the Rav: it will move, 10.7).
- Our page 587×770pt, text area 457×620pt; body leading 14pt (Word's here 12pt).
- Today: `\milonvolumeonefront` (milon.tex) sets the counter to -3 and writes `\milonfrontpages{2}`; `qa/volumes.py`
  fails when `book.front != 2` and reaches the index by `index_pdf.OPENING_PAGES`; `index_pdf.add` inserts after
  OPENING_PAGES=2 and pads the index to an even count.

## The rules (from Word's structure, for any פתיחה the Rav sends)

R1. **Order**: volume 1 = פתיחה's title page, then the rest of פתיחה, then the index, then `\mybookname` + blank,
    then the body. (His files' order, as 10.11.)
R2. **Word's pages** (point 4): Word's own PDF of פתיחה (made by Word through COM, as `index_pdf.word_pdf`; cached
    next to the DOCX, remade when older) is the oracle of where Word's pages start: each PDF page is matched to the
    DOCX paragraph (and line) it opens with, by text. A Word page that opens after an explicit break or after
    overflow of *empty* paragraphs (the page before ends in white, not in a cut paragraph) is a **new page** in the
    book; a page that opens in the middle of running text (overflow of text) is not (our text flows on). A Word page
    with no text is a **blank page**. Without Word (no COM, no cached PDF): the explicit breaks only, with a warning,
    as `index_pdf` does.
R3. **Kinds, in this order** (point 5): for each Word page group (from one new page to the next):
    a. **contents**: a line ending ":" followed by "– <name>" lines (as `volume2.contents_page`) → R6;
    b. **tab list**: at least half its non-empty paragraphs hold a tab → one column, each line the part before the
       tab, then the part after it at one indent (Word's tab stop from `w:tabs`, else the default stop);
    c. **placed**: ≤ NOTE_WORDS words, any sizes → every line at Word's height and indent, scaled to our text area
       (heights from Word's PDF of R2: each line's top as a fraction of Word's text area; `\milontitleline`);
    d. **running**: one column, the text area's width, each paragraph at Word's size, weight and alignment
       (centred / justified / right), Word's empty paragraphs as blank lines, line breaks kept, leading 14pt scaled
       by size (as `\milonsized`).
R4. **Footnotes** (points 7, 9): at the foot of their mark's page, numbered as Word shows them (Word's footnote
    numbering of פתיחה: read `w:footnotePr` restart rule; continuous by default), through a plain LaTeX footnote
    (`\milonfrontnote`), not `\myfootnote`/`\milonfootnote` (milonpage's ids, `milon.fnl`, `milon.lay` stay the
    body's only); a plain `\footnoterule`.
R5. **No running header, number, rule or thumb** on any front page (`milonclean`, as the introductions' pages).
R6. **Contents with page numbers** (the Rav's 10.15 "גם כאן שיצויינו מספרי העמודים", volume 2's contents, Q48):
    a "– <name>" line naming a section of the book's body prints with a dot leader and the section's page
    (Hebrew letters, as every page number of the book); "מפתח הערכים" the index's first printed number (read from
    its PDF's first page by index_pdf; how it reaches TeX: below); a line naming a front section
    or nothing numbered (אקדמות מילין, the prefaces, "מילון הראיה" = `\mybookname`, unnumbered) prints without a
    number (the front prints none: R5) and is listed for the Rav. Group headings ("כרך ראשון", "מדורים:",
    "נספחות:") at Word's size and weight. Keys (point 6): a contents line names a section with its subtitle
    ("אותיות, הוראת..."), so both sides reduce to the same string: `volume2.key`'s first word, plus the following
    words (up to the first comma or colon) only where two sections or two contents lines share the first word
    (front lines such as the prefaces), one function in `volume2.py` that both sides call. `add_keys` already covers the whole tex; `\milonsecmark` records `\c@page`
    only for numbered pages. Tested on both contents pages: every "– name" line naming a body section gets its
    number; volumes.py's unique-key check stays. The index's first printed number reaches TeX as a macro texer
    writes into `content.tex` (`\def\milonindexfirst{..}`; the aux is rewritten each pass); no index PDF → the line
    prints without a number and is listed for the Rav.
R7. **Counting and parity** (points 1-3): the front (title page included) ends on an even PDF page count
    (`\milonfrontend` pads with an empty page), so the index (even, padded) starts on a left-hand page and
    `\mybookname` too. `\milonfrontend` writes `\milonfrontpages{N}` (N = `\ReadonlyShipoutCounter`, the same pass);
    the counter is set to -1 right before `\mybookname` (texer writes it, after `\milonfrontend`'s last
    `\clearpage` and padding), so the body stays א; check 5 asserts `\mybookname`'s page is -1 and the body's first
    page א (`pages.Book.number`). `index_pdf.add`
    inserts the index after N pages (from the aux; 2 when absent), `qa/pages.py` and `qa/volumes.py` read N
    instead of OPENING_PAGES / 2.
R8. **The index's numbers** (10.7): its first printed number vs N + 1: reported (a question for the Rav, who said he
    renumbers his index), not a failure.

## Code

- `src/front.py`: `print_pages(path)` → a list of page groups (kind, paragraphs with alignment, size, bold runs, tab
  parts, empty paragraphs, footnote marks with Word's numbers), using Word's PDF for R2. Its own paragraph reader
  (not `add_paragraph`, which drops empty paragraphs and reads no alignment or size).
- `src/texer.py`: after `\milonvolumeonefront{title}`, `\milonfrontbegin`, the pages, `\milonfrontend`; then the
  `\setcounter{page}{-1}` and `\mybookname`. Front contents keys and the index number line.
- `input_tex/milon.tex`: `\milonvolumeonefront` without the -3 and `\milonfrontpages{2}`; `\milonfrontbegin/end`,
  `\milonfrontpage`, `\milonfrontblank`, `\milonfrontpar{align}{size}{text}`, `\milonfronttab{a}{b}`,
  `\milonfrontnote`, the contents line (reusing `\milonconline`'s leader), outside multicols.
- `src/index_pdf.py`: insert after N (aux); expose the index's first printed number.
- `qa/pages.py`: front = N alone (`tex/milon.pdf` holds no index); `qa/volumes.py` (which reads `milon-1.pdf`):
  N from the aux, plus `pages_added(index)` after it, instead of 2/OPENING_PAGES.
- Every page-by-page check skips `book.front_pages()` (point 8): word_oracle, structure_oracle, rules.py, sanity.py
  (its PDF parts), header_sides.py, page_breaks.py, title_pages.py, thumbs.py, text_oracle (already).

## Checks (red first)

- `qa/front_print.py` (new, in check_all): (1) the front's text: every word of פתיחה after its title page printed
  in the front pages, in order, nothing else but the contents' leaders and numbers (text_oracle's tokens and
  pairing); (2) R2: every new-page group opens a PDF page, blank pages blank; (3) R3c: placed lines within a line
  of Word's scaled height; (4) R6: every numbered contents line's number = its section's first page, every contents
  key unique (front and body); (5) R7: N even, `\mybookname` on an odd PDF page; (6) R8 reported; (7) R5: no
  header, number, thumb or rule on front pages; (8) R4: each footnote on its mark's page, Word's numbers.
- `qa/front_units_test.py`: index_pdf and pages/volumes with N ≠ 2 (a fake aux); the R3 kind precedence on
  synthetic paragraphs (no book text: `qa/text_guard.py`).
- After the build: `milon.fnl` rows = the body's `\myfootnote` count (the front adds none); check_all all pass.

## For the Rav (file 10)

- First: the contents' lines naming front sections have no number, since the front prints none, yet he asked for
  numbers ("גם כאן שיצויינו מספרי העמודים"): number the front pages (how), or leave those lines bare?
- The front pages as a sample for his marks; the hidden markers "(עמ' 2)", "(עמ' 5)" (which page each goes on);
  front lines with no number in the contents; the index's first number (10.7).
- Volume 2's front stays as built.
