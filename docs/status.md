# Milon HaRe'aya: status and plan

*Updated 17/11/2026, night. Branch `pdf-revival`, nothing pushed.*

- **Preview link** (for the phone): https://milonhareaya--preview-uzu4bvad.web.app (until 17/12; each redeploy renews it).
- The main address, https://milonhareaya.web.app, stays empty until publication.

## Now

**Working on: the letter rail on phones** (your screenshot, 22:11). The work:
- Bigger letters.
- The finger slides along the rail, and a big bubble shows the letter.
- A rail in every alphabetical section, not only where the book has letter headings.

**Next, in this order:**
1. Source tags that hold only a mark: the webber fix is written; rebuilding the data and testing it remain.
2. Hover previews.
3. The phone's + tab button.
4. The נספחות contents. The webber code is half written: it splits at headwords, and it detects the contents list, but the two aren't wired together yet.

**Not committed:** `parser/src/webber.py`, holding:
- the half-done נספחות work;
- the punctuation fix.

**Last commit:** `40ff996`: search loads ahead; references inside cards work; browser tests can run against the preview link.

## Your requests (all of them, by date)

| # | Request | State |
|---|---|---|
| 1 | First screen: a clear table of contents, not the dedication; the front matter under one row | ✅ done, tested |
| 2 | Direction A, "Jerusalem ceramic" | ✅ done |
| 3 | "בעלי חיים" chosen again goes back to its start | ✅ done, tested |
| 4 | The mouse wheel over the contents column scrolled the text | ✅ done, tested |
| 5 | Search while typing lagged a letter behind | ✅ done, tested |
| 6 | The phone can't open the local link | ✅ the preview link instead |
| 7 | The preview link for longer than a week | ✅ 30 days, renewed by each deploy |
| 8 | Search on the deployed site: the first letters found nothing (found by the tests against the link) | ✅ done, tested |
| 9 | A reference inside a preview card did nothing ("דעת אלהים") | ✅ done, tested |
| 10 | Grey tags around dashes, periods and quote marks (the list of names in מחקרים) | ⏳ fix written; test next |
| 11 | **Letter rail:** too small on the phone; it doesn't always appear | ⏳ now |
| 12 | **Hover previews** (desktop): resting on a reference or a note opens its card | ⬜ next |
| 13 | **Tabs on the phone** aren't clear: a + beside the counter, like Chrome | ⬜ |
| 14 | **נספחות in the contents:** "פתח, א, ב" is unclear; the opening list of contents. Its four parts become headings and rows: מחקרים, כללים להבנה נכונה, פרושי מילים, שני מכתבים (מכתב א, מכתב ב) | ⏳ webber half done |
| 15 | **"שמות הערכים"** (the list opening מחקרים) goes into the side contents | ⬜ after 14 |
| 16 | Keep the icon's blue | ✅ |
| 17 | No iPhone browser tests now; after deployment | ✅ moved to "After deployment" |
| 18 | Every fix gets tests | standing rule |
| 19 | A bug the site exposes in the parse is fixed in the parser, so the PDF gets it too | standing rule |

## Plan to deployment

### 1. Polish
- [ ] 10, 11, 12, 13, 14, 15 above, each with tests.
- [ ] **The glossary** (פרושי מילים) is one entry of 54 terms today. Each term becomes its own entry, so search finds it. This comes with 14: an entry is cut where a real headword opens a line, in about 700 blocks of the book. Example: "מגמתם ותעודתם של ישראל" inside the block of ישראל.
- [ ] **For the Rav (next question batch):** should those part titles print as headings in the book too?
- [ ] **Fonts:** the page waits for Google's font stylesheet before it shows anything (5 s on a slow connection tonight). Load it without blocking, or serve the font from the site itself.
- [ ] **A pass over every screen in A:** settings, tabs, saved, history, night and sepia. Checked from screenshots.
- [ ] **Circle references:** unlinked ones go to 0 (our misses fixed, the Rav's slips listed for him), and an ambiguous circle shows all its entries.

### 2. Tests
- [ ] **Browser suite against the preview link** after every deploy (`MILON_URL=... npm --prefix site run e2e`). Tonight's run there timed out on a slow connection (the page itself took 3.6 s): run it again on a good one.
- [ ] **Browser suite, the rest:**
  - a throttled weak phone;
  - the service worker (update, offline);
  - Back and history;
  - no sideways scroll at 320-1280 px;
  - load budgets.
- [ ] **`site/test/devices.md`:** a checklist for real phones (Android, an old weak one).

### 3. Publish
- [ ] Redeploy the preview; you check it on your phone.
- [ ] Production: deploy to https://milonhareaya.web.app (I'll ask first).
- [ ] Before the first `git push`: rewrite the unpushed history so no commit holds book text (I'll ask first), then push.
- [ ] **Android app:** point it at the new site; the new icon (mipmaps, Play icon); the Play listing (screenshots, description, feature graphic); release.
- [ ] **iPhone:** "add to home screen" (the PWA), with a short how-to on the site.
- [ ] **Retire the old stack:** the 2022 EC2 app and the dead GitHub Pages site.
- [ ] **Announcements:** the Vikisheva copy; שלומי פנסטר; קובי מלצר.

### After deployment
- [ ] iPhone browser tests (Playwright's WebKit, about 150 MB): the suite as an iPhone too.

### Print (with the Rav, alongside)
- [ ] His answers to batch 3 (sent 17/11), then the real full PDF.
- [ ] Later, two volumes, the second numbered on its own.

### Close
- [ ] TODO sweep in the .tex and Python files. TODO comments stay; their status goes in a review file.
