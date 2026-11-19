# Plan: the whole book offline, on request (F9, 19/11/2026)

## 1. Goal

The user (19/11): "add offline button, yes". Today the service worker (`site/public/sw.js`) keeps what was read:
the app opens offline, a part already read reads offline, an unread part says there is no connection. A button
saves the whole book on the device: every part readable and the search working (headwords and the full text)
with no connection. For a phone (the Android app is the site in Chrome, `docs/plan-android-twa.md`) and for an
iPhone home-screen PWA.

## 2. What is saved

Every data file the site fetches: all of `parser/webdata/` but `report.txt` (chunks 7.5 MB, search 14, pos 7.5,
text 5.9, snip 1.8, index 0.6: about 38 MB on the device; the transfer is compressed by Firebase, about a third).
One button for all of it, not reading only: two choices would need explaining, and a search that works offline
in the reader but not in the search box would look broken. The size is said on the button.

**The list**: `webber.py` writes `webdata/offline.json`: `{"files": [[path, bytes], ...], "bytes": total}`, every
data file but `toc.json` (fetched network-first already), `report.txt` and itself. The site cannot list a
folder, and the search shards' names are not in any other file. `qa/web_check.py` checks the list: every file
in it exists with that size, every data file is in it.

## 3. Saving (site/src/offline.ts)

- `saveBook(onProgress)`: reads `offline.json?v=<built>`, then every file as `/data/<path>?v=<built>` (the exact
  URL the app fetches, so the service worker's cache-first answers it later), straight into the worker's
  `data-v1` cache with the Cache API from the page: it works whether or not the worker controls the page yet. A
  file already in the cache is skipped (resume after a lost connection, a second press). 6 at a time; progress
  = bytes saved / total. A failed file: retried twice, then the save stops with "the download stopped: N% saved;
  press again to continue" (what was saved stays).
- `navigator.storage.persist()` on the press: asks the browser not to evict the cache (Chrome grants it to an
  installed app; Safari may refuse, see 6).
- The choice is remembered (`localStorage` key `milon.offline` = the build saved). At start, when `toc.json`
  has a new `built` and the choice is on, the new build's files are saved again in the background (the worker
  drops the old build's files when the new stamp is first fetched, `dropOldBuild`, so the device holds one
  copy). Not on a metered connection (`navigator.connection.saveData`), where it waits for the button.
- `removeBook()`: deletes the cached data files of this build, clears the choice.
- `bookState()`: `none | partial(p) | saved(built) | saving(p)`, from the cache (counting the list's files
  present), for the screen.

## 4. The screen

On the start page (where the app opens), under the book's contents, a row "קריאה בלי רשת":
- none: "שמירת כל הספר במכשיר, לקריאה ולחיפוש בלי חיבור (כ־38 MB)" and a button "שמירה".
- saving: a progress bar and "נשמר… 45%", "עצירה".
- partial (stopped): "נשמר חלק (45%). " + "המשך".
- saved: "כל הספר שמור במכשיר" + "הסרה" (a link, no dialog).
- A new version saving in the background: "מעדכן לגרסה החדשה… 30%".
No browser dialogs (`confirm`); "הסרה" undoes nothing irreversible (the book downloads again).

## 5. Tests

- `site/test/offline.test.ts` (fake Cache API and fetch): saves every listed file under the URL the app
  fetches; skips cached files; progress sums the bytes; a failing file stops it with the saved part kept and a
  second call finishes; remove empties; a new `built` re-saves when the choice is on, not when off.
- `site/test/screens.test.ts`: the row's states and buttons.
- `parser/qa/web_check.py`: `offline.json` matches the folder.
- `site/e2e/offline.full.spec.ts` (local build, Playwright): press "שמירה", wait for "כל הספר שמור", go offline
  (`context.setOffline(true)`), open a part never read and a search of a word in the text: both work. Then
  "הסרה", offline again: an unread part says there is no connection.

## 5a. Review round 1 (rejected; all eight taken)

