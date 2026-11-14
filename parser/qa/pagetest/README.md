# qa/pagetest — test suite for milonpage.sty

`milonpage.sty` (in `input_tex/`, loaded by `milon.tex`) cuts the pages of the two-column body: every
footnote on the page of its mark, both columns ending on one line, a fixed page bottom. This suite builds
synthetic documents with it and checks those promises from the PDF, the log and the package's own report
`milon.lay`. **Every change to `milonpage.sty` or to the template's spacing must pass it**, and then the
full book (`check.py tex`, below).

Everything runs from `parser/`. Build output goes to `lab/pagetest/<scenario>/` (gitignored).

```bash
uv run python qa/pagetest/run.py --keep-going --jobs 10    # all scenarios: build, check, table
uv run python qa/pagetest/run.py --only sizes,giant       # some scenarios
uv run python qa/pagetest/run.py --keep-going --check-only   # re-check existing builds (after a checker change)
uv run python qa/pagetest/run.py --keep-going --set "\milonsplitlongtrue" --out lab/pagetest-split  # an option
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

A full run (23 scenarios, ~2300 pages, 3 xelatex runs each) takes about 15-20 minutes with 4 jobs.

## Files

| file | what |
|---|---|
| `gen.py` | the scenario generator (deterministic, fixed seeds) |
| `check.py` | the checks P1-P8 for one build directory |
| `run.py` | build + check every scenario, table; mutations |
| `pdftext.py` | reads the PDF per character: body lines per column (in reading order, segments split by mid-page headings), headings, footnote area, 6-digit ids, superscript marks, footnote numbers |
| `glyphlines.py` | P8: compares two PDFs line by line, glyph by glyph |
| `coverage.py` | where each footnote mark landed on its page |

## Synthetic content

Built with the real commands (`\ערך`, `\הגדרה`, `\מקור`, `\צהגדרה`, `\paragraphs`, `\myfootnote{n}{..}`,
`\mylettertitle`, `\myletterslave`, `\newpage`). Footnote numbers restart after every heading.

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
| P3 | columns end together; fixed page bottom; no overfull | page kinds (the last `milon.lay` row of a page): `N` normal, `S` short (filling it would stretch the columns too much), `F` ends at `\newpage`, `G` a split long footnote, `X` nothing more fits (made as it is), `E` end of a section (LaTeX finishes the page), `C` (`\milonsplitlongtrue` only) full columns, the last footnote continued on the next page: checked as `N`. `N`: the last baselines of the two columns (below the last heading) within 0.5pt. Every page but `E`: the page's last footnote line - on an `N` page without footnotes its last body line - at the bottom of the text block, 719.38pt from the top (10.7in − 1.8cm), within 0.5pt. Every row: no column with badness 1000000 (overfull: the package sets `\vfuzz=\maxdimen`, so TeX would not warn) and no negative column height; no `Overfull \vbox` in the log. Columns at natural height (`E`, `S`, `F`, `G` rows; a page's rows belong in order to its column segments that hold text): the left column must not end more than 7pt (half the leading) below the right one (the Rav's rule: the right column is never the shorter; where no cut can keep it - the right column's next lines are a paragraph that cannot be parted and does not fit the room - the package writes `gbal` = 1 in `milon.lay`, and the page is listed under "for the Rav's decision" instead of failing; the claim itself is checked: on an `E`/`F`/`S` row it fails when both columns' lines, with a full entry gap, would fit in the right column alone, the left one empty), the right column is not empty while the left one has text, and the lines are not stretched: lines of one paragraph 14pt ± 0.3pt apart |
| P4 | adjustment stays small; band 27..41pt | `milon.lay`: on `N` pages with footnotes the band is within [27, 41]pt (on `S`/`F`/`G` pages the white above the footnotes is whatever is left: reported only); on `N` pages no column's badness above `\milonmaxbadness` (1500); stretch h−HR / h−HL reported per page (`-v`). From the PDF, independently: two consecutive lines of one paragraph (same id range) are 14pt ± 1pt apart (the package promises "a fraction of a point per line"); the last line of an entry and the first of the next, in one column segment, are 18.47pt apart (14 + `\paragraphs` 4.47) or 14pt when the entry has no `\paragraphs` before it, within −0.6 / +3.8pt. The +3.8 follows from the package's limit: badness ≈ 100r³, so r ≤ (1500/100)^⅓ ≈ 2.47, times the 1.5pt of stretchable glue between two entries (`\baselineskip` 0.2 + `\paragraphs` 1.2 + `\parskip` 0.1), plus 0.1. Reported per page and column, the worst gap |
| P5 | no errors, no plan warnings, terminates | xelatex finished within the timeout; PDF written; no `! ` / `file:line:` errors, no "differ from the plan" warnings, no emergency stop |
| P6 | determinism | `milon.lay` of run 1 and run 2 identical |
| P7 | no widow | a multi-line paragraph whose first and last ids are in different columns must not have its last line as the first line of a column |
| P8 | line identity without the package | the same content built with the same template without milonpage must print the same lines: every body/footnote line compared glyph by glyph (character + x relative to its column), page and column boundaries ignored, 0.05pt tolerance; any differing line or moved glyph is a failure |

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
that ends `\milonleading` in the template (the bug that ate the space of `\הגדרה{ }`), `widow` drops
`\setnowidow` from the template. The mutated copy goes to `lab/mut_<x>/`, builds to `lab/pagetest-mut-<x>/`;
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
* P7 looks only at multi-line paragraphs in lines/free mode with ids; club lines (first line of a paragraph
  at the bottom of a column) are allowed, as in the template.
* P8 skips headings (P2 checks their letters) and compares glyph positions, not text strings: pymupdf orders
  Hebrew punctuation differently from one PDF to the next.
* Not covered: `\mymotochapter`/`\myintrochapter`/`\mychapter`/`\mytitle`/`\mysubsection` (other structure
  commands), Miriam (`ת`-prefixed) material, `\מעוין`, `\stamletter`, `\footnotemark` re-mentions in
  synthetic content. The real book covers them: `check.py tex` after `main.py --pdf`, and P8 on the book by
  `glyphlines.py` against a build of the same `content.tex` without the package.
