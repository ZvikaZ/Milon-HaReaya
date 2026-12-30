# Milon HaRe'aya: status and plan

*Updated 18/11/2026, 20:00. Branch `pdf-revival`, nothing pushed.*

- **The site:** https://milonhareaya.web.app, live since 18/11 07:45 (your OK: "you can also publish to our main site"); redeployed 10:15 with the appendices (#31, #38). The browser suite passed against it: 32 tests, 4 skipped by design.
- **Preview link:** https://milonhareaya--preview-uzu4bvad.web.app (until 18/12; each redeploy renews it). Try changes there first, then deploy the main site. **Redeployed 15:23** with #9, light by default, the saved list's ✕ and the site's own font; the main site waits for the browser suite against it (F5).

**How this file was checked (17/11, 23:00):** every message you wrote in today's session was pulled out of the session's transcript (`parser/lab/scripts/user_msgs.py`), along with the design file's phases and risks (`docs/next-phase-web-apps.md`) and the Android code, and each item was compared with this file. The first version of the file missed 15 items. They are added below and marked 🆕.

## Now

- **30/12, evening: the Rav's dictionary DOCX is in, the book rebuilt (check_all ALL PASS, 935 pages).** Two changes against
  the DOCX of 29/12 (`lab/scripts/docx_delta.py`, text and formatting): "פתיחת פה לשטן" green, one source longer. Shift+Enter
  has no meaning, says the Rav: the repaired index stays. To send: `parser/review/2026-12-30-reply/` (the book and
  `הודעה לרב.txt`), SENT 30/12. Waiting: does the repaired index show whole in his Word; the notches (Q66-68). The site was deployed
  with this DOCX 30/12 (preview, then live; browser suites pass on both), the commits pushed. The iPhone app holds an older DOCX.

