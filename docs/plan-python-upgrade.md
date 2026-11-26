# Plan: the parser on a current Python (26/11/2026)

The user: "upgrade. but be careful not to break anything. i want good tests and verification"; "if the local patch
is obsolete, feel free to delete it. i dont need nostalgic relics"; "you CAN download newer 3.12". Why now: the
Hebrew NLP model for circle links (next) needs Python ≥ 3.10, and 3.8 has had no security fixes since Oct 2024.

Review 1 (26/11, a reviewer subagent): REJECTED, 10 fixes; this version takes all of them (marked R1.n).
Review 2: REJECTED, 4 fixes (R2.n), taken; it confirmed the page-break decision gives identical text everywhere
(1.1.2's `w:br` without `w:type` is "textWrapping" → "\n"; `w:cr`, `w:tab`, `w:t` and the order are the same
in both versions).

## What is old

| piece | now | target |
|---|---|---|
| Python (`parser/pyproject.toml`, `.python-version`, `uv.lock` `==3.8.*`) | 3.8.20, pinned `<3.9` | the latest 3.12 patch (`uv python install 3.12`; 3.12.10 is there already) |
| python-docx | the 2015 checkout v0.8.5 at `C:\Zvika\PycharmProjects\python-docx`, put first on `sys.path` by `parse.py` and `front.py` (so by every qa script that imports them), with 2 changed files and one untracked (`docx/diff.txt`) | the PyPI package: 1.1.2 (already in the venv, shadowed; the latest for 3.8), then the latest |
| pymupdf (qa only: reads the PDF back) | 1.24.11, pinned `<1.25` | the latest |
| lxml, requests, pywin32 | 5.3.0, 2.32.3, 311 | what `uv lock --upgrade` picks |

**The patch is not used.** It adds `CT_RPr.szCs` and `CT_RPr.sz_cs_val` (and a commented-out `Font.cs_size`);
nothing in the repo or in `lab/` uses `.szCs` or `sz_cs`. `format_classifier.py` reads `w:szCs` from the XML
(`rpr.find(qn("w:szCs"))`).