1. **The app's own files too**: `saveBook` also saves `/` and every `/assets/*` file of this build (the script, the
   style, every font subset the CSS names) into `shell-v1`: a first visit is not controlled by the worker, so
   they were never cached, and an offline reload would not start. The list comes from the build: a Vite plugin
   writes `dist/assets-list.json` (every file in `dist/assets/`). `dropOldAssets` keeps what the kept page and
   CSS name. `removeBook` keeps them (small; the app's own copy).
2. **`toc.json` and `offline.json` saved too**: `toc.json` under `/data/toc.json` in `data-v1` (the worker's
   network-first fallback ignores the query), `offline.json?v=<built>` with the rest.
3. **`dropOldBuild` drops only older builds**: a page left open for days (the Android app, the iPhone app) can
   fetch with an old stamp; the worker then deleted the new build's files. Now: delete only files whose stamp is
   older than the incoming one (ISO times, string order), never on a fetch with an older stamp. `sw.test.ts`: a
   fetch with A after B keeps B's files; a restarted worker likewise.
4. **The re-save starts when `loadToc` sees a new `built`** with the choice on (not "at start"), and the row shows
   "מעדכן…" (partial) until it ends; a lost connection then leaves "המשך". Tested.
5. **One URL builder**: `dataUrl(path)` in `data.ts`, used by `dataFetch` and `offline.ts` (the stamp holds `:`,
   encoded once). Tested: a file the page saved is answered by the worker's `cacheFirst` from the cache.
6. **iPhone**: Safari and the home-screen app keep separate storage, so in a Safari tab (not standalone:
   `navigator.standalone` false and not `display-mode: standalone`) the row says to add the app to the home
   screen and save from there. `navigator.connection` and `navigator.storage.persist` are guarded.
7. **The row's place**: right under the "continue reading" card on the start page, shown in both of its states
   (the contents list shows only without a stored place); and in the settings sheet.
8. **Browser test**: a fresh context, "שמירה" pressed before the worker controls the page; wait for "saved";
   offline; **reload**; the app opens with its font (`document.fonts.check`); a part never read opens; a
   full-text search, an exact search (`pos/`) and "did you mean" (`terms/`) work. Unit: `bookState` reads the
   cache's keys once. A `QuotaExceededError` from `cache.put` is caught there.

## 6. Risks

- **Storage eviction**: Safari on iPhone may delete a home-screen app's storage after weeks unused (F4 notes
  it); `persist()` helps where granted. The row shows the true state (`bookState` reads the cache), so a wiped
  book shows "שמירה" again rather than claiming it is saved.
- **Quota**: 38 MB is well within Chrome's and Safari's quotas; a `QuotaExceededError` stops the save with
  "אין מספיק מקום במכשיר".
- **Old builds' copies**: one build's files at a time: the worker's `dropOldBuild` deletes files of builds older
  than a stamp it sees, never newer ones (5a.3; string order works, a `+1` stamp sorts after the same time
  without it: say so in its comment and test it).

## 7. Built (19/11), and where it departs from the plan

- **The lists are written by the site's build, not by webber.py**: `site/offline-list.ts` from `vite.config.ts`
  (`data/offline.json`, `assets-list.json`, and the size as `<meta name="book-bytes">` so the row shows it before
  a press). The same result, it covers the tests' spec book too, and the parser (shared with another session) is
  untouched; `qa/web_check.py` therefore has nothing new to check (`test/offline-list.test.ts` checks the lists).
- `site/src/offline.ts` (saveBook, removeBook, bookState, refreshBook with a guard against a late look overwriting
  a save, startOffline), `site/src/offlinerow.tsx` (start page under the continue card, and the settings sheet),
  `sw.js` dropOldBuild only older stamps.
- **Removal and the browser's HTTP cache**: saving fetches every file once, and the browser keeps its own HTTP copy,
  which no page can clear; after "הסרה" a part may still open offline from it. The browser test checks the saved
  storage itself instead of an offline read.
- **WebKit (the iPhone project)**: Playwright's WebKit cuts the network before the worker under its offline
  emulation (a reload fails, and a fetch of a file saved under that very URL fails, with a worker in control). So
  in WebKit the test checks the iPhone line, the save and the storage; reading offline is tested in Chrome.
- Tests: `sw.test.ts` (older stamp drops nothing; a page-saved file is answered), `offline.test.ts` (12),
  `offline-list.test.ts`, screens (the row's states), `e2e/offline.full.spec.ts` (Chrome and WebKit).

Approved in round 2 (19/11), with notes for the build: fetch `assets-list.json` with `cache: 'no-cache'`, the
build writes the running `index-*.js` name into it, and when the running script is not in the list the app's
files are not saved this time (never a mix of two builds).
