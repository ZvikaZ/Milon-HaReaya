# Plan: a headword row of several entries opens in place (5/12/2026)

The user, 5/12/2026, on the search screen for "דמיון": the first row reads "דמיון, ערכים כלליים, 2 ערכים", but a
click opens the first entry only, with no way to choose the second. Approved: a click on a row of several entries
opens it in place, listing each entry with its opening words; a click on one opens it.

## Today
`site/src/searchview.tsx`: `group()` folds suggestions with the same headword (quote marks aside) in the same
section into one `Group {hw, sec, id, n}`; the row is `<a href=entryHash(g.id)>` with `open()` (click, Ctrl+click,
middle button). `headRows` keeps 6 rows (3 when fuzzy). `lead()` gives Enter the first group's `id`.

## Change
1. `Group` gains `members: {id, idx}[]`, in the order the suggestions came (the first is `id`, as today). `n` stays
   (`members.length`).
2. A row with `n === 1` stays exactly as today (`<a>` + `open()`).
3. A row with `n > 1` is a `<button type="button" class="grp" aria-expanded>`: the same `.t` and `.s` spans plus a
   `chev` icon (turned when open). A click toggles it. No navigation.
4. Open: under the button, `<ul class="members">`, one `<li><a href=entryHash(id)>` per member with `open(id, hw)`
   (so Ctrl+click / middle button open a tab, as every result). Its text: the entry's opening words from
   `snippetsOf([idx...])` (search.ts, the same snip/ files the text hits use), cut by CSS to one line with an
   ellipsis; "…" while they load; an entry with no text shows its headword. Snippets are fetched on first open
   and kept per group for the life of the result list.
5. Which rows are open: `useState<Set<string>>` keyed by the group's first id, emptied when the query changes (the
   q effect). Several may be open at once.
6. Enter (`lead`) is unchanged: it opens the first group's first entry.
7. CSS (`styles.css`, next to `.sugg`): `.sugg button.grp` laid out like `.sugg a` (full width, no border/background,
   text-align start, inherits font); `.members` indented, each member link a lighter row with 14px text in
   `--ink`, one line, `text-overflow: ellipsis`. RTL by default.
8. Keyboard: the group button is focusable and toggles with Enter/Space natively; members are links.

## Tests (written first, failing on today's code)
`site/test/screens.test.ts`, "search as you type":
- find in the spec book a query whose `headRows` has a group with `n > 1` (searched for, the test fails if none);
  type it; the row is a `button.grp[aria-expanded=false]` with "N ערכים"; a click leaves `location.hash`
  unchanged, sets `aria-expanded=true`, shows N member links whose hrefs are the group's entries (each
  `entryHash`), each with a non-empty text; a click on the second member goes to its `entryHash`; a second click on
  the button closes it.
- a single-entry row is still an `<a>` (the existing tests: Enter, headwords first, keep passing).
- typing a new query closes an open group.

## Review 1: REJECTED; the fixes
- R1.1 HW (אמונה) is two entries in the spec book, so its row is now a button: the existing tests take a row as
  `ul.sugg > li > a, ul.sugg > li > button.grp` (ROW); the mark check reads `.t mark`; Enter expects
  `entryHash(headRows(HW)[0].id)`; Ctrl+click opens the row and Ctrl+clicks a member, and the middle button on the
  second member opens another tab (new assertions).
- R1.2 the `.sugg li` / `.sugg a` rules are scoped to `.sugg > li` / `.sugg > li > a`, so the members get none.
- R1.3 a member link is a block; its text sits in a block span with the ellipsis.
- R1.4 `e2e/store.shots.ts` opens אמונה's row and clicks its first member (the same entry as before).
- R1.5 `snippetsOf(idxs, strict)`: with `strict` a snip file that did not come rejects (not '' = "no text"); the
  row then names its entries by their headword and the next opening retries (`asked` reset). Unit test in
  `passage.test.ts` (search.ts is fresh there, so a failure can be staged; in screens.test.ts its files outlive
  the tests). The row is keyed by the query, so a late answer can only fill a row still on screen (`alive`).
- Notes taken: `aria-controls` to the list's id, the chevron `aria-hidden`, `.t { min-width: 0 }`.

## Review 2: APPROVED (no required fixes)

## Checks
`npm --prefix site test`, then `qa/check_web.py`, preview + `e2e:preview`, live + `e2e:live`. A screenshot of the
open group on the preview, narrow and wide.