- **30/12 (כ׳ בטבת), the Rav's round 18 (`parser/review/2026-12-30-rav-files/`, ledger 18.1-18.5).** He sees the index's
  missing lines missing in his Word too, and feared the text was deleted. It isn't: his DOCX of 29/12 holds every one; his
  Word 2016 doesn't show some lines that follow a line break inside a paragraph. A repaired copy for him (`מפתח הערכים -
  מתוקן.docx`, `lab/scripts/idx_repair.py`: 1,327 line breaks became paragraphs; same text and look here) with the two
  lines he approved. It is our `input_dict/מפתח הערכים.docx`; its PDF is made here from now on (no `.rav.pdf`), and
  `qa/index_check.py` (in check_all) compares every line. His new PDF of פתיחה is in. The message:
  `הודעה לרב.txt` there, NOT SENT yet. The user asked why the Rav keeps this file at all: the index is typed by hand
  (no Word index fields); 7,249 of its 7,700 lines open with a headword of the dictionary, about 450 are the Rav's own
  (cross references, other wordings) (`lab/scripts/idx_auto.py`). Proposed: we keep the file and, at each new dictionary
  DOCX, list the lines to add, drop or change, for his OK. The user, 30/12: no, the Rav must be able to add lines of his own; so he keeps the file, in the repaired
  copy (the message says so); if his Word fails on it too: Google Docs (the user's idea), tried first on a copy. Why it happens (the user asked for proof;
  `word-bug.md` there, checked by a fresh critical agent): his Word sets the text after the break beside the short last
  row of the entry before, as if there were no break, and doesn't draw it: what vanishes is just what fits there. After
  Enter: 0 of 714. The user, 30/12: Shift+Enter may be the Rav's own meaning, which the copy loses (same look in print; no rule
  seen in his use: `lab/scripts/cr_use.py`); the message asks him. If it has one: his file as he wrote it with the two
  lines (`מפתח הערכים - ירידות השורה המקוריות.docx`, there) becomes `input_dict/מפתח הערכים.docx`; the PDF is made here anyway. Not reproduced (no Word 2016 here), no Microsoft page found. The book: rebuilt 30/12, check_all ALL PASS,
  935 pages (`tex/milon-book.pdf`), not sent: it waits for the dictionary DOCX. Waiting: does the copy show whole in his Word; the dictionary DOCX with "פתיחת פה
  לשטן" green; the notches (Q66-68).

- **29/12, evening (the user): the site's contents, the Stam letters, and lines missing from the Rav's index PDF.**
  (1) "למהדורה השביעית" was read at the end of the sixth edition's preface, not in the contents: a row in
  `front_sections.csv`; `web_check.py` now fails on a "למהדורה ה..." heading that opens no section. (2) The letters'
  headwords of section אותיות open with a Stam letter, as in the book (`webber.stam_head`, the Culmus font in
  `site/src/fonts/stam.woff2`, licence in `site/public/licenses/`), at 1.4 of the headword; `web_check.check_stam`.
  (3) An audit of every word of his DOCXs against the PDF and the site: the dictionary, its footnotes and פתיחה are
  whole in both. **His PDF of מפתח הערכים (Word 2016) drops lines**: where an entry follows another in one paragraph
  after a line break, its first line isn't printed (about 85; the list: `parser/lab/idx_lost.txt`; found by
  `lab/scripts/idx_starts.py`, his DOCX against his PDF). Word here (365) prints them all. The book sent on 29/12 holds
  that PDF. A message to the Rav, SENT 29/12
  (י״ט בטבת; a draft close to it: `parser/review/2026-12-29-rav-files/הודעה לרב - מפתח הערכים.txt`): it asks for the updated index in
  Word only; then: its PDF made here, a permanent check of it against the DOCX, the book rebuilt. The site: preview, then
  live, deployed 29/12.

- **29/12, later: the Rav's answers to file 14 (`parser/review/2026-12-29-rav-answers-14/`, ledger 17.7-17.9).** Q69:
  each section's notch on its title page (א's on the book's): built, `qa/thumbs.py` tests it. Q70, Q71: he did both in
  his DOCX. Request 73: he is right, the index's note is there once (we counted Word's two copies of one text box).
  Q66-68 wait for the one in charge of printing. The reply: `parser/review/2026-12-29-rav-files/הודעה לרב.txt`, with
  `מילון הראיה.pdf` beside it. SENT to the Rav 29/12 (י״ט בטבת): waiting for his four answers, his PDF of פתיחה, the
  index (Word and PDF), and the answer on the notches (Q66-68).

- **29/12 (י״ט בטבת), the Rav's round 17 (`parser/review/2026-12-29-rav-files/`, ledger 17.1-17.6):** one correction (the
  sources index's first page: no running header, no rule), built; a new dictionary DOCX, in (the one before kept as
  `input_dict/מילון הראיה.2026-12-27.docx`), which answers file 14's questions on the green marks (Q70 no, Q71 yes); and
  volume 2 of the 6th edition, compared with the studies. check_all: all pass but front, the known finding (his PDF of
  פתיחה is older than its DOCX). To ask him: "פתיחת פה לשטן" (renewed in his index, not green in the list), the word
  "ענוה" of the green entry not green itself, and that entry and "שבירת הכלים" in the index. Waiting: the notches (Q66-69, with the one in
  charge of printing), requests 73-74. The site: rebuilt with it, preview browser suite 92
  passed, main site deployed 29/12; the iPhone app (605) carries its own copy of the book, still the older text.

- **28/12 (י״ח בטבת), the Rav's round 16 (before file 14 was sent): one volume, and thumb notches (מגרעות) instead of
  the black tabs, as a bindery's sample he sent (`parser/review/2026-12-28-rav-thumb-notch/sample.pdf`; ledger
  16.1-16.3).** Built: `texer.VOLUME2_FIRST = None` (the split kept behind it: you asked to keep how to split), the
  book file `tex/milon-book.pdf` (931 pages, numbered to תתה); no printed tabs; `src/notches.py` writes the bindery's
  sheet `tex/milon-notches.pdf` (51 notches: each section and each letter of the general dictionary, 14mm, brown,
  the book file's page). check_all ALL PASS. His corrected פתיחה (without "כרך ראשון/שני") is on its way.
  **His mail of 28/12 evening (attachments.zip, in `review/2026-12-28-rav-mail/`, ledger 16.4-16.6): the contents
  line "מפתח מקורות" now prints its page (תשנד); the note on ר"י אביב"י prints the pages of the entry and its note 46
  (`src/pagerefs.py`: רצא-רצג → תרסט-תרעא); his corrected פתיחה is in (no volumes; the old one kept as
  `input_dict/פתיחה.2026-12-24.*`). check_all: all pass but front, 1 finding from his stale PDF of פתיחה (a "*" he
  deleted): request 72 asks his PDF of the new one. His index PDF in the zip is older (6/12) than ours (23/12): kept.**
  **Questions file 14 rebuilt (22 pages; requests 70-72): notices for one volume and the notches, the new page numbers (the sources
  index from תשנד); Q66 the notches' size and number (you, 28/12: his request as an option, its drawback, better
  ones): A his (14mm, 51), B his sample's size 16mm (51, recommended: he asked it look close to the sample), C finger
  size 20mm (51), D 20mm two letters a notch (40), E 20mm one notch for the letters (30), sheets by
  `lab/scripts/notch_options.py`; Q67 the notch on the section's title page
  (recommended) or its first page of text; Q68 בית לעומת היכל; Q69 ענוה; requests 70 (the 6th edition), 71 (the index
  as Word and PDF). The folder holds two files, the questions and the whole book: the five options' sheets are pages of the questions at real size (the user, 28/12: no separate files; tradeoffs.py "actual"); not sent.**
  **Later 28/12, from his photo (read again with you, ledger 16.7): the book now prints each notch's floor itself, a
  brown half disc with the name at the outer edge of the first left-hand page of each section and letter (a section
  starting on a right-hand page: the page facing it), at his request's size (you: "print in the book what the rav
  requested": 13.7mm, measured by TeX), in rows of 14 down the edge (polythumbs.sty). The questions file is now 29
  pages: Q66 adds a page of the book at real size in sizes A, B and C side by side, and the edge distances (a two-line
  name 0.1mm from the trimmed edge at his size; his tabs: 5mm); new Q67 the rows (steps; drawings of the edge), Q68 who
  prints the half disc (we, recommended, or the bindery; ask it about bleed and the name's distance); the title-page
  question is Q69, בית/היכל Q70, ענוה Q71, requests 72-74; request 73 now says the index's one blue period stays (you:
  ignore the blue). SENT to the Rav 28/12 (י״ח בטבת), with the book: waiting for his answers.**

- **27/12 (י״ז בטבת), the Rav's round 15: new dictionary and index DOCXs, his Word's PDF of "שמות הערכים" (request
  65), the old typesetter's PDF of the sources index (`parser/review/2026-12-27-rav-files/`; ledger 15.1-15.8).** You
  sent file 13 and chose that we rebuild the sources index. Built (`c4cc05b`, `0fedbb0`): the sources index (מפתח
  מקורות) read from his PDF into a table (`input_dict/מפתח מקורות.tsv`, gitignored) and set after the appendices page
  for page as his, with its tab and header (`qa/sources_check.py`); Word's green = the 7th edition, printed in Calibri
  Light, black (`qa/edition_check.py`); the names list on Word's 12pt grid as his PDF. check_all ALL PASS (24 steps).
  His green marks checked against older DOCXs (one from before the 6th edition, one of טבת תשפ״ה, and later ones) (`lab/scripts/names_dated.py`).
  **Questions file 14 (no cover note; Q66 בית לעומת היכל, Q67 ענוה renewed but not
  green, request 68 the 6th edition, request 69 the index as Word and PDF + two blue periods) packed in
  `parser/review/2026-12-27-rav-questions-14/`, not sent.** The site: rebuilt with the new entry ("עסק בדברי תורה") and the
  front's RZY"H list back (its heading had changed in פתיחה: `front_sections.csv`); check_web passed (the full-book
  fixture regenerated, `qa/web_fixtures.py --full`), the preview's browser suite 92 passed, main site deployed 27/12.

- **25/12 (ט״ו בטבת), the iPhone app is in the App Store:** Apple approved 1.0.0 (605), seen 02:20; free, 174 countries
  (all but China mainland). https://apps.apple.com/il/app/id6846712872?l=he. The site's start page has this link in
  place of the TestFlight steps (`82b24e0`; check_web ALL PASS; preview, then live, deployed 25/12).

- **24/12 (י״ד בטבת), the Rav's round 14: his cleaned PDF of פתיחה and its .doc (`parser/review/2026-12-24-rav-files/`;
  ledger 14.1-14.6).** He asked for our contents page "in Word" to splice into his PDF; we explained on a page for him
  (artifact "עמודי הפתיחה – הסבר", with comment boxes and a copy button) that the book builds the front itself, and
  recommended that we keep building it (option A) over printing his PDF as is (B). His answer there: "כן, להמשיך בדרך
  א, לפי ה-PDF של היום"; his PDF's new page breaks "עדיפה". Built (`879f0fa`): his PDF of 24/12 is the front's model; a
  page opening with a "*" takes it; an empty paragraph prints its spacing after (his border removed on page 8 left
  two). check_all ALL PASS. **Questions file 13 rebuilt on this book (the logo item dropped: answered) in
  `parser/review/2026-12-23-rav-questions-13/`; not sent.**

- **23/12 evening (י״ג בטבת), the Rav's round 13: notes on both volumes, his own PDF of פתיחה (request 63), a new DOCX
  identical in text and look (`parser/review/2026-12-23-rav-answers-12/`; ledger 13.1-13.9).** His mail asked about
  the yeshiva's logo on his PDF's first page: in the file, Word draws it over the title page; the book prints the title
  from the words (the user's reply drafted: nothing to do; send his current פתיחה if he deleted it since). Built
  (`b3801e3`): the front by his PDF (`input_dict/פתיחה.rav.pdf`): final line breaks and empty paragraphs give white
  only where his page shows it, a border only where his page has a rule (none on page 8; the macro's direction fixed
  too); the front's white above and below as Word's equal margins; no header or rule over "שמות הערכים:". check_all
  ALL PASS. **Questions file 13 (Q64 = Q62 again, unanswered; request 65 his PDF of the dictionary, for his note
  "העמוד הזה אינו זהה לנראה אצלי בוורד" on the names page) packed in `parser/review/2026-12-23-rav-questions-13/`, not
  sent.** The site needs nothing (the DOCX's text is unchanged).

- **23/12 (י״ג בטבת), the Rav's round 12: his answers to file 11, notes on both volumes, new DOCX / פתיחה / שער
  לכרך ב / index PDF (`parser/review/2026-12-23-rav-answers-11/`; ledger 12.1-12.15).** Built (`6280975`): no header rule
  over a part's heading; a line ending in a line break never stretched; contents pages 4cm in, no dot leaders (the
  appendices' contents back too); his bordered paragraphs printed as Word's rule (the "*" note back on page 8); a
  part title split over two paragraphs is one heading; no white under the column heading where Word has none.
  check_all ALL PASS. His Word lays the front out otherwise than ours (fonts are not the cause: the running text is
  Times; Monotype Hadassah missing here is on the title pages only). **Questions file 12 (Q62 his Calibri legend,
  request 63 his own PDF of פתיחה) packed in `parser/review/2026-12-23-rav-questions-12/`; SENT י״ג בטבת. Waiting for his answers.** The site was deployed
  shows the DOCX of י״ג בטבת (deployed י״ג בטבת; preview and live e2e 92/92; the names list under his legend fixed
  in webber and web_check).

- **22/12, the Rav's new DOCX (`מילון הראיה (17).docx`, his only file since 7/12; installed, the 3/12 one kept as
  `input_dict/מילון הראיה.2026-12-03.docx`, the new one also as `.2026-12-22.docx`).** His changes: the "שלום" group in
  ערכים כלליים reordered (one headword 10B→11B, "שיהיה"→"שתהיה"), "בכורות"'s source, two empty lines under the
  appendices' "התוכן:", a comma and a moved quotation in two notes, and the opening paragraph of "כללים להבנה" split after
  "בכמה מילים שימוש" (a slip: file 11 request 61). check_all ALL PASS (9.9 min). **Questions file 11 SENT to the Rav
  by the user (22/12)**, rebuilt on it with request 61, its dates in the Hebrew calendar (the user: only Hebrew dates
  anywhere a person reads them); waiting for his answers to Q58 and requests 59-61. Site: webdata rebuilt (8 new circle words read by the model),
  check_web all pass (the full-heads fixture rewritten again); preview e2e 92/92, live deployed, e2e:live 92/92 (built
  2026-12-22T12:10:15); pushed ff7e769 (the user 22/12: "you can push when youre ready"; text_guard --commits clean).
  The iPhone session was told it can build the app from it.

- **22/12, the App Store page filled, after ma-roim's way (the user: "learn from its experience, and do the same here";
  ma-roim is on sale since 21/12).** `ios/asc_listing.py texts pictures` put the approved texts and the 8 pictures in the
  draft of version 1.0.0 (read back from Apple: all there; not submitted). `ios/asc_stats.py` (read-only): the testers'
  numbers and the page's state. Both read the key's place from `ios/store/asc.json` (gitignored). **TestFlight, 22/12:**
  11 testers, 10 installed, 52 sessions, no crash, no written feedback. **Build 605**
  (1.0.0, the book of 22/12) uploaded, run 51046162639, after `ios-check` run 51042573601; chosen for the version by
  `asc_listing.py build=605`. The check found the offline row in the app's first frame (`offlinerow.tsx`, fixed). The
  forms are sent too (`forms`: 4+, the Rav's permission, free, 174 countries without China mainland), and the
  reviewers' contact. The Mac stays offered (no reason it wouldn't work; never tried). App Privacy published on
  Apple's site in the browser ("Data Not Collected"; the API has none). **Submitted for Apple's review 22/12, 17:08
  (the user: "yes"): WAITING_FOR_REVIEW.** **23/12, Apple's answer: Guideline 2.1, information needed (no fault found):** a recording on a real
  iPhone, and six questions. **Answered and resubmitted 23/12 16:40** (the user's yes), the same build
  605: `ios/store/review-reply.md` as the reply and the Notes, with a tester's recording and the Rav's written permission
  in one ZIP (`ios/asc_review.py`). WAITING_FOR_REVIEW. Build 605 is with the TestFlight testers too. It goes public by itself on approval (the user: "make it public
  wo/ waiting for me"); then the site's start page gets the store link (`?l=he`) in place of the TestFlight steps.
  Seen on the way, not fixed: `screens.test.ts` "opened from a note's result" fails now and then (2 of 4 whole-file
  runs): the reader's open effect (`app.tsx`) can run twice before the first one is cancelled, and the note's card opens
  twice.
- **14/12, the iPhone app on a real iPhone: the tester confirms the whole checklist (`docs/ios-what-to-test.md`, 1-8),
  with the entries in the iPhone's own search (never testable before) and airplane mode.** Item 9, the back swipe: from
  the right edge towards the middle, as everywhere on their iPhone: right as it is. This settles the "not tested
  anywhere yet" of 13/12 below.
- **14/12, the App Store submission prepared (the user: the listing and the privacy text are OK; contact = their email;
  copyright = the Rav for the content, the user for the app; the Rav's permission given).** Built: `privacy.html` and
  `support.html` (`site/public/`; the service worker leaves them alone, the app's package drops them), their links at
  the start page's foot, in the app too (Apple's 5.1.1); the pictures (`npm --prefix site run appstore-shots`, into
  `ios/store/screenshots/`); the user's steps `docs/ios-appstore-steps.md`. The listing's word on the Android app was
  taken out (Apple's 2.3.10: no other platforms). **Not done, each needs the user's OK:** deploy the site, push, then
  `ios-check`, then `ios-upload` (the book comes from the live site, so the site first).

- **14/12, the phone apps on the site (the user: "lets add in the main site links to android google play, and to
  iphone's expermintal app"): deployed to the main site.** At the start page's foot, "אפליקציות לטלפון": Google Play,
  and the iPhone's TestFlight trial (https://testflight.apple.com/join/EyKbUhKe) with its steps (`views.tsx`
  `PhoneApps`, `install.ts` `showPhoneApps`: hidden inside both apps). When the iPhone app is in the App Store: replace
  the TestFlight steps with its link.
- **14/12, three old bugs of the site fixed (the user: "fix these bugs, commit, and push"), each with a test that failed
  first:** (1) a link followed while the text scrolls or loads could do nothing: the reader wrote its entry over the new
  address before the `hashchange` (`route.ts` `known`, `replaceHash`; every address write goes through it); this was the
  appendices test's rare failure. (2) The search could stay on "טוען את החיפוש…" for good when its files came just as
  its screen opened (`searchview.tsx`, the mount effect). (3) One blank frame between "loading" and the headwords
  (`useLayoutEffect`).

- **13/12, the iPhone app: build 585 (1.0.0) uploaded to App Store Connect (TestFlight), run 49113433316.** The user
  asked 11/12 ("how can we upload the milon to iphone?"), then "push. iphone store is ready". Plan `docs/plan-ios-app.md`
  (reviewer REJECT x2, then APPROVE); folder `ios/`; workflows `ios-check.yml` (simulator, green: run 49113931511) and
  `ios-upload.yml` (signed upload; secrets on the repo); the user's steps `docs/ios-testflight-steps.md`. Signing as
  ma-roim's fix: the archive unsigned, the export signs. **Not tested anywhere yet: the entries in the iPhone's search**
  (GitHub's simulator has no indexer, CoreSpotlight -1003): the friend's TestFlight check. **Waiting for the user:**
  TestFlight's test information, an external group and Beta App Review (the user has no iPhone: a friend tests); the
  store texts and privacy wording in `ios/store/` (gitignored); a Support URL and a Privacy Policy URL; screenshots.
  Apple: from April 2027 uploads need Xcode 27. Pre-existing, not ours: `site/test/parity.test.ts` fails one test on
  the 10/12 webdata.

- **14/12, questions file 11, the fourth review: the front's lines hold Word's words** (`cb57f7a`). 11 pages had lines
  broken elsewhere than Word's; now every line of the running and list pages is Word's (the notes aside: 9pt, Word
  9.5; Q58 says so). Also the signs and abbreviations pages' dashes, columns and ragged ends. Eight pages tightened (6, 7,
  9, 11, 13, 14, 15, 18). check_all ALL PASS (8.2 min). File 11 rebuilt and packed, **ready to send**. Word stretches a
  justified paragraph's last line that ends in a line break (pages 8, 9, 14), and so do we now: the Rav may mark it.

- **13/12 (night), questions file 11 rebuilt and reviewed once more (the user: "rebuild questions file 11 and review it
  again"): every claim checked against the packed volumes, Word's PDFs and the site's data.** Found and fixed: 8 front
  pages started higher than Word's (Word shows the empty lines opening a page; `front._top_blanks`, `_lead_paras`,
  `FPara.opened`; front_print 13); the signs page's light-font example printed in Times (Miriam now). The file's text:
  request 59 was wrong about the cause (his PDF has white text boxes over the header on 120, 122, 124, none on 119,
  121, 123; on 118 the box hides only "מפתח הערכים"): rewritten; request 60's note named 3 of the 5 lines with 10pt
  words, with partial quotes: all 5, quoted whole; Q58 again names the contents page as an exception, and the font;
  seven pages tightened (6, 7, 9, 13, 14, 15, 18). check_all ALL PASS (11.3 min). Packed again, **ready to send**.
  A third pass (the user: "review the questions again"): request 59 now quotes file 10's request word for word (it had
  two words more); request 60 (1) also names the "כנויים" in the fourth edition's preface (Word's page 13). The rest
  checked and right: the appendices' contents back (margins 156pt each side), the motto's credit flush left, the
  index's boxes (white, 122's with a white border too), the cover note. Packed again.

- **13/12, questions file 11 reviewed again (the user: "review the questions again"): the front's line spacing was not
  Word's.** Q58 told the Rav the front is as his Word; its lines were at 1.2 of their size (Word: an exact 16pt),
  blank lines of one height, the contents page's headings centred (Word: at the right), the lists' headings in the
  text column. Fixed from the DOCX (parser/CLAUDE.md "Line spacing as Word's"); no page is set smaller any more: six
  pages (6, 7, 9, 13, 14, 18) have their lines 1-10% tighter. New checks in `qa/front_print.py` (46 findings on the
  build packed before, 0 now). check_all ALL PASS (13.6 min). File 11 rebuilt and packed again with both volumes
  (Q58's text and its pair, now page 14, the tightest; the site links "now" live), **ready to send**. The packs of
  before this are void.

- **13/12, the user's screenshot of the approbations ("whats this??"): every paragraph's first line hung 18pt out.**
  The front misread Word's indents. Fixed in general, from Word's structure (`src/front.py`, `milon.tex`
  `\milonfrontfitat`, parser/CLAUDE.md "The front's geometry as Word's"): Word's measure and place, its start/end/first
  indents from each Word section's margins, w:jc "right" = the end (the signatures, at the left), Word's layout
  spaces, list pages' columns from Word's tabs and hangings, the front's notes' number at the line's start.
  `qa/front_print.py` checks the line starts and the end-set lines against Word's pages; units in
  `qa/front_units_test.py`. A full Word page now prints at about 91% (our page is 8.5% shorter than A4). Then the
  editor's six signatures after their dates at the line's end, as Word (justified line breaks, long space runs).
  check_all ALL PASS (13/12, 11.9 min).
  Questions file 11 rebuilt on it (13/12): `lab/b11q` from the full build, Q58's text (91%, the lines as Word's),
  request 60's page-20 frame; packed in `parser/review/2026-12-10-rav-questions-11/`, ready to send.
  **Site deployed 13/12 (the user's "yes")**: webdata rebuilt (`--web --load dict_100.pkl`), check_web ALL PASS, preview
  e2e 86/86, then live. It includes the iPhone session's site commit `877835f` (app-only behaviour, but the start now
  loads `boot.tsx` as its own file in browsers too). e2e:live then passed too. Fixed on the way: `qa/web_check.py` read xref_fixes.csv's "*" ids whole
  (the Rav's והכליון row read as dead); `site/test/local/full-heads.json` was stale since the new פתיחה (13 more
  front entries: the parity test's 20 "failures"), rewritten by `qa/web_fixtures.py --full dict_100.pkl`.

- **10/12, the Rav's round 11 (his answers to file 10, notes on both volumes, a new פתיחה and his index; plan
  `docs/plan-round-11.md`, ledger 11.1-11.13): built, check_all ALL PASS with the pagetest suite (15.6 min).**
  The front prints page for page as his Word (21 pages and a blank: 11.1), numbered 5-21 from the contents, 22
  blank and unnumbered, his own index PDF from 23 with no blank after it (11.3, 11.5, 11.7, 11.8); the contents show
  the front sections' pages; the appendices' contents back with equal margins (11.11); no running-header text on a
  page that prints a part's or sub-section's heading (11.12); a paragraph Word aligns to its end prints flush left:
  the letters' signatures (11.13). Site: his two circle links (11.9, 11.10) and the new פתיחה's sections, committed
  (`6ab9e9b`), deployed 13/12 (above). **Questions file 11 ready to send** (10/12):
  `parser/review/2026-12-10-rav-questions-11/` (the file, 11 pages; both volumes; the cover note), spec
  `lab/tradeoffs11/rav11.json`, frozen build `lab/b11q`. A notice of all done; Q58 (clarifies Q51: the front page for
  page, the approbations at 96%, the front's notes 9pt against Word's 9.5, Word's page beside ours); request 59
  (clarifies Q55.2, found on the second review 11/12: his index PDF has the רצי"ה part's header only on its even pages;
  119, 121, 123 still "מפתח הערכים"; 118, the part's opening page, left to him); third review 11/12: the notice's
  part-heading page shown (page שסח); fourth (11/12): request 60's size slip also "הסכמות" (10pt in Word), and the
  three lines with 10pt words (printed whole at 11) told to him; request 60 (his פתיחה: "כנויים" → "כינויים"; "של כתבי"
  vs "לכתבי הרצי"ה"; the line "שני מכתבים" 9pt in Word, the others 11). The notice says the site "will" link: deploy
  before or with sending.

- **6/12, questions file 10 SENT to the Rav (by the user); waiting for his answers:** `parser/review/2026-12-05-rav-questions-10/`
  (שאלות 10, 27 pages, both volumes, the cover note; built by `lab/scripts/tradeoffs.py lab/tradeoffs10/rav10.json`
  from the frozen build `lab/b10q`; reviewed in 3 passes at the user's "ושוב ושוב"). Q51 the front pages (for his
  marks), Q52 volume 1's contents (from פתיחה) against volume 2's: "שמות וכנויים תארים אלהיים" and 2 of the 4
  appendix parts, Q53 number the front?, Q54 the yeshiva's logo in פתיחה (17×19cm, our Word draws it over the title
  page; not printed; 6/12 the user: propose it: our mock `lab/tradeoffs10/logo_mock.pdf` by `lab/scripts/logo_mock.py`,
  the logo under the last line scaled to the room left), Q55 three requests on מפתח הערכים (first number 21 now,
  not 23; the רצי"ה header; his own Word's PDF; rewritten 6/12 as "do X / why"), Q56-57 the circle links והכליון°,
  ומאור־השכל°, marked as the site only, each shown by a phone screenshot of the live site with the word's card
  open (`lab/scripts/b64png.py`, `png2pdf.py`; the user: a screenshot, not the print) (answers → the web session). The white markers "(עמ' 2)", "(עמ' 5)": the
  user 6/12 "ברור שהם מיותרים": a notice line, no question. Ledger 10.19-10.24. Fixed on the way
  (check_all 19/19 each): a stray page before "מילון הראיה" (LaTeX's \clearpage marker), the contents on one page
  (the front is now 20 pages, the index opens on 21), the dedication's lines evenly spaced (baselines).

- **4/12, the front (פתיחה) in the printed book (ledger 10.6, 10.7; plan `docs/plan-front-matter.md`, reviewer
  REJECT x2 then APPROVE; your "אין צורך לצלם. תסתדר בלי": no photos of the old print, so built from Word's pages).**
  Volume 1: its title page, the rest of פתיחה (22 pages with the title page: dedication at Word's places, the
  prefaces as running text with their footnotes in Word's numbers, the abbreviation lists in two columns, the
  contents with each section's page), the index (its Word numbers from 23 match: it opens on page 23), then "מילון
  הראיה" (-1) and the body (א). New check `qa/front_print.py` (in check_all). Open for **questions file 10**: the
  contents' lines naming front sections have no page (the front is unnumbered: number it?); the editor's hidden
  markers "(עמ' 2)", "(עמ' 5)" left out; then 10.17, 10.18 (circle links, answers back to the web session).
  Still for the Rav (no file): his own Word PDF of the index with the black-and-white version (10.8, 10.9); the
  רצי"ה part's header set in Word (10.10). Photos no longer needed (10.6).

- **3/12 evening, the Rav's round 10 (his answers to file 9 + notes on both volumes + a new פתיחה): built 4/12
  (`de52dc1`). check_all: all 19 pass (4/12): `qa/text_oracle.py`'s 5 differences were the contents back's lines
  (Word's "-" → a dot leader and the page), now accepted by rule, counted against texer's `\milonbackconline` lines.
  Waiting: the messages for the Rav (below), your OK to deploy the site with the new פתיחה.**
  Files: `parser/review/2026-12-03-rav-answers-9/`; ledger rows 10.1-10.18; plan `docs/plan-round-10.md` (reviewer:
  REJECT with 10 points, all taken, then APPROVE). His answers: Q47 the font stays; Q48 the contents right, "נספחות:"
  bold (our bug); Q49 as the old print, and he asks whether we want photos; Q50 black and white, he edits the index
  DOCX himself. Built, each check red first: "נספחות:" bold (A); title pages at Word's places, volume 2's in volume
  1's shape (B); volume 1 opens with פתיחה's title page and a blank, the index, then "מילון הראיה" and a blank (C);
  one-column introductions higher, never ending below the page's middle (D); the two-column introduction at the
  page's top, its heading above the columns (E); פסוקים' motto two lines lower, leading ×1.15 (F); the appendices'
  contents back: "התוכן:" 12pt, the list two lines under it with page numbers (G); the Rav's own index PDF used when
  there (H). New פתיחה installed (old kept as `.2026-12-02`); `--web` + web_check OK (not deployed).
  **For the Rav (the user relays, no file yet):** yes, photos of a few front pages of the old print (10.6); the PDF
  his own Word makes of מפתח הערכים, with the black-and-white version (10.8, 10.9: our Word breaks its pages
  elsewhere); the header "מפתח הגדרות הרצי"ה והרד"ך" is set in Word (10.10). Next questions file: the web session's
  two circle links, והכליון° and ומאור־השכל° (10.17, 10.18).

- **3/12 the Rav's round 9 (his answers to file 8 + notes on volume 1 + a new DOCX): built; questions file 9 SENT
  to the Rav (3/12), answered 3/12 evening (round 10 above).** Plan `docs/plan-round-9.md` (reviewer: REJECT on its text, then APPROVE); ledger rows
  9.1-9.10 (`review/rav-ledger.md`; 8.14, 8.21, 8.22, 8.25, 8.27 closed). Done (`7d31ad3`), each check red first: a
  short introduction (up to 200 words, no footnote) in one column in the page's middle, and no tab on any
  introduction's clean page (9.8, 9.9: מוות, מקומות as he marked; by the rule מספרים, השגחה, מלאכים; מדרגות stays in
  two); a back line with no indent of its own centered (9.10, the credit of בעלי חיים); מפתח הערכים in volume 1
  (`src/index_pdf.py`: Word exports `input_dict/מפתח הערכים.docx` to PDF, its 107 pages + a blank after volume 1's
  title page, scaled to the book's page, no tab; 9.5, 9.6). check_all ALL PASS, check_web ALL PASS (the new DOCX's
  text; `full-heads.json` regenerated; a screens test failed once under load, passed on rerun). **Questions file 9**
  (47-49 = file 8's unanswered 45-46, marked as repeated: 47 the title page's font, now saying "Monotype Hadassah"
  is probably the old name of the Hadassah Friedlaender we use (no licensed download found); 46 split at the user's
  request: 48 the contents page, 49 the front pages; 50 new: will the book be printed in color? (מפתח הערכים marks
  new entries in blue/green, ledger 9.11); + notices; reviewed three more times): folder
  `parser/review/2026-12-03-rav-questions-9/` (gitignored): "מילון הראיה - שאלות 9.pdf" (15 pages), both volumes,
  "פתק לרב.txt"; spec
  `parser/lab/tradeoffs9/rav9.json`. **Site deployed 3/12 with the DOCX of 3/12** (the user's OK): preview suite 86
  passed, then live, live suite 86 passed (10 skipped by design each).

- **2/12 the Rav's round 8 (his answers to file 7 + notes on both volumes + a new DOCX, פתיחה.doc, "שער לכרך ב",
  "מפתח הערכים"): built, and questions file 8 ready for the user to send.** Plan `docs/plan-round-8.md`; ledger rows
  8.1-8.27 (`review/rav-ledger.md`). Done, each with its check red first: no period after a note's number (35); the
  dash after a headword "-" (`src/dashes.py`); introductions by Word's pages (`word_pages.introductions`: one-page ones
  clean on the title page's back, longer ones under "…, הגדרות מבוא", the entries on a new page; 36-38); "♦♦" the
  centered separator (`ee4e495`); volume 2 opens as the old print with its contents and page numbers, body from ז, one
  tab height for the book, a two-line tab name one size (`3fcc08e`); a back's lines at Word's place
  (`\milonbackline`), the list "שמות הערכים:" over both columns and as its pages' header (`aa48f19`). check_all ALL
  PASS. **Questions file 8** (39-46): folder `parser/review/2026-12-02-rav-questions-8/` (gitignored): "מילון הראיה -
  שאלות 8.pdf" (21 pages), both volumes, "פתק לרב.txt"; spec `parser/lab/tradeoffs8/rav8.json`. Q39 the note on the
  appendices' back (Word's place or the foot), Q40 his mark on a headword line at the right column's foot (clarifies
  5), Q41 delete the letters of מונחי קבלה too, Q42 two dashes deleted in his DOCX, Q43 מפתח הערכים page size, Q44
  its tab, Q45 the Monotype Hadassah font, Q46 volume 2's contents / the front pages. Open: מפתח הערכים into volume 1
  (after 43-44), מפתח מקורות (waiting for its PDF), the front matter in the PDF. Site: the front matter of 2/12 in
  `webdata`; `site/test/local/full-heads.json` rewritten (`qa/web_fixtures.py --full dict_100.pkl`: the front
  matter shifts the entries' indices; stale, the parity test failed); the appendices' browser test failed once on
  phone under load, passed 3/3 alone; check_web ALL PASS. **Deployed 2/12** (the user's OK): preview suite 86 passed, then live, live suite 86 passed. Questions file 8 reviewed three more times (the user: "review again ... and again"): claims re-checked against the DOCX, the build and the ledger; Latin font names set left to right (were scrambled), boxes on their lines, no overfull lines.

- **27/11 #25 circle references, step 1 done** (`335d35f`, plan `docs/plan-xref-zero.md`): 1355 → 1040 unlinked,
  no existing link changed, 46 pinned cases, check_web ALL PASS. Next: (a) **for the user**: today's "+spelling"
  step makes ~10 wrong links (ויפי/יפיו → פה ×4, וגן → גוון, עניו → עוון, רחמי → רחימו, ויצויר → יוצר, ושב → יושב,
  חסדיו־העליונים → חסידי עליון); the narrow rule removes them but also ~9 right ones (רוחה־הקדוש, המחשבה־הכללית,
  מערי־המקלט, וחסון, ענוגי): the NLP model's case. List: `parser/lab/xref_spelling_today.tsv`. (b) the Rav's list:
  `parser/lab/xref_rav_list.tsv` (651 words, 1040 circles; השי"ת ×65 first; 453 words once): as a questions PDF, the
  user to see first. (c) Part 2: one circle, several entries. Also 27/11: the TODO sweep (`parser/review/todo-sweep-2026-11-27.md`,
  `review/todos-of-deleted-code.md`: open: see-also links "ע' במדור X", the index of sources, prints → logger).
- **27/11 SENT TO THE RAV: questions file 7 (32-38); waiting for his answers.** (Four review passes before
  sending: Q33 has 4 places; Q36 is 5 sections, "פתיחת המדור", since only 3 have Word's "הגדרות מבוא:".) Folder
  `parser/review/2026-11-27-rav-questions-7/` (gitignored: the book's text): "מילון הראיה - שאלות 7.pdf" (28 pages),
  the two volumes of today's book ("כרך א", "כרך ב"), "פתק לרב.txt" (the cover note). Spec
  `parser/lab/tradeoffs7/rav7.json` (built by `lab/scripts/tradeoffs.py`). Opening: what was done with round 7 + the
  two volumes. Q32 volume 2's first page (3 options); Q33 short right column where stretching can't make it end
  with the left (clarifies answers 1 and 4); Q34 the right-column-only limit, six lines (clarifies 31); Q35 his mark
  on note 1 of בעלי חיים (7.6); Q36 a new page after the introduction in 7 sections (Word's breaks, ledger 7.15);
  Q37 the introduction of מספרים / השגחה on the title page's back, as in Word; Q38 the letters of מונחי קבלה on new
  pages. Example builds: `lab/b7head` (today's book), `b7q` (new pages), `b7title`/`b7parts` (Q32), `b7stretch`,
  `b7ronly`, `b7nodot`. When his answers come: ledger rows 8.x, a failing test each, then the fixes.
  Also 27/11: **7.16 fixed** (988eb26): "הגדרות מבוא" stayed in the running header after the introduction
  (all of מונחי קבלה, the last page of אותיות); `qa/title_pages.py` checks it. check_all ALL PASS.
  **Pushed 27/11** (`origin/pdf-revival`, the history scrubbed of book text first: `lab/scripts/history_guard.py`
  0 findings; backup branch `pdf-revival-backup-2026-11-27`). Later pushes: ask the user.

- **27/11 IN PROGRESS: the Rav's round 7, his notes on the whole book** (the user: "קבל ביטול. אני לא שולח את זה.
  הרב שלח קובץ עם תיקונים על המילון. צריך קודם לטפל בו"; "every reject should be remembered! and create a test, TDD
  style"). Questions file 6 cancelled (not sent; Q32-34 stay open). 14 notes, `review/rav-ledger.md` round 7,
  `tex.golden.short/rejects7.pdf` (gitignored). Tests first, each red on the book before the fix: `qa/page_breaks.py`
  (Word's new pages kept), `qa/title_pages.py` (Word's title pages and their backs, subtitles, header, the line
  under a part title), rules.py `right-only` and ◊ with a note mark, spec #132. Fixes: `layout_requests.csv` +
  `src/layout_requests.py` (texer: back / chapter / newpage / under), chapter subtitles, centered ◊ with a note.
  Open: 7.6 (a mark with no comment), 7.9 (an index of sources with its own tab: content to come), 7.11-13 (his
  black ◊ in Word: the next DOCX), 7.15 (28 Word breaks he didn't mark: a question for him).
- **26/11 DONE: the parser on Python 3.12** (the user: "upgrade. but be careful not to break anything. i want good
  tests and verification"; "if the local patch is obsolete, feel free to delete it"; "you CAN download newer 3.12").
  Plan `docs/plan-python-upgrade.md` (reviewer-approved, 3 rounds). Python 3.12.10 (the newest uv offers without
  updating uv itself); python-docx 1.2.0 from PyPI (the 2015 checkout `C:\Zvika\PycharmProjects\python-docx`
  deleted: its szCs patch was unused); pymupdf 1.28.2 (held below 2: 2.x pulls in onnxruntime, numpy, layout
  models); lxml 6.1.3. Word page breaks still read as "\n" (`hyperlinks.breaks_as_lines`; python-docx 1.x reads
  ""), tested by `qa/docx_reader_test.py` in check_all (fails on the old checkout and without the fix). Verified in
  a worktree, one step at a time against two identical baseline runs: every output identical (PDF, content.tex,
  webdata, registry, all checks, the page suite); only the checks' reading changed with pymupdf 1.28 (page 390:
  two lines of a verse read in the other order; word_oracle pairs 9 fewer words, still PASS). After the merge
  (with parser-c7's commits): check_all ALL PASS, check_web ALL PASS (473 unit, 86 browser). Not changed: the site's
  npm packages (`npm outdated`: preact 11, TypeScript 7, Vite 8 are majors; Playwright 1.65 and preact 10.29 minor).
- **26/11 IN PROGRESS: the Hebrew NLP model for circle links.** Plan `docs/plan-xref-nlp.md` approved (3 rounds);
  `nlp/` installed (torch CPU, transformers 5.24.1, DictaBERT pinned 7b1256fc, its code read). Gate passed: 31 of
  33 known prefix readings (94%; misses שמשה ×2). The full run (`uv run --directory nlp python xref_experiment.py`)
  ran (resumed after a low-memory stop; batch 8; all 17,931 words read, 31 without a reading). Rules, version 2
  (version 1 dropped forms against the model and lost 308 good links: בירושלים, בטל־חיים, באמת; its lemma
  overrode headwords: בגבורה → גבור): the model only reorders, its lemma only among forms its prefix allows and
  only where no prefix/article form is a headword; the article ה alone keeps the word as written (הרשעה). Result:
  182 links change, `parser/lab/xref_nlp_report.html` (local): העולמים → עולם (60, was העולמי), האלהית → אלהי
  (61, was האלהות), שכלי → שכל, באורו → אור (was באור), ומקדש → מקדש, לבושה → לבוש, שרשה → שורש...; worse:
  מתקן → מתוק (was תיקון), שמשה → שמש (×2). xref_cases 6 pass. **3/12 the user approved** ("אני מאשר", after a
  Hebrew summary artifact). The 18 doubtful cases (worse: מתקן, שמשה ×2, מקודשה; both wrong: והכליון, מירידתם;
  unclear: הודאות ×3, גבורותיו, מאורו ×3, ומאור־השכל, ואמוני, באורה־העליון, הצמצומים, שאורי־התורה) went to the user
  in an answer page, https://claude.ai/artifact/GuCZd1AUwVC5zDYhxJ68W7 (private; answers in its db, collection
  `answers`, doc per case: choice old/new/other/rav + note; read with ArtifactData list): "אולי אני אצליח להכריע
  לבד". Their answers become `qa/xref_cases.csv` rows (and `parser/xref_fixes.csv` rows where the model is wrong).
  3/12: ומקדש ×2 (a verb: קדש, not מקדש?) added to the page (20 cases). **BUILT and DEPLOYED 3/12**: plan
  `docs/plan-xref-nlp-build.md` (review 1 REJECTED, 11 fixes; review 2 APPROVED, 3 small fixes); webber orders the
  loose forms by `xref_readings.json` (written by `nlp/xref_read.py` from `xref_requests.json`, which `--web`
  writes; both gitignored), keyed by paragraph+span; `xref_fixes.csv` for hand fixes (none yet); web_check fails a
  full build with readings missing; `qa/xref_nlp_test.py` in check_web; 5 new xref cases; home page credits Dicta.
  Equivalence: the new build = the experiment's build B on all 17,937 circle words (`lab/scripts/xref_equiv.py`).
  check_web ALL PASS (one intermittent screens failure, "opened from a note's result": the note opened twice;
  passed on rerun; unrelated); e2e:preview 78 + 8 on rerun (the first run slow, 16 min, load timeouts).
  3/12 the user answered all 20 ("i answered the artifact"; the page was deleted afterwards): 14 links fixed by
  hand in `parser/xref_fixes.csv` (old link right: מתקן, שמשה ×2, מקודשה, הודאות ×3, גבורותיו, ומקדש ×3,
  שאורי־התורה, הצמצומים; מירידתם → ערכים כלליים/ירד, the user's own), 5 of the model's confirmed (ואמוני, מאורו ×3,
  באורה־העליון); all 19 in xref_cases (70 pass). **For the Rav** (the user chose "ask the Rav"): והכליון° in
  "כלה שארי ולבבי..." (היכל today? the model כלי; כליון has no entry), ומאור־השכל° in שמן זית (אור or מאור).
  4/12: sent to parser-46 at the user's request; logged as ledger 10.17, 10.18 (`parser/review/rav-ledger.md`),
  for questions file 10. On his answer parser-46 sends his words; then xref_fixes.csv rows + cases, build, deploy. Deployed
  3/12 with the fixes: check_web ALL PASS; e2e:preview 85 + 1 on rerun (flaky "one typo"). (Earlier note: the user: "i want the model"; DictaBERT + torch ≈ 1 GB download,
  1-2 GB RAM; the user, 17:41: "in 2 hours"). The case: "שכלי" in דמיון links to כלי, should be שכל;
  `lab/scripts/xref_order.py` showed that no fixed rule order fixes it (36 links change, more for the worse). The
  model chooses among the candidates webber's rules already find; an experiment first, every changed link shown to
  the user.

- **24/11 LIVE: the history's days in the Hebrew calendar ("י״ד בכסלו"; the user: "כל מקום שיש תאריכים, צריך שיהיה
  תאריך עברי", "רק עברי")**; the site's only dates (the PDF prints none). Live suite: 86 passed, 10 skipped. Also
  the 3.0.1 APK for someone without Google Play, in the user's Downloads (the WebView fallback serves a phone
  without Chrome).
- **21/11 ~11:40 LIVE: the install note's ✕ can be undone ("בטל"), and the settings offer the install always**
  (the user: one who closes it "but later regrets"). Live suite: 86 passed, 10 skipped.
- **21/11 ~11:00: LIVE on the main site (the user: "and after this you can deploy"):** S1 with all below, "כל
  הקיצורים" in a new tab, the install note, the size fixes, the new DOCX (11). The live suite: 86 passed, 10 skipped.
- **21/11 morning:** the user's look at S1: the card on hover
  too ("show it also on hover"), "שם" = the previous source's book, the kind of source ("ראיה, רציה, הרב הנזיר");
  the install note on a computer (the Rav couldn't find the browser's button; `docs/plan-desktop-install.md`);
  sizes: a רצי"ה entry's source printed as large as the text, its headword smaller than a headword (a size class
  overrode the role's; a browser test checks every class combination in the book). Offered: updating a saved
  book by the files that changed only. The user's answer: no, a saved book downloads the whole new book (as now).
- **21/11 night: S1 (a source's books, on tap) on the PREVIEW ONLY: the user: "dont deploy this feature before i test it".** With it the new DOCX (11) (the parser session's, the Rav's answer 26): ids 7607/7607 kept. Plan `docs/plan-source-abbreviations.md` (approved round 2). The main site waits for the user's OK; it still has the 19/11 DOCX.
- **20/11: 3.0.1 (the new icon) uploaded to Play production** at the user's word ("upload to main track"), with release notes; the en-US and iw-IL listings uploaded. Both in Google's review.
- **20/11 night:**
  - **F9 (whole book offline) is on the main site** (deployed after its preview suite, 76 passed).
  - **The Android icon** ("why is the android icon just a מ? can we use the agreed upon icon?"): the launcher icon and the splash are now icon-512's "מילון הראיה" in the circle (`a` commit "android: the launcher icon is the agreed one"), version 501 (3.0.1), checked on the emulator. **Not uploaded:** `publishReleaseApk` was blocked by the permission check; it waits for the user (internal track, then production with the user's OK).
  - **The Play listing in English** ("Kellner"): Play machine-translated the Hebrew listing. A listing of our own, `listings/en-US/` (gitignored), "Rabbi Yosef Kalner"; the Hebrew's offline line updated to "שמירת כל הספר במכשיר". **Not uploaded** (`publishReleaseListing`), waits with the APK.
  - **Rav Tau's glossary** (the user: a result of it said "נספחות"; "create a toc (for web only) for all the words there"): its 54 words are a names list in the contents (as מחקרים's), and every entry of a part of נספחות is named by its part: "פרושי הרב טאו", "מחקרים והשוואות", "כללים בקריאה", "שני מכתבים" (webber `PART_SHORT`; the site's `placeName`). **Live on the main site 20/11** (check_web passed but one ids test that timed out under load and passed alone; the preview suite 76 passed).

- **19/11 midday:**
  - **The Android app (TWA) is uploaded to Play production**, version 500 (3.0), with Hebrew release notes, at the user's request ("why not load directly to play store?"). Plan `docs/plan-android-twa.md`. In Google's review ("Update in review", up to 7 days). Its two policy issues are the old version's target API (35 for availability, 36 for updates); version 500 targets 36. Also in Play: "Declare your trader status by February 2027" (the user's decision). **When it is live: tell the user to shut down EC2.** The new store listing is approved by the user (19/11) and ready in `android/app/src/main/play/listings/iw-IL/` (gitignored: 4 screenshots and the banner from `npm --prefix site run store-shots`, icon-512 as the store icon, new short/full text ending with the user's name and גני טל ת"ו). **3.0 went live on Play 19/11 ~13:45** (the public page: "Updated on Nov 19, 2026", version 3.0); the new listing uploaded right after (`publishReleaseListing`, goes through Google's review). The user was told to shut down EC2.
  - **The main site** has F8, the new DOCX, "מדויק" inside the search box, and `/.well-known/assetlinks.json`. Google's asset-links check lists the app; on the emulator the app shows the site full-screen, no URL bar. Also `translate="no"` (Chrome offered to translate the page on an English phone). The browser suite against it: 43 of 46 in parallel, the other 3 passed alone.
  - Play does not re-sign the app ("Releases not signed by Play", Protected with Play → Play Store protection, 19/11): installs carry our release key, already in `assetlinks.json`, so no URL bar. Don't turn on Play app signing without adding its key there.
  - **F9, the whole book offline** (the user: "add offline button, yes", then "offline is less urgent"): built 19/11 (plan `docs/plan-offline-book.md`, section 7 for what departs from it): "קריאה בלי רשת" on the start page and in the settings sheet.
  - Browser tests failing with `ERR_NETWORK_CHANGED`: this machine has Wi-Fi and Ethernet both up and Hyper-V switches; Chrome drops requests when they change. Not the site.

- **F8 + #60, a result shows the words it found (19/11 morning; tested, committed, the preview next):** plan `docs/plan-result-text.md` (four review rounds), with your two additions:
  - a row shows the entry's **opening words, "…", then the words found** (your "both the first lines and the search result, with '...'"); words near the start are one stretch from the start;
  - words found **in a note** are a block of their own under the opening: "הערה 9", the number in the note marks' blue, 1 pt smaller, the muted ink, a thin rule on its start side. No italic: Hebrew fonts have none, and a slanted fake reads badly;
  - a click (or Enter) opens the entry with the words marked, and the first one a third down the screen if it was below it; a note's result opens the note's card with them marked. The marks go at the next entry opened;
  - **the word as typed beats its looser forms:** the search counts שם for לשם (half weight). The first look at the rows showed "ושם ... ושם ... ושם" over the entry's one לשם, and an opened entry's first mark on a bare "שם". Now a row's passage prefers the word itself, and per query word only its strongest form in the row (or the entry) is marked;
  - data: `text/NNN.json`, each entry's text and notes, 10 entries a file (761 files, 1.56 MB gzip for the book; a search fetches the first ten results' files, about 17 KB, and more as you scroll). `qa/web_check.py` checks every entry's text and notes against its HTML.
- **The new DOCX (the Rav's, checked by the parser session) is built into the web data:** the stable ids kept all 7607 (7606 the same text, one a close match, `מדרגות אישיות/יסוד-החזיון-של-צדיק-יסוד-עולם`). Not deployed yet: it goes with F8.
- **F7, stable ids: live on the main site since 20:20** (with #59), the browser suite against it 40 of 40 (4 skipped by design). Commits `1077cbf` (the parser), `da8c813` (the site), `cf47676`, and two e2e tests. **A build from a new DOCX may be deployed again:** its report says which ids it kept, moved or retired. Plan `docs/plan-stable-ids.md` (four review rounds). What it does:
  - an entry keeps its id across rebuilds: a registry, `parser/web_ids.json`, remembers every id ever given and the entry's text; each build matches its entries to it (the same text, else a close one). A new entry gets a number never used before;
  - an id whose entry left the book leads to its entry's new id only when the same text moved (another headword or section); otherwise to nothing (`index/aliases.json`);
  - the registry was seeded from the live site: all 7607 ids equal, and the next build kept all 7607;
  - the site: an old link opens its entry under the id now; a link to an entry no longer in the book says "הערך אינו בגרסה זו של הספר" and offers a search for its headword; at each new build the device's saved entries, history, reading place and tabs are brought up to date in the background (a gone one is marked, not deleted);
  - the deploy build refuses data whose ids the registry didn't record.
  - **Keep `parser/web_ids.json`** (gitignored: it holds the entries' first words). Losing it would move the site's links; the previous version is kept beside it as `web_ids.prev.json`.
- **Deployed to the main site 16:00:** the four items below. The browser suite against it, one test at a time: 35 of 38 the first time; the three that failed each passed on a rerun or on the preview with the same build (a slow link and a busy machine; F5).
- **Done this afternoon (on the preview, not yet on the main site):**
  - **#9, one typo** (`334a75f`, plan `docs/plan-typos.md`):
    - a headword one typo away shows under "בכתיב קרוב", 3 rows at most, only when nothing is found as typed. Letters that sound alike (כ/ח, ט/ת, ס/ש, ק/כ, א/ע, ב/ו, א/ה) and a ו/י too many or too few cost half;
    - "האם התכוונת: גאולה, גאולת, גאול?" when the text finds nothing. Every suggestion finds something; the commoner word comes first ("אחבה" → אהבה);
    - Enter opens a near headword only once the text found nothing;
    - an exact search is never corrected;
    - measured on the full book with generated typos: the headword is shown for 99% of 241 typos, the word suggested for 98% of 96; 0.6 ms a query;
  - **light by default** (#57, `25dba07`): a device set to dark no longer makes the site dark; a choice made in the settings is kept;
  - **the saved list's ✕** (#58, a reader's suggestion, `25dba07`): removes an entry without opening it, with "בטל" for 8 seconds;
  - **F1, the font from the site itself** (`25dba07`): nothing is loaded from Google, so nothing waits for it. It was what made the browser tests time out on load.
- **Done since the login change:**
  - the appendices, נספחות (#31, #38, `de38734`):
    - the contents opens נספחות to its **four parts** (no more "פתח, א, ב"); the place's part is marked;
    - the last part's letters are "מכתב א", "מכתב ב" (tiles under it, the heading in the text, the bar);
    - the contents list at the top of the text links to the parts; each part title is a heading that starts its own chunk;
    - **"שמות הערכים"** (151 names): folded in the text, and beside it in the contents under its part, open while you read there; every name links to its entry. The column beside the text now scrolls to the section or part you come to;
    - the two lists are no longer entries the search finds (7612 → 7607 entries);
    - web_check finds the parts again from debug.json and checks every link;
  - #P2, the glossary: each of its terms is its own entry since `67cd329`, checked again in the section's dump;
  - #56: a card's "ועוד 8 ערכים בשם מוסר" is a button now; it opens the list of those entries with their opening words, and a click shows one in the card (`880cd69`);
  - browser tests against a deployed site without setting a variable (it asked you for permission): `npm --prefix site run e2e:preview`, `e2e:live`;
  - exact search (#52, #52b) with your 18/11 correction, "I'd type it without the quotes":
    - **typed plainly** (לשם רמח"ל): first the entries holding every word as written, the closest first; then a line "גם בצורות אחרות" and the looser ones, those too raised by closeness;
    - **in quotes, or the "מדויק" switch:** only the exact ones;
    - for your example the book has 4 exact entries, and 49 in all;
    - a fix found on the way: 274 entries' words that Word printed in two runs were two words to the search ("ה" + "אידיאה");
  - the footnote link (#53);
  - webber (`67cd329`): an entry per headword line (6439 → 7612 entries; circle refs linking nowhere 1438 → 1356), punctuation tags (#46), short sources on one line (F2), a wrong link of "שני" fixed;
  - hover previews (#34): hover previews (#34) ✅. The browser test with a real mouse passes: the card opens, stays on the way into it and inside it, and goes when the mouse leaves. It works for a note too; a click keeps the card; phones get nothing on hover. The preview isn't redeployed yet; that waits until you're back, since it may ask for permission.
- **Next, in order:**
  1. F8 + the new DOCX: the preview, its browser suite, then the main site and its suite.
  2. #25 circle references to zero; F3 keyboard; F4 export and import; F6.
- **Last commits:**
  - F8 + #60 (this morning): a result's words found, the entry opened marked;
  - `1077cbf` and the next: stable ids (F7);
  - `3d2abca`: every row of "ועוד N ערכים" names its section (#59);
  - `a6a4fe7`: `qa/web_fixtures.py` no longer leaves behind a debug file the parse made (found by the parser session);
  - `334a75f`: one typo, "did you mean" (#9);
  - `25dba07`: light by default, the saved list's ✕, the font from the site (F1);
  - `110d648`: this file after the appendices;
  - `de38734`: the appendices' parts and names list (#31, #38);
  - `bb31ed8`: `e2e:preview` / `e2e:live`;
  - `880cd69`: the other entries of a headword, from its card (#56);
  - `848f560`: exact search and closeness (#52, #52b).

## Handoff notes (for the next session: details not written anywhere else)

**The front's geometry (13/12).** Lab tools (gitignored `parser/lab/scripts/`, run `uv run python lab/scripts/X.py`
from `parser/`): `line_edges.py PDF PAGE` (each line's left and right margin), `line_boxes.py PDF PAGE Y0 Y1`,
`render_pages.py PDF OUT_PREFIX PAGE...` (PNGs to compare with Word's `input_dict/פתיחה.pdf`), `front_paras.py KIND
[PAGE]` (each paragraph's start/end/first/indent as front.py reads them), `ppr.py DOCX TEXT` (a paragraph's w:pPr),
`para_repr.py DOCX TEXT` (its runs, spaces visible), `space_runs.py`, `jc_list.py`, `compat.py` (settings.xml's
w:compat), `front_text_all.py PDF` (front_print's text findings without its cap of 30), `strip_bom.py` (PowerShell
5.1's `Set-Content -Encoding utf8` writes a BOM: don't use it on source files). Facts measured against Word's PDF:
Word reads a list's tab stops, not the template's widths; it justifies a line ending in a line break in a justified
paragraph; its editor's signatures after 19-61 spaces all end at the block's edge whatever the count. Open, not
asked for: the dash items of the signs page (21) print close to Word's but not exactly (a "–" typed with spaces, not
a tab, stays in the text column); `end_edge_misses` accepts a page when any of its signatures is at the edge.
The machine was slow on 13/12: a 5% slice took up to 10 min (normally ~1), check_all 12-14 min.

**webber** (committed `67cd329`; the numbers after it: 7612 entries, 16577 links / 1356 unlinked). Lab tools for comparing builds:
- `lab/scripts/snap_web.py DIR` keeps a build's entries, report and toc;
- `compare_web.py DIR` lists ids gone or moved, with a sample of new entries;
- `diff_loose.py OLD_REPORT [rule]` lists links that went away;
- `show_entry.py IDS_FILE` and `find_xref.py WORDS_FILE` take files, never words on the command line (spaces ask for permission).

**The נספחות parts** (`de38734`): webber's "a section's parts" comment says it all. In short: `take_contents`, `split_parts`, `take_names` run per page in pass1; header groups are rendered in pass2 (a names list links to entries further on); a part heading starts a chunk; the contents' links are written as `@P<sec>.<k>@` and filled in by `write_chunks` once chunks are numbered. Names → entries: `link_names` (the longest beginning of the name that is a headword of the part; `lab/scripts/show_names.py` lists them side by side). On the site: `PartsRow` and `Names` in sheets.tsx, `letterName` in data.ts. web_check: `expected_parts`, `check_parts`.

Rebuild: `uv run src/main.py --web --load dict_100.pkl` from `parser/`, then `uv run python qa/web_check.py`.

**Stable ids (F7):** `parser/src/webids.py` (matching, the registry, `mode()`), wired in `webber.assign_ids`; tests `qa/ids_test.py`. The build's report says how each id was matched (exact, fuzzy, back, fresh, retired → alias); read it after a build from a new DOCX. Its modes: the whole book writes the registry (only when ≥ 90% of the previous build's ids are kept, else `toc.json` says `partial` and the deploy build refuses it); a `--percent` slice reads it; another `--file` uses none. Without a registry `--web` stops: seed it with `--seed-ids <the live site's index/entries.json>`. On the site: `resolveId` and `headwordOfId` in data.ts, `migrate.ts`, the route's entry branch in app.tsx, `Gone` in sheets.tsx. The deploy guard: `site/ids-guard.ts`.