**Where 0.8.5 and 1.1.2 read the DOCX differently (R1.1)**, counted from the elements the DOCX files hold:
- **A page or column break (`w:br w:type="page"`):** 0.8.5's `run.text` gives "\n" for every `w:br`; 1.1.2 gives "" for a
  page/column break (`docx/oxml/text/run.py`, `CT_Br.__str__`). The book has 40, `dict_check.docx` 6,
  `dict_short.docx` 2, `פתיחה.docx` 10. The "\n" feeds `analyze_and_fix` (`new_line` items),
  `format_classifier.py` (`"\n" in r.text`), `paragraph.text` / `is_letter_para` in `parse.py`, and `front.py`
  (`run.text.split("\n")`).
  **Decision: keep the old reading**, so the bar stays "identical": `hyperlinks.unwrap_document()` (called on the
  python-docx document by `parse.py`, `front.py`, `check_content`, `structure_oracle`, `word_oracle`) also drops
  `w:type` from every page/column `w:br` of the body, so 1.x reads it as "\n" like 0.8.5. Nothing in `src/` or `qa/`
  reads a break's type. Whether a Word page break should print otherwise is a book question, not this upgrade's
  (written in status.md as an open item). The same function warns of any `w:noBreakHyphen` or `w:ptab` (none
  today; 1.x maps them, 0.8.5 didn't), so a later DOCX can't bring in the next difference silently.
  `qa/show_runs.py` and `qa/type_vs_format.py` (diagnostic tools, not in check_all) open the DOCX without it: they
  call it too.
- `w:softHyphen` (28 in the book): dropped by both. `w:lastRenderedPageBreak`: ignored by both. `w:noBreakHyphen`,
  `w:ptab`: none in any DOCX.
- `Paragraph.text` in 1.x includes hyperlinks: no matter, they are unwrapped first. `document._document_part` is
  used only on the fork (`hyperlinks.unwrap_ludoo`).

`src/docx_fork_ludoo/` (bundled; footnotes) stays as it is: its own lxml parser and class lookup.

**Python 3.12 (R1.6)**: invalid escapes in non-raw strings warn at compile time (stderr, into the logs):
`src/texer.py:212`, `:230` (`" \protect\\\\ "`), `:386` (`"\paragraphs\n\n"`), `src/parse.py:269`
(`"([\S־]*\S+°)"`), `src/docx_fork_ludoo/oxml/shared.py:171` (`[\w:]`), and any multi-line one: the real check is
`python -W error -m compileall -f -q src qa` under 3.12 (`-f`: a file with a current .pyc is skipped otherwise,
R2.3) (a lab script runs it). They are fixed on 3.8 first, by
writing the backslash out (`"\\protect\\\\"` keeps the same string; a raw string would change `\\\\`), and the
output must stay identical. No removed stdlib module (distutils, imp, asyncore, ...) or alias (`collections.Mapping`)
in `src/`, `qa/`. `sys.executable` in check_all, check_web, ids_test, validate_rejects follows the venv.

The site (Vite/Preact, npm audit clean), Android and `llm/` are current; step 5 only lists `npm outdated`.

## Where: a worktree

All the work in a git worktree `.claude/worktrees/py312` (in `.git/info/exclude`), branch `py312` off
`pdf-revival`, with its own `output/`, `tex/`, `webdata/`, `.venv`: the other parser session (parser-c7) and the
user's builds can't touch it, and the main checkout keeps 3.8 until the merge. Copied in (gitignored, never
committed): `input_dict/מילון הראיה.docx`, `input_dict/פתיחה.docx` (R1.2: without it `--web` skips the front
matter and `front.py` is never run), `web_ids.json`, `web_ids.prev.json`. Their SHA-256 are recorded and checked
before and after every run. The verification scripts (`lab/scripts/upgrade_runs.py`, `compare_runs.py`) are
written into the worktree's `parser/lab/scripts/` (gitignored, so not there by itself) and also copied to the main
checkout's `parser/lab/scripts/`, from where every comparison runs (see "the measuring tool").

`check_web.py` is not run in the worktree (R1.8: it needs `site/node_modules`): the site's tests read only
`parser/webdata`, so identical webdata gives the identical site; check_web runs once after the merge (step 6),
where node_modules is.

## How it is verified: identical output, step by step

One change per step; after each, the same runs as the baseline; every output compared with the baseline's.
**The bar: identical.** Any difference is explained in writing before going on; a difference that changes the
book or the site stops the step.

The runs (`lab/scripts/upgrade_runs.py STEP`, from the worktree's `parser/`; outputs under `lab/py312/STEP/`):
- before every build, `web_ids.json` and `web_ids.prev.json` are restored from the frozen copies (R1.3: a full
  `--web` run writes the registry, with its build stamp, and copies the old one to `.prev`), so every run starts
  from the same registry;
- `spec`: `src/main.py --pdf --web --file dict_check.docx`, then `qa/check_spec.py` and
  `qa/text_oracle.py --docx dict_check.docx` (R1.9);
- `short`: the same build of `dict_short.docx`;
- `rejects`: `src/main.py --pdf --file rejects.docx` (an old DOCX: its `--web` fails on today's code, a page named
  None, and its xelatex exits 1; the failure must stay the same, and its `content.tex` identical);
- `book`: `src/main.py --pdf --web` (with the front matter), then `qa/web_check.py`, then
  `qa/check_all.py --no-build`;
- `py`: the Python-only tests of check_web, which don't need node_modules: `qa/ids_test.py`,
  `qa/text_guard.py`;
- `pagetest` (only at the baseline and at step 3, it takes long): `qa/pagetest/run.py --keep-going --jobs 10`
  (`gen.py` is Python);
- the runner refuses to run anywhere but in the worktree (R2.2: it overwrites `web_ids.json` with the frozen
  copy, which in the main checkout would move the real registry back);
- saved after each build (R1.4): `debug.json`, `debug_front.json`, `dict_100.pkl` (every `--file` run writes it
  too), `output/` (debug.txt, debug_fix.txt, the checks' files), `webdata/`, `web_ids.json`, `web_ids.prev.json`,
  `brackets_open.csv`, `parser.log`, `tex/content.tex`, `tex/milon.pdf`, `tex/milon.lay`, `tex/milon.fnl`,
  `tex/milon.log`; and each command's output and exit code.

`lab/scripts/compare_runs.py A B`: every file byte for byte, except (R1.5), by file:
- `*.pdf`: its content per page, every span's text, font (subset prefix off), size, flags and box (0.01pt), and
  every drawing's box (the PDF's bytes hold a date and an ID);
- `*.pkl`: loaded and compared as objects (the pickle's bytes may differ across Pythons for equal data);
- `check_all.out`, `check_all.log`, `run.log`, `web_check.log`, `parser.log`: timings removed (seconds, minutes)
  and log timestamps; and the logger's source line numbers (`name:lineno - `, `logger_config.py`; steps 1-2 edit
  parse.py, texer.py, hyperlinks.py, so they shift; R2.1);
- `webdata/report.txt`: its date line; `webdata/toc.json`: `built` (with its "+1" suffix); the `?v=` stamps if any;
  `web_ids.json`: the build stamp;
- `tex/milon.log`: its date and the paths.
Nothing else is normalized. The two baseline runs are compared first: what differs between two identical runs is
exactly what the list must cover; a normalizer not needed there is removed.

**The measuring tool**: every comparison runs in the main checkout's venv (Python 3.8, pymupdf 1.24.11), the
baseline's, so a PDF is always read by the same pymupdf (R1, optional: pymupdf's order of Hebrew punctuation
changes between versions, `qa/pagetest/README.md`). In step 3 the checks themselves read the PDF with the new
pymupdf: there their outputs may change while the PDF doesn't, and each such change is looked at in the PDF.

### The steps

0. **Baseline**: the worktree as it is (3.8, the 2015 checkout, pymupdf 1.24). Twice (`base1`, `base2`),
   compared. Commit nothing.
1. **On 3.8, the escapes written out** (R1.6): compare. Commit.
2. **On 3.8, python-docx from PyPI**: the `sys.path` lines (and the patch comment) out of `parse.py`, `front.py`;
   the page breaks kept as before in `hyperlinks.unwrap_document` (R1.1); the comments of `check_content.py`,
   `show_runs.py`, `structure_oracle.py`, `word_oracle.py` ("puts the patched python-docx on sys.path") updated
   (R1.10). Compare. **A test** (R1.7), `qa/docx_reader_test.py`, exit 1 on failure, run by `check_all.py` (a
   step "docx reader", before the builds) and by `check_web.py`'s web-data step if quick enough, else only
   check_all:
   - imports `parse` and `front` first (they are what put the checkout on `sys.path`), then asserts that
     `docx.__file__` is under `sys.prefix` (the venv): fails with the 2015 checkout;
   - opens `dict_check.docx` through `hyperlinks.unwrap_document` and asserts that a paragraph holding a page break
     reads it as "\n" (`run.text` and `paragraph.text`): fails without the break fix on 1.x;
   - asserts the page break and the hyperlink counts the function returns (6 breaks in the spec).
   Its check_all step runs also with `--no-build` (outside the build branch, R2.4), so these runs run it. **The
   one expected difference of step 2**: `check_all.out`/`check_all.log` gain that step's line and section; nothing
   else.
   Commit.
3. **Python 3.12** (`uv python install 3.12`; `requires-python = ">=3.12,<3.13"`, `.python-version`,
   `uv lock`), the libraries at the same versions (3.12 wheels exist for pymupdf 1.24.11, lxml 5.3.0, pywin32
   311). `-W error compileall` passes. Compare. Commit.
4. **The libraries**: `uv lock --upgrade`, the pymupdf pin moved to the new minor. Compare (as said above).
   Commit.
5. **Docs**: root `CLAUDE.md` and `parser/CLAUDE.md` (3.12, no sibling checkout, the page breaks), status.md
   (with the open question of page breaks in print; `npm outdated`'s list). Lab scripts (gitignored) aren't
   migrated one by one; one that breaks is fixed when used.
6. **Merge** (R2.2): the last comparison is step 4's, in the worktree, done before the merge. Then: agree a moment
   with parser-c7 (SendMessage; on Windows `uv sync` can't replace a `.venv` whose python.exe is running), merge
   `py312` into `pdf-revival`, `uv sync` in the main checkout. There only the usual checks, with the main
   checkout's own registry and DOCX (never the runner): `qa/check_all.py` (with the builds) ALL PASS and
   `qa/check_web.py` ALL PASS, as before the upgrade. Then remove the worktree.
7. **Delete the 2015 checkout** `C:\Zvika\PycharmProjects\python-docx` (the user: "feel free to delete it"; it is
   outside the repo, so the deletion is announced before running it).

## Rollback

Each step is a commit on `py312`; until step 6 nothing touches `pdf-revival`. After it, `git revert` of the merge
and `uv sync` bring 3.8 back (3.8.20 stays installed in uv).

## Out of scope

The NLP model (its own plan, after this); any change of what the book or the site shows (page breaks included).
