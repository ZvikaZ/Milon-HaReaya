# Next phase: website, Android, iPhone

*Status: design draft, 2026-11-17. Nothing here is implemented yet.*

## 1. Where we are

| Piece | Where | State (checked 2026-11-17) |
|---|---|---|
| React site (`frontend/`) | `https://zvikaz.github.io/Milon-HaReaya/` | The shell loads, but all data calls fail. The MongoDB Atlas login returns `410 "Atlas App Services and Device Sync have reached EOL"`. No TOC, pages or search. |
| Backend | MongoDB Atlas App Services functions (`backend/` is empty) | Dead. The functions were never saved in git. |
| Old site + Solr | `http://18.159.236.82/milon/` (AWS EC2, Apache 2.4, Solr via CGI) | Alive, with **December 2022 content**. HTTP only: port 443 accepts the connection but the TLS handshake fails. It is a paid instance plus a paid fixed IP. |
| Android app | Google Play, `com.haramaty.zvika.milon` v2.1 (401) | A WebView that loads the 2022 EC2 site over plain HTTP (`usesCleartextTraffic`). `targetSdk 34`, below Play's current minimum for updates. |
| iPhone | none | none |

Eras, from git history:

- **2016:** DOCX → HTML pages, wrapped with PhoneGap and published on Play.
- **2021:** Cordova + an Electron desktop app, with elasticlunr search in the browser. Everything ran offline, but search was slow on old devices.
- **Dec 2022:** the content moved to the EC2 server (static HTML + Solr), and the app became a thin client of it.
- **2024:** a React + Mantine SPA on GitHub Pages over MongoDB Atlas. It was never finished: the TODOs say mobile layout, PWA, lighthouse.
- **2025:** Cordova was tried again and abandoned, then replaced by a native WebView wrapper pointed at the 2022 server.
- **Sep 2025:** MongoDB EOL. The new site lost its data.

**Lesson:** each era added a runtime dependency, and each of them died or froze. The data changes only when the DOCX changes, so the new design keeps runtime dependencies to a minimum.

## 2. Requirements (the user's, 2026-11-17)

- **The app is both a book and a dictionary.** It is a Jewish text to be *read* continuously, a few pages in a row like a sefer, and also a reference to look things up in.
- **Fast on old and weak devices.** Don't demand much of the device. Search speed is the known risk.
- **HTTPS.** No domain purchase unless it is really necessary.
- **Android:** keep the Play app. **iPhone: a PWA only,** with no App Store.
- **Offline:** nice to have, not required.
- **A fresh, light, modern UI.** It does not follow the book's typography, and the current UI/UX is thrown away.
- **SEO:** not required, but welcome if it comes easily.
- **A free server search is acceptable** if static search proves too slow.

## 3. Architecture

```
DOCX ─ parser ─┬─ texer.py  ─▶ print PDF        (unchanged)
               └─ webber.py ─▶ site/data/...    (new; replaces db_updater.py)
                                 ├─ chunks/<section>/<letter>.html   pre-rendered entry HTML fragments
                                 ├─ toc.json                          sections → letters → headwords (ids)
                                 ├─ heads.json                        headword search index (normalized)
                                 └─ search/<shard>.json               full-text inverted index, sharded
frontend (new) ─ vite build ─▶ site/ (app shell)  ─▶ static host (HTTPS)
android WebView ─▶ the same HTTPS site            iPhone ─▶ PWA (Add to Home Screen)
```

### 3.1 No backend
`--web` writes static files instead of uploading. The data has no keys and no secrets, so it cannot expire.

### 3.2 The parser renders the HTML
A new `webber.py`, a sibling of `texer.py`, turns typed items into **HTML fragments**: one fragment per letter of each section, split further if it gets large.

Why render in Python rather than in the browser:
- **Weak devices:** the phone inserts ready HTML and never builds the DOM from JSON in JavaScript. This is the cheapest path there is.
- **SEO almost for free:** the same fragment, wrapped in a page template, is a standalone page that search engines can read.
- **One home for all type-to-markup knowledge.** It lives in the parser, as it already does for the TeX output.

Markup is semantic, and all behaviour comes from `data-*` attributes, which the app handles through a few page-wide click handlers:

```html
<article class="entry" id="e-<id>" data-head="אהבה">
  <h3 class="head">אהבה</h3>
  <p class="def">… <a class="xref" data-to="<id>">יראה</a> … <sup class="fn" data-fn="12">12</sup></p>
  <span class="src" data-book="אורות">אורות קכ</span> …
</article>
```

