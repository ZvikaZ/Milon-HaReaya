# TODO comments of deleted code (19/11/2026)

The user asked to throw away all redundant code (19/11/2026). These files went: the dead React site (`frontend/`),
the old Android WebView app (`android/app/src/main/java/.../MainActivity.java` and its toolbar; the app is now a
Trusted Web Activity), and parser files nothing imports (`OLD-main.py`, `db_updater.py`, `footnote_fixer.py`,
`misc.py`, `search_index.py`, `upload_google_play.py`, `test_logging.py`). Git history keeps them.

The rule is never to delete a TODO comment: so each is here verbatim, with its status. "Obsolete" = about code or a
service that no longer exists; "done" = the new site or the print pipeline does it (where).

## frontend/ (the 2024 React site over MongoDB)

| File:line | TODO | Status |
|---|---|---|
| App.tsx:1 | linter | obsolete (site/ has tsc + tests) |
| App.tsx:2 | page route | done: `site/src/route.ts` |
| App.tsx:3 | fix mobile layout | done: site/ is phone-first |
| App.tsx:4 | PWABBuilder (for mobile installation) | done: site/ is a PWA (manifest, service worker); Android = TWA |
| App.tsx:5 | lighthouse | open, for site/: the browser suite's load budgets (status.md, Polish 2) |
| App.tsx:6 | keep in git the mongo functions, for reference | done: git history holds `frontend/src/utils/api.ts` |
| App.tsx:7 | give error to http://localhost:5173/Milon-HaReaya/toc/doesnt-exist | done: site/ says "הערך אינו בגרסה זו של הספר" for an unknown entry (F7) |
| content-page.tsx:53 | I dont like this skeleton, I prefer to use transition, but they start too late and that's looks bad. | obsolete |
| main-layout.tsx:11 | other default page? | done: site/ opens at the dictionary's start or the saved place |
| main-layout.tsx:24 | maybe use Mantine's: Breadcrumbs , Anchor, Skeleton (w/ React Query) | obsolete |
| not-found.tsx:3 | beautify this | done: the Gone card (F7) |
| search.tsx:7 | show where the search result is from | done: F8, the words found and the section |
| search.tsx:8 | move search bar above page | done |
| search.tsx:9 | break large sections to smaller (such as אדם) (maybe not?) | done: an entry per headword line (`67cd329`) |
| search.tsx:10 | maybe replace the skeleton after loading section with highlighting the search result in there | done: F8 marks the words in the opened entry |
| search.tsx:12 | searching אשה fails, maybe because of ניקוד | done: site/ search normalizes points |
| search.tsx:13 | clicking the footnotes on search results - jumps to them - not good | done: F8 opens the note's card |
| search.tsx:14 | fix <a> warning in console | obsolete |
| search.tsx:15 | (?) focus on search input when search page is (re)loaded | done (phones: the page's box gets focus) |
| search.tsx:16 | when user deletes search query, return to original page | open, small: today an empty query shows the search screen's start |
| search.tsx:17 | more weight to complete word (אב should be better than אבנט) | done: completions weigh less than the word |
| search.tsx:18 | different weights for title, content, and footnotes | done: headword 10, text 1, note 0.5, source 0.3 (#60) |
| search.tsx:19 | NLP (or maybe using N-gram indexing is simpler and good enough) | open as #10/#11 (related entries, ask) |
| search.tsx:20 | replace deprecated MongoDB HTTPS Endpoints (by September 2025) | obsolete: no MongoDB |
| search.tsx:33 | returns a little bit more than needed... | obsolete |
| section.tsx:1 | show sources tooltip on hover | open: a source's book name on hover (F-list candidate) |
| api.ts:3 | cache it | done: the service worker |
| api.ts:16 | handle errors | done: site/ offline states |
| api.ts:19 | cache data (can use toc's first item's _id as indicator if need to refresh cache) | done: toc.json `built` stamp |
| api.ts:27 | refresh the token after 24H or so | obsolete: no API |
| api.ts:40 | really use it | obsolete |
| books-acronyms.tsx:102 | maybe return also whether it's harav, ratzia, or hanazir; and display it (font? italic? size?) | open: whose book a source is (with the tooltip above) |

## parser/src/OLD-main.py (the 2016 HTML/Solr main)

| Line | TODO | Status |
|---|---|---|
| 1 | add waiting cursor | obsolete |
| 2 | programmatically delete and create core; upload files; update solr index | obsolete: no Solr |
| 3 | add splash to android | done: the TWA's splash |
| 4 | Hebrew solr search | obsolete |
| 6 | check 'אשכח תמרי' - the link to 'משל עניינו של רבי מאיר' ; and many more links in this page | open with #25 (circle references) |
| 7 | fix new errors in file | obsolete |
| 8 | refactor, split to files, unit tests | done |
| 9 | why "Pashut" is unknown? | obsolete (format_classifier) |
| 10 | fix "FOOTNOTE undefined: af7 None  :  homo" | done (footnotes rewritten; bidi.py) |
| 12 | TEX: with new version, " looks different (it's curly) | done: texer's ״ |
| 14 | TEX: 'tex.full' line 8089 failure (8246) - because of "Vav" in "Otiyot" - need to delete previous line, and re-enter | done (Stam letters, `_stam()`) |
| 15 | TEX: Mehkarim UVeurim - handle style (w/o numbers...) | parser session to judge |
| 16 | TEX: add prefixes and appendices | parser session to judge (front matter is on the web: front.py) |
| 17 | TEX: clean milon.tex, handle koma recommendations | parser session to judge |
| 18 | TEX: make sure that "fake_subject_normal" is correct - currently different between HTML and LyX | done (`\מודגשגדול`, the Rav's answer 6) |
| 19 | TEX: make sure there aren't any "Takala" in .tex file | done: close_latex asserts |
| 20 | TEX: publish my Tex packages? | open (the user's call) |
| 21 | create indexes? (both before and after main text...) | open (print) |
| 23 | Clean 'UNKNOWN's and 'fix_sz_cs' | done (format_classifier) |
| 24 | verify that it's running on clean GIT clone | open |
| 26 | change 'is_prev_subject(..)' to correctly handle "Toar Shem Tov" - should be more freely checking | parser session to judge |
| 27 | otiyot - stam font | done (`\stamletter`) |
| 28 | pagination at end | obsolete |
| 29 | subject_light vs sub-subjet_light - wait for Rav's response | parser session to judge |
| 31 | subjects size in Mehkarim | parser session to judge |
| 32 | references numbering | done (noterefs.py) |
| 33 | search "Natziv" not working | open: check on site/ |
| 34 | Yud and Lamed in Psukim | parser session to judge |
| 35 | splitted bubject, like "אמר לו הקדוש ברוך הוא (לגבריאל° …" (the TODO quotes the whole headword, 24 words of the book: shortened here for the book-text guard; in full in `git show d6e57a2^:parser/src/OLD-main.py`, a file the guard allows) | parser session to judge |
| 37 | circles shouldn't be part of subjects (and what about parentheses?) | parser session to judge |
| 38 | "Mehkarim" - make links, check styles! | open with #25 |
| 39 | Change "opening_abbrev.html" styling | obsolete (front matter on site/) |
| 40 | handle footnotes' styles | done |
| 41 | "Ayen", "Re'e" - see mail from 22.1.16 | open: unknown, the mail isn't here |
| 42 | "all subjects" page | done: the contents and שמות הערכים |
| 44 | make headings to links | done |
| 45 | save current location (and history?, with back and forward?) - use HTML5 local storage | done: the reading place, history |
| 46 | search - results page - write first words of definition | done (F8: and the words found) |
| 47 | add letters to TOC | done: the letter rail |
| 48 | make smarter links on circles ('Oneg' with and w/o Vav, 'zohama' with Alef or He, etc.) | done: webber resolve() spelling rules |
| 49 | increase/decrease font size | done: the text size setting |
| 50 | make definition in new line? (without ' - ') | obsolete |
| 52 | replace menu with Bootstrap style menu | obsolete |
| 53 | Make index.html's links clickable, or copyable | done: links and "העתק עם קישור" |
| 54 | better icon | done: the new icon |
| 55 | iphone? | open: the PWA on iPhone (Publish) |
| 56 | GUI | obsolete |
| 107 | call page_loaded to update saved URL also in other links | obsolete |
| 274 | remove this (commented-out code) | obsolete |
| 319 | support showing more than 1 result (commented-out code) | done (site search) |
| 375 | investigate why it happens? (it's a single corner case, I think) (commented-out code) | obsolete |
| 483 | make sure it's not missing... (commented-out `add_running_tag`) | obsolete |

## parser/src/search_index.py (the HTML-era search index)

| Line | TODO | Status |
|---|---|---|
| 95 | now we ignore duplicates - do we want to keep them as well? | done: repeated headwords are `~n` entries |
| 100 | fix, or remove (`None subject`) | obsolete |
| 123 | fix (`learn_footnote: KeyError`) | obsolete |
