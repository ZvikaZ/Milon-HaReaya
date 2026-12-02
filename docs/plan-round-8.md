# Plan: the Rav's round of 2/12/2026 (round 8)

What arrived and what each note means: the artifact "The Rav's 2/12 Round"
(https://claude.ai/artifact/JgsQxhwFDjV9bQXzkjsyr2) and `parser/review/2026-12-02-rav-book-notes/README.md`.
The user, 2/12: "go ahead. create a plan, and start working. dont forget to collect new questions round".
Decisions D1 and D2 of that page are taken as recommended (the user's "go ahead"); D3-D7 go to questions file 8.

Every note: a ledger row (`parser/review/rav-ledger.md`, ids 8.x), a failing check first, then the fix, as a rule for
the whole book read from Word's structure (no lists of places). A list a rule produces is printed as its output, never
used as its input. The repo is public: no more than 7 consecutive words of the book in a tracked file
(`qa/text_guard.py`). The Rav's photos (evidence for R2) stay in `review/` (gitignored).

Review round 1 (2/12): rejected, 12 points; all taken in below.

## 0. Baseline: the DOCX of 2/12

1. `qa/check_all.py` on the new DOCX with today's parser (running): record which checks fail, and why, before any
   change. Text changes of the DOCX (his fixes) are expected in nothing: every check reads the same DOCX.
2. Failing tests first, then fixes:
   - **"♦♦"** (U+2666; 8.18): a spec paragraph (`lab/scripts/add_spec_case.py`) + golden (centered_meuyan, the ◊
     rules of `parse.py` steps 1 and 8 extended to ♦); `qa/sanity.py`'s body-◊ size check and `qa/rules.py`'s ◊-line
     centering made to read ♦ too, each shown red on today's build first.
   - **A line opening with "*"** (a former footnote): a spec paragraph; golden = its text's ordinary type (definition),
     the "*" printed as text. Red if it is typed otherwise.
   - **Notes of a section without letters** (8.11): new check in `qa/footnote_refs.py`: in every chapter, the book's note
     numbers restart only where `\resetfootnotecounter` is written (chapter, letter, end of introduction), and run on
     1, 2, 3… between; on משיח וגאולה this means no restart. Where texer calls the reset is listed first.

## 1. Definitions read from Word (`src/word_pages.py`, beside `is_back`)

- **Introduction** of a section (or a part): the body paragraphs after the section's title page (and its back, when
  the back holds a motto or a credit) up to the first of: a headword entry (a paragraph opening with a `subject_*`
  run), a letter heading, a Word page break. It exists when at least one body paragraph precedes that point and none
  of them opens with a headword. `introductions(docx)` returns, per section: its paragraphs, whether it ends at a page
  break, its length in Word pages (Word's count: stable, unlike ours, which depends on the page style), whether Word
  puts it alone on the page after the title page (`is_back`).
- The build prints the introductions found (section, Word pages, how it ends); `qa/title_pages.py` compares that list
  with `sections_info.csv`'s `Intro?` rows (קבלה, אותיות) and fails if they disagree. Word's reading wins; the csv's
  columns stay until the check is green on the whole book, then become unused (not deleted, a note in the csv).
- **Word page break**: as `word_pages.mark_breaks` reads it (page breaks and next-page section breaks, by paragraph).
  It reaches texer as `layout_requests` rules do today ("newpage", ledger 7.10): `main.py` computes them from the
  DOCX, texer applies them at the item they name.

## 2. Rules for the PDF (in this order)

| id | rule | from | red check first | where |
|---|---|---|---|---|
| R6 | A note's number has no period: in the note ("1" not "1."); the text's mark and the web book have none today (checked) | Q35, D1 | `qa/rules.py`: a note whose first printed token is a number followed by "." | milon.tex line 124 `\deffootnote` |
| R7 | U+2013 / U+2014 right after a headword's text (types `subject_*`, `sub-subject_*`, their `fake_`/`lead_` forms), in the same paragraph, with only spaces between, prints as "-". Not U+05BE, not other dashes | 8.12 | a spec paragraph with "–" after a headword (golden: the text with "-"); `qa/text_oracle.py` reads such a dash as "-" on Word's side (a rule in its normalizer, counted) | a shared helper `src/dashes.py` used by texer and webber (the parse keeps Word's text: `debug.json` = Word) |
| R5 | The running header after an introduction is the section's full title (Word's), never its short name | 8.9 | `qa/title_pages.py` intro_headers: for every section with an introduction, the header after it = Word's title | texer `handle_intro`: the header reset uses the long name (`current_section` holds the csv short name: checked first) |
| R1 | Keep every Word page break, except before a one-letter heading of a section whose letters go on on their page (LETTER_REASON: a rule, the Rav's answer 38) | 8.7, 8.13, 8.15, 7.15 | `qa/page_breaks.py` with KEPT_ON_PAGE emptied: red on today's book (7 places); plus a new check: no page of the body is blank or holds only a heading | `word_pages` rule "break" → `layout_requests` → texer `\milonnewpage` (a no-op at the top of a page, which it already is: checked in `qa/pagetest` first) |
| R2 | **Introduction pages.** An introduction of one Word page: its page (a back or its own) is clean (no running header, no page number; the tab stays, as in his photo of מספרים; the page still counts), in two balanced columns; vertically centered when on a back. Longer: the header "‹full title›, הגדרות מבוא" over its pages, numbered as usual. If ours overflows a one-Word-page introduction to a second page, that page is numbered and headed (the clean style is for a page holding only the introduction) | 8.7, 8.8, 8.13, 8.15, 8.16, photos | `qa/title_pages.py`: every introduction's pages by the rule (header text, number, two columns ±1 line); BACK_ACCEPTED emptied (מספרים, השגחה) | milon.tex: a page style `milonclean` (fancyhdr empty, thumb kept); texer at the introduction's end |
| R3 | An introduction that Word puts alone after the title page (`is_back`) prints on the title page's back, as R2 (two columns, clean, centered). The full-width block tried 27/11 (ledger audit) is not used | 8.8, 8.16 | as R2 | texer `layout_request` back + R2's page kind |

R2's clean page for an introduction that is not on a back (מוות's short page) rests on "גם במדור מוות" and the
photo of מוות; the clean page for every one-page introduction is our generalization: a notice in file 8.

| id | rule | from | red check first | where |
|---|---|---|---|---|
| R9 | Volume 2 opens: title page, blank, contents, blank, פסוקים's title page, its motto; first body page ז. **Parity**: today volume 2 has 2 pages before א (odd א on the left); now 6 before ז (7, odd, on the left): the body's sides do not change. Inside the same xelatex run (`\milonvolume` emits the four pages, then the chapter). The title page's and contents' text read from `input_dict/שער לכרך ב.docx` (a plain reader as `front.py`); the contents' page numbers from the .aux (the second pass) | 8.1, 8.2 | `qa/volumes.py` rewritten first (red today): volume 2's pages 1-6 carry no number, 5 = פסוקים's title, 6 = its motto, 7 = ז on the left with the first entry; the printed text of pages 1 and 3 = the DOCX's words (in its order); each contents line's number = the page where that section starts | texer, milon.tex |
| R8 | Tabs: one slot height for the whole book: the 24/11 book's (all of the book's tabs in one column, "גודל הלשוניות ששלחת בפעם הקודמת"), plus one slot for מפתח מקורות after נספחות (D6 may add one); each volume's tabs from the top; a two-line name in one size | 8.3, 8.19, 8.17 | `qa/thumbs.py` extended: each tab's black height measured by a vertical scan; equal across volumes and = the frozen 24/11 height ±0.5pt; the two lines of a name at one font size (red: "מדרגות / אישיותיות") | polythumbs.sty slot count; the two-line name |
| R10 | A back of short lines keeps Word's paragraph layout, from the DOCX's fields: empty paragraphs and `w:spacing@before` before a line (its height on the page), `w:ind`, `w:jc` | 8.20, 8.22 | `qa/title_pages.py`: on each back, a line's height = the DOCX-derived height ±1 line; the indent ±2mm. Word's own PDF (`qa/word_render.py`, Word COM) only in the lab, to confirm the DOCX reading | texer back pages |
| R11 | Where Word changes to two columns under a heading that stands in one column (`word_pages.column_changes`), the heading prints above both columns, so both start level; the pages of that Word section carry the heading as running header. Checked with 7.10's newpage rule (same place) | 8.23, 8.24 | `qa/title_pages.py`: on the first page of such a section, both columns' first lines level ±1pt; its pages' header = the heading's text | texer |

After each rule: the spec (`check_spec.py`), `qa/check_all.py`, and after R1, R2, R3, R9, R8 also `--pagetest`. A spec
case in `dict_check.docx` + golden for R7 and for the parse-level parts of R1-R3 (an introduction ending at a page
break; one on a back; none). Each step updates `parser/CLAUDE.md` (the pipeline notes), `docs/status.md`, the ledger.
No golden of `tex.golden.short` is regenerated: it is a reference of old rounds, not a test.

## 3. New content (after file 8's answers)

- **The front matter (7th edition)**: the web book now (`qa/doc2docx.py`, `front_sections.csv`, `check_web`); the PDF
  later, in volume 1 "like the old print" (its look: a question, file 8). Font Monotype Hadassah (D7).
- **מפתח הערכים**: Word → PDF (COM export), joined into volume 1 after the front matter, before the dictionary. It
  moves volume 1's numbering: joined inside the run as included pages (`pdfpages`), counted, so parity and numbers
  stay true; its own tab (D6) and size (D3) after his answers.
- **מפתח מקורות**: the old typesetter's PDF when it arrives, included the same way after the appendices.

## 4. Questions file 8 (collected as we go: `parser/lab/tradeoffs8/rav8.json`)

Notices: D1 (no period), D2 (contents with numbers), R1 (Word's page breaks kept; letters go on), R2 (the one-page rule,
clean pages, our generalization for מוות-like pages), R3, R5, R7, R8 (the slot size; מפתח מקורות' slot), R9 (volume
2's opening pages, ז), R10, R11. Questions: D3 (the index's page size), D4 (two deleted dashes), D5a (a headword's
line alone at a column's foot), D5b (the letters of מונחי קבלה), D6 (a tab for מפתח הערכים), D7 (the font), the front
matter's look in print; and what the build turns up. Built like file 7 (`lab/scripts/tradeoffs.py`), reviewed by the
rules of `rav-questions-review` before the user sees it.

## 5. Order

0 baseline → R6 → R7 → R5 → (introductions: definitions, R1, R2, R3) → R9 (parity proof first) → R8 → R10 → R11 →
web data (new DOCX + front matter; deploy waits for the user) → questions file 8 for the user → section 3 after his
answers. Commit each step. No push.

## 6. Review round 2 (2/12): approved, with these gates

1. **Introduction vs. short lines.** An introduction holds running text: at least one paragraph of 15 words or more
   (Word's `is_back` "short lines" rule stays the mark of a credit, a list, a contents page, a part's one line: those
   keep today's handling and R10). `introductions()` gets a red test on both sides: spec cases of a credit on a back
   (stays numbered, R10) and of running text (an introduction). The printed list is checked by eye against the seven
   the Rav named (מוות, מדרגות, מקומות, מלאכים, מספרים, השגחה, מצוות) before any rule uses it.
2. **קבלה and אותיות.** The build prints their Word page counts. More than one page: they keep today's look with the
   header "‹full title›, הגדרות מבוא" (R2's long case; R5 after). One page: they become clean like the rest, and that is
   a notice in file 8 (the Rav never asked it of them). `title_pages.py` checks each introduction's look by its length,
   not only that the sets agree.
3. **R8 arithmetic.** h0 = the 24/11 book's slot height = usable edge / its slot count (28 tabs, one volume). Each
   volume's slots now: volume 1's tabs + (D6: מפתח הערכים), volume 2's + מפתח מקורות; each is below 28, so n·h0 fits the
   same usable edge. `thumbs.py` checks n·h0 ≤ usable for each volume; if an answer ever makes it not fit, the slot
   shrinks to usable / n of the fuller volume (one height for the book still). The tab assertions of `volumes.py` (first
   tab in the top slot, last in the bottom one, by the .aux counts) are listed in R9's rewrite and changed there, red first.
4. **Clean pages in the other checks.** After R2: `qa/header_sides.py`, `qa/rules.py`, `qa/sanity.py`, `qa/pagetest/check.py`
   are run; a page without header or number is accepted where `introductions()` (the rule, via `tex/milon.lay` or a list
   texer writes) says it is an introduction's clean page, never by a list of page numbers.
5. **R10 not circular.** Heights are measured as a fraction of the text area (our margins are not Word's). The DOCX
   reading is confirmed once against `qa/word_render.py` (Word's PDF) on both named backs (vol 1 p352, vol 2 p314),
   recorded in the ledger; the Word comparison is a lab step, not a `check_all` default.

Minor: R7: in "headword – phrase – text" only the first dash (right after the headword) becomes "-"; a spec paragraph
shows both. `qa/check_web.py` runs right after R7. R1's no-blank-page check: a baseline count on today's book first
(title pages' backs, volume ends are legitimate: by rule, not by count). R9: `volumes.py` keeps "the two files are every
page once" with the cut now before volume 2's title page.