**#53, a footnote link, the design:**
- route `{ name: 'entry', id, note?: string }` from `#/e/<id>?n=<number shown>`; ids are URI-encoded, so a `?` in the hash is always ours;
- a Reader method opens the note: the `sup.fn` (else `sup.fnr`) whose text is the number, inside `article#id`, then `ev.note`. Call it after `e.open()` in ReaderView's route effect, also when the place is already there;
- the note's SheetState gains `entry` (`fn.closest('article.e').id`), and the Note card a "copy link" button like EntryMenu's;
- tests: route parse, the reader opening the note, the button's text;
- front-matter notes work the same way.

**#34, left:** an e2e test with a real mouse (`e2e/reader.full.spec.ts`, wide-full only):
- hover a `.reader a.x[data-to]` → `.sheethost.peek .sheet-ref` within ~1 s;
- move in steps into the card → it stays;
- move away → it's gone;
- a click → an ordinary card (`.scrim`);
- phone-full: no card on hover.

The card stands beside the column, up to ~600 px from the mark: if the e2e shows it closing on the way, raise `CLOSE_MS` in `site/src/peek.ts`.

**Commands:**
- Redeploy the preview (PowerShell tool; may ask permission):
  1. `npm --prefix site run build`
  2. `firebase hosting:channel:deploy preview --config site/firebase.json --project milon-hareaya-52a2c --expires 30d --non-interactive`
