# Plan: a search result shows the words it found (F8 + #60)

*19/11/2026. APPROVED after four review rounds (R1-R9 and O1-O4 are round 1's points). After the approval, the user's note look (section 5, "A passage in a note") was added: a display change only.*

## 1. The problem

A result in "בכל הטקסט" shows the entry's first 120 characters (`snip/`, webber's `snippet()`), with the query's words marked where they happen to be. When the words are further on, or only in a note, the result shows neither word.
- F8: in "לשם רמח"ל" 3 of the 4 exact results show neither word, so you can't see why they were found.
- #60 (the user, 18/11): "החיפוש לא עובד בהערות". The notes are searched (weights: headword 10, text 1, note 0.5, source 0.3, already as asked; `site/test/notes.test.ts` shows a note-only word finds its entries), but the result never shows the note, so nothing seems to match. Asked: "להציג תמיד את הטקסט המתאים בתוצאת החיפוש".

Also asked (F8): the entry opened from a result has the words marked.

## 2. Sizes (measured, `lab/scripts/measure_text.py` on today's build)

Each entry's printed text and notes, as plain text: 7607 entries, median 166 characters, 90% 745, 99% 2739, max 14695. As JSON files of N entries:

| N | files | gzip, all | gzip, a file: median / 90% / max |
|---|---|---|---|
| 10 | 761 | 1.61 MB | 1.7 KB / 3.5 KB / 18 KB |
| 25 | 305 | 1.48 MB | 4.3 KB / 7.8 KB / 34 KB |

**N = 10.** A search fetches the text of its first 10 hits (about 10-20 KB gzip), the rest only when scrolled to.

## 3. The data (webber)

- **`text/NNN.json`**: entries `10*NNN … 10*NNN+9` in book order (`TEXT_ENTRIES = 10`; the file number is `idx // 10`, so `entries.json` gains no column). Per entry `[text, notes]`:
  - `text`: the entry as printed after its headword: body and sources in their order (sources with their brackets), a line break or a note mark as a space, whitespace squashed, the leading dash dropped (as `snippet()` does). A headless entry: its body and sources, which is all of it, as its `head` is empty.
  - `notes`: `[[num, text], …]`, the entry's own notes in the order of their marks; `num` is the mark as printed; the note's text squashed, its line breaks as spaces. A mark of another entry's note (`fnr`) adds nothing.
  - Built in `new_entry` beside `body`/`src`/`fn`: one more accumulator, `printed`, fed by every piece that goes to `body` or `srcs`, with the same gluing rule (a space only where something was taken out). The front matter goes through `new_entry` too.
- `snip/` stays for "ועוד N ערכים" and for hits 11-50 until their text comes (O1).
- **web_check** (`check_text`, R8):
  - one file per 10 entries, the right count in each;
  - per entry, `normalize(article's text) == normalize(head) + normalize(text)`, where the article's text has each note mark (`sup.fn`, `sup.fnr`) replaced by a space, as `new_entry` does. Not "the article without `.hw`": a later `subject_*` also renders as `.hw` but belongs to the text;
  - `notes`: the numbers are those of the article's `sup.fn` marks, in order, and each note's words are its `<template>`'s;
  - the largest text file's raw size is in `BUDGET`, at 1.2 × today's.

## 4. Matching: one query, the same rules as the index (`search.ts`)

