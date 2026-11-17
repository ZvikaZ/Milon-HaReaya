# The web book's test suite: plan

Status: a plan for review (17/11/2026). Nothing in it is built yet, apart from the parser's `qa/web_check.py`.

The site (`site/`) has three parts that can break apart from each other:
- **The data:** `parser/webdata/`, written by `webber.py`.
- **The engine:** loading, search, routes and stored state, in TypeScript.
- **The screens:** the reader, the sheets, search, the tabs.

Each gets its own layer of tests below, and one command runs them all.

## Principles

- **Pass/fail, like the parser's `qa/`.** Every check exits 1 on a finding. One command runs everything and prints one PASS/FAIL line per part.
- **The public repo holds no book text.** Tests run on two books:
  - *The spec book:* `input_dict/dict_check.docx`, already in git, built to `webdata` by `webber`. These run anywhere, CI included.
  - *The full book:* `parser/webdata` of the real DOCX. These run only where it exists and are skipped elsewhere. They print "skipped", not "passed".
- **Python and TypeScript must agree.**
  - The site normalizes a query the way `webber.py` normalized the book, in two languages.
  - Any drift silently loses search results, so a contract test pins it (layer 1).
- **The rules the user set are tests too:**
  - fast on weak devices;
  - no book text in git;
  - back closes a sheet before it leaves the page;
  - no page numbers;
  - the anti-generic look is reviewed by eye, not tested.
- **Tests guard behaviour, not the current layout.** No assertion on "entry X is at pixel Y". Screenshots are for eye review, not pixel diffs: fonts render differently from machine to machine.

## Layer 1: the data contract (Python, `parser/qa/`)

`qa/web_check.py` already checks `webdata` against `debug.json`:
- no text lost;
- footnotes, links, ids, chunks;
- the front matter.

Additions:

