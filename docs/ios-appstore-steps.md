# Submitting Milon to the App Store

Rewritten 22/12/2026 after ma-roim's way (on sale since 21/12/2026). Claude fills everything Apple's API is used for; what's left for you are the answers only the owner may give. The menu names are Apple's as last known; a few may be worded differently on screen.

## Done by Claude

- **Filled in the draft (22/12/2026)**, by `ios/asc_listing.py texts pictures`: subtitle, description, promotional text, keywords, categories (Reference, Books), copyright, support and privacy links, version `1.0.0`, "Manually release this version", the note to the reviewer, four iPhone and four iPad pictures. The source is `ios/store/` (only on this computer). To change a text: edit `listing.md` and run it again.
- **The forms (22/12/2026, the user: "dont let me fill boring forms")**, by `ios/asc_listing.py forms`, read back from Apple: age rating (none of it: 4+), content rights (third-party content, with the Rav's permission: keep it in writing, Apple may ask to see it), free, 174 countries. China mainland is out: with it, "Add for Review" was refused for ma-roim (an ICP filing number and two more forms). Apple's download statistics are on (they start a day or two after the request).
- **Still to do:** the new book on the live site (another session), push, `ios-check`, `ios-upload`, the new build chosen for version 1.0.0, the reviewers' contact (needs your phone number).

To see the page's state and the testers' numbers: `ios/asc_stats.py` (read-only).

## Your part (App Store Connect → Apps → מילון הראיה)

Apple's API has no way to do these. 1 and 2 can be done now.

1. **App Privacy:** **Get Started** → "Do you or your third-party partners collect data from this app?" → **No** → **Publish**.
2. **Pricing and Availability:**
   - **Mac:** "iPhone and iPad Apps on Apple Silicon Macs" is on by default. Untick it unless you want Milon offered on Macs, where it was never tried.
   - **Trader status**, if a banner asks (also under **Business**): your own legal declaration. For ma-roim you declared "not a trader"; that has to change before any income.
3. When Claude says the build is in place: **Add for Review**, then **Submit for Review**.

Look at the pictures on the version page before submitting: they are locked once the version is in review.

## The answer

An email comes either way. ma-roim's first version took about 25 hours, and nothing was rejected.

For Claude, once it's live: links to the store need `?l=he` (`https://apps.apple.com/il/app/idNNN?l=he`), or Apple's web page is in English; from an iPhone try `itms-apps://` first. A new app may not come up first in the store's search for its own name, so send the link.

- **Approved** ("Pending Developer Release"): open the version and click **Release This Version**. Tell Claude: the site's start page then gets the App Store link instead of the TestFlight steps.
- **Rejected:** don't answer yet. Copy Apple's message to Claude. The likeliest reason is guideline 4.2 ("minimum functionality", an app that is only a website), and there is a good answer to it.
