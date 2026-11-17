# Milon HaRe'aya: status and plan

*17/11/2026, evening. Branch `pdf-revival`, nothing pushed.*

## Where things stand

**The site** (`site/`, a static PWA). It runs locally with the full book; it is not published yet.

- **Look:** direction A, "Jerusalem ceramic" (קרמיקה ירושלמית):
  - cobalt and turquoise on glazed white, set in Frank Ruhl Libre;
  - letter tiles;
  - the bars stay in sight.
- **First screen:** a clear table of contents. The book's opening (dedication, approbations, prefaces, abbreviations, signs) is one row, "הקדמות". "התחל לקרוא" starts at the dictionary.
- **Reader:**
  - It opens exactly at the place, even when the web font arrives late or the text size changes.
  - A section chosen again goes back to its start.
- **Search** follows each letter at once. Older hits are dimmed until the new ones arrive, and a full word shows all its headwords.
- **Wide screens:** the contents sit in a column beside the text. The mouse wheel at the column's end no longer scrolls the text.
- **App icon:** ל1 is chosen, and its files are made.
- **Tests:** `uv run --directory parser python qa/check_web.py` passes everything:
  - 277 engine and screen tests;
  - 11 tests in a real browser (the installed Chrome, as a phone and a wide screen, on the full book);
  - the book-text guard;
  - the size budget (JS 18 KB, CSS 5 KB).

**The print PDF** is with the Rav: question batch 3 (Q19-23) was sent on 17/11, and his answers are awaited.

## Waiting on you

1. **The phone can't open the local link.** The computer's side checks out: Vite listens on all addresses, and the firewall allows node.exe. Two things to check:
   - Is the phone on the same Wi-Fi, "YairHatal", and not a guest network or mobile data?
   - What error does it show? "Timed out" means the router keeps devices apart. "Unreachable" means a different network.

   If it's the router, the way out is a Firebase preview link, which needs item 2.
2. **The Firebase project ID.** It sets the site's address. Then you run `firebase login` once (`! firebase login` here).
3. **The icon's blue** (#41587A) next to A's cobalt (#1E4D8F): align it, or keep it?
4. **iPhone tests in the browser suite** need Playwright's WebKit download, about 150 MB. Download it, or rely on a check on a real iPhone?

## Plan to the end

### 1. Polish (now)
- [ ] **נספחות:** its four parts, as its own contents list ("התוכן:") names them, become headings and the rows of the table of contents:
  - מחקרים;
  - כללים להבנה נכונה;
  - פרושי מילים (הרצי"ה טאו);
  - שני מכתבים, with מכתב א and מכתב ב in place of "פתח, א, ב".
  
  Today three of the four are only bold lines inside other entries. Done in webber, with tests.
- [ ] **מחקרים' list of entries** ("שמות הערכים:") goes into the side contents.
- [ ] **The glossary (פרושי מילים)** is one 54-paragraph entry today. Each term becomes its own entry, so search finds it.
- [ ] **For the Rav (next batch):** should those three part titles print as headings in the book too?
- [ ] **Hover previews** on wide screens: resting the mouse on a reference or a note opens its preview.
- [ ] **A pass over every screen in A:** settings, tabs, saved, history, night and sepia themes. Checked from screenshots.
- [ ] **Circle references:** unlinked ones go to 0 (our misses fixed, the Rav's slips listed for him), and an ambiguous circle shows all its entries.

### 2. Finish the tests
- [ ] **Browser suite (layer 4):**
  - a throttled weak phone;
  - the service worker (update, offline);
  - Back and history;
  - no sideways scroll at 320-1280 px;
  - load budgets;
  - WebKit, if item 4 is yes.
- [ ] **`site/test/devices.md`:** the checklist for real phones (Android, iPhone, an old weak one).

### 3. Publish
- [ ] Firebase preview link, then a check on real phones (you), then production.
- [ ] Before the first `git push`: rewrite the unpushed history so no commit holds book text (I'll ask first), then push.
- [ ] **Android app:** point it at the new site; the new icon (mipmaps, Play icon); the Play listing; release.
- [ ] **iPhone:** "add to home screen" (the PWA), with a short how-to on the site.
- [ ] **Retire the old stack:** the 2022 EC2 app and the dead site.
- [ ] **Announcements:** the Vikisheva copy; שלומי פנסטר; קובי מלצר.

### 4. Print (with the Rav, alongside)
- [ ] His answers to batch 3, then the real full PDF.
- [ ] Later, two volumes, the second numbered on its own.

### 5. Close
- [ ] TODO sweep in the .tex and Python files. TODO comments stay; their status goes in a review file.