- **`prepareQuery(q)`** (R3): the query part of `collect()`, split out and used by both the search and the reader. It does `parseQuery`, the one-letter and stop-word filtering, and per word its exact terms, prefix (the last unfinished word, ≥ 3 letters) and skeleton. It fetches `search/stop.json` only, never a shard, so a shared link on a weak phone stays light. `collect()` calls it, then loads the shards as today.
- **`matchers(pq, stop)`**: one predicate per query word, for a word of the text. They follow what webber indexed (`search()`, l.1066-1090):
  - **Stop words (R2).** A text token in `stop` never matches. A variant in `stop` has its exact test skipped, as webber skips its posting. Its skeleton is still tested: webber indexes `~skeleton(v)` for a stop variant too (l.1084-1086). A comment says so.
  - **Forms (R1).** For each form `f` of `[n, ...variants(n)]` (`n` = each of `normalize(word)`'s tokens), the predicate tests `exact.has(f) || f startsWith a prefix || skels.has(skeleton(f) || f)`. Today's `makeMatcher` takes the skeleton of the word as written only, so "רשם" doesn't mark הרושם, which the search found.
  - **Exact mode.** An exact word's predicate takes `f === t` for `f` in `[n, ...variants(n)]`: the word as written, behind a prefix letter of the text, as `written` counts it.
  - **Completions.** Prefix completion is not capped as the search's MAXKEYS (400) is. A completion beyond the cap is marked but did not count: a few extra marks, harmless (a comment says so).
  - `makeMatcher` (the list's marks) becomes the union of the predicates.

## 5. The passage (`search.ts`)

`passage(textEntry, preds): Passage | null`, a pure function. `Passage = { where: 'text' | 'note', num?: string, text: string, cutStart: boolean, cutEnd: boolean }`.
- **Words:** the text split on whitespace. A word keeps its punctuation for display, and is matched through `normalize()`'s tokens (`רמח"ל]` matches).
- **The window:** at most 18 words (≈ the 120 characters of today's snippet).
  - Its score is the number of distinct query words matched in it, then the number of matched words; the best window wins, the earliest on a tie.
  - It is then trimmed: it starts up to 3 words before its first matched word and ends 2 words after its last one (round 3), so the matched words sit in a short stretch and a 4-line row never clamps them away.
- **Where:** the text and each note are searched alike, and the best window wins. On a tie the text beats a note, and an earlier note beats a later one.
- **None:** no word of the text or the notes matches (the headword alone matched): `null`, and the row shows the null opening (the text's first 18 words; see "The opening lines too" below).
- `cutStart`/`cutEnd` put "…" where the window doesn't start or end the text.

**The opening lines too** (the user, 19/11: "maybe we should both show the first lines AND the search result? use '...'"). A row shows the entry's opening words, then "…", then the passage:
- **The opening:** the text's first 8 words (`OPENING_WORDS`). These are what the entry is about; the headword is the row's title already.
- **A passage in the text:**
  - when its window starts within the first 8 + 4 words, the row shows the text from its start to the window's end, with no "…" between (no gap worth marking);
  - otherwise it shows `opening … passage`.
- **A passage in a note** (the user, 19/11: "and if it's in a footnote? … make a visual note that it's a footnote, also in the search result. maybe 1pt smaller font? maybe italic?"):
  - A note is apart from the text in the book, so it is apart in the row: the opening words (up to 2 lines, "…" after them when cut), then **the note's passage as a block of its own**, below them.
  - The note's look:
    - a label "הערה 3" (the number in the reader's note-mark colour);
    - the passage 1 pt smaller than the row's text (14.5px against 15.5px), in the muted ink;
    - a thin rule along its start edge (the right, in RTL), as a quote has.
  - No italic: Hebrew fonts have none, and the browser's slanted fake reads badly in Hebrew.
  - The same look for a note in the opened entry's card is out of scope: the card is a note already.
- **`null`** (a headword-only match, or no match in the text or the notes): **the opening = the text file's first 18 words, "…" after them when cut** (about today's 120-character snip). This is the one definition of the null case, used in sections 5 and 6 (round 3, item 4). `OPENING_WORDS` (8) is only the short opening shown before a passage.
- **Marks:** the query's words are marked in both the opening and the passage. A joined row is built once from the text's words, so no word is shown or marked twice.
- **An empty opening** (all of an entry's content is in its headword or a note): the row is the note's block alone (or the passage alone), with no leading "…".
- **The clamp, round 3:** the row is clamped to 4 lines. Matched words could still fall past the clamp: 8 opening words plus a long stretch from the first to the last match exceed 4 phone lines. So when the stretch from the first matched word to the last is over 12 words, the opening is left out and the row is `… passage`. The matched words then always come in the first ~3 lines.

`Passage` gains `opening: string` and `joined: boolean` (true when the window reaches into the opening), and the row is built from them.

**Fetching:** `textFile(n)` through `getJson`'s cache. A failed fetch is not cached; the row keeps the opening words, and no error is shown.

## 6. The result list (`searchview.tsx`)

- **Hits 1-10 (O1):** `searchText` fetches their text files in the same round as the snip files (still fetched for all 50 hits, as today: they are small, and they are the fallback). It returns the hits with their passages, so their rows never show the opening words first and the list doesn't flash at every keystroke.
- **The fallbacks (round 2):**
  - A hit whose passage is `null` (a headword-only match, common in the top 10) shows the null opening of section 5 (the text file's first 18 words).
  - A hit whose text file failed, or hasn't come within 1.5 s (a per-file timeout, so one slow file can't hold the list back), shows its snip, as today. Its passage is asked for again when the row is in view.
- **Hits 11-50:** the snip files as today; a passage replaces the words when the row comes within 600 px of the view.
  - One IntersectionObserver per SearchView (O3). A ref callback per row observes it on mount and unobserves it on unmount; the observer disconnects when the view unmounts.
  - The passages are kept in a map keyed by `hq` + id, cleared when a new `hq` arrives, so a late passage of an old query is dropped.
- **A note's passage** is its own block under the opening, with the note look of section 5.
- **The clamp:** the opening is clamped to 2 lines, and the passage (text or note) to 3. A matched stretch of over 12 words drops the opening, and the window ends 2 words after its last match (section 5), so the marks stay inside the clamp.
- **`firstHit` (R6):** holds `{ id, q, num? }` for the first text hit, so Enter opens it the way a click does.

## 7. Opening a result with the words marked

**The address.** `openResult(id, q, num?)` goes to `#/e/<id>?q=<query>`, with `&n=<num>` when the passage is in a note. The route parses `q` beside `n` (`route.ts`). Ctrl+click and the middle button open the same address in a new tab. An entry reached from a "ערכים" row (a headword match) opens as today, without `q`.

**The reader** (`app.tsx` entry branch):
- The matchers come from `prepareQuery(q)` plus `stop.json` (R3).
- The words are marked on both `open()` paths: the stored-place shortcut and the index row (R6).
- **`Reader.markWords(id, preds)`** (R4):
  - It wraps the article's matched words in `<mark class="qm">`, in its text nodes only, never across an element. A word split over elements (`<b>ה</b>אידיאה`) is matched per piece (O2).
  - When the first mark is below the screen, it scrolls so the mark stands a third down. It does the scroll itself and sets `pin = { el: first mark, top }` and `lastY`, as `open()` does, so `keepAnchor` holds the mark when neighbouring chunks or the font arrive.

**A note (R5).** `openNote(id, num, preds?)` marks a detached copy of the template's HTML before `ev.note`. The `<template>` itself is never marked, so a later tap shows a clean note. The card's DOM is never post-processed, and `SheetState` gains nothing.

**Afterwards.** The address drops `q` and `n` (`quietHash(entryHash(id))`), so Back and the tab keep the plain entry.

**Marks go at the reader's next `open()` (R9).** Each `.qm` is unwrapped and its parent `normalize()`d, so a later `markWords` sees whole text nodes again.

## 8. Tests (each fails without its part)

**webber** (`qa/web_check.py`, `check_text`): the files and their words as in section 3, on the spec and the full book (`check_web`).

**Unit, the matchers and the passage** (`site/test/passage.test.ts`, on the spec book, with a full-book suite when it is there):
- רשם marks הרושם; חוכמה marks והחכמה (R1);
- a stop-word-only query gives `null` (R2);
- a word found only in a note gives `where: 'note'`, its number, and the word in the text;
- a word far into a long entry (past 120 characters) is in the passage;
- two words, far apart and close together: the window holds both;
- a headword-only match gives `null`;
- the window ends 2 words after its last match; a stretch of over 12 words between the first and last match drops the opening;
- an entry with no text and a note match is the note block alone, with no leading "…";
- the opening: a match far into the text gives `opening … passage`; a match within the first 12 words gives one stretch from the text's start, with no "…"; a note match gives the opening, then the note block (label "הערה N", its own element);
- a headword-only match shows the text's first 18 words;
- an exact search marks only the exact form (and behind a prefix letter);
- a failed text fetch, then a working one;
- `prepareQuery` fetches no shard.

**Full book, with an independent oracle (R7).** For "לשם רמח"ל" (exact) and for 200 random text words (seeded):
- each hit's postings with field 1/2/3 for that entry (the shards themselves, not the matcher) say whether its words are in its text, sources or notes. These are the postings of the very terms `collect()` used for each word: its exact term, its variants, `~sk` and `sk`, and the completions walked up to MAXKEYS;
- every such hit must get a non-null passage holding a matched word;
- every hit whose only postings are field 0 gets `null`.

**Screens:**
- hits 1-10 render once: their first render already has the opening and the passage together, with no snip-only stage (asserted on the first render);
- a headword-only hit in the top 10 shows its opening words from its text file;
- a failed or slow (> 1.5 s) text fetch for a top-10 hit shows its snip;
- hits 11+ get theirs only when in view (an IntersectionObserver stub);
- the note label;
- a click, and Enter, go to `#/e/<id>?q=…` (and `&n=`);
- a late passage of an old query is not shown.

**Reader** (`reader.test.ts`, layer 2):
- `markWords` marks words of one article only and splits no element;
- after unwrap, the article's text nodes equal the original's (R9);
- the pin is the first mark;
- a note's card HTML is marked while the template stays clean.

**Route:** `?q=` and `?n=&q=` are parsed, and the address drops them after opening.

**e2e (full book):**
- a word found only in notes: its result has the note block ("הערה N", smaller than the row's text); a click opens the note's card with the word marked;
- at phone width (360 px), "לשם רמח"ל": every row's marks lie inside the row's clamped box;
- "לשם רמח"ל": the first result's text has both words marked; opened, a marked word is on the screen, and still is after the neighbouring chunks have loaded (R4).

## 9. Out of scope

- Ranking: the weights are already as #60 asks.
- "ועוד N ערכים" keeps its opening words.
- Marking words in the reader after a headword ("ערכים") match.

## 10. Changed while building (19/11/2026)

- **Strength.** A matcher says how strongly a word counts: 2 the word as typed (behind a prefix letter of the text, or
  completed when it is the last), 1 a looser form (the query word without its prefix letter, לשם → שם; another
  spelling). A window is scored by how many query words, then their strongest forms, then the matched words. The
  first look at the full book's rows for "לשם רמח"ל" showed "ושם ... ושם ... ושם" over the entry's one לשם.
- **What is marked** (`markerFor`): per query word, only its strongest form in the stretch (a row, an entry, a note).
  An opened entry's first mark was a bare "שם" above its לשם.
- One "…" between the opening and the passage (both printed one).
- The screens test of a failing text file stages the row without its words instead: the mocked search module keeps its
  file cache across tests. The failing fetch itself is in `passage.test.ts`.
