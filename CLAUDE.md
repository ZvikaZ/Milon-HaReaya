# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Monorepo for **Milon HaRe'aya (מילון הראיה)** — a Hebrew dictionary of Rav Kook's terminology. The single source of truth is a Hebrew DOCX file (`מילון הראיה.docx`, gitignored; small tracked test files: `parser/input_dict/dict_check.docx`, `dict_short.docx`, `rejects.docx`). Everything else is derived from it:

```
DOCX ──parser/src/parse.py──▶ pages structure (pickled to dict_{percent}.pkl, dumped to debug.json)
        ├── --web: webber.py ──▶ parser/webdata/ static files (chunks, search index; gitignored) ──▶ site/ (the PWA,
        │        https://milonhareaya.web.app) ──▶ android/ (a Trusted Web Activity of it). docs/status.md is the tracker.
        └── --pdf: texer.py ──▶ tex/content.tex + input_tex/milon.tex ──▶ xelatex ──▶ tex/milon.pdf (print book)
```

Nearly all content is Hebrew/RTL — expect RTL text inside source files (TeX commands like `\ערך` are Hebrew-named), and be careful when editing mixed-direction lines. Development happens on Windows.

## Components & commands

### parser/ — Python 3.12 (pinned <3.13), uv-managed
Run from the `parser/` directory (all paths are CWD-relative):

```bash
cd parser
uv run src/main.py --pdf --percent 30     # PDF from first 30% of the DOCX (fast iteration)
uv run src/main.py --web                  # parse + write static site data to parser/webdata/ (webber.py)
uv run src/main.py --pdf --load dict_30.pkl   # reuse a previous parse, skip DOCX reading
uv run src/main.py --pdf --file dict_check.docx  # parse an alternative DOCX from input_dict/
```

- At least one of `--web`/`--pdf` is required. Each run wipes and recreates `output/` and `tex/`.
- PDF output: `parser/tex/milon.pdf` (xelatex runs twice; first pass is allowed to fail).
- Requires `xelatex` on PATH and installed fonts: Times New Roman, Miriam, Hadassah Friedlaender, Guttman Stam.
- `--file` is resolved relative to `input_dict/`; the default is the full `מילון הראיה.docx`.
- python-docx comes from PyPI (until 26/11/2026: a 2015 patched checkout on `sys.path`, and Python 3.8; `docs/plan-python-upgrade.md`). Word page breaks read as line breaks, as before, through `hyperlinks.unwrap_document()` (see `parser/CLAUDE.md`). Footnotes are read via the bundled `src/docx_fork_ludoo/` fork; the two readers' paragraphs/runs are `zip()`ed together and must stay aligned.
- Logging: console shows INFO+, `parser.log` gets full DEBUG (overwritten each run); `PARSER_DEBUG=1` shows DEBUG on console. Per-run traces: `output/debug.txt` (raw run classification) and `output/debug_fix.txt` (after fixups).
- `--web` writes the site's data (`webber.py`); check it with `uv run python qa/web_check.py`. It needs the stable-ids registry `parser/web_ids.json` (gitignored; keep it).

Key data files in `parser/`:
- `formats.csv` — Word's effective formatting (font, size, bold, centered) → semantic type (the heart of parsing; `src/format_classifier.py`). A format with no row is reported at the end of the parse.
- `sections_info.csv` — per-section config: short name for headers/thumbs, moto/intro flags, end-of-intro marker.
- `tex.golden.short/` and `output.golden.check/` — golden reference outputs. Verify parser/TeX changes by diffing `debug.json` / `debug_fix.txt` / the PDF against these (there is no automated test suite).
- Directories like `tex.20/`, `tex.30/`, `output.30/`, `*.bak` are saved runs at various `--percent` values; `OLD/` and `TEMP/` are legacy — ignore them.

**Read `parser/CLAUDE.md` before touching `input_tex/milon.tex` or the parse pipeline** — it documents every custom TeX command (`\ערך`, `\הגדרה`, `\מקור`, chapter hierarchy, thumbs, footnotes) and the parse/fix pipeline step by step.

Pipeline internals (files in `parser/src/`): `parse.py` reads runs and maps them to semantic types (`format_classifier.py`, see `parser/CLAUDE.md`), then `parse.py:analyze_and_fix` corrects types by paragraph context (fake subjects, missing sources, circle cross-references). `texer.py` converts typed items to the Hebrew TeX commands; `webber.py` writes the site's data; `footer.py` extracts footnote bodies.

### site/ — the website: a static PWA (Vite + Preact + TypeScript), on Firebase Hosting
Data: `parser/webdata` (`uv run --directory parser src/main.py --web`). Design: `docs/next-phase-web-apps.md`; plans `docs/plan-*.md`.
```bash
npm --prefix site run dev                       # dev server
npm --prefix site test                          # unit + screens tests (vitest, happy-dom)
npm --prefix site run e2e                       # browser tests (Playwright) on the local build
npm --prefix site run e2e:preview | e2e:live    # the same against the preview / the main site
uv run --directory nlp python xref_read.py      # after --web: the Hebrew model reads new circle words; then --web --load dict_100.pkl again
uv run --directory parser python qa/check_web.py   # everything: web data, ids, book-text guard, types, tests, build, size, browsers
```
- Deploy: the preview first (`firebase hosting:channel:deploy preview --config site/firebase.json --project milon-hareaya-52a2c`), its browser suite, then `firebase deploy --only hosting --config site/firebase.json --project milon-hareaya-52a2c`.
- The old address (GitHub Pages, `/Milon-HaReaya/`) forwards to the new one: `.github/workflows/deploy-frontend.yml` + `pages-redirect/`. The 2024 React site (`frontend/`, over a MongoDB API) was deleted 19/11/2026.

### llm/ — Python 3.12, Streamlit chat over OpenAI
```bash
cd llm
uv run streamlit run app.py
```
RTL chat UI querying the dictionary via OpenAI Responses API + file_search vector store. Needs `.env` with `OPENAI_API_KEY`, `MILON_PROMPT_ID`, `MILON_PROMPT_VERSION`, `MILON_VECTOR_STORE_ID`.

### android/ — the Play Store app
Being rebuilt (19/11/2026) as a Trusted Web Activity of https://milonhareaya.web.app, replacing the old WebView app (which loaded a 2022 EC2 server). Plan: `docs/plan-android-twa.md`. Same package (`com.haramaty.zvika.milon`) and signing key; secrets in `android/key/` and `android/keystore.properties` (gitignored).

## Testing

There is no automated test suite. Verification is manual:
- Parser: `input_dict/dict_check.docx` + `output.golden.check/debug_fix.txt` are the spec (years of bug cases). Every parser change must pass `qa/check_spec.py` (see `parser/CLAUDE.md`).
- Parser/TeX: run with a small `--percent` (or `--file dict_check.docx`), inspect `debug.json`, `parser.log`, and the PDF; compare against the golden dirs.
- Site: `qa/check_web.py` (above): unit, screens and browser tests.