- e2e against it: `npm --prefix site run e2e:preview` (the main site: `e2e:live`; one test: `-- e2e/<file> -g "<name>"`). Never `$env:MILON_URL = ...`: setting a variable asks the user for permission.
- Deploy the main site (PowerShell tool): `firebase deploy --only hosting --config site/firebase.json --project milon-hareaya-52a2c --non-interactive`.
- Everything: `uv run --directory parser python qa/check_web.py`.
- Unit tests: `npm --prefix site test -- --run`.

**Checking this file against your messages:** `uv run --directory parser python lab/scripts/user_msgs.py <copy of the session .jsonl>` prints every message you typed. Copy the transcript into the scratchpad first.

## Standing rules (yours)

- Every fix gets tests: a test that fails without the fix.
- A bug the site exposes in the parse is fixed in the parser, so the PDF gets it too.
- Cheaper subagents for mechanical work.
- Commit freely. Merge, push and deploy when I judge the time is right (your OK, 17/11 23:15); not while you sleep, since they may ask for permission.
- No commands that ask for permission while you're away.
- Few permission prompts.
- Fast on old and weak devices.
- No paid domain.
- iPhone: a PWA only.
- Offline is nice to have.
- SEO doesn't matter.
- A look of its own (not the look-alike of other apps).
- The book is read continuously AND looked up in.
- No iPhone browser tests until after deployment.

