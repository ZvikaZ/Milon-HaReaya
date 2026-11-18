# qa/pagetest — test suite for milonpage.sty

`milonpage.sty` (in `input_tex/`, loaded by `milon.tex`) cuts the pages of the two-column body: every
footnote on the page of its mark, both columns ending on one line, a fixed page bottom. This suite builds
synthetic documents with it and checks those promises from the PDF, the log and the package's own report
`milon.lay`. **Every change to `milonpage.sty` or to the template's spacing must pass it**, and then the
full book (`check.py tex`, below). P9-P11 check the Rav's layout decisions of 16/11/2026
(`review/2026-11-16-rav-answers/answers.md`, questions 2-5), P7 his answer to question 12 of 17/11/2026
(`review/2026-11-17-rav-answers/answers.md`).

Everything runs from `parser/`. Build output goes to `lab/pagetest/<scenario>/` (gitignored).

```bash
uv run python qa/pagetest/run.py --keep-going --jobs 10    # all scenarios: build, check, table
uv run python qa/pagetest/run.py --only sizes,giant       # some scenarios
uv run python qa/pagetest/run.py --keep-going --check-only   # re-check existing builds (after a checker change)
uv run python qa/pagetest/run.py --keep-going --set "\milonsplitlongfalse" --out lab/pagetest-whole  # an option
uv run python qa/pagetest/check.py lab/pagetest/sizes     # one build, with the findings (-v: per-page info)
uv run python qa/pagetest/check.py tex                    # the real book after main.py --pdf: number-based P1
uv run python qa/pagetest/run.py --keep-going --mutate a --ref-from lab/pagetest   # mutation test
uv run python qa/pagetest/coverage.py lab/pagetest/sweepH3 --per-footnote   # where the marks landed
uv run python qa/pagetest/glyphlines.py <ref.pdf> <test.pdf>   # P8 alone, on any two PDFs
```

