# Plan: the Rav's round 9 (3/12/2026)

Ledger rows 9.1-9.10 (`parser/review/rav-ledger.md`, round 9). Inputs: `parser/review/2026-12-03-rav-answers-8/`
(answered.pdf = questions file 8 with his answers, volume1-annotated.pdf = volume 1 of 2/12 with his notes,
docxdiff.txt = the new DOCX's text edits); the new DOCX is installed as `input_dict/מילון הראיה.docx` (dated copy
`.2026-12-03.docx`). Standing rules: every note becomes a rule read from Word's structure (no per-place lists); a
check red on today's build before each fix; check_spec, check_all, check_web green at the end; no book text in tracked
files (qa/text_guard.py); commit, no push.

## Nothing to build (answers that keep today's book)
9.1 Q39 the appendices' note at Word's place ("זה טוב כך"); 9.2 Q40 a slip; 9.3 Q41 the letters of מונחי קבלה stay;
9.4 Q42 the dashes deleted on purpose (the DOCX). Close 8.14, 8.21, 8.22, 8.27 in the ledger.

## R9-1. A short introduction: one centered column, no tab (9.8, 9.9)
His notes on מוות ועניינו and מקומות וארצות (the introduction on the title page's back, today two balanced columns):
"לעמד במרכז העמוד בעמודה אחת", "בעמודה אחת באמצע העמוד", and on both pages' tab "למחוק לשונית כאן". The old print's
photos (`review/2026-12-02-rav-book-notes/picture1.png`, `picture2.png`) show the same: one column, a block in the
page's middle, no tab. On 26/11 (8.13) he asked for מדרגות "לעמד את הגדרות המבוא בשני טורים", and did not mark it
on 2/12's volume 1 (two columns there): it stays two columns.
- Rule (word_pages): a one-page introduction (Intro.short) of at most INTRO_COLUMN_WORDS words (200) and with no
  footnote prints in one column; longer ones (today only מדרגות, 291 words) in two balanced columns, as today.
  Today's short ones: מוות 104, מקומות 59, השגחה 73, מספרים 121, מלאכים 115 words (one column), מדרגות 291 (two).
  200 = about a third of the page in one column; the gap is wide (121 / 291). Intro gets a property `one_column`.
- texer: `\milonintrobegin[1]{title}` (the optional 1 = one column) for such an introduction.
- milon.tex: one column = a block of the book's column width (`\columnwidth` of the two-column body), centered on the
  page across and down, its lines justified as the body's; two columns as today. Both: the page has no tab
  (a page style without the thumb: the header, number and rule were already gone).
- Checks first (qa/title_pages.py intro_pages): for each short introduction, from word_pages: one column (every
  line's x-extent within the middle column's band: its centre within 2pt of the page's text centre, its width at most
  the column width + 1pt) or two (as today), vertically centred (the white above and below within 2 lines), and no
  tab on the page (no filled black rectangle at the edge, as qa/thumbs.py finds tabs). Red on today's build
  (`lab/b8head`): 5 introductions in two columns, 6 pages with a tab.

## R9-2. A back's line without an indent of its own: centred (9.10)
His note on the credit of בעלי חיים ("רוב ערכי מדור זה נלקטו...", on the title page's back): "אמור להיות באמצע הרוחב
של העמוד". In Word that paragraph has no `w:ind` and no `w:jc` (it starts at the right margin); the appendices' back
lines all carry the indent he set (`w:ind left=1650`, 8.22, his "להסיט את כל זה יותר למרכז הרוחב של העמוד").
- Rule (word_pages.back_layouts): a back line whose paragraph has no start indent and no alignment of its own is
  centred (WLine.centered); its height stays Word's (8.20). A paragraph with an indent keeps it, as today.
- Check: qa/title_pages.py back_layout reads WLine.centered from word_pages: with the rule, red on today's build (the
  credit starts at the right), green after.

## R9-3. מפתח הערכים in volume 1, Word's PDF at the book's size, no tab (9.5, 9.6; closes 8.25)
His words: "את מפתח הערכים נעביר לpdf כמו שזה, וזה יהיה תקין להדפסה" (8.25), and file 8: Q43 "כך לעשות." (shrink to
the book's page), Q44 "לא – בלי לשונית".
- src/index_pdf.py: `input_dict/מפתח הערכים.docx` (gitignored, the book's text) → `input_dict/מפתח הערכים.pdf` by Word
  (COM ExportAsFixedFormat, as qa/word_render.py), redone only when the DOCX is newer than the PDF; without Word or
  without the DOCX: a warning, no index (the build goes on).
- texer.cut_volumes: volume 1 = milon.pdf's volume-1 pages with the index's pages inserted after the opening page and
  its back (before page א), each index page placed on a new page of the book's size (20.7cm × 10.7in) scaled by
  min(width ratio, height ratio) (≈0.967) and centred, as Word prints it (its own page numbers 23..., its header);
  an odd count gets a blank page after it, so page א stays a left-hand page. milon.pdf is unchanged (the checks that
  read it are untouched); a build without a volume break (a slice) adds no index.
- Check (qa/volumes.py): volume 1 = its opening pages + the index's pages (+ a blank when odd) + milon.pdf's
  volume-1 body, in that order; each index page the book's size; its text the index PDF's text (same words in
  order); no tab on them; page א still on the left (odd PDF page of milon-1.pdf). Red on today's build (no index).
- CLAUDE.md (parser): the index step; the root CLAUDE.md's pipeline line.

## Back to the Rav (9.7): questions file 9
Q45 (the font Monotype Hadassah) and Q46 (volume 2's contents page, the front pages) came back unmarked: asked again,
marked as repeated, with the same options; plus notices of what round 9 did (R9-1..3, with examples) and, as a
notice, the rule's threshold (short introductions in one column, מדרגות in two, as he asked on 26/11).

## Order
R9-2 (smallest) → R9-1 → R9-3; after each: the check red before, green after; spec (check_spec) for any parser
change; then a full check_all, check_web (the new DOCX's text on the site), the questions file 9 (reviewed three
times), status.md, commit.