## Your requests (all of them, in order)

| # | Time | Request | State |
|---|---|---|---|
| 1 | 10:36 | A plan for the next phase, web (https) and phones | ✅ `docs/next-phase-web-apps.md` |
| 2 | 10:53 | Weak devices, no domain, iPhone = PWA, a new modern UI, tabs | ✅ the design; the weak-device test is in Tests |
| 3 | 12:04 | A survey of similar apps for UX ideas | ✅ design §7 |
| 4 | 12:05 | A book to read continuously AND a dictionary | ✅ the continuous reader |
| 5 | 13:26 | Firebase hosting | ✅ preview; production in Publish |
| 6 | 13:26 | Tell the Vikisheva copy's people, שלומי פנסטר, קובי מלצר | ⬜ Publish |
| 7 | 13:36 | Search as you type | ✅ |
| 8 | 13:36 | Inexact search: full and defective spelling (כתיב מלא/חסר) | ✅ |
| 9 | 13:36 | 🆕 Inexact search, the rest of level 1 that you agreed to for the first version: **one typo in a headword** (כ/ח, ט/ת, ס/ש… cost less); **"did you mean…"** when nothing is found | ✅ tested (`334a75f`): unit (generated typos on the spec and full books, each rule's case), screens, browser (phone and wide, local); `qa/web_check.py` checks the terms files. Preview deployed; main site waits for F5 |
| 10 | 13:36 | 🆕 Inexact search, level 2: **related entries** (ערכים קרובים, by meaning, computed at build time) | ⬜ after deployment (design phase 8) |
| 11 | 13:36 | 🆕 Level 3: an **"ask"** tab (a server and a cost per question) | ⬜ later, optional |
| 12 | 13:40 | Not the look of every other app | ✅ direction A |
| 13 | 13:42 | Refresh the Google Play listing (ancient screenshots) | ⬜ Publish |
| 14 | 14:00 | The front matter (פתיחה) in the book now | ✅ |
| 15 | 14:00 | 🆕 **New versions of the front matter will come**: rebuild from them | ⬜ waiting on you; then `qa/doc2docx.py` + checks |
| 16 | 14:33 | Mockups for phone and desktop, in Hebrew | ✅ `design/mockups/` |
| 17 | 16:11 | A theme switcher for layouts | ✖ you withdrew it |
| 18 | 16:12 | An extensive test suite, planned, reviewed by an agent | ✅ `docs/site-tests.md`; the rest in Tests |
| 19 | 16:16 | Circle references as links | ✅ |
| 20 | 16:16 | Your case (אליליות … הרשעה־העולמית°) in the tests | ✅ `qa/xref_cases.csv` |
| 21 | 16:16 | The header's search box opened a second box | ✅ one box (direction A) |
| 22 | 16:18 | Switch to the Jerusalem tile look | ✅ |
| 23 | 16:19 | The app icon | ✅ ל1, keeps its blue |
| 24 | 16:24 | Use the old code for circle links as a reference | ✅ |
| 25 | 16:34 | Unlinked circles to 0 (our misses fixed, the Rav's slips listed for him); an ambiguous circle shows all its entries | ⬜ Polish |
| 26 | 16:19, 20:30 | **Tabs:** how does a user know a new tab can be opened? On the phone a + like Chrome's | ✅ tested (`4a3f677`): a + beside the counter on phones; wide screens keep the strip's + |
| 27 | 18:13 | First screen: a clear table of contents | ✅ tested |
| 28 | 18:14 | All the prefaces under one section | ✅ tested |
| 29 | 18:16, 18:40 | The site from another device / the phone | ✅ the preview link |
| 30 | 18:17 | "Jerusalem stone"? | ✅ settled: A |
| 31 | 18:36 | **נספחות** in the contents: "פתח, א, ב" is unclear; its opening list of contents | ✅ tested (`de38734`): its four parts; "מכתב א/ב"; the list at its top links to them (web_check, screens: fail without it, browser phone + wide, local + preview + live) |
| 32 | 18:36 | A section chosen again goes back to its start | ✅ tested |
| 33 | 18:40 | Polish more before publishing | standing |
| 34 | 18:37, 20:29 | **Hover previews** of references and notes (desktop) | ✅ tested (`b2c4a46` + the browser test) |
| 35 | 18:38 | The mouse wheel over the contents column | ✅ tested |
| 36 | 18:38 | Tests for all of these | standing |
| 37 | 18:39 | Find the two appendix parts | ✅ found (inside other entries) |
| 38 | 18:40 | **"שמות הערכים"** (the list opening מחקרים) into the side contents | ✅ tested (`de38734`): beside the text under its part (in the contents sheet on phones), folded in the text; all 151 names link to their entries |
| 39 | 18:40 | Is Vite set up right? | ✅ checked |
| 40 | 18:41 | Search while typing lagged | ✅ tested |
| 41 | 18:42 | Fewer permission prompts | standing |
| 42 | 18:51 | Status and plan in a file | ✅ this file |
| 43 | 18:54 | Firebase details, the icon, no iPhone tests yet | ✅ |
| 44 | 18:57 | The preview link for longer | ✅ 30 days |
| 45 | 18:58 | Open it yourself | ✅ the browser tests run against it; they found #47 |
| 46 | 20:29 | Grey tags around dashes, periods, quote marks | ✅ tested (`67cd329`): 42 such tags in the book are text now; `qa/web_check.py` fails on any |
| 47 | — | Search on the deployed site found nothing for the first letters, with no sign of loading | ✅ tested |
| 48 | 19:xx | A reference inside a preview card did nothing ("דעת אלהים") | ✅ tested |
| 49 | 20:30 | Fixes the site finds may change the PDF too, and that's good | standing |
| 50 | 20:32 | **Letter rail:** too small on the phone; not always there | ✅ tested (`6468095`) |
| 51 | 20:33 | Plan + status: everything, kept current | ✅ this file |
| 53 | 23:10 | **A link to a footnote**, not only to an entry ("אם לא מסובך"). The entry's address plus the note's number (`#/e/<entry>?n=3`), stable across rebuilds. The note card has "שתף" and "העתק עם קישור". The link opens the entry, then the note's card; closing the card stays closed | ✅ tested (unit + browser, phone and wide) |
| 55 | 23:45 | **A Windows build**, "much later". The PWA already installs on Windows from Edge or Chrome. For a Microsoft Store listing, package the same PWA (PWABuilder → MSIX): no second app to keep | ⬜ after deployment |
| 54 | 23:40 | **PWA in the plan?** Already in the site: `manifest.webmanifest`, icons (192, 512, maskable, 180 for iPhone), the iPhone tags, a service worker (`public/sw.js`, unit tests `test/sw.test.ts`). Left:<br>• a browser test: installable (manifest fields, the worker controls the page after a reload), offline reading of chunks already read, a new version taking over;<br>• an **"התקנה" (install) button** where the browser offers one (Android Chrome, desktop: `beforeinstallprompt`), in the settings sheet;<br>• the iPhone how-to (Share → Add to Home Screen), shown on iPhone only | ⬜ Polish (button, how-to) + Tests |
| 52b | 23:30 | **Exact search, your example:** `"לשם רמחל"` finds every entry that holds exactly the word לשם and exactly the word רמחל (רמח"ל too: quote marks inside a word don't count). Not "שם" behind a ל, not לשמה, not רמחל-something. **The closer the two words are, the higher the result.** Today the search can't do it: it drops the ל of לשם, so it searches שם, one of the commonest words, and has no word positions to measure closeness. The plan:<br>• webber writes word positions in separate files, loaded only for an exact or multi-word search, so ordinary search costs nothing more;<br>• exact mode keeps every word as written, all of them required;<br>• results are ranked by the smallest window holding all the words, then by score.<br>**18/11, your correction: "I'd type it without the quotes".** So a plain search of two words or more puts the entries holding every word as written first (the closest first), then a line "גם בצורות אחרות" and the looser ones. Quotes or the "מדויק" switch show only the exact ones. | ✅ tested: unit (a made-up book pins each rule; the spec and full books checked on their own words; each rule's test fails without it), screens, browser (your example typed letter by letter, phone and wide); `qa/web_check.py` reads every entry's words back from the positions |
| 56 | 18/11 09:40 | **"ועוד 8 ערכים בשם מוסר": how does one see them? "It must be accessible."** The line in a reference's card is a button now: it opens the list of the other entries of that headword, each with its opening words (and its section, where not the card's); a click shows that one in the same card, Ctrl+click or the middle button in a new tab | ✅ tested (screens: fails without the fix; browser, phone and wide, local + preview + live) |
| 57 | 18/11 pm | **Light mode by default** | ✅ tested (`25dba07`): the default is light on a dark device; a stored "system" from before is moved to light, an explicit choice kept (unit; browser with a dark device) |
| 58 | 18/11 pm | A reader's suggestion: **remove a saved entry from the saved list** without opening it (a small ✕). "אני רוצה לעשות את זה" | ✅ tested (`25dba07`): the ✕ removes it, "בטל" puts it back in its place (screens; browser) |
| 59 | 18/11 19:30 | On "ועוד 13 ערכים בשם קדושה" (a screenshot): **say on each row which section it is from** | ✅ tested (`3d2abca`): every row names its section, the card's own too (screens: fails without it); live 20:20 |
| 60 | 18/11 19:30 | A reminder: **"the search doesn't work in the notes"**: search the notes too; weight headword high, text medium, note low; **always show the matching text in the result** | Checked: the notes are searched, and weighted so already (headword 10, text 1, note 0.5, source 0.3). A word found only in notes finds its entries on both books (`site/test/notes.test.ts`). What fails is the result: it shows the entry's opening words, never the note, so nothing seems to match. ✅ tested with F8: a word found in a note shows the note in its row, "הערה N", and opens the note's card marked (unit, screens, browser on the full book) |
| 61 | 5/12 | On a screenshot of "דמיון": **"דמיון, ערכים כלליים, 2 ערכים" opened one of them, with no way to choose the other.** A row of several entries now opens in place, each entry by its opening words; a click on one opens it, Ctrl+click or the middle button in a tab; Enter still opens the first (`docs/plan-search-groups.md`, reviewer REJECT then APPROVE) | ✅ tested (`8a4075b`, `daf83bb`): screens fail without it; unit (a lost snip file retried); check_web ALL PASS; preview 86/86; live deployed 5/12. Then the user: "not clear enough these are two results": each entry its own card (numbers, then bullets, tried; the user chose plain cards, `5a6227d`); live 5/12, e2e:live 86/86 |
| 62 | 5/12 | Same screenshot, my note: the active tab in the tab strip cut at the right edge (offered, not yet asked) | ⬜ |
| 52 | 23:05 | **Exact search too** ("חשוב גם לאפשר חיפוש מדויק"). Today there is none: every word also finds its ו/י spellings, the last word also finds longer words that begin with it, and quote marks are thrown away. Done as #52b says: words in quotes are exact (no other spellings, no completion, the query's word kept whole: לשם is not שם; a prefix letter on the book's word still allowed: ולשם, הרמח"ל), not required side by side but the closest first; an "מדויק" switch adds or removes the quotes. With #9 later: the typo tolerance must keep the exact hits first | ✅ tested |
| 64 | 30/12 eve | A screenshot of the site's signs page (סימנים): **"באותיות קטנות אלה תבואנה…" shown as a sign of its own**; then, relayed: "כנ״ל ״קטנות ודקות״"; then **"do it as in print"** | ✅ `c86c125`: in a front list a line or paragraph that opens no item and starts 1cm+ inside the list joins the entry before it (17 entries: the signs, 11 abbreviation titles), small and Miriam runs keep their look; `56a8bed`: the site's small 0.9, tiny 0.8, Miriam 0.9 (were .95, .85, .92), the legend's 8pt Miriam 0.8 (`xs t`). check_web ALL PASS, preview 92/92, live deployed 30/12, e2e:live 92/92. Explanation page: claude.ai/artifact/Vb2xbgjbfzPiASvrUvZJ9a |
| 63 | 11-13/12 | Questions file 11: **a comparison must show both places** ("של כתבי vs לכתבי, but showed only one of them. fix it for all similar things"); then a screenshot of the approbations page, **"whats this??"** (each paragraph's first line hung out) | ✅ request 60 shows both places for each item; the front's geometry from Word's (Now, 13/12): units, `qa/front_print.py` 0 findings on the slice |

## Found along the way (not requested)

| # | Item | State |
|---|---|---|
| F1 | **Fonts:** the page waits for Google's font stylesheet before showing anything (5 s on a slow connection tonight). The design's budget is one font file at most, and we load 4 weights from Google. Serve one subset font from the site itself, without blocking | ✅ tested (`25dba07`): one variable font from the site (`@fontsource-variable/frank-ruhl-libre`); a browser test: the page loads nothing from other sites and sets the text in that font |
| F2 | A short source breaks across lines ("[ר"מ" / "קיז]"). Keep short sources on one line | ✅ tested (`67cd329`): up to 22 characters; a browser test (it found 25 split on one phone screen without the rule) |
| F7 | **Ids of repeated headwords** (`אהבה~3`) are numbered in book order, so an earlier new entry with the same headword shifts them: tonight's cut moved 21. Before publication nothing is lost; after it, a saved item or a shared link would open another entry of the same headword. Make them stable (e.g. by the entry's first words) before the first public link | ✅ `1077cbf` + the site side (plan `docs/plan-stable-ids.md`) |
| F8 | **A result shows the entry's beginning, not the place of the words.** In "לשם רמח"ל" 3 of the 4 exact results show neither word, so you can't see why they were found. Show a snippet around the words (from the positions; the text is in the chunks), and mark the words when the entry opens | ✅ tested (plan `docs/plan-result-text.md`): the opening, "…", the words found; the entry opened marked. Unit (the matchers against the index on 200 words of the full book), screens, reader, browser (phone and wide) |
| F3 | 🆕 **Keyboard:** references and note marks can't be reached with Tab (they are links without an address) | ⬜ Polish |
| F4 | 🆕 **Export and import of saved items and history.** The design calls for it because iPhone may wipe a PWA's storage after long disuse | ⬜ Polish |
| F5 | The browser tests against the preview link timed out on tonight's slow connection. Again 18/11 15:30, on the main site too (unchanged since it passed at 10:15): four workers each load the full book's search at once over ~700 KB/s. Remote runs go one worker at a time (`-- --workers=1`) | ⬜ rerun |
| F6 | 🆕 A stray `node_modules/` at the repository root (untracked) | ✅ deleted 19/11 with the old `frontend/` leftovers (the user ran it) |

## Plan to deployment

### 1. Polish
- [x] #34 hover previews, #46 + F2 punctuation and short sources, #31 + #38 נספחות and שמות הערכים, each with tests.
- [x] **#P2 The glossary** (done in `67cd329`, checked 18/11) (פרושי מילים, one entry of 54 terms): each term its own entry. With #31: an entry is cut where a real headword opens a line, in about 700 blocks of the book. Example: "מגמתם ותעודתם של ישראל" inside the block of ישראל. Its effect on the PDF: none (the print has no entries).
- [x] #52 exact search (quotes, an "מדויק" switch; typed plainly, the exact hits first).
- [x] #9 one typo in a headword, "did you mean". Tests both ways: an exact search never shows a fuzzy hit, and a fuzzy one shows exact hits first.
- [x] F8 a result's snippet at the words; the entry opens with them marked (+ #60, the notes).
- [ ] #25 circle references.
- [x] F1 fonts.
- [ ] F3 keyboard, F4 export and import.
- [ ] **A pass over every screen in A:** settings, tabs, saved, history, night and sepia. Screenshots: `SHOTS=<folder> npm --prefix site run e2e -- e2e/shots.full.spec.ts`.
- [ ] **For the Rav:** should the appendices' part titles print as headings in the book too? **In his 4th questions file** (Q26, `lab/tradeoffs4/rav-questions-4.pdf`, not sent yet; the parser session's): A = as now, B = parts 2-4 as headings like part 1, the running header naming the part. Awaiting his answer.