The run tests a frozen copy of the lab (`<out>_lab/`, with `FROZEN.txt` naming the package's sha1), so
editing the package while the suite runs cannot mix two versions. To develop the package, work on a copy
(`--lab lab/dev`: milon.tex, milonpage.sty, polythumbs.sty) and add `--ref-from lab/pagetest` (the reference
builds depend only on the content and the template, so they are reused).

`run.py` options: `--lab DIR` (default `input_tex`), `--out DIR` (default `lab/pagetest`), `--set LINE`
(repeatable: a package switch put after `\usepackage{milonpage}`), `--ref-template DIR` (milon.tex +
polythumbs.sty for P8; default: the lab's milon.tex with `\usepackage{milonpage}` taken out, written to
`<out>_ref_template/`), `--no-ref` (skip P8), `--ref-from DIR` (reuse the reference builds of an earlier run),
`--once` (one xelatex run: P6 skipped), `--jobs N` (parallel builds, default 4), `--timeout S` (per xelatex
run, default 300 s; a timeout is a P5 failure), `--keep-going` (otherwise it stops at the first failing
scenario). Exit code 1 if any property fails.

Per scenario, `run.py`:
1. `gen.py` writes `content.tex` and `manifest.json` (what was generated: paragraphs, footnotes, headings);
2. copies the frozen `milon.tex`, `milonpage.sty`, `polythumbs.sty` and runs xelatex **twice**; the first
   run's `milon.lay` is kept as `milon.lay.run1` (P6 compares the two runs - every scenario, not a subset);
3. builds the same content once more without milonpage in `<scenario>/ref/` (P8);
4. runs the checks and writes `result.json`.

A full run (31 scenarios, ~4900 pages, 3 xelatex runs each) takes about 20-25 minutes with 10 jobs.

## Files

| file | what |
|---|---|
| `gen.py` | the scenario generator (deterministic, fixed seeds) |
| `check.py` | the checks P1-P11 for one build directory |
| `run.py` | build + check every scenario, table; mutations |
| `pdftext.py` | reads the PDF per character: body lines per column (in reading order, segments split by mid-page headings), headings, footnote area, 6-digit ids, superscript marks, footnote numbers |
| `glyphlines.py` | P8: compares two PDFs line by line, glyph by glyph |
| `coverage.py` | where each footnote mark landed on its page |

## Synthetic content

Built with the real commands (`\ערך`, `\הגדרה`, `\מקור`, `\צהגדרה`, `\paragraphs`, `\myfootnote{n}{..}`,
`\mylettertitle`, `\myletterslave`, `\newpage`). Footnote numbers restart after every heading. `gen.py`
writes `content.tex` through texer's `src/widowmarks.py`, so every paragraph carries the book's `\milonw`
marks (the widow rule's fourth word from the end).

The ground truth is in the text itself:
* **body ids** 100000-899999, increasing in document order: one at the end of every headword, one inside
  every source `[...]` (the paragraph's last), and one every third item in between, so that every printed line
  holds at least one id;
* **footnote ids** 900000-999999, increasing, the first one opening the footnote, then every third item;
* a footnote mark is always glued to the body id before it (no line or page break is possible between
  them), so the page of that id is the page of the mark.

Two ways of setting text: *lines* mode breaks a paragraph with `\newline` into segments that each fit one
line, so an entry has exactly N lines and a footnote exactly N lines; *free* mode is a justified paragraph of
about N lines (random scenarios).

## Scenarios

| name | content |
|---|---|
| `plain` | 3 sections of free paragraphs of 1-12 lines, no footnotes |
| `sweepH1/3/8` | 81 variants, each on a fresh letter page: entries adding up to v lines (v = 0..80), then a 4-line entry whose first line carries a footnote of 1, 3 or 8 lines, then more entries. The mark walks through every line of a heading page, both columns |
| `sweepF1/3/8` | the same on a full page (a 2-line entry and `\newpage` first), v = 0..92 |
| `sizes` | footnotes of 1..40 lines in order; mixed sizes; 3 marks on one line; a mark on each of 10 consecutive lines; ~45 one-line footnotes; two and three footnotes after one id (adjacent marks); marks in the headword and after the source |
| `giant` | a 60-line footnote (more than a page: a page body holds ~51 footnote lines) |
| `giant-near` | footnotes of 45 and 50 lines |
| `giant3` | footnotes of 115 and 130 lines: the rest of the split is itself taller than a page (the real book has one of ~115 lines) |
| `giant-dense` | footnotes of 70 and 120 lines whose mark line is followed at once by another mark line, and later: what text can stand atop the pages of a long footnote (P11). Then footnotes of 100 and 140 lines whose mark comes in mid-page, 8 lines before the next mark: split under the line of its mark, those lines atop the next page (P11; the `giantfirst` mutation) |
| `club` | one-line entries in two shifts, v = 68..86 of them, then a 5-line entry (with a footnote when v is odd); then 12 sections of v one-line entries and 50 three-line entries, some with a footnote: first lines at the foot of either column on both kinds of page (P9) |
| `widow` | the widow rule (question 12): one-line entries adding up to v lines, then a 4-line entry whose last line has w = 3, 4, 5 words, then more: its last line walks through the foot of the right column (v = 30..40 on a heading page, 36..48 on a full page) and of the left one (v = 78..92), every other variant with a footnote on its first line, in two shifts (both kinds of page). Then sections that end on their page (columns balanced at their natural height, the pages of question 12): k = 0..5 one-line entries and m = 6..8 three-line entries whose last line has w = 3, 4, 5 words, the middle of the section on every line of a three-line entry. P7: a last line of 4 words or more may open the left column, no other (the `widow`, `widow4` mutations) |
| `pair` | a two-line paragraph parted (question 19, 18/11/2026: C, `\ifmilonpartpair`): the same walk with a 2-line entry whose last line has w = 3, 4, 5 words, and sections that end on their page with k = 0..5 one-line entries and m = 9..16 two-line entries. P7 as in `widow`; P9 keeps the first line from the foot of a left-hand page |
| `gap` | footnotes of 6, 14 and 26 lines after v = 60..92 lines of a full page: the white a footnote that does not fit leaves, below and above two lines (P10) |
| `gapfine` | the threshold itself: a split needs the mark line, two footnote lines and the least band (7pt below the usual one), so only a white of about 31-35pt can go either way, and only on a page that has footnotes already. v = 76..86 one-line entries on a full page, the first with a footnote of 1-3 lines, k = 0..3 of them with the gap between entries, then a one-line entry with an 8-line footnote: the white moves by about 2pt (P10; the `gap0` mutation is caught here only) |
| `splitlines` | the two lines of a split footnote: on a full page, v = 70..91 one-line entries (k = 0..2 with the gap between entries), then a one-line entry with a footnote of 4, 5 or 6 lines and right after it one with a one-line footnote, so that no cut takes more than the first mark's line: the room under the columns walks through each line of the footnote. Split where two lines or more stay on each page, else kept whole (P10: `milon.fnl`, `rid room`; the `lines`, `first3` mutations). And where equal columns would take the mark's line only with the next one, the page takes it in the right column, a line longer (P10's next-line check; the `oddcut` mutation). Until Nov 2026 a 4-line footnote was never split, and such a page kept four lines of white |
| `longend` | a long footnote (44, 55, 120 lines) whose mark comes k = 0, 2, 5, 9 lines into a fresh page, t = 0, 1, 3, 8, 30 lines before the section ends: split under the line of its mark (G) where full columns would end the section, its rest (even one taller than a page) after the section's last lines - the book's pages 197-199 of 16/11/2026 (P1, P10, P11). Then (44, 120 lines, k = 2, 3, 5, 8, t = 1, 3) the mark on a one-line entry and on every line after it: equal columns never end with the mark's line, the cut has the right column one line longer (`\milon@underlast`) |
| `ends-title` | sections of n lines (1, 2, 3, 30..42, 64..80: about one and two columns ±) each followed by `\mylettertitle`, footnotes inside |
| `ends-slave` | the same sizes followed by `\myletterslave` and 8 more lines with a footnote (the section ends mid-page) |
| `orphan` | a section of n lines (n = 10..70), `\myletterslave`, then an entry whose first line has a footnote of 30 or 15 lines: as n grows the footnote stops fitting under the heading, which must go to the next page with its lines |
| `ends-multi` | 6 short sections (`\myletterslave`) of 1-5 lines with footnotes on one page, 4 times |
| `forced` | `\newpage` after 5 lines, mid right column, in the left column, right after a footnote, twice in a row, before a heading; footnotes before and after |
| `blocks` | 90 two-line entries; 60 two-line entries without gaps; 150 one-line entries; one 55-line entry (> a column); one 110-line entry (> a page) with footnotes; two-line entries with footnotes |
| `empty` | heading right after heading (title+title, title+slave, slave+slave), a heading as the last thing |
| `random1..5` | ~15 pages each of mixed free entries, 30% with 1-3 footnotes of 1-14 lines, occasional headings and `\newpage` |

## Properties

| | property | how it is checked |
|---|---|---|
| P1 | every footnote on the page of its mark, printed once, in order | ids: every footnote id is printed exactly once, under the rule, on the page of the anchor id (the exceptions: a footnote longer than the room of a page, which the package splits and reports as a `G` page, and with `\milonsplitlongtrue` the last footnote of a `C` page - its parts must be on consecutive pages from the mark's page on, each continuation opening its page's footnotes); the footnote ids in reading order are exactly the generated sequence; the number at the right edge of the footnote's first line is its number; the superscript digits glued to the anchor id read as that number (two or three adjacent marks: their numbers concatenated, either order) |
| P2 | no body line lost, duplicated or reordered | the body ids in reading order (per page: right column, left column; a heading in mid-page splits the page into segments) equal the generated sequence exactly; no body id in the footnote area; no two ids printed glued; the heading letters in order |
| P3 | columns end together; fixed page bottom; no overfull | page kinds (the last `milon.lay` row of a page): `N` normal, `S` short (filling it would stretch the columns too much), `F` ends at `\newpage`, `G` a split long footnote, `X` nothing more fits (made as it is), `E` end of a section (LaTeX finishes the page), `C` (`\milonsplitlong`, on since the Rav's answer to question 2) full columns, the last footnote continued on the next page: checked as `N`; `D` the same where full columns would stretch too far, the columns balanced at their natural height: checked as `S`. A heading that opens a page without footnotes (synthetic content: a letter title) stands at its top, at most 180pt from the paper's top edge: the white of a short page goes below its columns (until Nov 2026 such a page stretched the glue above the heading, which came down to mid-page; with footnotes `\flushbottom` still takes a few points of the heading's glue to bring them to the bottom). `N`: the last baselines of the two columns (below the last heading) within 0.5pt. Every page but `E`: the page's last footnote line - on an `N` page without footnotes its last body line - at the bottom of the text block, 719.38pt from the top (10.7in − 1.8cm), within 0.5pt. Every row: no column with badness 1000000 (overfull: the package sets `\vfuzz=\maxdimen`, so TeX would not warn) and no negative column height; no `Overfull \vbox` in the log. Columns at natural height (`E`, `S`, `F`, `G`, `D` rows; a page's rows belong in order to its column segments that hold text): the left column must not end more than 7pt (half the leading) below the right one (the Rav's rule: the right column is never the shorter). Where no cut can keep it - the right column's next lines are a paragraph that cannot be parted and does not fit the room - the package stretches the right column to end with the left one (`\milonevenright`, the Rav's answer to question 4) and writes `gbal` = 1 in `milon.lay`: the two columns' last baselines must then be within 0.5pt. When that stretch is beyond `\milonmaxbadness` it writes `gbal` = 2, the left column stays the longer, and the page is listed under "for the Rav's decision" instead of failing. The claim itself is checked: on an `E`/`F`/`S` row it fails when both columns' lines, with a full entry gap, would fit in the right column alone, the left one empty. The right column is not empty while the left one has text, and the lines are not stretched: lines of one paragraph 14pt ± 0.3pt apart (not in a right column stretched by `gbal` 1: P4's limits) |
| P4 | adjustment stays small; band 27..41pt | `milon.lay`: on `N` pages with footnotes the band is within [27, 41]pt (on `S`/`F`/`G` pages the white above the footnotes is whatever is left: reported only); on `N` pages no column's badness above `\milonmaxbadness` (1500); stretch h−HR / h−HL reported per page (`-v`). From the PDF, independently: two consecutive lines of one paragraph (same id range) are 14pt ± 1pt apart (the package promises "a fraction of a point per line"); the last line of an entry and the first of the next, in one column segment, are 18.47pt apart (14 + `\paragraphs` 4.47) or 14pt when the entry has no `\paragraphs` before it, within −0.6 / +3.8pt. The +3.8 follows from the package's limit: badness ≈ 100r³, so r ≤ (1500/100)^⅓ ≈ 2.47, times the 1.5pt of stretchable glue between two entries (`\baselineskip` 0.2 + `\paragraphs` 1.2 + `\parskip` 0.1), plus 0.1. Reported per page and column, the worst gap |
| P5 | no errors, no plan warnings, terminates | xelatex finished within the timeout; PDF written; no `! ` / `file:line:` errors, no "differ from the plan" warnings, no emergency stop |
| P6 | determinism | `milon.lay` of run 1 and run 2 identical |
| P7 | no widow, but a line of four words or more atop the left column (question 12: "תמיד בראש הטור השמאלי בלבד, ורק בשורה של ארבע מילים לפחות") | a multi-line paragraph whose first and last ids are in different columns must not have its last line as the first line of a column, unless that column is the left one of the page whose right column holds the paragraph's line before, and the line has 4 words or more as printed (runs of characters parted by a space, holding a letter or digit: the source's two count; counted, `info`) |
| P8 | line identity without the package | the same content built with the same template without milonpage must print the same lines: every body/footnote line compared glyph by glyph (character + x relative to its column), page and column boundaries ignored, 0.05pt tolerance; any differing line or moved glyph is a failure |
| P9 | no paragraph's first line alone at the foot of a left-hand page (the Rav, question 5: "אסור רק בתחתית עמוד שמאלי, שבו הקורא צריך להפוך דף") | by the manifest: the last line of a column that is the first line of a multi-line paragraph whose next line is on the next page. Fails in the left column of a page with an odd `\c@page` (`milon.lay` `pageno`; a left-hand page in a Hebrew book). Allowed at the foot of the right column and of a right-hand page (counted, `info`). Where the column holds nothing but that line (no other cut), the package writes `club` = 1 and the page is listed for the Rav. Skipped without a manifest (real content: `qa/structure_oracle.py`) |
| P10 | a long footnote that does not fit splits only where keeping it whole leaves more than two lines of white (question 2: "כשהרווח הוא לא יותר משתי שורות כמו א. גדול יותר כמו ב.") | `milon.lay` `gap`: the white beyond the usual band that keeping the footnote whole leaves (`\milonsplitgap` = 35pt, 2.5 lines). A `C` or `D` row (split) must have gap > 35pt. An `S`/`X` row (kept whole): the white is also measured in the PDF - from the rule, less the constant an `N` page shows between its rule and its band (calibrated per build), or from the last body line to the page bottom when the page has no footnotes - and must agree with the package's figure within 5pt; above 35pt it fails when the next page opens with a footnote mark (the line that went on with its footnote), unless the package writes `nosplit` (1: no room for the footnote's first two lines under the columns, or less than its last two lines would go on, 2: the columns would stretch beyond `\milonmaxbadness`, full or balanced, 3: `\milonsplitlongfalse`, 4: the section ends with the footnote's lines, and what follows would put its footnotes before the rest, 5: the lines that would fill the page bring more footnotes than one split can hold, 6: it could be split under the line of its mark but for the club rule - that line opens a paragraph that would stand alone at the foot of a left-hand page, the Rav's rules 2 and 5 against each other), then it is listed for the Rav. Nosplit 1 only as a note: the Rav's answer 11 (17/11/2026, A) sends a footnote that can't leave two lines on each page whole to the next page. A `D` row is a `C` whose full columns would stretch too far: the columns balanced at their natural height (checked as `S`), the footnotes to the page bottom. Where neither is possible the package splits the footnote under the line of its mark (`G`, `\milon@splitunder`): a short page with more than 80pt of white (room for the mark's line and two lines of the footnote) whose next page opens with the footnote's mark and splits it (`G`) is a failure - the split belongs on the short page (the book's page 197 of 16/11/2026: 596pt) - unless `nosplit` is 6 (`giant-dense` page 1). **Lines**: the package reads every footnote's lines when it is made (`milon.fnl`: id, lines, the room its first two lines take, the room from which less than its last two go on; a footnote of under 4 lines is never split); until Nov 2026 it compared `\milonsplitmin` (24pt) with the whole height, which refused the cuts that leave exactly two lines. A footnote that goes on has at least two of its lines on each page (PDF). Every footnote printed whole has the number of lines the package read, and its line before last is as far from its second as the package says (0.1pt); one the package could not read fails on synthetic content (noted on the book). A split refused for want of room (`nosplit` 1 or 2 with `rid room` in `milon.lay`: the footnote and the room it had) fails when that room holds its first two lines and leaves two or more for the next page, by its printed lines. **The next line**: a short page (`S`) fails when its white (the package's figure) holds its next line - in the right column, a line longer - with that line's footnotes and the least band, unless the line may not end the page (the last but one of its paragraph: a widow; a paragraph's first line on a left-hand page: the club rule); lines next to an entry's gap are not modelled (counted). Until Nov 2026 the package grew a page by a line in each column only |
| P11 | text atop every page of a footnote longer than a page (question 3: "טקסט בראש כל עמוד", and on page תרפב "נא להוסיף בעמוד זה עוד שורה") | every `G` page: at least `\milongiantlines` (2) lines in each column above the footnote. Fewer: listed for the Rav when the next line holds a footnote mark of its own (it would bring its footnote onto the page: no more text can come), noted when the text ends, else a failure. And no more than the rule needs: at most 7 lines (2 a column and lines that cannot be parted) after the long footnote's mark (the page's last mark), or atop a page that carries its rest (the book's page 198 of 16/11/2026: 22). A page of its rest with fewer lines after a `C`/`D` page that split it filling its columns with lines after its mark is a failure: those lines belong atop it - the package splits a footnote taller than a page under the line of its mark (`G`) before it tries `C`/`D` (the book's pages 679-680 of 16/11/2026; `giant-dense` pages 5-6 and 12-13, until then listed for the Rav) |

Without `manifest.json` (real content) P2 and P7 are skipped and P1 is number-based: every footnote number
printed under the rule needs a superscript mark with that number on the same page, a mark whose footnote is
on the next one or two pages is a failure, and a footnote area that starts with an unnumbered line (a
footnote continued from the previous page) is a failure. Adjacent marks print as one number ("27"+"22" =
"2722"): a run of mark digits is split only into distinct numbers that are all footnotes on this or a
neighbouring page, and never when the whole number is a footnote nearby or a `\footnotemark[n]` re-mention
in `content.tex` (read when present).

## Mutations (`--mutate`)

The suite must fail on a broken package: `a` removes `\marks\milon@fnmarks{...}`, `b` sets
`\milonbandmin=5pt`, `c` swaps the two columns in round A's re-contribution, `relax` removes the `\relax`
that ends `\milonleading` in the template (the bug that ate the space of `\הגדרה{ }`), `widow` lets a
paragraph's last line stand alone wherever TeX cuts (until Nov 2026 it dropped `\setnowidow` from the
template; the package now sets the body's `\widowpenalties` itself), `widow4` atop the left column with fewer
than four words (P7, on `widow`). For the Rav's rules: `club` never treats a page as left-hand (P9),
`clubside` takes the even pages for left-hand (P9), `gap0` / `gapinf` set `\milonsplitgap` to 0pt / 1000pt
(P10: splits where two lines of white would do, or never), `giant` lets the first lines of a long footnote's
page hold any later mark (P11), `evenright` turns off the right column's stretch to the left one's end (P3).
Found with the book's build of 16/11/2026: `giantcols` never finds enough lines atop a long footnote (the
columns go to a third of the page: P11, P2, P3), `under` never splits a footnote under the line of its mark
(P10), `underlast` never with the right column one line longer, where equal columns cannot end with the
mark's line (P10), `giantfirst` splits a footnote taller than a page with C/D before G (its next page left
without text: P11, on `giant-dense`), `lfound` shares `\milon@findL`'s flag with `\milon@giantcols`' again (a rejected split
went out as found, its footnote not counted: P5, "footnotes differ from the plan"), `endrest` leaves the rest
of a footnote split at the end of a section to LaTeX (a rest taller than a page is lost: P1) - all on
`longend`. On `splitlines`: `lines` never reads a footnote's lines (cut by `\milonsplitmin` against its height,
the rule before Nov 2026: P10, unread footnotes and refused splits), `first3` cuts only where three lines of
the footnote fit (P10, refused splits), `oddcut` grows a short page by a line in each column only (P10, the
next line). `rest1` (a cut that leaves less than the footnote's last two lines) is **not** caught, and need
not be: TeX's no-widow rule inside the footnote cuts it a line earlier, two lines go on, and the extra white
goes into the band. Whether such a split is wanted rather than a short page is a question for the Rav (Nov
2026).
The mutated copy goes to `lab/mut_<x>/`, builds to `lab/pagetest-mut-<x>/`;
the reference builds always come from the unmutated template (or `--ref-from lab/pagetest`, the unmodified
run's).

## Known limits

* The 0.5pt tolerances and the 1pt-per-line stretch limit are this suite's reading of the package's
  promises, not numbers from the package; the E-page rules (7pt, 0.3pt) were set by the project; the
  between-entry window (−0.6/+3.8pt) follows from `\milonmaxbadness` (`MAXBADNESS` in `check.py`: change
  both together).
* Gaps around a heading are not checked (lines in different column segments are never compared); synthetic
  content has no ◊ centred lines.
* The page bottom is taken from the geometry (719.38pt); the checks do not know about pages that end early
  on purpose (`E` = end of a section, `F` = `\newpage`), which are excluded from P3's bottom/column checks.
* P1 by numbers (real content): a `\footnotemark` re-mention looks like a mark without footnote; a footnote
  number used twice near a page break can hide a misplacement; a continued footnote is found only from an
  unnumbered first line.
* Lines are found by baseline (±1.5pt) per column; body text overprinted on the footnote area is classified
  as footnote text, which then shows up in P2 (body id in the footnote area) and P8 (a body line missing, a
  footnote line extra).
* P7 looks only at multi-line paragraphs in lines/free mode with ids. Club lines (first line of a paragraph
  at the bottom of a column) are P9's: allowed except at the foot of a left-hand page's left column. P7
  counts a line's words by the gaps between its characters (1.2pt; a space is 1.7pt at the least).
* P9 takes the page's side from `\c@page` (`milon.lay`); the book will be split into two volumes, the second
  re-numbered, so the side is never taken from the physical page number.
* P10's measured white rests on the rule-to-band constant of `N` pages; a build without `N` pages with
  footnotes has no calibration, and the package's figure is then taken alone.
* P8 skips headings (P2 checks their letters) and compares glyph positions, not text strings: pymupdf orders
  Hebrew punctuation differently from one PDF to the next.
* Not covered: `\mymotochapter`/`\myintrochapter`/`\mychapter`/`\mytitle`/`\mysubsection` (other structure
  commands), Miriam (`ת`-prefixed) material, `\מעוין`, `\stamletter`, `\footnotemark` re-mentions in
  synthetic content. The real book covers them: `check.py tex` after `main.py --pdf`, and P8 on the book by
  `glyphlines.py` against a build of the same `content.tex` without the package.