Footnote bodies go in the same chunk, in a hidden `<template>`, and they open in a bottom sheet.

### 3.3 Stable entry ids
Today's keys (`page__page_N`) are positions, so they change with every DOCX edit. Saved entries, history, shared links and tabs all need ids that survive edits.

- **id = section slug + normalized headword,** plus `-2`, `-3` for duplicate headwords.
- Saved items also store the headword text. If an id disappears after a DOCX edit, the app re-finds the entry by headword search instead of breaking.

### 3.4 Search: fast on weak devices
Two layers. In the 2021 setup, the whole index was loaded and parsed on every launch, which is the likely cause of the slowness (a guess; nobody remembers). Here no step loads a large file.

1. **Headword index (`heads.json`).**
   - **Contents:** a sorted array of `[normalized key, display, id]`, including prefix-stripped variants.
   - **Loading:** on the first focus of the search box, then cached.
   - **Lookup:** a binary-search prefix match. That is instant on any device and covers most lookups.
2. **Full-text shards (`search/<shard>.json`).** An inverted index split by the first two letters of each normalized word. A query fetches only the shards for its own words, a few KB to tens of KB each, then intersects and ranks. Results are paged at 20.

**Normalization** happens at build time and again on the query:
- strip niqqud, cantillation, punctuation and geresh/gershayim;
- fold final letters (ך→כ etc.);
- also index each word without one leading prefix letter (ו/ה/ב/ל/מ/ש/כ, and the pairs וה/וב/ול/שב/שה…). The parser's `clean_non_letters` already does the first part.

**Ranking:**
1. exact headword
2. headword prefix
3. headword after removing a prefix letter
4. hit in the definition text
5. hit in a source or footnote (the old Solr weighted headword : text : footnotes as 10 : 1 : 0.5)

Exact matches always come first.

**Fallback (only if the test fails):** a server search over the same normalized data, kept to one function and one table so it is easy to drop. On Firebase, Cloud Functions need the pay-as-you-go (Blaze) plan. That plan keeps a free monthly quota, but it needs a billing account. Firestore has no full-text search. So the choice would be one of:
- (a) Firebase Blaze plus a Cloud Function that searches an index file stored with it;
- (b) a free Cloudflare Worker with D1 (SQLite FTS5) on `*.workers.dev`, called from the Firebase site (CORS).

Decide only if it comes to that.

**Test result (2026-11-17, `parser/lab/search-spike/`, from `dict_100.pkl`):**
- **Size:** 6227 entries (6031 with a headword), 4153 distinct headwords, 46k distinct words.
- **Headword index:** `heads.json` is 104 KB gzipped and parses in 6 ms on a desktop (about 35 ms at a 6× slower CPU). Suggestions take under 1 ms per keystroke even at 6×.
- **Full-text index:** 481 shards. A query needs 1–3 of them, 2–40 KB gzipped each (median 2.3 KB). Searching takes 4–12 ms of CPU cold and 1–3 ms warm (×6 is still under 100 ms).
- **The old way:** loading the whole index is 1.84 MB gzipped. At Slow 4G that is about 9 s of transfer, then 0.7 s of parsing at 6×. This confirms the guess about why the 2021 search felt slow.
- **Quality:** אשה, ואהבה and אור החיים all find the right entries first.
- **Not measured:**
  - **Chrome didn't start** in the test session, so the timings come from the same `search.js` run in Node.
  - **Slow 4G times are arithmetic, not measured:** about 0.7 s for `heads.json`, and an estimated 1–1.7 s for a cold full-text search.
  - **What to fix:** the cold full-text bottleneck is the second round trip for result snippets, not the index.

**Verdict: static search is fast enough, and no server search is needed.** For the real build:
1. fetch snippets in parallel with the shards, or ship smaller snippet files (about 20 entries each, about 120 characters);
2. add a stoplist (של, את, …) so the common shards stay small;
3. show the section next to duplicate headwords (אהבה appears in 5 sections);
4. still check once on a real phone over a slow network.

**Search as you type:** headword suggestions update on every keystroke. Full-text results update live about 250 ms after typing pauses, shown below the suggestions. They take milliseconds once their shards are cached, and about a second the first time on a slow network.