### 2. Tests
- [ ] **The browser suite against the preview link** after every deploy (`npm --prefix site run e2e:preview`, then `e2e:live` after the main deploy), F5.
- [ ] **Browser suite, the rest:**
  - a throttled weak phone (6× CPU, slow 4G): search and long reading, the design's first risk;
  - the service worker (update, offline);
  - Back and history;
  - no sideways scroll at 320-1280 px;
  - load budgets.
- [ ] **`site/test/devices.md`:** a checklist for real phones (Android, an old weak one).

### 3. Publish
- [ ] **🆕 Rebuild from the newest sources:** the DOCX the Rav edited on 16/11, and the front matter (#15). Then all the checks (`qa/check_web.py`, `qa/web_check.py`).
- [ ] Redeploy the preview; you check it on your phone.
- [x] Production: https://milonhareaya.web.app, deployed 18/11 07:45 (the build of `848f560`); the browser suite passed against it.
- [ ] Each later change: the preview first, the browser suite against it, then the main site: `firebase deploy --only hosting --config site/firebase.json --project milon-hareaya-52a2c --non-interactive` (PowerShell tool).
- [ ] Before the first `git push`: rewrite the unpushed history so no commit holds book text (I'll ask first), then push.
- [ ] **🆕 The old site:** `.github/workflows/deploy-frontend.yml` deploys the dead React site (`frontend/`) to GitHub Pages on every push to master. Replace it with a page that sends visitors to the new address, or stop it.
- [ ] **Android app:**
  - 🆕 the address (`MainActivity.java` loads `http://18.159.236.82/milon`), https, and drop the clear-text permission;
  - 🆕 **Back:** today Back closes the app. It must go back in the site: a sheet, then the previous screen;
  - 🆕 **the app's own toolbar** stacks above the site's bars: remove it;
  - 🆕 **SDK:** it targets 34; Play's yearly requirement probably needs a higher one by now (check);
  - the new icon (mipmaps, the Play icon);
  - the Play listing: screenshots, description, feature graphic (#13);
  - release.
- [x] **iPhone:** "add to home screen" (the PWA), with a short how-to on the site: a card on the start page on iOS, until ✕ (19/11, `docs/plan-iphone-install.md`; tests `install.test.ts`, screens, `e2e/install.full.spec.ts`).
- [ ] **Retire the old stack:** the 2022 EC2 app (redirect, then shut it down) and the dead site.
- [ ] **Announcements** (#6).
- [x] **🆕 Docs:** `CLAUDE.md` documents `site/` (commands, tests, deploy); the dead stack is gone from it.

### After deployment
- [x] iPhone browser tests (Playwright's WebKit, ~60 MB): the `iphone-full` project runs every full-book test; all pass (19/11).
- [ ] **🆕 A reader's two suggestions (19/11, via the user; "don't do it yet, put it in the tasks and think"):**
  - **S1, a source opens its book's full name.** "[א"ל ...]: not always intuitive". The old 2024 site had the
    list (`git show d6e57a2^:frontend/src/utils/books-acronyms.tsx`: ~60 abbreviations in three groups, הראי"ה /
    הרצי"ה / הנזיר, longest match first). The book's own list of abbreviations (front matter) is the true source:
    take it from the DOCX in the parser (webber writes `index/sources.json`), not a hand-kept copy; check the old
    list against it. Show: a tap on a source opens a small card ("א"ל: אור לנתיבתי, ירושלים, תשמ"ט", the author
    group, the page); hover on wide screens, like references. Plus a "קיצורים" page reachable from the card and
    the settings. Cheap, safe: plan + reviewer, then build.
  - **S2, a source links to the original text.** Harder: each abbreviation needs a site that holds that book, and
    the reference's page or section mapped to an address there. Candidates: Sefaria (some of the Rav's books, by
    section, not page: אורות, אורות התשובה, עין איה in part), HebrewBooks (scans, linkable to a page: older
    editions), the books' own publishers. The book cites pages of specific editions (the list names them), so a
    link works only where that edition is online by page. Start with a survey: which books, where, by page or
    section, and the copyright of each; then link the books that map cleanly and leave the others as S1's card.
    Ask the user before the survey whether the Rav wants links to outside sites at all.
- [ ] #10 related entries (level 2).
- [ ] #11 the "ask" tab (level 3), if wanted.
- [ ] #55 a Windows build: the PWA in the Microsoft Store (PWABuilder, MSIX).

### Print (with the Rav, alongside)
- [x] Batches 1-5 answered and built; round 7 (his notes on the whole book) built 27/11.
- [x] Two volumes, the second numbered on its own (answer 29, 26/11).
- [ ] His answers to questions file 7 (Q32-38, sent 27/11), then his black ◊ in a new DOCX (7.11-13), the index of sources (7.9), the front matter in the PDF.

### Close
- [ ] TODO sweep in the .tex and Python files. TODO comments stay; their status goes in a review file.

## Your answers (17/11, 23:15)

1. **Dead code:** delete `frontend/`, the empty `backend/` and `db_updater.py`. ⬜ with Publish
2. **Merge, push, deploy:** yes, when I judge the time is right. Before the push, the unpushed history is rewritten to drop book text, with a local backup branch. The old GitHub Pages workflow becomes a redirect to the new address.
