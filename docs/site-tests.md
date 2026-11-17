# The web book's test suite: plan

Status: a plan, approved by the reviewer agent in round 3 (17/11/2026). The user does not read it: a reviewer agent approves it.
Already built:
- the parser's `qa/web_check.py`, with circle reference cases;
- the code fixes the review found (listed under each layer as "fixed").

The site (`site/`) has three parts that can break apart from each other:
- **The data:** `parser/webdata/`, written by `webber.py`.
- **The engine:** loading, search, routes, stored state, the reader and the service worker, in TypeScript and JS.
- **The screens.**

Five layers test them. One runner runs everything.

## Principles

- **Pass/fail, like the parser's `qa/`.** Every check exits 1 on a finding. The runner prints one PASS/FAIL/SKIP line per step.
- **Two books:**
  - *The spec book:* `input_dict/dict_check.docx`, public in git already. Its `webdata` is built and committed as a test fixture (see "Data for the tests"). These tests run anywhere.
  - *The full book:* `parser/webdata`. These tests run only where it exists and print SKIP, not PASS, elsewhere. Nothing derived from the full book is committed.
- **Python and TypeScript must agree** on normalization: a pinned contract (layer 2).
- **Deterministic first.** Budgets count bytes, requests, DOM nodes and long tasks. Milliseconds are printed, never a failure.
- **Tests guard behaviour, not the current layout.** No assertion on where entry X lands. Screenshots are a one-off review script, not a test.
- **One place per behaviour.** Logic is tested in layers 2-3 (Node, seconds). Layer 4 (a real browser) covers only what needs one: scrolling and layout, history, the service worker, the keyboard.

## Data for the tests

| What | Where | In git | Made by |
|---|---|---|---|
| Spec book `webdata` | `site/test/fixtures/spec-webdata/` | yes (built from the public `dict_check.docx`) | `uv run python qa/web_fixtures.py` (in `parser/`) |
| Normalization contract | `site/test/fixtures/normalize.json` | yes (crafted strings only, no book text) | the same script |
| Spec book head parity | `site/test/fixtures/spec-heads.json` | yes | the same script |
| Full book head parity | `site/test/local/full-heads.json` | no (`site/test/local/` is gitignored) | `qa/web_fixtures.py --full` |
| Spec book query table | `site/test/queries.spec.json` | yes: only words of the spec book, written by hand | by hand |
| Full book queries | generated at test time from `parser/webdata`, seeded | no | the test itself |
| Full book hand-picked queries | `site/test/local/queries.full.json` | no | the user / the Rav's people, when they have some |

How `qa/web_fixtures.py` works:
- It parses `dict_check.docx` by calling `parse()` and `webber.build()` directly, with the output directed to a temporary folder. It never runs `main.py`, which wipes `tex/` and `output/`, and it never writes `dict_100.pkl`.
- It then copies the result into the fixture folder.
- The tests' stub `fetch` reads only from the fixture folder or `parser/webdata`, never from `site/public/data` (the dev copy, gitignored). A test asserts it.

**A guard on book text** (local, in the runner: `qa/text_guard.py`). It reads the full book's text from `debug.json` and normalizes it: no vowel points, no punctuation, single spaces. It then hashes every 8-word run into a Python set of ints (about a million, built in seconds).

It checks every git-tracked file (`git ls-files`) in this order:
1. **Allowed:** the files that hold samples of the book on purpose, already public. The literal list:
   - `parser/input_dict/dict_check.docx`, `dict_short.docx`, `rejects.docx`;
   - everything under `parser/output.golden.check/` and `parser/tex.golden.short/`;
   - everything under `site/test/fixtures/` (built from `dict_check.docx` only).

   The list lives in the script. Adding to it is a decision for the user, never a way to make the guard pass.
