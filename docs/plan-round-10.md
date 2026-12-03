# Plan: the Rav's round 10 (3/12/2026 evening)

Review: REJECT (10 points, all taken), then APPROVE with 5 small fixes (taken: the marker regex, the site's reading
of פתיחה unchanged, shared keys fail volumes.py, two-column introductions read from the build, the -3/-2 numbers).

Source: `parser/review/2026-12-03-rav-answers-9/` (his answers on questions file 9, notes on both volumes of 3/12,
a new `פתיחה (1).doc`). Ledger: `parser/review/rav-ledger.md`, rows 10.1-10.16. Every item below: a ledger row, a
failing check first (red on the 3/12 build, `lab/b9head/` or the volumes he annotated), then the fix, then
`qa/check_all.py` ALL PASS. Rules from Word's structure, never a list of places (memory: generalize the Rav's notes).

Page geometry used below (our page 770.4pt tall; the body's first line's top at 102.9pt; line pitch 14.4pt; the
page's middle 385.2pt).

## Nothing to build

- 10.1 (Q47 font): "זה בסדר" — Hadassah Friedlaender stays.
- 10.4 (Q48 contents): "כן – כמו היום".
- 10.7 (the index's page numbers, Word's from 23): will move when the front matter comes; his Word's numbers, his
  matter.
- 10.8 (Q50 colours): black and white; he edits the index DOCX himself ("כך אעשה"); we wait for it.

## A. Volume 2's contents: "נספחות:" bold (10.5)

Word has "נספחות:" bold (11B, `bCs`), as "מדורים:". Our bug: `volume2.contents_page()` decides a line's bold by
`line.split()[0] in t` for some run; "נספחות:" is one line of a paragraph that goes on after a line break, and its
colon is a run of its own, so the test fails ("נספחות:" is in no run). Fix: cut the paragraph's runs at line breaks
(as `title_page()` does) and set a line bold when its lettered runs are bold.
Check (red first): `qa/volumes.py` — every non-"–" line of volume 2's contents page prints bold exactly where Word's
runs are bold (the DOCX through `StyleResolver`, the PDF through `pdfmodel`).

## B. Title pages at Word's places (10.2, 10.3, and C below)

His words: "העמוד הזה צריך להיות זהה בצורתו לעמוד השער בכרך א. עמוד השער בכרך א נמצא בקובץ הפתיחה"; "לעשות רווח
בין השורות האלה כשורה וחצי" (מהדורה שביעית / ירושלים).

Today `volume2.title_page()` stacks the lines at 1.2× their size, from the page's top + 1.5cm: the block is 338pt
tall from 202pt; Word lays the same DOCX 472pt tall (Word's PDF of it, our Word: Monotype Hadassah is substituted
there, so line heights are approximate). Volume 1's title page (the new פתיחה's first page) differs from volume 2's
DOCX in its spacing: 36pt between מהדורה and ירושלים (Word), where volume 2's has 16pt — what he asks for.

Rule: a title page prints each lettered line at Word's place, as a back page does (`word_pages.back_layouts`):
top as a fraction of the text area, from the DOCX's empty lines, line spacing and spacing before/after. The line
computation of `back_layouts` is taken out into a function over a list of paragraphs (`word_pages.page_lines`), used by
both. "(עמ' N)" lines (the editor's page markers in פתיחה) are not printed.

Volume 2's title page takes its **shape** from volume 1's: its lines are matched one to one with volume 1's title
page's lettered lines in order (same count: 8 and 8 today; "כרך ראשון" ↔ "כרך שני"), and each takes the place of its
match. If the counts differ (a DOCX changed), volume 2's own places are used and a warning is logged.

Matched lines also take volume 1's sizes (and weight), so the two pages are one shape even where the DOCXs' sizes
differ (a warning names each line whose size differs).

The page markers: a line matching `^\(\s*עמ['׳]\s*[\dא-ת"״'׳]+\s*\)?$` (a bracketed עמ' and a number, alone on its
line, the number in digits or letters with or without quote marks; the closing bracket may be missing: "(עמ' 4") is
not printed; one function (`front.page_marker()`), used by the title-page reader only (the site keeps its reading of
פתיחה as today: web_check lists every paragraph), with a unit test in `qa/` on the forms in פתיחה and "(עמ' י״ב)".

Check (red first): `qa/volumes.py` — compares the two printed pages: volume 2's title page against volume 1's title
page (C), line by line in order, every line's top within 2pt and its size within 0.5pt (not against `page_lines`, the
fix's own computation); and the gap between "מהדורה" and "ירושלים" at least 1.5 of their lines. Red today: volume 1
has no title page of its own (C), and volume 2's lines are 1.2× stacked.

## C. Volume 1's opening: its title page, the index, then "מילון הראיה" (10.11)

His words (on the blank page after the index): "צריך לבוא כאן עוד עמוד שער עם מילון הראיה (בעמוד שמאלי. ועמוד
ימני ריק אחריו) כמו בוורד אצלי." In his files the order is פתיחה (its first page: the title page "מילון הראיה ...
כרך ראשון"), the index, then the main DOCX (its first page: the heading "מילון הראיה", our `\mybookname`). Today
volume 1 opens with `\mybookname` and its blank back, the index is inserted after them, and the body follows the index.

