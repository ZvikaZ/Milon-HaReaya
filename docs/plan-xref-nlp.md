# Plan: a Hebrew NLP model for the circle (°) links (26/11/2026), the experiment

The user (26/11): "שכלי" in דמיון links to כלי (should be שכל): "האם יכול להיות לזה פתרון?"; "maybe we should use
a Hebrew NLP library, at least at build time, not live"; "i want the model"; at 20:36 OK'd the download.

Review 1 (a reviewer subagent): REJECTED, 8 fixes (R1.n), all taken: chiefly, the model's results are no longer
saved under a key and read back by another program; one process does everything (below). Review 2: REJECTED, 3
fixes (R2.n), taken. Review 3: APPROVED (26/11), with a note for the code: a window's circle-word span is shifted
to the window's own offsets, and the cache is keyed by the hash of the string actually sent.

## The problem

`webber.resolve()` finds a circle word's entry by rules, from the safest: as written ("exact"); with the words
before it ("context"); then `loose_keys()`: a prefix letter off the first word (`variants`, `PREFIXES`) / the
article off a later word / one inflection ending undone (`lemmas`), by cost (prefix 1, article 1, inflection 2),
tried as written (the "loose" loop), across ו/י spellings (the "+spelling" loop over `hwskel`) and shortened from
the end (`loose_keys(exact=True)`). 16.5k of 17.9k circle words link, 11.8k by a loose rule. The rules can't tell
whether a first letter is a prefix: "שכלי" = ש+כלי (cost 1) wins over שכל+י (cost 2).
`lab/scripts/xref_order.py`: raising the prefix's cost changes 36 links (26 distinct words), more for the worse
(בהויה → בהו, שמשה → שמש). Only the sentence tells.

## The model

DictaBERT, its joint model `dicta-il/dictabert-joint` (Dicta, BERT-base, ~180M parameters): per word in context, its
prefix segmentation, lemma, part of speech (and syntax, NER: turned off where `predict()` allows, for speed).
Pretrained mostly on modern Hebrew, its heads fine-tuned on modern treebanks (R1.5): the Rav's prose is not its
domain, so a go/no-go gate comes first (below). Local only: the book's text never leaves the computer.

**Security (R1.7):** it runs Dicta's own Python from the hub (`trust_remote_code=True`). Pinned: revision
`7b1256fc0846e22d1af431eae299e2dcecee2778` passed as `revision=` and `code_revision=` to the tokenizer and the
model, `use_safetensors=True`; the files' code (the modeling file and what it imports) read at that revision
before the first run; after the download, runs are offline (`HF_HUB_OFFLINE` in the script's own `os.environ`, not
in a command); `transformers` pinned exactly by `nlp/uv.lock` (installed: 5.24.1; if Dicta's code needs 4.x, pin
`<5` and relock).

**Read at the pinned revision (26/11, copied to `parser/lab/dicta_code/` by `nlp/copy_model_code.py`):** four
files, `BertForJointParsing.py` and the three heads it imports; they import only torch, transformers and the
standard library (dataclasses, re, typing, inspect: function signatures; os: a type hint; json: a debug print); no
network, files, shell or eval. `predict(sentences, tokenizer, compute_syntax_mst=None, output_style='json')`
(None, not False: with the syntax head off, `forward()` raises for any value but None; R2.1)
returns per sentence `tokens`: `token`, `offsets` {start, end} on the string passed in (wordpieces merged),
`seg` (prefix letters, word), `lex` (the top-3 lemma candidates' first that shares letters with the word, else
`[BLANK]`), `morph`. The tokenizer splits punctuation off (maqaf ־, quote marks: their own tokens). Heads off:
`from_pretrained(..., do_syntax=False, do_ner=False)`. License CC-BY-4.0: if it ever feeds the build, the site
credits Dicta.

## Where (R1.8)

What exists already: `nlp/` at the repo root, a uv project (Python 3.12; torch 2.15.0+cpu from PyTorch's CPU index,
transformers 5.24.1), installed 26/11; the model in the Hugging Face cache (`%USERPROFILE%\.cache\huggingface`),
outside the repo. The parser's venv is untouched: the experiment runs as `uv run --directory nlp python ...` and
reaches `parser/src` by `sys.path` (webber, webids, websources import only the standard library). parser-c7 (the
other session working on the parser, the print book) keeps a light `parser/` venv.

## The experiment: one process, nothing saved under a key (R1.2, R1.3, R1.6)

