# parser/ — DOCX → PDF / Web pipeline

Transpiles the Milon HaRe'aya DOCX (`input_dict/מילון הראיה.docx`) into a print-ready PDF (XeLaTeX) and/or uploads to the website DB. Everything below runs **from the `parser/` directory** — all paths are CWD-relative.

## Running

```bash
uv run src/main.py --pdf --percent 30          # PDF from first 30% of paragraphs (fast iteration)
uv run src/main.py --web                       # parse + upload to the DB API (needs src/secret.py)
uv run src/main.py --pdf --load dict_30.pkl    # skip parsing, reuse a saved parse
uv run src/main.py --pdf --file dict_check.docx
```

- At least one of `--web`/`--pdf` is required. Every run **wipes and recreates `output/` and `tex/`**.
- Each parse is pickled to `dict_{percent}.pkl` and dumped to `debug.json` (the full pages structure — the main thing to diff).
- Python 3.8 (pinned `<3.9`), uv-managed. `parse.py` prepends `C:\Zvika\PycharmProjects\python-docx` to `sys.path` — a locally patched python-docx (szCs support, see python-openxml/python-docx#248) that must exist as a sibling checkout. (It also prepends `C:\Users\sdaudi\Github\python-docx`, which wins if that path exists.)
- The same DOCX is opened **twice**: once with patched `docx` (styles) and once with the bundled `src/docx_fork_ludoo/` (footnote references). Their paragraphs/runs are `zip()`ed together — they must stay aligned.
- **Hyperlinks** (`src/hyperlinks.py`): python-docx's `paragraph.runs` and `paragraph.text` skip the runs inside a `w:hyperlink`, in both readers. `parse()` unwraps every hyperlink (its runs in its place) in the body of both readers and in the footnotes before reading anything. Until Nov 2026 their text was lost: a book's title in a source on page קסח, "שם־טוב אבן שם־טוב (הראשון)", and a name in a footnote. A check that reads runs or `paragraph.text` must unwrap too (`check_content`, `word_oracle` and `structure_oracle` do).
- **Direction** (`src/bidi.py`): Word orders a paragraph by Unicode's bidi algorithm, with a rule of its own: in a run marked `w:rtl` (nearly every run of the DOCX), a character without a direction of its own (space, comma, apostrophe, hyphen, digit) reads right to left. XeTeX prints each word in one direction with whatever is glued to it. `bidi.isolate()` resolves each paragraph's runs as Word does and marks every stretch Word prints left to right with LRI…PDI (U+2066/U+2069). The parser does this in the body and `footer.py` in the footnotes. texer prints a stretch in `\LRE{...}`, and `db_updater` drops the marks (the website is unchanged). Until Nov 2026: "Ecce homo," printed with its comma on the phrase's right, "ero'Panth" for Word's "Panth'ero", "XIIII-XV" for Word's "XV-XIIII". A Latin phrase with a plain space between its words would have printed in reverse ("homo Ecce").
- Logging (`src/logger_config.py`): console shows INFO+; `parser.log` gets everything incl. DEBUG (overwritten per run). Set `PARSER_DEBUG=1` for DEBUG on console.

## Pipeline map

```
main.py
 └─ parse.py ──────────── DOCX runs → typed items, organized into pages
     ├─ format_classifier.py  run → type by effective Word formatting (formats.csv) — the default
     ├─ styles_table.py    legacy: CSV lookup on raw attributes (styles.csv), only with --legacy-styles
     ├─ styles.py          legacy fallback tables (--legacy-styles only)
     ├─ fixers.py          legacy heuristic fixups (--legacy-styles only; fix_section_name etc. still used)
     ├─ helpers.py         subject/pos predicates, sectionize, create_dirs
     └─ footer.py          footnote body extraction
 ├─ texer.py ─────────── pages → tex/content.tex → xelatex ×2 → tex/milon.pdf
 │    ├─ input_tex/milon.tex        the template (copied into tex/)
 │    ├─ input_tex/milonpage.sty    page cutting: footnotes on the page of their mark (tests: qa/pagetest)
 │    ├─ input_tex/polythumbs.sty   side thumb tabs
 │    └─ sections_info.csv          per-section config
 └─ db_updater.py ────── pages → sections → upload to remote API (secret.py)
```

`src/footnote_fixer.py` is an obsolete standalone pass (see below). Not part of the pipeline (nothing imports them): `src/search_index.py` (HTML-era search index, dead), `src/upload_google_play.py` (old Python-2-era APK uploader), `src/misc.py`, `src/temp.py` (needs `rftokenizer`, not installed), `test_logging.py` (StylesTable logging demo). `src/OLD-main.py`, `OLD/`, `DEBUG_TEX/`, `output.*`, `tex.20/`, `tex.30/`, `*.bak` are legacy/saved runs.

## The semantic type system

Every DOCX run is classified into a type; everything downstream (TeX command choice, web sections, search) keys off these strings:

- Roles: `subject` (headword) / `sub-subject` / `definition` / `bold_definition` / `source` (citation in `[...]`)
- Size/font suffix: `_normal` (10pt) / `_small` (9pt) / `_light` (= תלמידים material, Miriam font)
- `fake_` prefix: text styled like a subject that isn't really one (mid-sentence bold etc.) — rendered as emphasized definition, excluded from section titles/links
- Structure: `heading_title`, `heading_section`, `heading_sub-section[-bigger]`, `heading_letter`, `section_title_secondary`
- Markers: `s02Symbol` (מעוין ◊), `centered_meuyan`, `footnote`, `footnote_recurrence`, `FootnoteReference`, `new_line`, `unknown_light`

## Stage 1: parse.py

### Run classification: format_classifier.py (default since Nov 2026)
Each run is typed by what Word **shows**, not how Word stores it:
1. `StyleResolver` resolves the run's font (`rFonts@cs`), size (`szCs` only: for Hebrew Word ignores `sz`; no `szCs` anywhere in the chain = 10pt) and bold (`bCs` only), walking run → character style chain → paragraph style chain → docDefaults, like Word. Verified against Word itself by `qa/word_render.py` (Word exports the DOCX to PDF via COM): 99.9% of the full book's words agree, and the rest is Word substituting missing fonts.
2. `formats.csv` (~20 readable rows: kind, font (`*` = any but Miriam), size, bold, centered) maps the format to a type; centered rows (headings by size) are tried first for centered paragraphs. A format with no row falls back to the nearest body type by size and is listed as a warning at the end of the parse.
3. Context rules in `classify()`: footnote-reference-style runs → `FootnoteReference`; a vowel-point-only run takes the type of the letter it sits on; letterless runs inside an open `[...]` take the source's type (smaller page numbers); spaces/commas/quotes between two runs of one type take that type (not dashes); **רצי"ה headword**: a 10pt bold phrase opening a line whose text (the first non-bold lettered run, skipping a bold sub-headword) is 9pt regular → `subject_small` (printed `\צערך` = headword, the Rav's request 2/11/2025). 9pt bold at a line start is a numbered sub-item, not a headword. **Stam letters** (section אותיות, `_stam()`): a run in a Stam font that opens the word after it (דל"ת: "ד" in Guttman Stam 11pt, "ל"ת" Times 11B) takes that word's type, so the headword stays whole and texer gives it its `\stamletter`; a Stam letter on its own ("(ם)") → `stam_letter`. Until Nov 2026 they were typed by size and weight: 24 of the 27 letter headwords printed a plain 10pt letter followed by bold text.
4. The two overrides below (letter paragraphs, `footnote_recurrence`) apply to both classifiers. Real/fake/sub headwords are still decided by `analyze_and_fix`.

