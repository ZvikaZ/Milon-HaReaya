# Submitting Milon to the App Store

Rewritten 22/12/2026 after ma-roim's way (on sale since 21/12/2026). Claude fills everything Apple's API is used for; what's left for you are the answers only the owner may give. The menu names are Apple's as last known; a few may be worded differently on screen.

## Done by Claude

- **Filled in the draft (22/12/2026)**, by `ios/asc_listing.py texts pictures`: subtitle, description, promotional text, keywords, categories (Reference, Books), copyright, support and privacy links, version `1.0.0`, "Manually release this version", the note to the reviewer, four iPhone and four iPad pictures. The source is `ios/store/` (only on this computer). To change a text: edit `listing.md` and run it again.
- **Still to do, after your OK:** deploy the site (the privacy and support pages), push, run `ios-check`, run `ios-upload`.

To see the page's state and the testers' numbers: `ios/asc_stats.py` (read-only).

## Your part (App Store Connect → Apps → מילון הראיה)

Steps 1-4 can be done now. Steps 5-6 wait for Claude to say that the new build is up.

1. **App Information:**
   - **Content Rights:** contains third-party content: **Yes**, and you have the rights to it: **Yes** (the Rav's permission; keep it in writing, Apple may ask to see it).
   - **Age Rating:** **No / None** to everything. The app has no web browser, chat, ads or user content.
2. **App Privacy:** **Get Started** → "Do you or your third-party partners collect data from this app?" → **No** → **Publish**.
3. **Pricing and Availability:**
   - Price **Free** (0).
   - **Countries:** all except **China mainland**. With China in the list, "Add for Review" was refused for ma-roim: China asks for an ICP filing number and two more forms.
   - **Mac:** "iPhone and iPad Apps on Apple Silicon Macs" is on by default. Untick it unless you want Milon offered on Macs, where it was never tried. It takes the store up to a day to drop it.
   - **Trader status**, if a banner asks (also under **Business**): your own legal declaration. For ma-roim you declared "not a trader"; that has to change before any income.
4. **The version page (1.0.0) → App Review Information:** your name, phone and email (only Apple sees these). "Sign-in required" stays unticked.
5. **The version page → Build:** click **+** and choose the newest one, not 585.
6. **Add for Review**, then **Submit for Review**.

Look at the pictures on the version page before submitting: they are locked once the version is in review.

## The answer

An email comes either way. ma-roim's first version took about 25 hours, and nothing was rejected.

For Claude, once it's live: links to the store need `?l=he` (`https://apps.apple.com/il/app/idNNN?l=he`), or Apple's web page is in English; from an iPhone try `itms-apps://` first. A new app may not come up first in the store's search for its own name, so send the link.

- **Approved** ("Pending Developer Release"): open the version and click **Release This Version**. Tell Claude: the site's start page then gets the App Store link instead of the TestFlight steps.
- **Rejected:** don't answer yet. Copy Apple's message to Claude. The likeliest reason is guideline 4.2 ("minimum functionality", an app that is only a website), and there is a good answer to it.