Change: texer writes volume 1's title page (B's renderer on פתיחה's first page) and a blank back before
`\mybookname` (`\milonvolumefront`'s first half, generalised to take a title page alone). `index_pdf.OPENING_PAGES`
stays 2: the index goes after the new title page and its back, then `\mybookname`'s page (a left-hand page: the index
takes an even count) and its blank back, then the body from א on a left-hand page. Without פתיחה.docx: as today.
The rest of the front matter (dedication, approbations, prefaces, abbreviations) waits for 10.6 (photos of the old
print).

Page numbers: milon.tex starts the counter at -1 (`\mybookname` = -1, its back 0, the body from א = PDF page 3).
With two pages before it the counter starts at -3, so `\mybookname` stays -1 and the body stays א; the new pages are
`empty` style (no number, no tab); the build log is checked for errors from `\alph` of -3 and -2 (sanity's log check). `qa/pages.py` (`FIRST_OFFSET`), `qa/header_sides.py` ("PDF page 3 is page א"),
the docstrings of `pages.py` / `index_pdf.py` and `volumes.index_pages`' message ("page א" after the index → the
book's title page after it) are updated; `pages.Book` reads the offset from milon.aux (texer writes the number of
front pages) rather than a constant, so a build without פתיחה works too.

The oracles: `pages.Book.front_pages` (one place: volume 1's title page and back, volume 2's four opening pages)
is skipped by every DOCX-to-PDF check (text_oracle, word_oracle, structure_oracle, page_breaks, title_pages where it
reads the body, rules, sanity); `volumes.py` checks those pages' words against their own DOCX (פתיחה, שער לכרך ב).

Without `input_dict/פתיחה.docx`: no title page in TeX, the counter at -1, front_pages without them, C's check
skipped with a note, B's volume 2 page on its own places. `qa/check_all.py` is run once with the file moved aside.

Check (red first): `qa/volumes.py` — volume 1: page 1 is the title page (its lines = פתיחה's first page's, markers
aside), page 2 blank, then the index (as today), then a page whose only text is the book's name (odd PDF page), a blank
page, then the body's first page, numbered א in its header, on an odd PDF page.

## D. One-column introductions higher (10.12)

His words: מוות "צריך להגביה שהשורה התחתונה תהיה כשתי שורות מעל חצי העמוד"; מקומות "...בערך כשלש ארבע שורות מעל
חצי העמוד"; מספרים "להגביה שהשורה התחתונה תהיה בחצי העמוד". Measured on his volumes: the blocks are 141, 112 and
155pt tall; his three wishes put their first line at 216, 216-230 and 230pt. One rule meets all three within a line:
**the block's first line 8 lines (8 × 14.4pt) below the body's first line** (102.9 + 115 = 218pt), not centred.
His words speak of the last line: so the block never ends below the page's middle — a longer block (up to 200
words) starts higher, its last line at the middle. `\milonintrobegin[1]` sets the minipage in a box first, then
`\vspace*{\dimexpr min(8×14.4pt, middle − box height − the body's top)}` (the pitch as a length, `\milon@pitch` =
14.4pt: inside the clean page `\baselineskip` is not the body's), `\vfill` below.

Check (red first): `qa/title_pages.py` intro_pages, one_column: the first line's top within 3pt of the body's first
line + 8 pitches, or the last line's bottom within 3pt of the page's middle when the block is taller; never below
it; and his three wishes, each within one line (the last line vs the page's middle: −2, −3.5, 0 lines).

## E. A two-column introduction at the page's top (10.13)

His words (מדרגות והערכות אישיותיות): "להגביה לראש העמוד להנמיך את העמודה השמאלית שתתחיל בגובה השורה של אישיות -
מימין". Today the two-column block is centred on the page and its first line, "הגדרות מבוא:" (a short bold line
ending in a colon, alone in its paragraph), opens the right column.

Rule: a two-column introduction starts at the page's top (no `\vfill` above); an opening line that is a heading of
its own (bold, ending in ":", at most 4 words, a paragraph of its own: texer sees it as the introduction's first item)
is set above the columns at the start (right) margin, through multicols' preamble (`\begin{multicols}{2}[heading]`,
the columns stay balanced), so both columns open level with the first entry. The rule holds for every two-column
introduction; which ones are two-column is read from the build (`layout_rules`' intro vs intro1 actions) before
claiming it, and the build's report names the pages.

Check (red first): `qa/title_pages.py` intro_pages, two columns: the first line within one line of the body's first
line; the two columns' first lines level (within 2pt), the heading line above them.

## F. פסוקים' motto lower, with more leading (10.14)

His words: "להנמיך בשתי שורות ולהגדיל קצת את הרווח בין השורות (שיהיה דומה יותר לעמוד המקביל בספר בהדפסה
הקודמת)". Today its first line is at 120.8pt, pitch 14.4pt. Rule (a motto page: texer's begin_moto; פסוקים is the
only one): two lines more white above, leading 1.15× (16.6pt).