Why: `styles.csv` keyed on raw attributes, so every invisible variation needed a row, and some rows hinged on `rFonts w:hint="cs"` (added by Word according to the keyboard language), which made the same visible 10B phrase a רצי"ה headword or a sub-headword by chance.

### Legacy classification (`--legacy-styles`)
1. `lookup_run()` collects attributes: `style_id, bold, cs_bold, bCs, font_size, szCs, font (cs font name), eastAsia, hint_cs` and calls `StylesTable.lookup()`.
2. **If the CSV lookup hits, that's the answer** — the legacy fixers are skipped. Two overrides apply after *either* path: a paragraph whose whole text is exactly one Hebrew letter becomes `heading_letter`, and superscript digits not defined as footnotes become `footnote_recurrence`. The letter rule ignores alignment on purpose: the Oct 2025 DOCX lost the centering of 27 letters in פסוקים/קבלה. The older "centered alnum run in a ≤2-run paragraph" rule also split headings like "שני מכתבים…" into a fake letter "ש".
3. **Only if the lookup misses** (combo not in `styles.csv`) does the legacy fallback chain run: `styles.py` dict on `style_id(+_bold)` → `fix_unknown()` → `fix_DefaultParagraphFont()` → `bold_type()` → centered-run size match (`Sizes`, EMU sizes → heading kinds) → `fix_sz_cs()` → `fix_b_cs()` → `fix_misc_attrib()`. These are hard-coded heuristics on style ids (`s01`…`s16`) and raw font sizes. A run that is still `unknown` after this chain has no TeX mapping, so it fails the PDF build. `fix_DefaultParagraphFont()` `assert`s on any unmatched size, so a new size in the DOCX (e.g. a heading the Rav enlarged) crashes the whole parse; teach it via `styles.csv`. For punctuation-only runs it returns `definition_normal`. It used to return `None`, and `analyze_and_fix` silently drops `None`-typed items.
4. The miss is also recorded in `unknown_styles.csv` (with up to 20 sample texts + paragraph context + occurrence count).