2. **Binary files:** `.docx`, `.pdf`, `.pkl`, `.zip` and images fail if they are not on the allowed list. Their text can't be read as plain runs, and book text has no business in a new one.
3. **Text files:** each is read as UTF-8 (files that don't decode are skipped and listed), normalized the same way, and every 8-word run is looked up in the set. A hit fails, with the file and the run.

`docs/` is scanned like any other text: a quoted entry in a plan is fine under 8 words.

## Layer 1: the data contract (Python, `parser/qa/web_check.py`)

**Already checked** (do not rebuild):
- the text of every entry and footnote against `debug.json`, and the headings;
- ids unique and equal to `entries.json`;
- every `data-fn` has its template in the same chunk; every `data-to` is an entry id;
- `toc.json`'s chunks are the chunk files in order, and its counts equal the index;
- the front matter;
- `heads.json` sorted by Python's `(key, flag, idx)` and pointing at real entries;
- shard terms sorted, postings in range;
- snippet count, and the snippet file = `idx // 25`;
- **circle reference cases** (`qa/xref_cases.csv`): references that must link to a given entry, or to none. Built 17/11/2026. It holds:
  - the user's case: הרשעה־העולמית° in אליליות → רשעה;
  - wrong links met while writing the rules, which must not come back (כנס"י, מצות → מצה).

**Additions:**
- Each shard's file name is `hex2` of each of its terms, without the leading `~`.
- `toc.json`:
  - `e0` is continuous: each chunk's `e0` = the previous `e0` + `count`;
  - `built` is present;
  - no section has zero chunks;
  - each `entries.json` section index is in range.
- **Budgets** (raw bytes, from today's sizes + 20%): `entries.json`, `heads.json`, the largest shard and the largest snippet file. Each chunk is ≤ webber's `LIMIT` (60,000 bytes) unless it holds a single entry. webber splits only at entry boundaries, so one giant entry may exceed `LIMIT`; such chunks are listed.
- **Circle references:**
  - The unlinked count may not grow. `qa/xref_unlinked.txt` holds the ceiling, 1,438 of 17,933 on 17/11. More fails; fewer passes and prints "lower the ceiling in qa/xref_unlinked.txt from OLD to NEW", a one-line edit.
  - The goal is 0 (the user, 17/11). Each unlinked circle is our bug (a missing rule) or an error in the DOCX, which goes to the Rav in a list.
  - Later, when one circle may link to several entries (`data-to` with several ids, all shown in the preview), the check accepts every id.
  - `report.txt` lists every loose link by rule, which stays an eye review;
  - the cases table grows with every wrong or missing link the user reports.

## Layer 2: the engine (Vitest in Node, happy-dom, seconds)

`npm --prefix site test`.

**Normalization parity** (`normalize.json`):
- *Inputs:* about 60 crafted strings, by category:
  - vowel points U+05B0-05BD, U+05BF, U+05C1-05C2, U+05C7;
  - cantillation U+0591-05AF;
  - the space-like marks U+05BE (maqaf), U+05C0, U+05C3, U+05C6;
  - geresh and gershayim U+05F3/05F4, ASCII `"` and `'`, U+2018/2019/201C/201D;
  - the bidi marks U+2066-2069 and U+200E/200F;
  - final letters;
  - Latin, with capitals;
  - digits;
  - Yiddish ligatures U+05F0-05F2 and presentation forms U+FB1D-FB4F;
  - mixed strings.
- *Outputs per input:* `normalize`, and per token `variants`, `skeleton` and `hex2`. Also `idnorm` for strings with `/`, `#`, `~`, a quote mark and a maqaf.
- *Test:* the TypeScript gives exactly the Python output. `idnorm` and `hex2` move to a shared module the site uses for links.

**Index parity**, on the spec book, and on the full book when present:
- For a flag-0 row of `heads.json`, `key` = TS `normalize(head text)` joined with spaces. The head text comes from `spec-heads.json` / `full-heads.json`: webber's `e["head"]`, which is not in the site's data.
- For a flag-1 row, `key` is one of TS `variants(first token)` + the other tokens.
- TS `lower()` (binary search) finds every key of the real `heads.json`. This tests JS `<` against Python's sort.
- "Fixed point" means this:
  - for every shard term `t` without `~`, `normalize(t)` equals `[t]`;
  - for every `~t`, `normalize(t)` equals `[t]`, and `t` has no ו or י.
- `stop.json` ⊆ webber's `STOP_CANDIDATES` (copied into the fixture) and has at most `STOP_COUNT` words.

**Search behaviour.** Run on the spec book's table and on the generated full-book table (300 seeded headwords, seed printed). Each must hold:
- The exact headword comes first.
- A prefix while typing (3+ letters) suggests the headword.
- Prefix letters (ו, ה, ב, ל, מ, ש, כ and the two-letter ones) find the bare word.
- ו/י spellings meet, both ways: suggestions and text (חוכמה ↔ חכמה).
- Two words: an entry must hold both; a stop word is ignored.
- A word only in a footnote or a source is found, below the body. The front matter ranks below the dictionary.
- Nonsense, a single letter, and punctuation give nothing and don't throw.
- A short prefix (אה): the walk stops at `MAXKEYS` (400 terms) and 300 headword rows, and still gives results.
- Suggestions group the same headword in one section with a count.
- The highlighter marks exactly the matched words.

**Search cost, deterministic.** For each query: the number of shard files and bytes fetched. A budget (e.g. at most 4 shards for a two-word query) fails it; the time is printed only.

**Failures** (fixed 17/11):
- A shard fetch that fails, then succeeds: the second search has results. The same for `heads.json`, `stop.json` and snippets.
- Two letters with no shard (not in `manifest.json`) are not fetched.
- `dataFetch` adds `?v=<built>` to every file but `toc.json` and throws on a non-OK status.
- A failed chunk is fetched again on the next call.

**Routes:**
- `parse()` and `entryHash()` round-trip ids with `/`, `~2`, `#n`, quote marks, maqaf and spaces;
- an unknown hash goes home.

**Stored state** (`state.ts`), in happy-dom with history and `localStorage`:
- Tabs:
  - at most 6; with the active tab the oldest, the oldest *other* tab goes;
  - closing the active tab moves to its neighbour, the one after it, or before it if it was last (fixed);
  - closing the only tab leaves a fresh one;
  - keys are unique even within one millisecond (fixed).
- Saved toggles. History removes duplicates and keeps 200; searches keep 50.
- A stored value of the wrong shape (an older version) does not crash: it falls back to the default. A `localStorage` that throws is survived.
- **Sheets and history:**
  - opening sheet B while A is open adds no second history step;
  - `closeSheet` then `popstate` does not navigate away;
  - a double Escape closes one sheet and leaves the page;
  - `navigate()` from inside a sheet replaces the sheet's step, so one Back then leaves the new place;
  - a `popstate` that arrives after `navigate()` does not reopen anything.
- **Settings:**
  - each choice sets its CSS variable or `data-theme`;
  - `system` follows a `prefers-color-scheme` change;
  - the `theme-color` meta follows the theme.

**The reader's logic** (`reader.ts`), with a fake `IntersectionObserver`, a stub `fetch` with deferred promises, and stubbed `getBoundingClientRect` and `elementFromPoint` (happy-dom has no layout). Scenarios:
- Scrolling down past KEEP (5) chunks:
  - `next()` appends and drops from the start, once per chunk over 5;
  - the anchor entry's offset is restored after each drop (`keepAnchor`);
  - `lo`/`hi` match the chunks in the page.
- The same upward: `prev()` prepends, then drops from the end.
- `open()` while a `next()` is pending (fixed). When it resolves late, it does nothing, and loading continues (the busy flags are not stuck).
- `open()` to an entry inside the loaded window does not re-render. Outside it replaces the window.
- A chunk fetch that rejects in `next()`/`prev()`:
  - a retry is scheduled (fake timers, 3 s) and loading continues (fixed);
  - when the *first* chunk fails, the reader shows the offline line;
  - the `online` event reopens the same place (fixed).
- `atTop()` over a sheet or the header (`elementFromPoint` returns no article) falls back without throwing.
- The place event reports `frac` = entry index / total, and the right section and letter.

**The service worker** (`public/sw.js`), loaded into a Node `vm` context with fake `self`, `caches`, `fetch`, `Request` and `URL`:
- `install` caches the shell. Code change: `install` must not fail as a whole when one shell file is missing; it caches what it can (`addAll` → separate `put`s).
- Navigation answers with the cached `/` when offline. Only hash routes exist, so any path gets `/`; tested.
- `toc.json` is network-first. Offline, it serves the cached copy whatever its query string.
- `/data/*?v=A` is cache-first.
- A request with `?v=B` deletes every `v=A` entry and keeps `toc.json`.
- After a restart of the worker (a new context, empty `stamp`), the first `?v=B` request still prunes the `v=A` entries.
- **Old assets.** Today `SHELL` keeps every hashed `/assets/*` file of every build. Code change: after a navigation fetched from the network, delete the `/assets/*` entries its HTML does not reference.

## Layer 3: the screens as components (Vitest, happy-dom)

Logic that needs rendering only:
- **Search screen.** A stub `fetch` with deferred promises (the test resolves them in any order):
  - a slow old result never replaces a newer one;
  - typing searches once after the pause;
  - Enter opens the first result; Escape clears;
  - the empty box shows the recent searches and clears them;
  - the no-results text;
  - the address follows the query without history steps;
  - the header box (wide) and the page box (phone) drive the same query.
- **Sheets:**
  - a reference preview shows the entry without its headword, cut to 3 paragraphs, with "ועוד N ערכים";
  - the note sheet; the entry menu (save/unsave, copy with link);
  - Escape closes.
- **Home, Saved, History:** they render from the stores, including the empty texts and the open tabs list.
- **The table of contents** (home; built 17/11 with direction A): the book's opening is one row, "הקדמות", that opens to its parts; a section with letters opens to letter tiles, one without opens at once; "התחל לקרוא" and the reader with no place start at the dictionary, after the opening. The spec book has no front matter, so the test marks its first section as front.
- **The tab strip:** + opens a tab; × closes; the active tab is marked.

## Layer 4: real browsers (Playwright: Chromium and WebKit, minutes)

`npm --prefix site run e2e`. It runs on a production build of the spec book's data, so the service worker is real. A second job runs on the full book when `parser/webdata` exists.

**Built so far (17/11, `site/playwright.config.ts`, `site/e2e/`):** the installed Chrome (`channel: 'chrome'`, no browser download), a phone (390×844, touch) and a wide screen (1366×860), each on the spec build (port 4183) and the full book's (4184; `*.full.spec.ts`). Each server builds its book and then serves it (Playwright starts the servers before a global setup would run). `qa/check_web.py` runs it. The cases: search as you type, letter by letter (the headwords follow at once, older hits are marked, the box keeps its focus and value); the first visit at the dictionary's title, also when the text above grows (a late font); a new text size keeps the entry at the top; a section chosen again goes back to its start; the mouse wheel over the contents column (and at its end) scrolls it, not the text. WebKit, the throttled weak phone and the cases below come next.

**How the builds are made** (built 17/11):
- `site/vite.config.ts` reads `MILON_DATA`, the data folder relative to `site/`; the default is `../parser/webdata`. A build copies it into `<outDir>/data`, whatever `--outDir` is.
- So `vite preview --outDir dist-a` serves build A's own data. The dev server's `/data` middleware serves the same `MILON_DATA` folder.
- `dist-*/`, `test/local/`, `test-results/` and `playwright-report/` are gitignored.
- No `cd` or `&&`. Playwright's `globalSetup` runs each build with `child_process.spawnSync(npx, ['vite', 'build', '--outDir', 'dist-a'], { cwd: siteDir, env: { ...process.env, MILON_DATA: 'test/fixtures/spec-webdata' } })`.
- The full-book job uses the default folder and `dist-full`.
- The preview is started the same way (`spawn`, with `cwd` and `--port 4173 --strictPort`) by a fixture that the service worker test can stop and restart with `dist-b`. The other tests use Playwright's `webServer` with `cwd: siteDir`.

**Devices:**
- Chromium as a weak Android phone: a 360×640 screen, 4× CPU slowdown, Slow 4G. That approximates a 2017-2018 mid-range phone; the site's build target is Chrome 61 / Safari 12.
- WebKit as an iPhone: 390×844, touch, without throttling. CPU slowdown and network conditions come through CDP, which is Chromium-only.
- In WebKit, offline with a service worker is less reliable (on Windows above all). The offline step runs in Chromium; WebKit runs it as allowed-to-fail and reports the result. If it passes in the first real runs, it becomes a hard failure.
- Every build is checked for book files that must not ship: no `report.txt` (webber's report quotes the book's text and is filtered out by `vite.config.ts`).

Playwright downloads its browsers once, about 300 MB.

**Reading** (needs layout):
- Opening `#/e/<id>`: the entry is at the top under the bars, highlighted; the header shows its section and letter.
- Scrolling down 30 screens and up 30, the page never holds more than 5 chunks, and the entry at the top never jumps (±2 px) when a chunk is added above or dropped.
- Slow chunks: a route delays each chunk 2 s, then fast scrolling up and down: no blank screen that stays, no stuck loading.
- A 404 chunk (route): the retry, then the next chunk loads when the route heals.
- Reload keeps the place.
- The bars stay in sight while reading (direction A; B hid them).
- The first visit's "התחל לקרוא" opens at the dictionary's title, also when the web font arrives late (a route delays it 1 s): the reader keeps its place when the text's height changes (a ResizeObserver; until 17/11 the end of the book's opening showed above the title). Changing the text size in the settings keeps the entry at the top.

**History, for real:**
- Follow a reference from inside its preview ("פתח כאן"), then press Back once: you are at the first entry, with no sheet open.
- Open a preview, Back closes it; Back again leaves.
- On the full book: in אליליות, tap הרשעה־העולמית° and get the preview of רשעה (the user's case, end to end).

**Search:**
- typing on the phone: the box is at the top and stays in view while the results scroll; the tab bar hides while typing;
- on the wide screen, the header box: a single box, not two (the user's report, 17/11).

**Service worker, two builds:**
1. Build A and build B are the same data with a different `built` stamp in `toc.json` (the test copies the fixture and edits the stamp). They go to `dist-a/` and `dist-b/`.
2. Preview serves A; read some chunks.
3. Restart the preview on the same port with B; reload.
4. Assert: the cache holds only `v=B` data, plus `toc.json`; old `/assets/*` are gone; the page shows B.
5. Offline (`context.setOffline`): reload; what was read is readable; an unread chunk shows the offline line; back online, it loads.

**Layout:**
- no horizontal scroll at 320, 360, 768 and 1280 px;
- right to left;
- the tab strip, the contents column beside the text and floating previews only at 960 px and up; the letter rail and the tab bar only below.

**Budgets** (deterministic, fail):
- the cold load's bytes and request count on the phone profile;
- JS ≤ 100 KB gzip and CSS ≤ 20 KB gzip (also checked alone from `dist/`, in a second);
- DOM nodes after the 30-screen scroll;
- long tasks over 200 ms during the scroll (Performance API), at most N.

The time to first text is printed, as the median of 3 runs.

**Deferred** (not part of passing): an axe-core scan of each screen, and a keyboard-only walk.

## Layer 5: real devices (by hand, `site/test/devices.md`)

Before each release, on a Firebase preview channel. Each line is a step with its expected result.

**Android app (WebView), after its update:**
- open a reference preview, press the phone's Back: the preview closes, the app stays;
- Back again: the previous place;
- the search keyboard leaves the box visible;
- leave the app, reopen: same place;
- airplane mode: a chunk read before opens, an unread one shows the offline line;
- dark mode of the phone with the theme on automatic.

In this list, the WebView needs: service workers enabled (default), `onBackPressed` → `webView.goBack()` when it can, DOM storage on. That is the Android update's checklist too.

**iPhone, Safari, then installed (PWA):**
- Add to Home Screen; it opens standalone, without Safari's bars;
- the safe areas (notch, home bar) don't cover the header, tab bar or search box;
- the keyboard and the bottom search box;
- reopening from the home screen keeps the place;
- offline after reading.

Playwright's WebKit does not run the installed mode, so these are by hand only.

**An old Android phone in Chrome, and a desktop browser:** the reading and search steps.

## The runner

`uv run --directory parser python qa/check_web.py`. It is Python, like `qa/check_all.py`. Each step is a separate process with its own working directory, so there is no `cd` or `&&`. One PASS/FAIL/SKIP line per step; the full output goes to `output/check_web.log`. The steps:
1. `qa/web_check.py`
2. the book-text guard
3. `npm --prefix ../site exec -- tsc --noEmit -p ../site`
4. `npm --prefix ../site test`
5. the size budget on `site/dist`
6. `npm --prefix ../site run e2e` (`--no-e2e` skips it)

`check_all.py --web` will call it, so the PDF and the web are checked by one command when both changed.

Before a deploy, it must pass on the full book.

CI is a later step. Layers 2-4 can run on GitHub from the committed fixtures (layer 4 builds with `MILON_DATA`). Layer 1 and remaking the fixtures need the parser (Python 3.8 and the patched python-docx).

## Tool versions

- **Vite:** at a patched version, done 17/11.
- **Vitest and happy-dom:** at least Vitest 4.1.12 and happy-dom 21. npm failed to install them ("Cannot read properties of null (reading 'edgesOut')"); reinstall from a clean `node_modules`.
- `npm audit` must report nothing.
- After any Vite upgrade: build, then layer 4.

## Order of work

1. Install Vitest and happy-dom; `qa/web_fixtures.py`, then the spec fixtures; layer 2's parity and the stub fetch. Done.
2. The rest of layer 2, with the reader and the service worker tests and their two code changes (install, old assets). Done.
3. Layer 1's additions and the book-text guard; `qa/check_web.py`. Done.
4. Layer 3: done 17/11, `site/test/screens.test.ts` (26 tests). The screens render whole (`App`) with the reader stubbed, and `searchText` counted and gated by `vi.mock`. It found that `useStore` lost a store change made between a component's render and its subscription: a sheet opened as the screen appeared never showed (fixed in `store.ts`).
5. Layer 4. Playwright's download is a default the user may override.
6. `devices.md`.

## Defaults chosen (the user may override them)

1. Playwright, with its browsers (about 300 MB, once).
2. The full book's query table is generated (300 seeded headwords). Hand-picked queries go to `site/test/local/queries.full.json`.
3. CI stays local for now.
