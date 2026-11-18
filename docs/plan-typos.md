# Plan: one typo in a headword, and "did you mean…" (#9)

*18/11/2026. Status row #9; design: `docs/next-phase-web-apps.md`, "Inexact search, level 1".*

What the design asked for:
- **One typo on headwords:** an edit distance of 1 against every headword key, on each keystroke, with lower cost for the common confusions (כ/ח, ט/ת, ס/ש, ק/כ, א/ע, ב/ו).
- **"Did you mean…" in the full text:** shown when nothing is found, from a terms-only list loaded on demand.
- Exact matches first; fuzzy hits marked as such. An exact search (quotes, the "מדויק" switch) never shows a fuzzy hit (status, the plan's test line).

Already in place, untouched: niqqud and final letters folded, prefix letters, prefix completion, the ו/י skeleton (level 1).

## 1. The edit (shared, `site/src/fuzzy.ts`)

`edit1(q, key, whole)`: the cost of turning `q` into `key` (`whole`) or into some beginning of `key` (not `whole`) with **one** edit, or -1. Edits:
- substitution of one letter;
- a letter too many or too few (a space counts as a letter: "אהבההעליונה" for "אהבה העליונה");
- two neighbouring letters swapped (Damerau).

Cost:
- 0.5 for a substitution within a confusion pair: כ/ח, ט/ת, ס/ש, ק/כ, א/ע, ב/ו, א/ה;
- 0.5 for a ו or י too many or too few (the spellings the skeleton misses inside a phrase);
- 1 for anything else.

Linear in the length: walk both strings to the first difference, then try the four edits on the rest. The keys are already normalized (final letters folded), so ם/מ never counts.

## 2. Headword suggestions (`search.ts`, `suggest`)

Not for an exact query (`suggestExact` returns before this).

**Only when the existing candidates found nothing** (review point 5): a correct beginning typed letter by letter always has non-fuzzy rows, so no "בכתיב קרוב" flashes while typing; a fuzzy row never stands beside a non-fuzzy one, so exact matches are always first. The query must have at least 3 letters (spaces aside).

Every row of `heads.json` is then tried (about 9.7k rows; the design's 5.6k counted keys without their prefix-letter forms). Both flags are tried, so a typo after a prefix letter ("אחבה העליונה" → "האהבה העליונה") is found too. A cheap prefilter on length comes first:
- the whole key, length within ±1 of the query's → rank 6;
- a beginning of the key, key length ≥ the query's − 1 → rank 7.

One idx may have several keys (its headword and its prefix-letter forms); it keeps its best (rank, cost).

**Order** (the screen shows 3, so the order among equal costs matters: re-review point 1). Whole matches come before beginnings. Within each:
1. by cost;
2. the key's first letter equal to the query's first (a typo is rarer in the first letter);
3. how close the key's length is to the query's (0 before 1; for beginnings, not the shortest key first);
4. more entries under the same key first (a headword many entries share is the likelier one);
5. place in the book.

Lengths are counted in code points (`cpLen`) on both sides.

**A 3-letter query** takes only edits of cost 0.5. With 3 letters, any edit reaches hundreds of keys. A query of 4 letters or more takes any edit.

`Sugg` gets `fuzzy: boolean`.

**On screen** (`searchview.tsx`, `headRows`):
- the fuzzy rows stand under a divider "בכתיב קרוב" (the same `h3.tier` as the text's "גם בצורות אחרות");
- at most 3 of them.

**Enter** (review point 2), in both places that set `firstHit`:
- **At once (line 112):** the first non-fuzzy group, else null.
- **After the text result:** the first non-fuzzy group, else the first text hit, else the first fuzzy group.

A fuzzy headword can be opened by Enter only once the text found nothing. Today Enter opens `groups[0]` at once; with a fuzzy row there, a word that is in the text but is no headword would open a near headword.

Cost: the scan runs only when nothing else was found.

## 3. "Did you mean…" (full text)

**Data** (webber, `search()`): `search/terms/<n>.json` for each length `n`, the index's terms of that length.
- The terms are exactly the shards' keys that are not skeletons (`~`) and hold a Hebrew letter: the words as written and their forms without a prefix letter. Numbers and Latin words are left out; as corrections they are noise.
- Each file is sorted by the number of entries holding the term, most first, then alphabetically. The order is the ranking, so the files hold no counts.
- `search/terms/manifest.json` lists the lengths. It is fetched once and cached by `getJson`, like the shards.
- **A failed fetch** gives no suggestions. It is not cached, so the next search tries again (as `getJson` does today).
  - A null manifest means "no suggestions", never "every word is wrong".
  - A shard that failed offline can leave a correct word's map empty. The terms fetch fails too then, so nothing is suggested.
- Lengths are in code points (Python's `len`, `cpLen` in the site).
- Size today: 59,562 terms; all lengths together are 161 KB gzip. A word of length n fetches lengths n-1, n and n+1, at most about 120 KB gzip (lengths 5-7). These files are fetched only when a search found nothing in the text.

**One shared step** (review point 3). `searchText` is split:
- **`collect(q)`:** parses the query, drops stop words and one-letter words as today, loads the shards, and builds each word's postings (`maps`: its term, the prefix walk for the last word of 3 letters or more, `variants`, `~skeleton`, the bare skeleton) and the entries holding all of them (`list`).
- **`searchText`:** `collect`, then the ordering, the positions and the snippets, unchanged.
- **`countText(q)`:** `collect(q).list.length`. No snippets, no `pos/`, so it is cheap (review point 4).

"A word has no posting" means its map from `collect` is empty: exactly what the search did, so the two cannot drift. A single stop word is kept by `collect` as by `searchText` today, and it has postings in the headwords or it doesn't.

**Engine** (`search.ts`): `didYouMean(q): Promise<string[]>`.
- Returns `[]` for an exact query (any quotes); exact words are never corrected.
- Runs `collect(q)`. If `list` isn't empty, or no word's map is empty (every word is in the text, only not together), it returns `[]`: spelling is not what's wrong there.
- For each word whose map is empty, the corrections are the terms within one edit (`edit1(w, term, true)`). They are ordered by cost plus 0.5·log10(1 + the term's place in its file). The file's order is by frequency, so half a point of cost equals a word ten times as common.
  - *Changed while building (18/11):* by cost alone, "אחבה" offered החבה and אחוה (cheap pairs) before אהבה.
- Also behind a prefix letter: for each `variants(w)` form v, the corrections c of v give `prefix + c`, at cost + 0.1 ("ולאחבה" → "ולאהבה" even where the text has only "אהבה").
- A word of 3 letters or fewer: edits of cost 0.5 only.
- **Candidates:**
  - one word wrong: its best 3 corrections, each in the query in its place;
  - several words wrong: the best correction of each, in one query;
  - then each wrong word corrected alone (its best correction; the others left as typed);
  - then, while there is room, the second best of the first wrong word.
- **Kept:** a candidate is kept only if `countText` finds something for it, as an inexact query (no quotes). That is at most 3 calls, sharing the cached shards, so every suggestion leads somewhere.
- **The words are shown** as normalized, with only the last letter of each word put back in its final form (מ→ם, נ→ן, צ→ץ, פ→ף, כ→ך). Normalizing that again gives the same terms (tested).
- Quote marks inside abbreviations are lost (רמחל). The search treats both forms alike.

**On screen** (review point 1):
- `Found` gets `dym: string[]` for the query `hq`. The update at each keystroke (line 111) sets `dym: []`, so a line for an older query never shows above a newer one.
- When `searchText` finds nothing and the query isn't exact, the screen stays busy (the spinner, no empty message yet). It awaits `didYouMean`, checks `gen` again, then sets the hits and `dym` together.
- The empty message and the line therefore appear at once, with no flash and no shift.
- A query that finds something never waits for it.
- The line: "האם התכוונת: <b>אהבה עליונה</b>, …?" at the top of the results. Each suggestion is a button that sets the query. The empty message stays below it.

## 4. Tests (each fails without its part)

**Engine** (`site/test/typos.test.ts`, spec book + full book when present, seeded like search.test.ts). Every test has a positive case in it, so a stub that returns nothing fails it (review point 7):
1. `edit1`:
   - the four edits;
   - the cheap costs;
   - -1 at two edits;
   - whole vs beginning;
   - 0 only for equal strings or a true beginning.
2. **A typo finds its headword.** For a sample of headword keys of 4 letters or more, one generated typo each (substitution, a letter dropped, a letter added, a swap; the place seeded).
   - Only the typos for which the existing rules find nothing are used: that is the fuzzy path. At least 70% of the sample must qualify, so the test cannot pass empty.
   - **What the user sees:** the headword must be among the rows of `headRows(typo)`, the visible ones (at most 3 fuzzy), marked fuzzy.
   - **Pass mark:** at least 80% of the qualifying typos, or what the first full-book run measures less a margin if that is lower, never under 70%. The fraction is logged on every run.
3. **Exact first, and never fuzzy when exact.**
   - For a sample of keys, `suggest(key)` holds no fuzzy row.
   - For the typos of test 2, which do give fuzzy rows unquoted (checked in the same test), `suggest('"' + typo + '"')` gives none.
4. **Nonsense and existing tests.**
   - The nonsense strings of search.test.ts and screens.test.ts are more than one edit from every key, so they stay empty. A string one edit from a real key does not.
   - search.test.ts's tests with a max of 100000 assert only that a headword is among the results. The fuzzy scan never runs for them, since they all have non-fuzzy results.
5. **Speed:** on a warm engine (heads loaded, the scan run once), the fuzzy `suggest` on the full book averages under 25 ms over 50 typo queries. The time is logged. 25 ms is a generous ceiling; the desktop is expected near 2 ms.
6. `didYouMean`:
   - **positive:** for a sample of body terms with a generated typo whose `collect` map is empty, the term is among the suggestions. Every suggestion's `countText` is > 0. At least 70% of the sample qualifies.
   - **in the same test:** the term itself gives `[]` (it finds something), and the typo in quotes gives `[]`.
   - **fetches:** only `search/terms/<n-1..n+1>.json` and the terms manifest, read from `net.log` (setup.ts logs every request).
   - **a failed terms fetch:** gives `[]`; the next call, with the network back, gives the suggestion.
   - **final letters:** for each suggestion s, `normalize(s)` equals the corrected terms.

**webber**, in web_check:
- the terms files hold exactly the shards' non-skeleton terms with a Hebrew letter, each once;
- a term is in the file of its length;
- each file's order is by entry count, then alphabetically;
- the manifest lists exactly the files there are.

**Screens** (`screens.test.ts`, the spec book):
- the "בכתיב קרוב" divider above the fuzzy rows;
- Enter pressed at once, before the text's timer, opens nothing while the only headword rows are fuzzy;
- after the text result, Enter opens the text hit if there is one, else the fuzzy headword;
- the "האם התכוונת" line appears for a typo, together with the empty message. A click sets the query and shows results;
- typing on after it: the line for the older query is gone at once.

## Deliberate additions to the design

- **The pair א/ה** (both silent at a word's end).
- **ו/י too many or too few costs 0.5,** inside phrases, where the skeleton does not reach.
- **Fuzzy headwords only when nothing else is found.** The design said "exact matches first". This is stricter, and it keeps typing quiet.

**Browser** (`e2e/search.full.spec.ts`): a typo of a real headword shows it under "בכתיב קרוב". A typo of a body word that finds nothing shows "האם התכוונת" and its click finds results. Phone and wide; local, then the preview and the live site.

## 5. Out of scope

- Two typos.
- Typos in the text search's own results (only a suggestion is offered).
- Semantic search (levels 2 and 3).