Check (red first): `qa/title_pages.py` (or volumes.py): a motto page's first line at least 2 pitches below the body's
first line + its 3/12 offset (≥ 149pt), its line pitch 16-17.5pt.

## G. The appendices' contents page (10.15, 10.16)

His words (on the back of the נספחות title, its list of parts): "להגביה את זה ולקרב ל- התוכן: (שהמרווח ביניהם יהיה
כשורה שתיים) גם כאן שיצויינו מספרי העמודים"; on "התוכן:": "להגדיל את הגופן (בוורד הוא 12 לעומת המילה הערה: שהיא
10)". Today the back's lines are at Word's places (8.20, 8.22: Word's own gap is 50pt of 842, ours 63pt) at the body's
size.

Rules:
1. A back line prints at Word's size: `WLine` gets a `size` field (the line's largest lettered run), `\milonbackline`
   a fourth argument, the size (with a 1.2 leading, as the body's commands). Today only "התוכן:" differs (12pt); the
   notes stay 10pt.
2. A back that holds a section's contents list (the lines `parts.py` reads: "התוכן:", then "- <title>" lines) prints
   the list as a contents page: two lines (of the list's size) under its heading, each line with a dot leader and its
   part's page (`\milonconline` and `volume2.key`, the parts' commands write their pages already: `add_keys` covers
   `\mypartchapter` and `\mypartsubsection`). The lines after the list (the note "הערה: ...") stay at Word's places.
   Two sections sharing a key (the .aux's last definition wins: a part opening with a section's first word would
   take its number) fail `qa/volumes.py` (it reads the keys from `tex/content.tex`'s `\milonnextkey`s), beside
   `add_keys`' warning.

Check (red first): `qa/title_pages.py` back_layout: "התוכן:" at 12pt; the list's first line 2-2.5 of its lines under
the heading's; every list line ends with a number (Hebrew letters, `volumes.numeral`) equal to the printed number of
its part's title page (`pages.Book.number`).

## H. For the Rav (the user relays; no file)

1. 10.6: yes — we ask for photos of a few front pages of the old print (the dedication, an approbation, a page of
   the abbreviations list).
2. 10.9: the index's pages break differently in our Word (the fonts are all there: the PDF embeds every font the DOCX
   asks for; a Word version or printer difference): could he send the PDF his Word makes (File → Save As → PDF)?
   Then the pages are exactly his. With the black-and-white version (10.8).
3. 10.10: the header "מפתח הגדרות הרצי"ה והרד"ך" over the index's last part: we print Word's pages as they are, so
   it is set in Word (a section break before that part, its header unlinked from the previous one).

His PDF gets a name of its own: `index_pdf.RAV_PDF` = `input_dict/מפתח הערכים.rav.pdf` (gitignored as `*.pdf`).
When present it is the index, never overwritten; when older than the DOCX, a warning (his DOCX changed since his PDF:
ask for a new one). Without it: Word's export as today. `qa/volumes.py` compares the pages against whichever PDF
`index_pdf.source()` names. A unit check in `qa/` for `source()` on the three cases (only DOCX, his PDF newer, his PDF
older), with temp files.

## I. The new פתיחה

Install: `פתיחה (1).doc` → `input_dict/פתיחה.doc`, its DOCX (`qa/doc2docx.py`) → `input_dict/פתיחה.docx` (the old
ones kept as `.2026-12-02`). `--web` and `qa/web_check.py` (front sections; the dedication's font change is no
concern of the site). No deploy without the user's OK.

## Order and verification

A, then B+C (one renderer), D, E, F, G; each: red check, fix, a slice build (`--percent` cannot hold volume 2's front:
whole book), `qa/check_all.py` ALL PASS at the end, `qa/check_web.py` after I. Then: parser/CLAUDE.md (the title
page renderer, intro placement, back sizes and contents), docs/status.md, ledger rows done, commit.
