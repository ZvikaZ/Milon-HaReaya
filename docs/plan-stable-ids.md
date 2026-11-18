# Plan: stable entry ids (F7)

*18/11/2026, fourth version. The first review's 14 points are answered below as R1-R14, the second's 9 as S1-S9, the third's 4 as T1-T4. Status row F7. Code: `parser/src/webids.py`.*

**The problem.** An entry's id is `<section>/<headword>`. A headword that repeats in a section gets `~2`, `~3`… in book order. A headless entry gets `<section>/<letter>/#n`, and front matter `פתיחה/<section>/#n`, both also in book order. The book has 1403 `~n` ids.
- When the Rav adds an entry, every later entry with the same headword moves up by one: tonight's cut moved 21.
- The site is live, so a shared link (`#/e/אהבה~3`), a saved entry, a history row, a tab or the reading place would then open **another entry**, silently.

**The guarantees.**
1. An entry keeps its id across rebuilds while it is recognizably the same entry.
2. An id is never given to a different entry.
3. An old id leads to its entry's new id when there is exactly one sure successor. Otherwise it says the entry is not in this version and offers a search for its headword. It **never guesses**.

## 1. Fingerprints

`words(text)`: the text with niqqud and punctuation removed, final letters folded, **digits kept**, split on whitespace. It is the same on every machine and run: no sets iterated, no `hash()`.

For each entry:
- **`full`**: sha1 of `words(head) | words(body) | words(src) | words(fn)`. The whole entry, so two entries that differ anywhere differ here (R2).
- **`bodyhash`**: sha1 of `words(body) | words(src) | words(fn)`, without the headword. It is for a renamed headword (R3).
- **`bw`**: the first 60 words of `words(body) + words(src)`. It is for the fuzzy match only.

All three come from text the site publishes (the chunks), so the registry can be rebuilt from the deployed site if this machine's copy is lost (a recovery script, later).

## 2. The registry: `parser/web_ids.json`

