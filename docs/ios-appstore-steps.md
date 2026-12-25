# Submitting Milon to the App Store

Rewritten 22/12/2026 after ma-roim's way (on sale since 21/12/2026). Claude fills everything Apple's API is used for; what's left for you are the answers only the owner may give. The menu names are Apple's as last known; a few may be worded differently on screen.

## Done by Claude

- **Filled in the draft (22/12/2026)**, by `ios/asc_listing.py texts pictures`: subtitle, description, promotional text, keywords, categories (Reference, Books), copyright, support and privacy links, version `1.0.0`, released by itself on approval, the note to the reviewer, four iPhone and four iPad pictures. The source is `ios/store/` (only on this computer). To change a text: edit `listing.md` and run it again.
- **The forms (22/12/2026, the user: "dont let me fill boring forms")**, by `ios/asc_listing.py forms`, read back from Apple: age rating (none of it: 4+), content rights (third-party content, with the Rav's permission: keep it in writing, Apple may ask to see it), free, 174 countries. China mainland is out: with it, "Add for Review" was refused for ma-roim (an ICP filing number and two more forms). Apple's download statistics are on (they start a day or two after the request).
- **The build:** 605, with the book of 22/12, uploaded and chosen for version 1.0.0 (`ios/asc_listing.py build=605`). The reviewers' contact is filled in.

To see the page's state and the testers' numbers: `ios/asc_stats.py` (read-only).

## Your part (App Store Connect → Apps → מילון הראיה)

Apple's API has no way to do these. 1 and 2 can be done now.

1. **App Privacy:** done (22/12/2026), "Data Not Collected", published.
2. **Pricing and Availability:**
   - **Mac:** left on (22/12/2026): Milon uses no camera, compass or GPS, and its wide layout works with a mouse and a keyboard. It was never tried on a Mac.
   - **Trader status**, if a banner asks (also under **Business**): your own legal declaration. For ma-roim you declared "not a trader"; that has to change before any income.
3. **Submit for Review:** done (22/12/2026), by the API.

Look at the pictures on the version page before submitting: they are locked once the version is in review.

## The answer

**Approved 25/12/2026, on sale:** https://apps.apple.com/il/app/id6846712872?l=he

An email comes either way. ma-roim's first version took about 25 hours, and nothing was rejected.

For Claude, once it's live: links to the store need `?l=he` (`https://apps.apple.com/il/app/idNNN?l=he`), or Apple's web page is in English; from an iPhone try `itms-apps://` first. A new app may not come up first in the store's search for its own name, so send the link.

- **Approved:** it goes public by itself. Tell Claude: the site's start page then gets the App Store link instead of the TestFlight steps.
- **Rejected:** don't answer yet. Copy Apple's message to Claude. The likeliest reason is guideline 4.2 ("minimum functionality", an app that is only a website), and there is a good answer to it.

## Apple asks for more information (Guideline 2.1), as on 23/12/2026

Usual for a new app. Answer it in the Notes and as a reply, then resubmit:
1. A recording on a real iPhone with the latest iOS, from opening the app; trim what is private. Rights: an e-mail
   "I approve" from the author, with a translation, is a form Apple lists.
2. `ios/asc_review.py FILE` writes the Notes and attaches FILE. Apple keeps one attachment: put several in a ZIP.
3. The reply: only in the browser (Reply to App Review).
4. "Resubmit" stays grey until the item is resolved: API `reviewSubmissionItems` `resolved: true`, then
   `reviewSubmissions` `submitted: true`.