**Inexact search, in three levels (decided 2026-11-17):**
1. **Hebrew-aware fuzzy, in the first version, static:**
   - **Spelling skeleton:** each term is also indexed without its ו/י (matres lectionis), so full and defective spelling find each other (תיקון ↔ תקון).
   - **One typo on headwords:** an edit distance of 1 against all ~5.6k headword keys on each keystroke (a few ms on a weak phone), with lower cost for common confusions (כ/ח, ט/ת, ס/ש, ק/כ, א/ע, ב/ו).
   - **"Did you mean…" in full text:** shown when nothing is found, from a terms-only list loaded on demand.
   - **Already in place:** niqqud stripping, prefix-letter stripping, and prefix match on terms (אהב → אהבתו).
   - Ranking keeps exact matches first, and fuzzy hits are marked as such.
2. **Semantic "related entries" (ערכים קרובים), soon after, static:**
   - At build time, embed every entry (an embedding API; a few cents per build for ~6k entries) and store each entry's 5–10 nearest neighbours in the entry data.
   - Each entry shows them, including related entries that share no words with it.
   - No runtime cost; works offline.
   - Embeddings are cached by entry text, so a rebuild only pays for changed entries.
3. **Semantic free-text search / "ask" (שאל), later, optional:**
   - Needs a server to embed the query or call an LLM: Firebase Blaze plus a Cloud Function, or a Cloudflare Worker, calling OpenAI. A model inside the browser is tens of MB, too heavy for weak phones.
   - Builds on the existing `llm/` project (OpenAI Responses API + file_search vector store).
   - Costs money per query, and needs a usage cap.
   - Answers must cite and link the entries they rest on, because a paraphrase of the Rav can be wrong. Hidden when offline.

Pagefind is a third option to compare in the test. It does on-demand chunk loading and supports Hebrew text, but has no Hebrew prefix handling, so our normalization would be needed anyway.

### 3.5 Frontend tech
- **Tooling:** Vite, TypeScript, **Preact** (~4 KB), no UI library. Theming through CSS variables, so a settings change costs no re-render.
- **Budget:** under 100 KB of compressed JS at first load; no web fonts by default (system Hebrew fonts), or one subset font at most.
- **Long reading:** `content-visibility: auto` with `contain-intrinsic-size` on chunks. Chunks are loaded and dropped around the viewport, and anchored by entry id rather than pixel offset.
- **Browser support:** a modest baseline, roughly Android 8 WebView (Chrome 60+) and iOS 13+. Avoid features newer than that, or have a fallback for them.
- **Routing:** hash or path routes `#/e/<id>`, `#/read/<section>/<letter>`, `#/search?q=`. Every sheet and tab change goes through `history.pushState`, so the Android back button and the iOS swipe close the sheet first, then step back through history.

### 3.6 Hosting (HTTPS, no domain)
**Decision (2026-11-17): Firebase Hosting.** The user already has Firebase for other projects.

| Option | URL | Notes |
|---|---|---|
| **Firebase Hosting** (chosen) | `<project-id>.web.app` (and `.firebaseapp.com`), e.g. `milon-hareaya.web.app` if the ID is free | Free HTTPS on the free (Spark) plan: 10 GB stored, 360 MB/day transfer. The site is a few MB, so this is plenty. `firebase deploy --only hosting` uploads the local build with **no git involved**. The site sits at the domain root. A new project goes in the existing account. |
| GitHub Pages (exists today) | `zvikaz.github.io/Milon-HaReaya/` | Ruled out. Actions builds from the repo, and the repo is public and must not contain full-dictionary content. |
| Cloudflare Pages | `milon-hareaya.pages.dev` | Equivalent. Not needed now that Firebase is chosen. |

The old EC2 site: once the app update has spread, Apache answers `301` to the new site. After a few months, terminate the instance and release the fixed IP. This needs the AWS console.

### 3.7 Android
Keep the existing native WebView app, with the same package and signing key, so this is a normal Play update.
- Load the HTTPS URL, and remove `usesCleartextTraffic`.
- Raise `targetSdk`/`compileSdk` to Play's current requirement, and bump `versionCode`.
- Route the hardware back button through `webView.canGoBack()/goBack()`, which works with the `pushState` scheme above.
- Open external links in the browser, and let the page set the toolbar/status-bar colour (light/dark).
- Later, if offline is wanted: serve the site from the APK assets through `WebViewAssetLoader`, or rely on the service worker.