Gitignored: it holds headwords and text. One row per id ever issued: `id, base, full, bodyhash, bw, pos` (the entry's index in the book at its last build), `last` (the stamp of the last build it was live in), `alias` (the live id it leads to, or null).

Two rules:
- **Every write is atomic** (a temporary file, then `os.replace`), and the previous file is kept as `web_ids.prev.json` (R7).
- **Every write refreshes `full`, `bodyhash`, `bw` and `pos` of every matched id.** So a change in `words`, `snippet` or the parse moves the stored fingerprints along, and they don't drift (R7).

## 3. Assigning ids (webber `pass1`, where the three id lines are today)

The entries are collected first and ids assigned after the loop; nothing between reads `e["id"]` before that. The work is **per (kind, base)**, in sorted order, everything sorted by explicit keys (R1, R14: the same ids under any `PYTHONHASHSEED`).
- **T1:** a headword "ד" and a section's headless entries under the letter ד share the base string `שמות אלהיים/ד`.
- They are matched and numbered apart, as webber always did.
- Their ids can't collide (`…/ד`, `…/ד~2` against `…/ד/#1`).

For each base, the new entries N (book order) are matched against the registry's ids of the same base, in four steps, in this order (S1: exact always before fuzzy, so an entry that comes back unchanged is never taken by a fuzzy match first):
1. **Exact `full`** against the ids live in the previous build. One to one; several equal ones pair in order of stored `pos` ↔ book order (R2).
2. **Exact `full`** against the retired ids: an entry that comes back gets its old id back, and its alias is dropped (R5). For example, a build without the front matter, then one with it.
3. **Fuzzy** against the live ids.
4. **Fuzzy** against the retired ids.

The fuzzy steps:
- They pair only entries whose `bw` has **at least 6 words on both sides** (R1). A shorter entry, like "X ע' במדור תורה", matches exactly or not at all.
- Score: `difflib.SequenceMatcher(None, old.bw, new.bw, autojunk=False).ratio()` on the word lists, ≥ 0.75. `real_quick_ratio()` and `quick_ratio()` filter first.
- Pairs are taken best first; ties go by (new position, old pos, old id).

**A new entry still unmatched** gets a fresh id:
- `base` if that was never issued;
- else `base~k` (headless and front: `#k`), with k one more than the highest ever issued for the base. A number is never reused (guarantee 2).

**An old id still unmatched is retired**, and gets an alias only by the cross-base rule (R3, R4):
- some entry **new to this build** has the same `full` (a section renamed), or the same `bodyhash` (a headword renamed) when the text without the headword has **6 words or more** (S2: a short body like "ע' במדור משכן ומקדש." is no proof that it is the same entry; the rows keep the count, `bn`, T2). "New to this build" means a fresh id, or an old id come back (T3: a rename undone, A → A′ → A, leads A′ back to A);
- and that entry is the only one in the build with that hash.

Otherwise the alias is null. There is no "the only entry left" rule and no near-match rule: a not-found card with a search for the headword covers those cases without ever opening the wrong entry (R4, the reviewer's simpler path).

**Aliases are resolved to live ids at write time** (R6):
- an alias whose target was retired takes the target's alias;
- a chain that ends in null becomes null.

**`index/aliases.json`:** `{old id: live id | null}` for every retired id. Null means "removed in this version". It is `{}` without a registry.
- It is written by every build, from an in-memory copy of the registry into which this build's matching was recorded (T4). So a `partial` build's aliases know its own retirements.
- The file on disk is written only for a `registered` build.
- On the site, an alias whose target isn't in the index counts as gone (T4).

## 4. When the registry is read and written (R7, R8)

The table is one pure function, `webids.mode(registry_exists, prev_exists, seed, percent, default_file)`, tested on its own (S5). The registry's path is a parameter of `build()` (main.py passes `web_ids.json`), so tests run `webber.build` with a temporary output folder and a temporary registry and never touch `parser/webdata` or the real registry (S5).

| run | registry | ids | `toc.json` `ids` |
|---|---|---|---|
| `webber.build(pages)` with no registry argument (`qa/web_fixtures.py`) | not used | book order, as today | `none` |
| main.py `--web --seed-ids LIVE.json`, no registry and no `.prev` | created from this build (book order), **only if its ids equal those of `LIVE.json`** (the live site's `index/entries.json`) | book order | `registered` |
| `--seed-ids` with a registry or a `.prev` present, `--percent` < 100 or another `--file` | — | **fails** (S3: a re-seed would bring book order back) | — |
| main.py `--web`, no registry, no `--seed-ids` | — | **fails**: "no web_ids.json: seed it with --seed-ids from the live site's entries.json" | — |
| main.py `--web` with `--file` other than the default | not used | book order | `none` |
| main.py `--web`, `--percent` < 100 | read only | matched or fresh | `partial` |
| main.py `--web`, whole book, ≥ 90% of the previous build's live ids matched | read and written | matched or fresh | `registered` |
| the same with < 90% matched | read only, a warning | matched or fresh | `partial` |

- A cross-base alias counts as matched for the 90%, so renaming a section's short name doesn't block the registry forever (R7).
- `--load dict_100.pkl` (the usual path) is the whole-book row. If the pickle is really the spec (check_all overwrote it), the build matches about 1% and lands in `partial`.
- **The order of writing** (S4):
  1. `toc.json` is written with `ids: "partial"` (or `none`).
  2. The whole build finishes, with its checks (the duplicate-id check included).
  3. Only then is the registry saved.
  4. Only after the save does `toc.json` get `ids: "registered"`.

  A failure anywhere in between leaves `partial`, and the deploy guard refuses it.

**The deploy guard** (R8): `site/vite.config.ts` copies parser/webdata into the build. For the deploy output (`dist`, no `MILON_DATA`), it refuses unless `toc.json` says `ids: "registered"`. The e2e builds (`dist-full`, `dist-spec`) are not affected.

**The report:** ids kept exactly, kept by a fuzzy match (both texts' first words, for an eye check), back from retirement, fresh, retired with an alias, retired without one.

## 5. Seeding from what is live (R9)

The main site was deployed at 16:00 from the current `parser/webdata`, which was built from `dict_100.pkl`.
1. Fetch the live `index/entries.json` into the scratchpad. Done 16:05: it is byte-identical to the local build's.
2. Run `--web --load dict_100.pkl --seed-ids <that file>`. The tool compares the ids itself and refuses on any difference, listing them (S3).

## 6. The site

**`data.ts`:**
- `resolveId(id): Promise<{ id: string } | { gone: true } | { failed: true }>`. It gives the id when the index has it; else its alias from `index/aliases.json` (loaded once on demand, cached); `gone` when the alias is null or there is none. `failed` when the index or the aliases could not be fetched, and that is not cached (S6).
- `entryIndex` stays exact.
- `entryArticle(id)` resolves first and returns the resolved id, and so does `openRefInNewTab` (R12).

**The migration at each new build** (R10, S6-S8). It runs when `toc.json`'s `built` stamp differs from the stamp stored on the device, **in the background**: the first screen never waits for it (S8). Only the `#/read` branch, which opens the stored place, waits for it.
- **`saved` and `visits`:** each id is resolved, the rows already marked `gone` too (an id can come back, S7):
  - a resolved id is rewritten, and a `gone` mark removed;
  - a gone one is marked `gone: true`;
  - two rows that end up with the same id are merged: the newer one's time, and a note from either row (the newer one's when both have one).
- **`place`:** the id is resolved, and `n` is taken again from the index (the chunk of the resolved id). `n` alone shifts whenever chunks are renumbered, which happens with every rebuild. If the id is gone, the place is dropped (the reader opens at the start).
- **`tabs`:** `#/e/<id>` hashes are resolved and rewritten. A gone one **keeps its hash** (S7): the route's not-found state offers the search, and the tab works again if the entry comes back. `#/c/<n>` hashes stay: see section 8.
- **Any `failed`:** the migration writes nothing and does not store the stamp, so it runs again at the next start (S6).
- The writes apply to the store's value as it is when the fetches return, not to a copy taken before (R10). The stamp is stored only after all the writes.
- While it runs, the save button may not know a saved entry under its old id. A save pressed in that second adds a row the migration then merges, so no duplicate is left.

**The route `#/e/<id>`** (R11). In ReaderView's entry branch:
1. resolve first;
2. if the route is still current (`live`), `history.replaceState` to the new id (keeping `?n=`);
3. then everything uses the new id: the place shortcut, which takes the chunk from the resolved id's index row, not from `place.n` (S8); `addVisit`; `open`; `note()`'s `quietHash`; `openNote`.

`gone` shows the not-found state; `failed` shows the existing "couldn't load" state.

**Not found:** the card (`sheets.tsx`) and the reader say "הערך אינו בגרסה זו של הספר".
- A search button for its headword, which comes from `hw` where known, else from the base of a headword id (`<section>/<headword>`) without the section.
- A headless or front id (`…/#n`) gets no search button: its base is a letter or a section's name.
- Saved and history rows marked `gone` show the same mark and the same search.

## 7. Tests (each fails without its part)

**webber** (`parser/qa/ids_test.py`, plain asserts, exit 1 on failure, added to `qa/check_web.py`). It works on `webids.assign`/`record` directly, and on `webber.build` with a temporary output folder and a temporary registry (S5); it never runs main.py. Made-up pages, with three entries named אהבה (A, B, C, each over 6 words), two short "X ע' במדור …" entries, a headless entry and a front entry:
- **`webids.mode`:** every row of the table in section 4 (S5);
- **no registry:** book order, unchanged;
- **seed:** ids as today, refused when they differ from the given live list;
- **inserted before:** a new entry before A → A, B, C keep their ids, the new one is `~4`;
- **equal entries:** two identical entries, a third identical inserted before them. Both old ids stay live, and one new id is issued (S9). Which copy holds which id doesn't matter: they are the same text;
- **a short body under a new headword:** X ("ע' במדור משכן ומקדש.") deleted, Y with the same body added → X's alias is null, not Y (S2);
- **revived before fuzzy:** an entry that comes back unchanged gets its own old id, even where a live id of its base is a close fuzzy match (S1);
- **a headword and headless entries sharing a base string** (a headword "ד", entries under the letter ד): numbered apart, the seed equal to book order (T1);
- **a rename undone:** A → A′ → A: A comes back, and A′ is aliased to A (T3);
- **a partial build's aliases:** an id this build retires is in its aliases.json; the registry file is unchanged (T4);
- **deleted:** B gone → `~2` retired, alias null, never reissued (a later new entry is `~4`);
- **back:** B restored a build later → `~2` again, and its null alias is gone (R14);
- **edited:** C's text changed in one word → C keeps `~3`. Changed beyond 0.75 → `~3` retired (null), the entry fresh;
- **short entries never fuzzy:** "X ע' במדור תורה" changed to "… נפשיות" → a fresh id, not the old one (R14);
- **headword renamed:** A's headword changed → fresh id in the new base, and `אהבה` aliased to it (bodyhash);
- **section renamed:** all of a section's ids aliased (full);
- **alias chain:** old → X, then X retired with no successor → old's alias null; X aliased to Y → old → Y (R14);
- **front matter left out, then back:** every front id retired, then all back with no aliases (R5, R14);
- **registry missing:** without seeding, fails; seeding with a registry or `.prev` present fails (R14, S3), through `mode()` and `build()` on temporary paths;
- **partial:** the < 90% case writes nothing and says `partial`; a non-default `--file` says `none` (through `mode()`);
- **order of writing:** a build that fails after the toc is written (a forced duplicate id) leaves `ids: "partial"` and no registry file (S4);
- **atomic write:** the previous file is kept as `.prev`;
- **determinism:** the same build under `PYTHONHASHSEED` 0 and 1 (two subprocesses) → identical ids and registry (R14).

**The real book:** the seed check in section 5. Then `qa/web_check.py`, when `toc.json` says `registered`:
- aliases point at live ids or null;
- no id is both live and aliased;
- every live id is in the registry.

**Deploy guard:** a vite build of `dist` from webdata whose toc says `partial` fails; `registered` passes (unit test of the plugin's check function) (R14).

**Site** (unit, screens; the spec fixture's `aliases.json` gets two made-up rows, an old id → a real one and an old id → null, written by `qa/web_fixtures.py` itself, R13):
- `resolveId`: alias, null, unknown, an alias to an id the index lacks (gone, T4), and a failed fetch then a working one;
- **migration** (R14):
  - saved and visits rewritten, with duplicates merged and the note kept;
  - `place.n` recomputed;
  - a tab's `#/e/` hash rewritten, a gone one kept;
  - a gone id marked, and unmarked when it comes back (S7);
  - a failed fetch: nothing written, no stamp, and it runs again (S6);
  - the first screen renders before it finishes (S8);
  - the stamp stored only after;
  - nothing done when the stamp is unchanged;
- **route:**
  - an aliased `#/e/old?n=2` replaces the hash without a history step;
  - the note opens (R14);
  - addVisit records the new id;
- `entryArticle` through an alias returns the article (R14);
- **not-found** card and reader: the text and the search button.

## 8. Out of scope (follow-ups)

- **F9, chunk links:** `#/c/<n>` addresses (a tab, a section opened from the contents, a shared section link) name a chunk number, which shifts when chunks are renumbered. A stable form would be `#/c/<the chunk's first entry id>`. It is a route change of its own.
- **Ids for footnotes:** a note link is its entry plus the note's number (#53), and a note added before it shifts the number.
- **The recovery script** (the registry rebuilt from the deployed site).

## 9. Order of work

1. webber, the registry and their tests.
2. The seed from what is live, checked against the live index.
3. The deploy guard.
4. The site: resolve, migration, route, not-found.
5. Tests, then check_web.
6. The preview and its e2e, then the main site.