`nlp/xref_experiment.py`, run from `parser/` (`uv run --project ../nlp python ../nlp/xref_experiment.py`, or with
`--directory` and the paths as arguments; whichever runs without a prompt):
1. **Build A**, exactly as `main.py --web` builds (R1.3): the pages from `dict_100.pkl` (its SHA-256 printed and
   recorded; the full book: the script refuses a pickle of a `--file` or `--percent` run, by its page count),
   the front matter from `debug_front.json` (as main.py prepends it; its footnote keys turned back into ints on
   load, as `front.py` makes them and `webber.rel()` looks them up: JSON made them strings; R2.3), the registry `web_ids.json` read but never
   written (webids mode "read"; the script asserts the file's hash is unchanged at the end). A recording hook on
   `Builder.linkify`/`resolve` (as xref_order.py) keeps, in build order, every circle word: the word, its entry
   id, the rule and target found, and its **sentence**: the entry's paragraph as printed (its items between
   `new_line`s joined; for a footnote, the note's paragraph), bidi.py's marks off (`strip_marks`), the ° off, with
   the circle word's character span in that string kept exactly (R1.6).
2. **The model** on every distinct sentence once (all its circle words together; batches; R1 suggestion), with
   per-token character offsets on the exact string passed in. The model reads at most 512 wordpieces and cuts the
   rest silently (R2.2): a paragraph longer than 400 wordpieces (counted with the tokenizer) is sent as windows of
   at most 400 around its circle words, whole words, each word read in the window where it sits nearest the
   middle. The circle word's span maps to its tokens; where it doesn't map cleanly (a token across the span's
   edge, or no token in the span at all), the word gets **no** model decision and is counted ("unmapped"). Cache: `parser/lab/xref_nlp_cache.json` (gitignored: `parser/lab/`), keyed by the sentence's
   SHA-256, holding only the model's outputs for the circle words' tokens, never the sentence (R1.1); records the
   model revision and transformers version; resumable.
3. **Build B**: the same build, with `loose_keys()` replaced (so the filter applies in all three loose loops: as
   written, +spelling, shortened; R1.4b) by one that takes the model's reading of the word being resolved (taken
   from the same build order as A; asserted: the same count and the same word at each position, R1.2). "exact"
   and "context" stay first and untouched. The decision (R1.4):
   - a. **The first word's prefix, by surface letters** (R1.4a): the letters the model takes off before the stem,
     as they are written (the hidden article of בבית is not a letter: ignored). None → that word's "prefix" forms
     are dropped; letters X → only the forms that take off exactly X stay, and the unprefixed form. Later words of
     a phrase: no model decision (webber takes only the article off them; kept as is).
   - b. **Frozen words** (with ״/׳, `QUOTES`): no model decision (R1.4c).
   - c. **The lemma** (R1.4d, e): run through `normalize()` (final letters, points, quotes) and compared by
     `skeleton()` (ו/י folded), word by word for a maqaf phrase, against each candidate *form* `loose_keys` yields,
     counting only forms that hit `hwmap`: an equal one moves first. A lemma that is `[BLANK]`, empty, or the word
     itself unchanged is no information, counted.
4. **The report**, `parser/lab/xref_nlp_report.html` (gitignored; local, it holds sentences): every changed link,
   with its sentence, the old and new target, the rule each came by, the model's reading; grouped (the prefix
   decided / the lemma decided / now unlinked / now linked); שכלי in דמיון first. Counts by group, unmapped, no
   lemma. `qa/xref_cases.csv`: every case checked in build B, and a case whose entry isn't in the build **fails**
   (R1.3).

## The gate, before the full run (R1.5)

The 26 words of `xref_order.py` whose right reading is known (שכלי → שכל, שרשה → שורש, לבושה → לבוש, כבישה → כיבוש
(not בושה), שמשה → ש+משה, בהויה → ב+הויה, לבנים → ל+בנים, באורה → ב+אורה, ...; the list written into the script
with each expected prefix): the model's prefix reading must be right on at least 23 of 26 (~90%); else stop and
report to the user, nothing more run.

## Privacy (R1.1)

The gitignore is the only guard for these files (text_guard hashes 8-word runs; single words pass it):
`parser/lab/` (the cache, the report) is ignored already; `nlp/.gitignore` added for anything the nlp project
writes (`*.json`, `*.html`, `__pycache__/`); `nlp/.venv` is ignored by uv's own `.venv/.gitignore` (checked with
`git check-ignore`). Committed: only `nlp/pyproject.toml`, `nlp/uv.lock`, the scripts, this plan.

## Then

The user (and through them the Rav, for the doubtful ones) decide from the report. Only then a plan to make it the
build (webber reads the model's decisions when present; the model a build step after the parse; tests: the
xref_cases with the model, a new case for שכלי).

## Out of scope

Changing the site; the unlinked circle references (#25) beyond what the model links; any GPU.
