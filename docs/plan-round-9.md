# Plan: the Rav's round 9 (3/12/2026)

Ledger rows 9.1-9.10 (`parser/review/rav-ledger.md`, round 9). Inputs: `parser/review/2026-12-03-rav-answers-8/`
(answered.pdf = questions file 8 with his answers, volume1-annotated.pdf = volume 1 of 2/12 with his notes,
docxdiff.txt = the new DOCX's text edits); the new DOCX is installed as `input_dict/מילון הראיה.docx` (dated copy
`.2026-12-03.docx`). Standing rules: every note becomes a rule read from Word's structure (no per-place lists); a
check red on today's build before each fix; check_spec, check_all, check_web green at the end; no book text in tracked
files (qa/text_guard.py); commit, no push.

Revised after the reviewer's REJECT (3/12): the text now states what was built (7d31ad3) and why; no code change.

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
  footnote prints in one column (property `Intro.one_column`); the others in two balanced columns, as today.
  Today's short ones: מוות 104, מקומות 59, השגחה 73, מספרים 121, מלאכים 115 words (one column), מדרגות 291 (two).
  The threshold is not what fits a page (a column line holds about 9-10 words, so even 291 words would fit one
  column, about 32 lines): it lies between his one-column examples (59, 104 words) and his two-column one (291),
  in the wide gap between 121 and 291 words.
- Wiring: `layout_rules()` emits a new action `intro1` for such an introduction (`intro` for the other short ones,
  `introlong` as before); `layout_requests.INTRO_KINDS` holds it, and its docstring and `intro_kind()`'s describe it;
  texer treats `intro1` as `intro` (`intro_due`) and sets `intro_one_column`, writing `\milonintrobegin[1]{title}`.
- milon.tex: at `\milonintrobegin` the columns are already closed (`\milonendcols`), so the width is stated outright:
  a minipage of (`\textwidth` − `\columnsep`) / 2, centred across with `\hfil` on both sides and down with `\vfill`,
  its lines justified as the body's; two columns as today. Every introduction's clean page (one or two columns) has
  no tab: the page style `milonclean` drops the thumb (the header, number and rule were already gone).
- Checks first (qa/title_pages.py intro_pages), for each short introduction (from word_pages):
  - no tab on the page (one or two columns): a tab is white text (color 0xFFFFFF), as qa/thumbs.py finds tabs
    (pymupdf's get_drawings does not see the tab's fill);
  - one column (`one_column()`): the whole block's width (from its leftmost to its rightmost text) at most one
    column's width + 1pt, i.e. every line within one column's width of the text area's centre line; the block's
    middle across within 2pt of the text area's centre line (a single line's centre is not tested: a paragraph's
    last line is short); vertically, the white above and below the block, measured against the text area (not the
    paper: the margins are 3.5cm top, 1.8cm bottom), within two lines (28pt) of each other;
  - two columns: balanced, as today (the vertical test is the one-column page's only).
  Red on the 2/12 build (`lab/b8head`, with the 2/12 DOCX): 6 pages with a tab, 4 introductions wider than a column,
  1 off-centre.
- A one-column block crossing the gutter changes how pdfmodel, text_oracle (its clean-page branch) and
  structure_oracle read that page: check_all must confirm they stay green.

## R9-2. A back's line without an indent of its own: centred (9.10)
His note on the credit of בעלי חיים ("רוב ערכי מדור זה נלקטו...", on the title page's back): "אמור להיות באמצע הרוחב
של העמוד". In Word that paragraph has no `w:ind` and no `w:jc`, and its style sets no alignment (it starts at the
right margin); the appendices' back lines carry the indents he set (`w:ind left=1650`, and `left=1508` on the two
lines of the note: 8.22, his "להסיט את כל זה יותר למרכז הרוחב של העמוד").
- Rule (word_pages.back_layouts): a back line whose paragraph has no start indent and no alignment of its own is
  centred (WLine.centered); its height stays Word's (8.20). A paragraph with any indent keeps it, as today.
- Check: qa/title_pages.py back_layout reads WLine.centered from word_pages: red on the 2/12 build (the credit starts
  at the right), green after.

## R9-3. מפתח הערכים in volume 1, Word's PDF at the book's size, no tab (9.5, 9.6; closes 8.25)
His words: "את מפתח הערכים נעביר לpdf כמו שזה, וזה יהיה תקין להדפסה" (8.25), and file 8: Q43 "כך לעשות." (shrink to
the book's page), Q44 "לא – בלי לשונית".
- src/index_pdf.py: `input_dict/מפתח הערכים.docx` (gitignored, the book's text) → `input_dict/מפתח הערכים.pdf` by Word
  (COM ExportAsFixedFormat, as qa/word_render.py; gitignored: `input_dict/*.pdf`), redone only when the DOCX is newer
  than the PDF; without Word or without the DOCX: a warning, no index (the build goes on). Its paths are taken from the
  module's place (texer.cut_volumes runs in tex/).
- texer.cut_volumes: volume 1 = milon.pdf's volume-1 pages with the index's pages inserted after the opening page and
  its back (before page א), each index page placed on a new page of the book's size (20.7cm × 10.7in) scaled by
  min(width ratio, height ratio) (≈0.967) and centred, as Word prints it (its own page numbers 23..., its header);
  an odd count gets a blank page after it, so page א stays a left-hand page. milon.pdf is unchanged (the checks that
  read it are untouched); a build without a volume break (a slice) adds no index.
- Check (qa/volumes.py index_pages): volume 1 = its opening pages + the index's pages (+ a blank when odd) +
  milon.pdf's volume-1 body, in that order; each index page the book's size; its text the index PDF's (the same
  letters); no tab on them: white text beyond the index page's own (Word's index has a white span of its own, on its
  page 10); page א still on the left (an odd PDF page of milon-1.pdf). Without the index: red when the index DOCX is
  in input_dict but its PDF is not (the build lost it); passes when neither is there (a checkout without the book's
  files). Red on the 3/12 baseline (no index).

## Docs
parser/CLAUDE.md: the Introductions bullet (one column, no tab), the layout-rules bullet (`intro1`; the centred back
line), the two-volumes bullet (the index step). milon.tex: the comments of `milonclean` and `\milonintrobegin`.
layout_requests.py: `INTRO_KINDS`, the module docstring, `intro_kind()`. word_pages.py: the header docstring's
`backline` (centred) and `intro1`. The root CLAUDE.md points to parser/CLAUDE.md for the pipeline's detail: unchanged.

## Back to the Rav (9.7): questions file 9
Q45 (the font Monotype Hadassah) and Q46 (volume 2's contents page, the front pages) came back unmarked: asked again,
marked as repeated, with the same options; plus notices of what round 9 did (R9-1..3, with examples) and the rule
(short introductions of up to about 200 words and no notes in one column; מדרגות, about 290 words, in two, as he
asked on 26/11), with no claim about how much of the page a column fills.

## Order
R9-2 (smallest) → R9-1 → R9-3; after each: the check red before, green after; spec (check_spec) for any parser
change; then a full check_all, check_web (the new DOCX's text on the site), the questions file 9 (reviewed three
times), status.md, commit.
