# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this repo is

Monorepo for **Milon HaRe'aya (מילון הראיה)** — a Hebrew dictionary of Rav Kook's terminology. The single source of truth is a Hebrew DOCX file (`מילון הראיה.docx`, gitignored; small tracked test files: `parser/input_dict/dict_check.docx`, `dict_short.docx`, `rejects.docx`). Everything else is derived from it:

```
DOCX ──parser/src/parse.py──▶ pages structure (pickled to dict_{percent}.pkl, dumped to debug.json)
        ├── --web: webber.py ──▶ parser/webdata/ static files (chunks, search index; gitignored) ──▶ the next-phase site
        │        (docs/next-phase-web-apps.md; the old db_updater.py → remote DB API → frontend/ React → android WebView is dead)
        └── --pdf: texer.py ──▶ tex/content.tex + input_tex/milon.tex ──▶ xelatex ──▶ tex/milon.pdf (print book)
```

Nearly all content is Hebrew/RTL — expect RTL text inside source files (TeX commands like `\ערך` are Hebrew-named), and be careful when editing mixed-direction lines. Development happens on Windows.

## Components & commands

### parser/ — Python 3.8 (pinned <3.9), uv-managed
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
- `parse.py` prepends `C:\Zvika\PycharmProjects\python-docx` to `sys.path` — a patched python-docx checkout (szCs support) that must exist as a sibling project. Footnotes are read via the bundled `src/docx_fork_ludoo/` fork; the two readers' paragraphs/runs are `zip()`ed together and must stay aligned.
- Logging: console shows INFO+, `parser.log` gets full DEBUG (overwritten each run); `PARSER_DEBUG=1` shows DEBUG on console. Per-run traces: `output/debug.txt` (raw run classification) and `output/debug_fix.txt` (after fixups).
- `--web` needs no secrets any more (the old `db_updater.py` upload, which needed `src/secret.py`, is no longer called). Check it with `uv run python qa/web_check.py`.

Key data files in `parser/`:
- `styles.csv` — the DOCX-attributes → semantic-type mapping table (the heart of parsing). Unrecognized attribute combinations are written to `unknown_styles.csv` for triage.
- `sections_info.csv` — per-section config: short name for headers/thumbs, moto/intro flags, end-of-intro marker.
- `tex.golden.short/` and `output.golden.check/` — golden reference outputs. Verify parser/TeX changes by diffing `debug.json` / `debug_fix.txt` / the PDF against these (there is no automated test suite).
- Directories like `tex.20/`, `tex.30/`, `output.30/`, `*.bak` are saved runs at various `--percent` values; `OLD/`, `src/OLD-main.py`, and `TEMP/` are legacy — ignore them.

**Read `parser/CLAUDE.md` before touching `input_tex/milon.tex` or the parse pipeline** — it documents every custom TeX command (`\ערך`, `\הגדרה`, `\מקור`, chapter hierarchy, thumbs, footnotes) and the parse/fix pipeline step by step.

Pipeline internals (files in `parser/src/`): `parse.py` reads runs and maps them to semantic types via `styles_table.py` (CSV lookup is authoritative; the hard-coded heuristics in `styles.py`/`fixers.py` run only when the lookup misses), then `parse.py:analyze_and_fix` corrects types by paragraph context (fake subjects, missing sources, circle cross-references). `texer.py` converts typed items to the Hebrew TeX commands; `db_updater.py` sectionizes pages and uploads `pages`/`sections`/`toc` collections; `footer.py` extracts footnote bodies; `search_index.py` is dead HTML-era code (not imported).

### frontend/ — React 18 + TypeScript + Vite + Mantine
```bash
cd frontend
npm run dev       # dev server (vite --host)
npm run build     # tsc && vite build
npm run lint      # eslint, zero warnings allowed
```
- Vite `base` is `/Milon-HaReaya/` (GitHub Pages). Deployed automatically on push to `master` by `.github/workflows/deploy-frontend.yml`.
- Talks to the DB API via env vars `VITE_DB_API_URL`, `VITE_DB_API_KEY`, `VITE_DB_ENDPOINT_URL` (GitHub secrets in CI; token-auth flow in `src/utils/api.ts`).
- The backend itself is an external service — the `backend/` directory is empty.

### llm/ — Python 3.12, Streamlit chat over OpenAI
```bash
cd llm
uv run streamlit run app.py
```
RTL chat UI querying the dictionary via OpenAI Responses API + file_search vector store. Needs `.env` with `OPENAI_API_KEY`, `MILON_PROMPT_ID`, `MILON_PROMPT_VERSION`, `MILON_VECTOR_STORE_ID`.

### android/ — WebView wrapper app
Thin Android app loading the website with a Hebrew toolbar. See `android/README.md` for gradle commands (`./gradlew assembleDebug`, `assembleRelease`, `publishReleaseApk`) and required signing/keystore files.

## Testing

There is no automated test suite. Verification is manual:
- Parser: `input_dict/dict_check.docx` + `output.golden.check/debug_fix.txt` are the spec (years of bug cases). Every parser change must pass `qa/check_spec.py` (see `parser/CLAUDE.md`).
- Parser/TeX: run with a small `--percent` (or `--file dict_check.docx`), inspect `debug.json`, `parser.log`, and the PDF; compare against the golden dirs.
- Frontend: `npm run lint` is the only check.