| Check | What fails it |
|---|---|
| Markup contract | An `article.e` without a unique `id`.<br>A `sup.fn`/`fnr` whose `data-fn` has no `template#fn-…` in the same chunk.<br>An `a.x` whose `data-to` is not an entry id. |
| Index contract | `heads.json` not sorted the way the site's binary search expects (by UTF-16 code unit = Python code point order for Hebrew).<br>A shard whose keys aren't sorted, or that holds a term whose `hex2` isn't its file name.<br>An `entries.json` row whose chunk/section doesn't exist.<br>A snippet file with the wrong count. |
| `toc.json` contract | Chunks out of book order.<br>`e0` + `count` not continuous.<br>A section with no chunk.<br>No `built` stamp. |
| Sizes (weak devices) | A chunk over the limit (60 KB).<br>`entries.json` or `heads.json` over a budget (set from today's sizes + 20%).<br>A shard over a budget. |
| Fixtures for layer 2 | `qa/web_fixtures.py` writes `site/test/fixtures/normalize.json`: crafted strings (vowel points, cantillation, maqaf, geresh/gershayim, ASCII quotes, final letters, Latin, digits, the bidi marks, Yiddish ligatures) with `normalize`, `variants`, `skeleton`, `hex2` and `idnorm` of each. No book text; committed. |

## Layer 2: the engine (Vitest, Node + happy-dom, seconds)

`npm --prefix site test`. The book's files are read from disk by a stub `fetch`, so no server is needed.

**Normalization parity:**
- Committed fixture: every string gives exactly the Python output.
- Full book (when present): every `heads.json` key is reproduced from its entry's headword by the TypeScript `normalize`.
- Every term in every shard is a fixed point: normalizing a term gives the term itself.

**Search, on the spec book and the full book.** A table of queries with their expected results (`site/test/queries.json` for the spec book; the full book's table stays local, out of git):
- The exact headword comes first (אהבה → an entry whose headword is אהבה).
- A prefix while typing (אהב) suggests אהבה.
- A word with prefix letters (והאהבה, בהשגחה) finds the bare word's entries.
- ו/י spellings meet: חוכמה and חכמה, תיקון and תקון find the same entries, in both directions.
- Two words: an entry must hold both; a stop word in the query is ignored.
- A word found only in a footnote or only in a source is found, ranked below the body.
- The front matter ranks below the dictionary for the same word.
- Nonsense, a single letter, and a query of only punctuation give nothing, and nothing throws.
- Suggestions group the same headword in one section ("4 ערכים").
- The highlighter marks the words that matched and nothing else.

**Speed budget.** Each query of the table runs under a fixed time in Node, measured after the first load. This is a proxy: the real check is layer 4 on a throttled CPU.

**Routes:**
- `parse()` and `entryHash()` round-trip ids with `/`, `~2`, `#n`, quote marks, maqaf and spaces.
- An unknown hash goes home.

**Stored state:**
- tabs: at most 6; closing the active tab moves to a neighbour; closing the last one leaves a fresh tab;
- saved toggles; history removes duplicates and keeps 200; searches keep 50;
- everything survives a `localStorage` that throws (private mode).

**Data loading:**
- `?v=<built>` on every file but `toc.json`;
- a failed chunk is fetched again on the next try (a phone that lost its signal);
- `byNum`, `pos` and `totalEntries` are computed from the toc.

## Layer 3: the screens, as components (Vitest + happy-dom)

**Search screen:**
- Typing runs one search after the pause, and a slow old result never replaces a newer one.
- Enter opens the first result; Escape clears.
- With an empty box: the recent searches, and clearing them.
- The no-results text.
- The address follows the query without adding history steps.

**Sheets:**
- a reference preview shows the entry without its headword, cut to 3 paragraphs, with "ועוד N ערכים";
- the note sheet; the entry menu (save/unsave, copy with the link);
- Escape closes a sheet.

**Home, Saved, History:** they render from the stores, including the empty texts.

**Settings:** each choice sets its CSS variable or `data-theme` on `<html>`.

## Layer 4: the reader in real browsers (Playwright, minutes)

`npm --prefix site run e2e`. It runs on the production build (`vite build` + `vite preview`), so the service worker is real. It runs in Chromium as a weak Android phone (Moto G4 screen, 4× CPU slowdown, Slow 4G) and in WebKit as an iPhone. Playwright downloads its own browsers once, about 300 MB, into its cache.

**Reading:**
- Opening `#/e/<id>`: the entry is at the top under the header, highlighted. The header shows its section and letter, and the address stays on it.
- Scrolling down 30 screens:
  - the next chunks load before the reader reaches the end;
  - the page never holds more than 5 chunks;
  - the entry at the top never jumps (±2 px) when a chunk is added above or dropped.
- The same scrolling up, into the previous chunk and the previous section.
- The place is kept: reload, and it opens where the reader stopped. The same in another tab of the app.
- The bars hide while scrolling down, come back on scrolling up or a tap, and stay while text is selected.

**References and notes:**
- A cross-reference opens its preview:
  - "פתח כאן" goes to the entry;
  - Back from the preview closes it and stays on the page;
  - Back again leaves.
- A footnote mark opens its note, and so does a repeated mark (`fnr`).

**Tabs:**
- A new tab from a preview, switching tabs, closing one.
- Each tab keeps its place.

**Search end to end:**
- typing shows results while typing;
- a tap opens the entry;
- the phone's keyboard does not hide the search box.

**Offline:**
- After reading a few chunks: offline, reload. The app opens, what was read is readable, and an unread chunk shows a plain "no connection" message, not a blank page.
- A new build's stamp drops the old build's files.

**Layout:**
- no horizontal scroll at 320, 360, 768 and 1280 px;
- right to left everywhere;
- the letter rail and floating previews only on wide screens.

**Budgets:**
- JS ≤ 100 KB gzip; CSS ≤ 20 KB gzip;
- on the slowed phone, the first text appears within a set time on a cold load;
- a long scroll keeps the page under a set number of DOM nodes;
- the build-size check also runs on its own, in a second.

**Accessibility:** an axe-core scan of each screen (home, reader, preview, search, settings), with no serious findings. Every control can be reached by keyboard and has a Hebrew label.

**Eye-review screenshots:** each screen, phone and desktop, light and night, saved to a folder to look through after a change. Not compared by pixels.

## Layer 5: real devices (a checklist, by hand)

`site/test/devices.md`: what to do on each device, ticked before a release:
- an old Android phone in Chrome;
- the Android app (WebView) after its update;
- an iPhone in Safari, installed as an app (PWA);
- a desktop browser.

Each release is checked first on a Firebase preview channel, with a link that expires.

## Running it

| Command | What | Time |
|---|---|---|
| `uv run python qa/web_check.py` (in `parser/`) | layer 1 | seconds |
| `npm --prefix site test` | layers 2-3 | seconds |
| `npm --prefix site run e2e` | layer 4 | a few minutes |
| `npm --prefix site run check` | tsc, all of the above, the size budget; one PASS/FAIL line each | a few minutes |

Before any deploy, `check` must pass on the full book.

**CI (GitHub Actions):** a later step, and only partly possible.
- The spec book's `webdata` needs the parser, which needs Python 3.8 and the patched python-docx checkout. So CI would use a small spec `webdata` built locally and committed. That's acceptable only because `dict_check.docx` is already public.
- Until then, the checks run locally.

## Before writing tests: tool versions

The versions installed today have published advisories. All are development tools: nothing ships to readers, but the dev server is open to the local network (`--host`). Upgrade before building on them:
- Vite to ≥ 6.4.4 (or 7);
- Vitest to ≥ 4.1.11;
- happy-dom to ≥ 21.

Then `npm audit` must report nothing.

## Order of work

1. Upgrade the tools, add `npm test`, the fixtures script and layer 2's normalization parity. That is the riskiest drift.
2. The query table and the rest of layer 2.
3. The layer 1 additions in `web_check.py`.
4. Layer 3.
5. Layer 4, after the user approves the Playwright download.
6. The device checklist and the `check` command.

## Defaults chosen (the user may override them)

1. **Playwright, with its browsers (about 300 MB, once).**
   - It is the only way to test WebKit (the iPhone), CPU throttling and offline in one script.
   - The fallback, the wmux browser panel, has Chromium only, with no throttling.
2. **The full book's query table is generated, not hand-written.**
   - For a fixed random sample of headwords (seeded), the entry must come first for its own headword.
   - The words of each sampled entry's first sentence must find that entry.
   - Hand-picked queries from the user or the Rav's people can be added to the table later.
3. **CI stays local for now.** `check` runs on the developer's machine before every deploy. The GitHub workflow is a later step (see Running it).