A TWA is not needed. It would need `assetlinks.json` at the domain root, which Firebase Hosting allows, so the option stays open.

### 3.8 iPhone and desktop: PWA
- Provide a manifest, icons and a theme colour, plus an "Add to Home Screen" hint on iOS Safari.
- **Service worker:** caches the app shell, plus each chunk as it is read.
- **Offline (later):** a "download the whole book" switch that shows its size.
- **iOS limits:** iOS may evict storage from a PWA that goes unused. Treat saved items and history as conveniences, and offer **export/import** as a JSON file or a share link.

## 4. UX design

Sources: a survey of Sefaria, Otzaria, AlHaTorah, TorahApp, the Hebrew Academy terms site, Rav-Milim/Morfix, Pleco, the Wikipedia app, Kindle, Apple Books, YouVersion and Readwise. See section 7.

### 4.1 Principles
1. **Reading and lookup share one text.** Lookup lands you *inside the book* at the entry, not on an isolated card. Both modes render the same entry markup, so save and share behave the same everywhere.
2. **The reading place is never lost.** Every lookup from the text opens over it, in a sheet or a new tab, never instead of it.
3. **Quiet, light screen.** Generous whitespace, no boxes around entries, a bold headword and a hairline between entries. The chrome hides while you read.
4. **One sheet at a time.** Small screens (360 px) get crowded fast.

### 4.2 Structure (RTL)
Bottom bar on phones, side rail on desktop. Five destinations, all visible: Wikipedia hid History and its users got confused.

| Tab | Content |
|---|---|
| **בית** | "המשך מ-X" (continue reading), recent searches, recent entries, sections of the book (intros, ערכים כלליים, …), "entry at random" |
| **קריאה** | The continuous reader (4.3) |
| **חיפוש** | Search (4.4) |
| **שמורים** | Saved entries, with an optional note on each and later named lists. Sort by headword or by date; filter. Export/import. |
| **היסטוריה** | Recently viewed entries and searches, grouped by day. Clear. |

### 4.3 Reader (book mode)
- **Continuous vertical scroll** through the whole book: intros, then sections, then letters, then entries, crossing chunk boundaries with no breaks. Scrolling is the default, because HTML can't be paged reliably; a paged mode is an optional extra.
- **Sticky thin header, "you are here":** `section › letter › current headword`. Tapping it opens the TOC sheet: sections → letters → headwords, with the current place highlighted and auto-scrolled into view.
- **Alphabet strip** on the left edge, away from the iOS back-swipe edge in RTL, for a fast jump within the current section. Tap targets of at least 44 px.
- **Progress:** a thin progress line, and a scroll slider to jump through the section (as in Apple Books).
- **Immersive:** scrolling down hides the top and bottom bars, scrolling up or tapping the middle shows them.
- **Position memory:** the last entry id and offset, saved after a pause and on `visibilitychange`. This feeds the "המשך מ-X" card. Each tab remembers its own place.
- **Reader settings (an "Aa" popover):**
  - text size (stepper), line spacing, theme (light / sepia / dark / system);
  - show or hide source chips ("plain reading").
- **No print page numbers** in the reader (decided 2026-11-17).
- **The intros and approbations are part of the continuous book,** in the book's order, and they appear in the TOC (decided 2026-11-17).

### 4.4 Lookup (dictionary mode)
- **Search box at the top,** with an always-visible search icon in the reader too.
- **Headword suggestions while typing** from `heads.json`:
  - exact and prefix matches first, with no Enter needed;
  - a hit on a variant shows "נמצא תחת: X";
  - the first suggestion is highlighted, and Enter opens it.
- **"חפש בכל הטקסט"** (search all the text) as the final row, or after Enter. Results are grouped by entry, with a highlighted snippet and the section shown, paged at 20. A filter chip limits to: headwords / text / footnotes, and to a section.
- **When the box is empty:** recent searches and recent entries.
- **Opening a result** goes into the reader at that entry, with a short highlight. A setting can open it in a new tab instead.