### styles.csv / unknown_styles.csv workflow (legacy path only)
- `styles.csv` columns: `kind` + the normalized attribute set (`bCs, bold, cs_bold, eastAsia, font, font_size, hint_cs, style, szCs`) + bookkeeping (`first_text, first_strings, context, occurrences`).
- All attribute values are normalized to strings; booleans/None/''/'false' → `'0'`, True/'true' → `'1'` (`_normalize_value`). Keys are compared as sorted-JSON strings — a normalization mismatch means silent lookup misses.
- **To teach the parser a new style**: run, open `unknown_styles.csv`, fill in the `kind` column for rows you recognize, re-run. On load, rows with a non-empty `kind` (from either file) are merged into the known table, and at the end of the parse `save()` rewrites both files: every known row (including the ones you just filled in) goes to `styles.csv`, so they **move there by themselves**. You don't move them by hand.
- `save()` writes `unknown_styles.csv` from **this run's misses only**. An unfilled row whose attribute set didn't come up in this run (e.g. a `--percent 10` run after a full run) is dropped from the file. It also writes the bookkeeping columns of `styles.csv` empty/0 every time (they're reset on load and not updated on hits), so `styles.csv` sample texts never survive.
- `save()` runs after the paragraph loop of every parse, so even a `--pdf` run rewrites both CSVs. Diff `styles.csv` before committing.

### analyze_and_fix() — per-paragraph passes, in order
0. Every `@` character is stripped from run text.
1. ◊-only runs → `centered_meuyan` if only whitespace precedes it in the paragraph (a DOCX `"\n◊◊◊\n"` too; until Nov 2026 a leading line break or space printed 7 ◊ at the column edge), else `s02Symbol`; merge adjacent same-type runs (also glue `""`/`°`/`־`/`,` fragments onto the previous run, except after footnotes).
2. Split on `\n` → standalone `new_line` items.
3. Fake-subject detection: a subject is *real* only at paragraph start, after a newline, or after a meuyan; after another subject it demotes to sub-subject; otherwise it becomes `fake_*`.
4. Missing sources: a `[...]` followed by a period inside a non-source item (Word left it at the text's size) is decided by `src/brackets.py`:
   - It's a source (`source_normal`/`source_light`) when it starts, after עפ"י/ע'/וכן…, with a book from `sources.csv`: the abbreviation list in `input_dict/פתיחה.doc` plus extra titles.
   - Right after a `(...)` it stays text. The book's legend: the Rav's word in (round brackets), the editor's correction in [square].
   - Otherwise it follows `brackets.csv` (`decision` = source/text). Unanswered rows stay sources and are listed there with a warning.
   - A nested `[a (b [c])]` is split as the outer bracket.
5. Circle cross-references: words ending in `°` are split into their own items (not for subjects).
6. Newlines inside headings are dropped.
7. A paragraph with a subject but no definition → subject demoted to `fake_` (empty subject).
8. `centered_meuyan` is only legal alone in its paragraph (line breaks and spaces aside), otherwise demoted to `s02Symbol`. Line breaks before the ◊ are kept (the blank line before it); those after it are dropped, so the book prints only the template's 2mm after a centered ◊ even where the DOCX has a blank line (≈ the 4.47pt gap before it).

Each fixed paragraph is appended to `output/debug_fix.txt`; the raw run classification trace goes to `output/debug.txt`.

### Sections and pages
- `is_need_new_section()`: `heading_title`/`heading_section` → new page (`NEW_SECTION`); two headings back-to-back merge into one name (`UPDATE_NAME`; a previous "מדורים" is replaced, not concatenated); `heading_letter` → `NEW_LETTER`: new page named by tuple `(section, letter)` with `appear_in_toc=False`.
- `fix_section_name()` renames section "מילון הראיה" → "ערכים כלליים".
- Page shape: `{"name": str | (section, letter), "items": [(type, text), ...], "appear_in_toc": bool, "footnotes": {rel_id: {...}}}`.
- Post-pass: `merge_paras()` merges consecutive same-type items, strips leading/trailing newlines, collapses whitespace-separated newline runs, drops empty pages.
- A page is appended to `pages` when the *next* heading opens a new one, and the open page is appended after the loop. Until Nov 2026 that final append was missing, which silently dropped the whole second letter of the "שני מכתבים" appendix. `qa/check_content.py` guards against this class of bug.

### Footnotes
- References come from the ludoo fork (`footnote_run.footnote_references`); numbering is **restarted per page**: `rel_id = note.id - first_abs_id_on_page + 1`. Body content is `footnotes_part.notes[note.id + 1]`, analyzed by `footer.py` (bold runs → `sub-subject_small`, rest → `definition_small`, paragraph breaks → `new_line`). Bold is Word's, by `bCs` through `StyleResolver` (`FormatClassifier.resolver`); until Nov 2026 it was `run.bold` (`w:b`, which Word ignores for Hebrew): 53 footnote runs printed bold that Word shows regular, 6 the other way round. Sizes and sources inside footnotes are not classified (all 9pt).
- Superscript digits with no reference id are `footnote_recurrence` → `\footnotemark[n]` (re-mention of an existing footnote). `src/noterefs.py` gives `n` as the book's number of the note they name: a Word NOTEREF field names the note in its bookmark (88 in the book), a number typed by hand the note with that number in Word's numbering of its section (2). Word restarts its numbering at every Word section, the book at every chapter and letter: until Nov 2026 the marks printed Word's digits, and 17 of the 90 named another note or none. The items carry a marker `⟦note:digits⟧` until `NoteRefs.resolve()` at the end of `parse()`; a field whose number is split over runs gets one marker. `qa/footnote_refs.py` checks it.

## Stage 2: texer.py

`create_pdf()` copies `input_tex/milon.tex` + `milonpage.sty` + `polythumbs.sty` into `tex/`, converts every page, appends to `tex/content.tex`, then runs `xelatex` **twice** (first pass `check=False`; two passes needed for the thumbs), leaving `tex/milon.pdf`.

### Type → TeX command (`latex_type()`)

| type | command | | type | command |
|---|---|---|---|---|
| `subject_normal` | `\ערך` | | `subject_light` | `\תערך` |
| `sub-subject_normal`, `fake_sub-subject_normal` | `\משנה` | | `sub-subject_light` | `\תמשנה` |
| `fake_subject_normal` (11B in Word that isn't a headword) | `\מודגשגדול` (11B) | | `definition_light`, `unknown_light` | `\תהגדרה` |
| `fake_subject_small`, `bold_definition_normal` | `\הגדרהמודגשת` | | `bold_definition_light` | `\תהגדרהמודגשת` |
| `definition_normal` | `\הגדרה` | | `source_light` | `\תמקור` |
| `source_normal` | `\מקור` | | `s02Symbol` | `\מעוין` |
| `sub-subject_small` | `\צמשנה` | | `centered_meuyan` | `\מעויןמרכזי` |
| `fake_sub-subject_small` | `\צהגדרהמודגשת` | | `section_title_secondary` | the chapter command's `[subtitle]` |
| `definition_small` | `\צהגדרה` | | `stam_letter` | `\stamletter` |
| `source_small` | `\צמקור` | | `sub-subject_tiny`, `fake_sub-subject_tiny` (8B) | `\צצמשנה` |
| *anything else* | `\תקלה` + type | | `source_tiny` (7pt) | `\צצמקור` |

`\מודגשגדול`, `\צצמשנה` and `\צצמקור` print 11pt bold, 8pt bold and 7pt as in Word: the Rav's answers of 16/11/2026 (questions 6, 8, 9). Until then `fake_subject_normal` printed 10B, the 8pt bold 9B and the 7pt 8pt. The website has no styles for the new types: `db_updater.WEB_TYPE` maps them to the nearest old ones.

`close_latex()` **asserts `\תקלה` never appears** in the output — an unmapped type fails the build. The assert runs *after* `tex/content.tex` is written and *before* xelatex, so grep `content.tex` for `\תקלה` to find the culprit. Types the parser can produce that have **no mapping** (and so would fail the build): `fake_subject_light`, `bold_definition_small`, plain `unknown` (from the fallback path), and any `kind` you add to the CSV that isn't in the table. `fake_sub-subject_light` → `\תהגדרהמודגשת`, by analogy with the other `fake_sub-subject_*` types. A `footnote_recurrence`/`FootnoteReference` whose text isn't a number (e.g. a lone space) is emitted as plain text; it used to produce `\footnotemark[]`.

`latex_type()` has a pitfall: several branches are written `type in ("subject_normal")` / `type in "fake_sub-subject_small"`. With no comma these are **strings, not tuples**, so `in` does a substring test, and the order of the branches decides the result. When adding types, use real tuples or `==`.

`subject_small` (a רצי"ה headword) → `\צערך`, which milon.tex aliases to `\ערך` (the Rav's request, 2/11/2025). Until Nov 2026 it went to `\משנה`, so that alias had no effect.

### Headings → structure commands
- First `heading_title` in the document → `\mybookname`, later ones → `\mytitle`.
- `heading_section` → `\mymotochapter` / `\myintrochapter` / `\mychapter`, chosen by the section's `Moto?`/`Intro?` flags in `sections_info.csv` (can't be both).
- `heading_sub-section[-bigger]` → `\mysubsection`.
- `heading_letter` → `\mylettertitle` inside section מילון הראיה, `\myletterweaktitle` inside פסוקים, `\myletterslave` elsewhere. These checks (and the אותיות check below) compare against `current_section["section"]`. That is the CSV **short name**, or the raw heading text when the section isn't in the CSV. So "מילון הראיה" is the heading text, not the renamed page name "ערכים כלליים" (that rename only affects `debug.json`/web).
- Consecutive identical `\my...` commands are merged into one via `unite_lines()` (`\protect\\` between the lines).
- `section_title_secondary` (a section's subtitle: in the DOCX only "הוראת האותיות / וענין התגים, הנקודות והטעמים" under "אותיות", Word 16pt centered; `formats.csv` 16 centered) becomes the optional argument of the preceding chapter command (`add_subtitle()`): `\myintrochapter[subtitle]{title}{short}`. milon.tex's `\mysubtitle` sets it under the title on the chapter page at `\mysectiontitlesecondarysize` (16/28), out of the running header and the thumb. Until Nov 2026 it was typed `subject_normal`, demoted to a fake subject and printed 10B at the top of the next page. The frontend shows the type as an `<h3>`.

### sections_info.csv
Columns: `Section Long name, Short name, Moto?, Intro?, End-of-intro: type, End-of-intro: text`. UTF-8 with BOM (read via `utf-8-sig`, with `csv` since Nov 2026, so a quoted cell may hold a comma), booleans are `yes`/`no`/empty. The short name is passed as `#2` of the structure commands, which becomes the `\part[...]`/`\chapter[...]` short title and the `\addPolythumb` thumb. Running headers use `#1`, the full heading text, except after end-of-intro, where the header is reset to the short name. `get_section_short_name()` *returns* the short name with its words reversed (a fancytabs workaround), but that return value is used only by `unite_lines()` for merged headings. Normal headings get the un-reversed `current_section["section"]`. If a section is missing from the CSV the long name is used and a "CSV failed search" line is printed.

- **Moto sections**: the first content item after the heading (any type; in the current DOCX the motto is plain text, not a subject) opens a centered minipage (`adjustbox`) motto page, and the next heading or `\ערך` closes it, closing a pending `\leftline` first. Lines after the first newline inside the moto are wrapped in `\leftline`. A LaTeX error here once truncated the PDF at page 390 of ~760: xelatex exits non-zero but still writes a PDF, so **check the page count**.
- **Intro sections**: `\myintrochapter` shows "הגדרות מבוא" in the header until the item matching `End-of-intro: type/text` is reached, then `\newpage` + header reset + footnote-counter reset.
- In section אותיות (after its introduction), every headword (`subject_normal`, and `subject_small` = a רצי"ה headword) opens with its first Hebrew letter in `\stamletter` (Guttman Stam, 14pt), with the letter's points (תּ keeps its dagesh); a quote mark before the letter stays in the headword's font (״נו״ן״). Until Nov 2026 the Stam "letter" was the text's first character (a quote; a ת without its dagesh), and רצי"ה headwords and a headword repeating the one before it had none: 16 of 21 headwords got it. The 27 letter headwords (אל"ף ... תי"ו) come with their first letter already in Stam in the DOCX; the classifier keeps it in the headword (`_stam()`), so they get `\stamletter` too.

### Final text substitutions (`close_latex`)
`"` → `״`, `'` → `׳`, runs of `־` → `\hebrewmakaf`. Circle `°` chars get wrapped as `\mycircle{°}` when a line is added. Then `direction_commands()`: bidi.py's LRI…PDI → `\LRE{...}` (a stretch whose marks don't pair up within one command's braces is printed plain, with a warning), and a number range (`123-4`, `30-32`) → `\mbox{\LR{...}}`, an unbreakable box (bidi's `\LR` alone breaks, like `\LRE`). Until Nov 2026 a line could end in "123-" with the "4" opening the next line.

## milon.tex (the template)

- XeLaTeX, KOMA `scrbook` 12pt, page 20.7cm × 10.7in, two-column `multicols` body, `polyglossia` Hebrew (RTL), page numbers in Hebrew letters (`\pagenumbering{alph}`, starts at -1).
- Header: the page number on the outer edge, with the thumb. In a Hebrew book page א is a left-hand page, so odd pages carry it on the left, even pages on the right (the Rav, `rejects6.pdf`, Nov 2026; until then the numbers were on the inner edge). Under polyglossia's RTL mode fancyhdr's L/R are swapped (`\fancyhead[RO]` prints at the left), while the thumbs (`\fancytab[LEFT]`/`[RIGHT]` in `\PolythumbWrapper...`) are placed absolutely. `qa/header_sides.py` checks every page.
- Fonts: Times New Roman (main, LetterSpace=3), Miriam (`\hebrewfonttt`, AutoFakeBold — the "light"/תלמידים material), Hadassah Friedlaender (book titles), Guttman Stam (`\stamletter`).
- Sizes: `\mylarge` 11pt, `\mynormalsize` 10pt, `\mysmall` 9pt, `\mytiny` 8pt, `\myscriptsize` 7pt, `\myfootnotesize` 9/12, `\mystamsize` 14, `\mysectiontitlesecondarysize` 18/34 — all on 14pt leading unless noted.
- Structure commands (`\mybookname`, `\mytitle`, `\mychapter`, `\mymotochapter`, `\myintrochapter`, `\mysubsection`, `\mylettertitle`, `\myletterweaktitle`, `\myletterslave`) all follow the same pattern: `\end{multicols}` → KOMA `\part`/`\chapter`/`\subsection` → optional `\addPolythumb`/`\replacePolythumb` → `\setfancyheadtitleboth` → `\resetfootnotecounter` → `\begin{multicols}{2}`. `\mychapter`/`\mymotochapter`/`\myintrochapter` take an optional `[subtitle]` first (`\mysubtitle`). `\mytitle` deliberately adds **no** thumb; `\mylettertitle` (vs weak variant) replaces the thumb and sets header "אות X".
- Entry commands: `\ערך` (bold 11), `\משנה`/`\הגדרהמודגשת` (bold 10), `\הגדרה` (10), `\מקור` (9); `צ`-prefixed = one size down, `צצ` two (`\צצמשנה` 8B, `\צצמקור` 7); `ת`-prefixed = Miriam via `\texttt`; `\מודגשגדול` bold 11 that isn't a headword. `\צערך` is aliased to plain `\ערך` (Rav's request, 2/11/2025; the original is kept commented out); texer emits it for `subject_small`.
- `\myfootnote{n}{text}` prints with `\myfootnotesize`, wrapped in milonpage's `\milonfootnote`; footnote mark/indent/rule spacing are customized; counter reset per section.
- **milonpage.sty** (Nov 2026) makes the body pages instead of multicol: every footnote on the page of its mark, both columns ending on one line, the footnotes at a fixed page bottom. Its header comment explains the method (two output-routine rounds: A decides the cut, B builds the page) and the page kinds it reports per page in `tex/milon.lay` (N normal, S short, F `\newpage`, E end of section, X nothing more fits, G a footnote split under the line of its mark: longer than a page, or where a short page would leave more than `\milonsplitgap` of white and no C/D cut exists (`\milon@splitunder`; until Nov 2026 the book's page 197 kept 596pt of white), tried before C/D for a footnote taller than a page (C/D fill the columns with the lines its next page needs atop: until Nov 2026 the book's page 680 was all footnote); C a footnote continued on the next page; D the same with the columns at natural height, where full ones would stretch too far). It fills a column that is a bit short by stretching the template's glue: `\milonleading` (0.2pt per line, on every `\my...size`), `\paragraphs` (4.47pt plus 1.2pt) and `\parskip` (0pt plus 0.1pt), capped by `\milonmaxbadness`. The Rav's layout answers of 16/11/2026 (`review/2026-11-16-rav-answers/answers.md`) are switches, all on: Q2 `\milonsplitlong` + `\milonsplitgap` (35pt: a footnote that doesn't fit stays whole when that leaves up to two lines of white, else it continues on the next page, at least two of its lines on each page: the package reads every footnote's lines when it is made, `\milon@fnlinesof`, and writes them to `tex/milon.fnl`; until Nov 2026 it compared `\milonsplitmin`, 24pt, with the whole height, which refused the cuts that leave exactly two lines and never split a 4-line footnote), Q3 `\milongiantlines` (2 text lines per column atop every page of a footnote longer than a page; his page 682), Q4 `\milonevenright` (where no cut makes the right column the longer one, it is stretched to end with the left one), Q5 `\milonnoclub` (no paragraph's first line alone at the foot of the left column of a left-hand page = odd `\c@page`; it reads the penalty TeX discarded at the cut through e-TeX `\savingvdiscards`). `milon.lay` rows have 20 fields: `page kind C F h band HR HL firstfn lastfn trials badR badL gbal pageno gap club nosplit rid room` (described above `\milon@report`); `gbal`/`club`/`nosplit` mark where a rule could not be kept, and the checks list those pages "for the Rav's decision"; `rid room`: a split refused for want of room, the footnote and the room it had (the checks test it against the footnote's printed lines). A short page takes its next line where it fits with its footnotes, the right column a line longer (`\milon@oddcut`; the split's search tries it only after the usual cut fails, so full pages keep columns that end together): until Nov 2026 the search cut both columns at one height, the page grew by a line in each column only, and a page kept four lines of white where the next line's footnote fitted whole. A short page's white goes below its columns (`\milon@raggedpage`; until Nov 2026 a short page without footnotes pushed its heading to mid-page). Pitfall: LaTeX's `\loop` does not nest, and a macro called from a `\loop` body may run its own; write such loops as tail recursion (`\milon@rlstep`, `\milon@gcstep`: until Nov 2026 `\milon@rightlonger@` stopped after one try). Pitfall: `\milon@keep` moves `\milon@R/L/rest` into `\milon@Rgood/Lgood/restgood`, so read the trial's boxes before it (until Nov 2026 `\milon@giantcols` read them after, saw empty columns, and put 22 lines atop the book's page 198). Likewise flags: a routine that calls another must not share its `\if` (`\milon@findL` has its own `\ifmilon@Lfound`: sharing `\ifmilon@found` sent a rejected split out as found, its footnote never counted). A footnote split on the page that ends a section: a rest that fits a page goes on to LaTeX after the environment, a taller one is the package's (`\milon@gclose` 2: round B gives back the end-of-environment penalty after an invisible rule, since TeX discards a penalty that opens a page holding only inserts; until Nov 2026 such a rest overflowed or was lost, `qa/pagetest` scenario `longend`). `\setcounter{columnbadness}` and `\setcounter{collectmore}` in the template have **no effect** any more (the package balances and gathers itself); `nowidow` still does. **Every change to the package or the template's spacing must pass `qa/pagetest`** (see Verifying).
- Header comment block lists the known open issues (Psukim not recognized as moto chapter).

## Footnote auto-fixer (obsolete)

Obsolete since milonpage.sty: multicol's "Footnotes on page X might be wrong" no longer comes up (the package puts every footnote on the page of its mark, and `qa/pagetest/check.py tex` checks it). Kept for reference. `src/footnote_fixer.py` (standalone, run manually): parses `tex/milon.log` for multicol "Footnotes on page X might be wrong" warnings and inserts `\needspace{8cm}` before the offending lines in `tex/content.tex` for a re-compile. Caveat: it maps log line numbers to content.tex lines using a hard-coded `MILON_TEX_INCLUDE_LINE = 370` offset. `\include{content}` is now at milon.tex line 396, and since the file is `\include`d, the "input line N" in the log most likely already refers to a content.tex line, which would make any offset wrong. Verify before trusting it.

## Web path (--web)

`db_updater.adapt_and_upload()`: each page is split into sections (`helpers.sectionize_in_pages` — a section ends at a multi-`\n` break; heading/subject text becomes the section title and key), `prepare_search()` adds `raw_subject/raw_text/raw_footnote` strings, then POSTs to `{API_URL}/update` the collections `pages` and `sections`, plus a doc `{key: "toc", data: [...]}` in collection `misc` (a fresh token is fetched per request). Upload failures are only printed, never raised. Auth values (`TOKEN_URL`, `WRITE_API_KEY`, `API_URL`) come from `src/secret.py` (gitignored). Note: sectionizing **deletes `items` from the page dicts**, so don't reuse the same parsed data for `--pdf` expectations after `--web` in-process changes.

## Verifying changes

`qa/` holds the checks (no pytest suite).

**All of them in one command: `uv run python qa/check_all.py`** builds the spec and checks it, builds the whole book, then runs every check below on it (3 at a time) and prints one PASS/FAIL line each; exit 1 if anything fails, full output in `output/check_all.log`. About 8 minutes. `--percent N` builds a slice instead; `--no-build` only checks the build already in `tex/` (no spec: its build would replace `tex/`); `--pagetest` adds milonpage.sty's synthetic suite (after changes to the package or the template's spacing). Run it after every parser or template change.

- **The spec: `input_dict/dict_check.docx` + `output.golden.check/debug_fix.txt`.** The DOCX collects the parser's bug cases from years of work (127 paragraphs); the golden file holds the expected final type of every item. Its text is compared too (normalized: whitespace, bidi.py's marks), so text the parser loses fails it. `lab/scripts/add_spec_case.py` (gitignored lab) copies paragraphs of the book into it, with their footnotes and their hyperlinks' targets (`--para TEXT`, `--note TEXT`). Word must still open the result: `qa/word_render.py` opens it in Word. Every parser change must pass it: `uv run src/main.py --pdf --file dict_check.docx`, then `.venv/Scripts/python.exe qa/check_spec.py` (exit 1 on any differing paragraph). When the spec and the output disagree, settle it by the effective Word formatting of the phrase (what Word shows), not by the old parser's output. Update the golden file only for a confirmed spec error, and add new bug cases to `dict_check.docx` + the golden file.
  `check_spec.py` reports "printed" differences (the two types print with a different TeX command look) separately from type-only ones; `--strict` fails on both. Known accepted differences (Nov 2026): 5 spec errors where Word shows otherwise (#8, #10, #14, #83, #119) and 2 where the spec contradicts the רצי"ה headword rule (#25, #39). They are listed in its `ACCEPTED` with a fingerprint of what each prints now: one that prints anything else fails again (a failing paragraph shows its fingerprint, `[1a2b3c4d]`, for adding it after checking).
- `.venv/Scripts/python.exe qa/word_render.py [--docx NAME]`: Word renders the DOCX to PDF (COM, needs Word + pywin32) and every word's font/size/bold is compared with `StyleResolver`. The resolver must match Word.
- `.venv/Scripts/python.exe qa/word_oracle.py [--pdf tex/milon.pdf]`: aligns DOCX words with our PDF (whole words, across Word's runs and the PDF's spans) and lists phrases whose printed look departs from Word. Pass/fail since Nov 2026 (the Rav's answers settled the departures): exit 1 on any beyond the deliberate rules (Times keeps size/weight, Miriam goes up a step, רצי"ה headwords 10B→11B, a Stam letter in Stam at `\stamletter`'s size, Word's odd sizes and other fonts as body text, Word's ≥13pt = headings, not compared) and its `ACCEPTED` (each with its reason: the 4 sources the Rav fixed in his Word, answer 7). `--footnotes`: the footnotes' words against Word, by weight only (they print at 9pt); pass/fail, exit 1 on any.
- `qa/show_runs.py TEXT...`: the runs of the paragraphs starting with TEXT, with effective format and raw attributes.
- `uv run python qa/footnote_refs.py [--percent N]`: every footnote cross reference (a note's number mentioned again, superscript) prints its note's number in the book. Reads the DOCX's XML on its own (fields, bookmarks, Word's sections), the book's numbers from `debug.json`, the printed ones from `tex/content.tex`; prints each note's opening words. Exit 1 on any finding.
- `uv run python qa/header_sides.py [tex/milon.pdf]`: the page number and the thumb of every page on its outer edge (odd pages left, even right), and no thumb within 40pt of the paper's top edge (rejects1 p9). Exit code 1 otherwise.
- `.venv/Scripts/python.exe qa/check_content.py [docx] [debug.json] [percent]`: every non-empty DOCX paragraph must appear intact and in order in `debug.json`. Exit code 1 on loss. Must report 0 after any parser change.
- `uv run python qa/text_oracle.py [--docx NAME] [--percent N]`: every word, number and mark Word shows is printed, in its order, nothing else (body, headings and footnotes). Both sides are read in a Hebrew reader's order, right to left: on Word's side, a stretch bidi.py says Word prints left to right has its tokens reversed; on the PDF's side, characters are read by position. Pairing works like word_oracle (anchors, then difflib). Exit 1 on anything unpaired beyond its `ACCEPTED`. This check found the hyperlink loss, the Latin direction and the broken number ranges (Nov 2026). It runs on the spec too (`--docx dict_check.docx`; the spec's last 6 paragraphs, added Nov 2026, are those cases, with their footnotes).
- **`qa/pagetest/`: the test suite of milonpage.sty** (see its README). `uv run python qa/pagetest/run.py --keep-going --jobs 10` builds 29 synthetic scenarios (~3800 pages) with the committed package and checks P1-P11: every footnote on its mark's page, no line lost, columns ending together, the page bottom, small stretch, no errors, determinism, no widows, the same lines as without the package, and the Rav's rules (P9 no first line alone at a left-hand page's foot, P10 split a footnote only beyond two lines of white, P11 text atop the pages of a long footnote). Exit 1 on any failure. After it passes, check the real book: `uv run src/main.py --pdf`, then `uv run python qa/pagetest/check.py tex`. Pages it lists "for the Rav's decision" are the open questions, not failures.
- `uv run python qa/rules.py tex [--all]`: layout rules distilled from the Rav's comments, on the PDF alone (`qa/pdfmodel.py` reads it back with pymupdf: font/size/bold/position per span and per character). Rules: cross reference not bold, every footnote on its mark's page (both ways), the right column not shorter, no white hole at the left column's foot, the columns reach the page bottom, line spacing, no makaf runs, ◊-only lines centered. A finding that `tex/milon.lay` explains (end of section, short page, natural-height part, no cut with the right column longer, giant footnote) is accepted with its reason; the rest fail, exit 1. **Pass/fail since Nov 2026: must report 0 after a full build.**
- `uv run python qa/structure_oracle.py [--pdf tex/milon.pdf]`: aligns the DOCX words with the PDF's (`word_oracle.align`) and checks line breaks, blank lines between entries (a centered ◊'s own 2mm isn't one), widows at a column top, clubs (a DOCX line's first line alone at the foot of a left-hand page's left column, the Rav's question 5; the page's side from `tex/milon.lay`, those it marks `club` 1 accepted; skipped without the lay) (until Nov 2026 also the headword's size only opening a DOCX line: the Rav decided that 11pt bold in mid-text prints as in Word). In the footnotes, the line breaks: every paragraph of a note opens a line (rejects3 p31). Exit 1 on any finding; must report 0 after a full build. About a minute on the whole book.
- `uv run python qa/sanity.py [--percent N]`: what a proofreader flags at a glance. These fail it (exit 1): the build log (a missing character, an overfull line, an undefined reference, a LaTeX error; loose lines are only counted), a line opening with a closing mark or ending with an opening bracket that the DOCX's text doesn't explain (TeX breaks only at a space, so such a line means a space beside the mark), and a body ◊ off the common size (rejects.docx). The DOCX's slips are listed for the Rav and don't fail: spaces beside marks, unpaired brackets, "במדור X" naming no heading, a particle twice ("של של"). All in `output/sanity.txt`.
- `uv run python qa/validate_rejects.py`: runs rules, structure, word and header checks on the Rav's annotated rounds (`tex.golden.short/rejects*.pdf`) and lists which of his notes each catches. The rounds were built from an older DOCX, so a note on text that changed since can't be caught by the DOCX-based checks. The misses (Nov 2026) are style requests against Word, a sentence space, and one unclear note (rejects p48): all queued for the Rav.
Manual verification:
1. Run with a small slice: `--percent 20/30` or `--file dict_check.docx`.
2. Diff `debug.json`, `output/debug.txt`, `output/debug_fix.txt` against a pre-change run (goldens: `tex.golden.short/`, `output.golden.check/`).
3. Check the console/`parser.log` for new "Missing:"/unknown-style lines and `unknown_styles.csv` for new rows.
4. For PDF work, inspect `tex/milon.pdf` and run `qa/check_all.py` (or, on a build you made, `qa/check_all.py --no-build --percent N`); the build hard-fails on any `\תקלה`. A full build takes about 4 minutes (2 xelatex passes); iterate on a `--percent` slice and build the whole book at checkpoints.

## Gotchas

- Sources are full of RTL Hebrew (including TeX command names like `\ערך`) — editor display order can be misleading; edit carefully.
- Module-level mutable state everywhere (`heading_back_to_back` in parse.py, `keys` in helpers.py, `LatexProcessor` fields) — nothing is re-entrant; one parse per process.
- `run.font.size` is in EMUs (12700 per pt, e.g. 139700 = 11pt); `szCs` values are half-points as strings (`"20"` = 10pt). The fallback tables in `styles.py`/`fixers.py` and the `font_size`/`szCs` CSV columns compare them raw.
- `styles_table` lookups are exact-match on the full normalized attribute dict — adding a new attribute to `lookup_run()` invalidates every existing CSV row until re-keyed.
