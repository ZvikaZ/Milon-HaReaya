# Plan: the Hebrew model's readings in the site's build (3/12/2026)

The user approved the experiment's result (`docs/plan-xref-nlp.md`, version 2 rules: 182 links change, none lost)
on 3/12: "אני מאשר". The 18 doubtful cases went to them in an answer page (status.md); their answers become rows of
`qa/xref_cases.csv` and, where the model's link is wrong, of a fixes file (step 4).

Review 1 (a reviewer subagent, 3/12): REJECTED, 11 fixes (R1.n), all taken below. Review 2: APPROVED (3/12), with
3 small fixes (R2.n), taken.

## What changes, in one line

`webber` reads, for each circle word, the model's reading of it (its prefix letters, its lemma) from a local file
passed to it, and orders `loose_keys()`'s forms by it exactly as `nlp/xref_experiment.py`'s `loose_keys_b` (version
2) does; a separate step in `nlp/` (the model's venv) writes that file. Without the file, or for a word it has no
reading for, webber links as today.

## 1. The key: a circle word's paragraph and span, computed by webber alone

The experiment found each word's paragraph through hooks (`Recorder.place`). That logic moves into webber:
`Builder.circle_place(text, cur)` (the open note's content or the entry's items, between `new_line`s, footnote
marks left out, bidi marks and ° off: `strip_marks(...).replace("°", "")`; the item matched by an advancing pointer
per entry/note as now), called from `linkify()`, with the note context set by `note_html()` around its loop (set
and restored, as the hook did). Only `note_html` and `render_entry` call `linkify`; the note cache sends each note
through it once (a note shared by two entries: one request, in the first entry's context, as in the experiment).
For each circle word it gives `(para, s, e)`, or none when the text can't be placed (no key: today's links).

The key: `reading_key(para, s, e) = sha256(para + "|%d:%d" % (s, e))` (a module function of webber). Keyed by the
content, so a changed paragraph has no reading (today's rules) instead of a wrong one; no position or build order is
trusted across programs (R1.2 of the experiment's review). Two words with the same paragraph and span send the model
the same input, so a shared key is harmless.

## 2. The files

- `parser/xref_requests.json`, written **only by `main.py --web`** (R1.1: not by `Builder`/`build()`, so the
  fixtures' and tests' builds never touch it): `{"book": "full" | "slice", "words": [[key, para, s, e, word], ...]}`,
  every circle word with a paragraph, in build order. The Builder gathers them in `self.requests` (in `linkify`),
  and main.py writes the file from the Builder `build()` returns (R2.2). "full" when the build has at least 15,000
  circle words, as the experiment decides (R2.1: on `--load` main.py's flags can't tell a pickle of a `--file` run).
- `parser/xref_readings.json`, written by the nlp step: `{"_rev": REV, "_tf": transformers version, "readings":
  {key: reading | reason}}`, a reading = `{"prefix": str | null, "lemmas": [str | null, ...]}` (as the experiment's
  `reading_of()`, without its debug fields), a reason = "unmapped" / "misaligned". Only the model's outputs and the
  hashes, no paragraph (as the experiment's cache, R1.1 of the first plan).
- Both hold the book's words: `parser/.gitignore` gets the lines (R1.10)
  ```
  xref_requests.json
  xref_readings.json
  ```
  checked with `git check-ignore` before the first build writes them.

## 3. The nlp step: `nlp/xref_read.py`

From the repo root: `uv run --directory nlp python xref_read.py`. Reads `parser/xref_requests.json`; refuses a
"slice" one (R1.1: "build the whole book with --web first"); for each key not in `parser/xref_readings.json` (or all
of them when `_rev`/`_tf` differ), windows the paragraph (≤400 wordpieces, `window()` as in the experiment), runs
the model (batches of 8; `HF_HUB_OFFLINE`; the pinned revision, `trust_remote_code` at that revision,
safetensors), maps the span (`reading_of()`), saves every 20 batches (resumable). Its first run re-keys the
experiment's cache (`parser/lab/xref_nlp_cache.json`, keyed by `sha(window + "|s:e")`): the same `window()` with
the same tokenizer and `_rev`/`_tf` finds the cached output, so the 80 minutes are not spent again. It never drops a
key unless given `--prune` (R1.1), and `--prune` refuses fewer than 15,000 requests. No requests file: "run main.py
--web first", no traceback. Prints: requests, read now,
from the file, without a reading (by reason).

The shared code (Model, window, reading_of) moves from `xref_experiment.py` into `nlp/dicta.py` **after** the
equivalence dump of step 6 is taken (R1.5).

## 4. In webber

- **Paths passed, never found (R1.2):** `build(pages, ids=None, readings=None, fixes=None)`: paths or None. Only
  `main.py --web` passes `xref_readings.json` and `xref_fixes.csv`; `web_fixtures`, the tests and the experiment pass
  none (or their own temporary files), so the committed fixtures (`site/test/fixtures/spec-webdata`) never depend
  on a developer's readings. A path given but missing or unreadable: no readings, counted in the report.
- `linkify()` sets `self._reading` (the reading for this word's key, or None) around `resolve()`. As in the
  experiment, it is live in everything `resolve()` calls: the three loose loops of `resolve_today`, #25's edge rule
  (`resolve_more` → `loose_keys`), and the abbreviation branch, whose `resolve_today(table[cand])` orders the
  expanded phrase's forms with the circle word's reading (its first word: the abbreviation's first letter's
  phrase). The experiment's 182 changes were measured that way, so the build keeps it.
- `loose_keys()` becomes `loose_keys_b`'s logic (version 2), reading `self._reading`. With no reading it yields
  exactly today's list (an as-written form costs 0, every other form at least 1, so `cost == 0` and "all as
  written" skip the same combinations; with a reading an as-written combination costing LATE is still skipped, and
  with exact=True comes last: the experiment's behaviour, kept). The `LATE` constant and the docstring move with it;
  the experiment's `_dec` bookkeeping and `ORIG_LOOSE_KEYS` are not carried over (R1.6).
- **Fixes:** `parser/xref_fixes.csv` (committed: entry ids, single words, a target id; its `note` column never
  quotes the book; text_guard checks it), columns `entry,word,target,note`: where the user (or the Rav) said a link
  is wrong, the target to use (`-` for none). It applies to every occurrence of that word in that entry (R1.7).
  Applied in `linkify()` before `resolve()`: the target id → the entry index through the ids of pass 1 (an id that
  is no entry fails the build, a ValueError naming the row); the link counts under rule "fixed" in `xrule`, and
  does not go to `self.loose` (R1.11). Why a list: the model's errors are single readings (שמשה read as one word,
  מתקן's lemma), which no rule can tell from its right readings (שכלי read the same way); today's rules have none.
  The user is asked to confirm a per-place list for links (their rule "generalize" was given for the print's
  layout).
- `report.txt` (already kept out of the site by check_web's size step): the counts "with a reading / without one:
  missing key N, no readings file, unmapped N, misaligned N, no paragraph N", the fixed links, and every link the
  reading changed with its old and new target: for each word with a reading, a second `resolve()` with `_reading =
  None` gives the old target (R1.6; ~18k extra resolves, seconds; `resolve()` touches no counter, linkify does).
  The counts are one line, which web_check reads (R2.2): `xref readings: with N, missing key N, no readings file
  0|1, unmapped N, misaligned N, no paragraph N`.

## 5. The build order, and the guard

`uv run src/main.py --web` (writes the requests, links with the readings it has) → `uv run --directory nlp python
xref_read.py` (only the new or changed paragraphs: minutes after a small DOCX change) → `uv run src/main.py --web
--load dict_100.pkl` (links with all the readings). A `--file` run in between overwrites `dict_100.pkl` (parser/
CLAUDE.md warns of it): `--load` then rebuilds the wrong book, and the requests are a "slice". Written into
CLAUDE.md (root and parser/) and `docs/status.md`.

The guard (R1.3): `qa/web_check.py` reads the counts from `webdata/report.txt` (the build it checks) and fails on
"missing key" > 0 or "no readings file", **only with `--xref-ceiling`**, which only check_web.py's full-book run
passes (as `check_abbreviations`' dead rows). Spec, `--percent` and fixture builds are not guarded. So
`qa/check_web.py`, the deploy's gate, can't pass on a full book built without the model's current readings.

## 6. Tests (each fails without the change)

- `parser/qa/xref_nlp_test.py` (standard library), **a Step in check_web.py's list** (R1.9): a Builder on made-up
  pages (`web_fixtures`) with readings and fixes written to a temporary folder and passed as paths:
  - שכלי with reading `{prefix: "", lemmas: [null]}` links to שכל; without the reading, to כלי (today's rule);
  - בירושלים-like: a word whose only headword form is the prefix one still links with reading prefix "" (never dropped);
  - הרשעה-like: reading prefix "ה" keeps the word as written first;
  - the surface guard: a lemma never beats a prefix form that is a headword (בגבורה → גבורה, not גבור);
  - **no reading (R1.4):** today's `loose_keys` frozen as a copy in the test file; the new one with no reading
    equals it on every circle word of the fixtures and on crafted tokens: a frozen word, exact=True, phrases of 2
    and 3 words, an article on a later word;
  - `circle_place` / `reading_key`: a word in an entry and one in a footnote get their own paragraph and span
    (hand-written expected strings); a note referenced from two entries gives one request; a text that can't be
    placed gives no key and today's link, no crash;
  - a fixes row overrides every occurrence, counts as "fixed"; a row with an unknown target raises;
  - a readings path that is missing builds as today and is counted.
  - in a temporary working folder holding an `xref_readings.json` that would change a link, `build()` called
    with no `readings=` gives today's links (R2.3: the path is never read unless passed).
- `qa/xref_cases.csv` (R1.7): new rows only for entries where every occurrence of the word links to one target
  (chosen from the build's xrefs, not assumed): שכלי → שכל in דמיון, an entry with העולמים → עולם, one with
  האלהית → אלהי, באורו → אור in אבינו, ומקדש → מקדש in תמימות; and the user's answers. They fail on a build without
  the readings.
- **The equivalence check, once (R1.5):** before any code moves, the experiment is run unchanged from its cache on
  the same `dict_100.pkl` and `debug_front.json` the new build uses, and its build B dumped (entry, word, target, in
  build order) to `parser/lab/xref_b.json` (gitignored; a `--dump` flag added to the experiment, nothing else
  changed). After the change, a script in `parser/lab/scripts/` builds with the new webber (readings from
  `xref_read.py`, no fixes) recording every circle word's (entry, word, target) in order, and compares all of them,
  not only the 182: expected difference zero. Any difference is explained before going on.

## 7. The credit (CC BY 4.0: the model card at the pinned revision, `license: cc-by-4.0`)

The site's Home view (`site/src/views.tsx`) gets a small credit line at its foot, below its buttons (R1.8: the
site has no about page; under the subtitle it would push "continue reading" down): "הקישורים בין הערכים נעזרים
במודל DictaBERT של דיקטה (CC BY 4.0)", linked to https://huggingface.co/dicta-il/dictabert-joint. A screens test
checks the line and its link. The site ships none of the model: only links the build chose.

## 8. Deploy

`qa/check_web.py`, preview, `e2e:preview`, live, `e2e:live`, as always, after the full order of step 5 on the
current DOCX. status.md records it.

## Out of scope

The #25 unlinked words beyond what the readings change; the model at the site (it runs only at build time); any
GPU; the PDF (texer prints circle words without links); an about page.