### 4.5 Entry interactions
- **Cross-reference (ע"ע / ○):**
  - **tap:** a **preview sheet** with the headword and the first lines, plus buttons "פתח כאן" (open here) and "פתח בלשונית חדשה" (open in a new tab);
  - **long-press:** opens it in a new tab directly. In the Wikipedia app's testing, 10 of 13 people long-pressed a link to open a new tab.
- **Headwords inside running text:** linked at build time, never at runtime. They open the same preview sheet. Not every word is linked; the rules are decided together with the content.
- **Footnote marker:** a bottom sheet with the footnote, and a drag handle; swiping down or Back closes it. A footnote that refers to another footnote opens in the same sheet.
- **Source chip** (e.g. `אורות קכ`): tapping shows the full book name and place (from `books-acronyms`). Many sources in a row are grouped so they don't clutter.
- **Entry menu (⋯ or long-press the headword):**
  - save, with an optional note;
  - share: a link, plus clean text "headword, definition, sources, link";
  - copy;
  - open in a new tab.

### 4.6 Tabs
- Each tab is a place in the book (reader + position) or a search. Tab switcher cards show the headword, the first line and the section.
- "Close all"; at most about 5 tabs on phones, and on overflow the least recently used one closes.
- Tabs persist on the device. Search can be a tab of its own.

### 4.7 Look
**It must not look like every other generated app** (the user, 2026-11-17). Many AI-built apps share one look, and this one must have its own identity.

What to avoid:
- the default Tailwind/shadcn look: Inter or Heebo everywhere, a purple or blue gradient hero, identical rounded cards with soft shadows, emoji as icons;
- a stock component library's defaults;
- the "landing page" pattern.

How to get there:
- **The identity comes from the content:** a sefer of Rav Kook's thought, a quiet study companion. That means a typographic voice of its own, with a deliberately chosen Hebrew text face (e.g. Frank Ruhl Libre or David Libre, subset to Hebrew, one file) and a distinct face for headwords. Not a skin of the print book.
- **A small palette of its own,** drawn from a place rather than a framework (e.g. Jerusalem stone, ink, a single warm accent). Real dark and sepia variants.
- **Details people remember:** how a headword opens an entry, the ◊ divider, how the sheet rises, how the "you are here" header reads.
- **Before building, the design phase makes 2–3 visibly different directions** (static mockups of the reader, the search and an entry sheet), and the user picks one. Load the `frontend-design` skill for that work.

The remaining points are a baseline under whichever direction is picked:
- Comfortable size (~18 px base), line height ~1.7, and a line length capped on wide screens.
- Neutral light background, one accent colour, real dark and sepia themes.
- The headword is bold and slightly larger. Sources are in a muted smaller style; footnote markers are small and accented.
- Sticky, translucent bars; rounded bottom sheets; nothing that imitates the printed page.
- Icons from one light set (e.g. Tabler), inlined as SVG, mirrored for RTL where they show direction.

## 5. Risks and checks
- **Search speed on a weak device: this decides the search design.** Before any UI work, run a test (6.1) and measure with Chrome DevTools at 6× CPU slowdown plus Slow 4G, and on whatever old phone is at hand.
- **Long continuous reading on old devices:** YouVersion users report freezes. Load and drop chunks, and test the full book, not a sample.
- **`content-visibility` support** on old WebViews: if it's missing, fall back to plain rendering of the chunks near the screen.
- **iOS storage eviction:** export/import, and a silent re-cache.
- **Content parity:** the web types the print has and the web doesn't (`WEB_TYPE` in `db_updater.py`) must map cleanly. Check them against `dict_check.docx`.

## 6. Phases
1. **Search test (throwaway, under `parser/lab/`):**
   - from `dict_100.pkl`, build `heads.json` and the shards;
   - measure the sizes and the number of headwords and distinct words;
   - a bare HTML page times queries at 6× slowdown; compare with Pagefind.
   - Decide static or Worker.
2. **`webber.py`:** chunks, TOC, ids and search files, plus checks (every entry, footnote and cross-reference resolves; compare with `dict_check.docx`).
3. **Frontend skeleton:** the shell, reader with chunk loading, TOC and position memory. Test the full book on a weak profile.
4. **Lookup:** suggestions, live full-text search, Hebrew-aware fuzzy search (level 1), preview and footnote sheets.
5. **Tabs, saved, history, settings, share,** PWA and offline caching.
6. **Deploy** to Firebase Hosting, then the Android update (URL, SDK, back button) and a Play release. **Refresh the Google Play listing:** its screenshots are ancient. Take new ones of the new design (phone, plus tablet if listed), and update the description, the feature graphic and, if the look changed, the icon.
7. **Retire EC2:** redirect, then shut it down.
8. **Related entries:** build-time embeddings (search level 2).
9. **Later, optional:** the "ask" tab (search level 3).
10. **Announce:** tell the Vikisheva (Yeshiva.org.il wiki) maintainers, and שלומי פנסטר and קובי מלצר.

## 7. Research notes (summaries from the 2026-11-17 survey)
- **An existing copy online:** the Yeshiva.org.il wiki (Vikisheva) has a `מילון הראי"ה:` namespace, e.g. `https://www.yeshiva.org.il/wiki/index.php/מילון_הראי%22ה:מלך`, with bracketed sources, ע"ע links and redirects (יונק → יניקה). It is an old version of this project (the user, 2026-11-17).
- **Sefaria:** an "A/א" font popover; tapping text opens a bottom resources panel. Hebrew search goes to Dicta for morphology, and it sometimes returns odd top hits, so keep exact matches first.
- **Otzaria:** text and commentary side by side (desktop). TorahApp: multiple tabs for sefarim. AlHaTorah: select a word for a menu.
- **Hebrew Academy terms:** a dropdown while typing, plus a separate browse-dictionaries page.
- **Wikipedia app:**
  - link previews keep your place;
  - long-press opens a new tab;
  - tabs remember scroll;
  - moving History under Search confused users.
- **Pleco:** one-tap save from any entry, tap-a-word lookup in a reader, offline-first.
- **Kindle and Apple Books:** continuous scroll as an option; a centre tap shows the controls; a progress slider.
- **YouVersion:** reader settings; footnotes in a sheet return you to the text. Users asked for cross-references that open directly, and for markers on noted verses.
- **Performance:**
  - `content-visibility: auto` rendered about 7× faster in web.dev's demo;
  - service workers work in Android WebView from API 24;
  - an installed iOS PWA has storage separate from Safari and can lose it after long non-use.

## 8. Decisions (2026-11-17)
1. **Hosting:** Firebase Hosting, as a new project in the user's existing account.
2. **Print page numbers in the reader:** no.
3. **The Vikisheva copy** is an old version of this project. When the new site is done, tell them, and שלומי פנסטר and קובי מלצר.
4. **Intros and approbations:** yes, they are part of the continuous book and the TOC. They aren't in the main DOCX: they live in `parser/input_dict/פתיחה.doc` (Word 97 format; convert it to .docx through Word COM, as `qa/word_render.py` drives Word). Use that file for now. Newer versions will come later and replace it (the user, 2026-11-17).

6. **Look: direction A, "Jerusalem ceramic" (קרמיקה ירושלמית)** (the user, the evening of 2026-11-17; B "Dawn (Orot)" was chosen that morning, "but I might regret", and built first). The mockups of all three directions are kept in `design/mockups/index.html`; its A section is the spec.
   - Glazed white (#FAFBFC), cobalt (#1E4D8F) and turquoise (#13706F) as on Jerusalem's ceramic street signs, deep-navy ink (#1C2A3F), one ochre accent (#B9831C), mist (#E3EAF2) for lines and tiles.
   - Frank Ruhl Libre for the text and headwords, the system's sans for the controls. Letters are framed tiles (cobalt, a thin inner white frame), in the text and the indexes.
   - A classic app frame: the bars stay in sight; a thin ochre line above the tab bar shows the place in the book.
   - Search box at the top on phones; sources as small cobalt tags; references underlined in turquoise.
   - Desktop: the table of contents in a column beside the text (the book's opening as one row, letter tiles), tabs as pills, previews as floating cards.
7. **The first screen is the table of contents** (the user, 2026-11-17: "a first-time user sees a clear table of contents, not the dedication"). The book's opening (dedication, approbations, prefaces, abbreviations, signs) is one row, "הקדמות", that opens to its parts (the user: "put all the prefaces under one section"); reading with no saved place starts at the dictionary itself. Grouped in the site (`isFront`, `startChunk` in `site/src/data.ts`); webber's sections and the entry ids are unchanged.
5. **Search:** static and client-side. The test showed it is fast enough (3.4). It works as you type and is fuzzy in Hebrew's ways (level 1). Related entries come from build-time embeddings (level 2). The server-backed "ask" is a later option (level 3).

Firebase: project `milon-hareaya-52a2c`, Hosting site `milonhareaya` → https://milonhareaya.web.app (`site/firebase.json`). Still open: one check on a real phone.
