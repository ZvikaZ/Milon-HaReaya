# Plan: the Hebrew model's readings in the site's build (3/12/2026)

The user approved the experiment's result (`docs/plan-xref-nlp.md`, version 2 rules: 182 links change, none lost)
on 3/12: "אני מאשר". The 18 doubtful cases went to them in an answer page (status.md); their answers become rows of
`qa/xref_cases.csv` and, where the model's link is wrong, of a fixes file (step 4).

## What changes, in one line

`webber` reads, for each circle word, the model's reading of it (its prefix letters, its lemma) from a local file,
and orders `loose_keys()`'s forms by it exactly as `nlp/xref_experiment.py`'s `loose_keys_b` (version 2) does; a
separate step in `nlp/` (the model's venv) writes that file. Without the file, or for a word it has no reading
for, webber links as today.

## 1. The key: a circle word's paragraph and span, computed by webber alone

The experiment found each word's paragraph through hooks (`Recorder.place`). That logic moves into webber:
`Builder.circle_place(text, cur)` (the open note's content or the entry's items, between `new_line`s, footnote
marks left out, bidi marks and ° off: `strip_marks(...).replace("°", "")`; the item matched by an advancing pointer
per entry/note as now), called from `linkify()`, with the note context set by `note_html()` (an attribute set and
restored around its loop, as the hook did). For each circle word it gives `(para, s, e)`.

The key of a reading: `reading_key(para, s, e) = sha256(para + "|%d:%d" % (s, e))` (a module function of webber).
Keyed by the content, so a changed paragraph has no reading (falls back to today's rules) instead of a wrong one;
no position or build order is trusted across programs (the objection R1.2 of the experiment's review).

## 2. The files (both gitignored: `parser/.gitignore`; they hold the book's words)

- `parser/xref_requests.json`, written by every `--web` build: `{"words": [[key, para, s, e, word], ...]}`, every
  circle word with a paragraph, in build order (the same paragraph once per word: kept simple, ~18k rows).
- `parser/xref_readings.json`, written by the nlp step: `{"_rev": REV, "_tf": transformers version, "readings":
  {key: reading | reason}}`, a reading = `{"prefix": str | null, "lemmas": [str | null, ...]}` (as the experiment's
  `reading_of()`, without its debug fields), a reason = "unmapped" / "misaligned". Only the model's outputs and the
  hashes: no paragraph (as the experiment's cache, R1.1).

## 3. The nlp step: `nlp/xref_read.py`

From the repo root: `uv run --directory nlp python xref_read.py`. Reads `parser/xref_requests.json`; for each key
not in `parser/xref_readings.json` (or all of them when `_rev`/`_tf` differ), windows the paragraph (≤400
wordpieces, `window()` as in the experiment), runs the model (batches of 8; `HF_HUB_OFFLINE`; the pinned revision,
`trust_remote_code` at that revision, safetensors), maps the span (`reading_of()`), saves every 20 batches
(resumable). Its first run re-keys the experiment's cache (`parser/lab/xref_nlp_cache.json`, keyed by window +
span): a window computed the same way finds its cached output, so the 80 minutes are not spent again. Keys in the
readings file that no request holds are dropped (the file holds the current book only). Prints: requests, read now,
from the file, without a reading (by reason).

The shared code (Model, window, reading_of) moves from `xref_experiment.py` into `nlp/dicta.py`; the experiment
imports it (it stays runnable, its report the tool for the next look at the model's changes).

## 4. In webber

- `Builder.__init__` loads `xref_readings.json` when present (a missing or unreadable file: no readings, a line in
  the report). `linkify()` sets `self._reading` (the reading for this word's key, or None) around `resolve()`.
- `loose_keys()` becomes `loose_keys_b`'s logic (version 2), reading `self._reading`: with no reading it yields
  exactly today's list (a test pins this: step 6). The `LATE` constant and the docstring move with it. As in the
  experiment, every caller of `loose_keys()` (the three loose loops of `resolve_today` and #25's edge rule) sees
  the reading: the experiment's 182 changes were measured that way.
- **Fixes:** `xref_fixes.csv` (parser/, committed: entry ids and single words, as `qa/xref_cases.csv`), columns
  `entry,word,target,note`: where the user (or the Rav) said a link is wrong, the target to use (`-` for none),
  applied in `linkify()` before `resolve()` (rule "fixed"). Today's rules have no such file: until now a wrong link
  was fixed by a rule. The model's errors are single readings (שמשה read as one word, מתקן's lemma), which no rule
  can tell from its right readings (שכלי read the same way). Every row is also a case in `qa/xref_cases.csv`, and
  `web_check` fails a row no circle word uses (dead).
- `report.txt`: the counts (words with a reading, without one by reason, no readings file), and every link the
  reading changed: its old and new target (so the next DOCX's changes can be looked at).

## 5. The build order, and the guard

`uv run src/main.py --web` (writes the requests, links with the readings it has) → `uv run --directory nlp python
xref_read.py` (only the new or changed paragraphs: minutes after a small DOCX change) → `uv run src/main.py --web
--load dict_100.pkl` (links with all the readings). Written into CLAUDE.md (root and parser/) and `docs/status.md`.

`qa/web_check.py` fails when a request's key has no entry in the readings file (a reading or a reason): the
readings are stale, "run nlp/xref_read.py, then --web again". So `qa/check_web.py`, the deploy's gate, can't pass on
data built without the model. A build of the spec book (`--file`) has its own requests; the check runs on what was
built.

## 6. Tests (each fails without the change)

- `parser/qa/xref_nlp_test.py` (standard library; in `check_web.py`): a Builder on made-up pages (`web_fixtures`)
  with readings written to a temporary file:
  - שכלי with reading `{prefix: "", lemmas: [null]}` links to שכל; without the reading, to כלי (today's rule);
  - בירושלים-like: a word whose only headword form is the prefix one still links with reading prefix "" (never dropped);
  - הרשעה-like: reading prefix "ה" keeps the word as written first;
  - the surface guard: a lemma never beats a prefix form that is a headword (בגבורה → גבורה, not גבור);
  - no reading: `loose_keys()` equals today's list on every word of the fixtures;
  - `reading_key` / `circle_place`: a word in a footnote and in an entry get their own paragraph; the same span
    the experiment's Recorder computed (a fixture checked against a hand-written expected paragraph);
  - a fixes row overrides, and a missing readings file builds as today.
- `qa/xref_cases.csv`: new rows from the experiment (שכלי → שכל in דמיון, one העולמים → עולם, one האלהית → אלהי,
  באורו → אור, ומקדש → מקדש) and from the user's answers. They fail on a build without the readings.
- **The equivalence check, once:** the new build's links against the experiment's build B (its report's 182
  changes, by entry and word): the same targets, or the difference explained (expected: none). Run before the
  first deploy, from `xref_experiment.py` given the new webber (its A = today's rules = webber with no readings).

## 7. The credit (CC BY 4.0)

DictaBERT's license asks for attribution. The site's home view (`views.tsx`, under the subtitle) and its about
text get one line: "הקישורים בין הערכים נעזרים במודל DictaBERT של דיקטה (CC BY 4.0)", a link to
https://huggingface.co/dicta-il/dictabert-joint. A screens test checks the line. The site ships none of the model:
only links the build chose.

## 8. Deploy

`qa/check_web.py`, preview, `e2e:preview`, live, `e2e:live`, as always, after the full order of step 5 on the
current DOCX. status.md records it.

## Out of scope

The #25 unlinked words beyond what the readings change; the model at the site (it runs only at build time); any
GPU; the PDF (texer prints circle words without links).
