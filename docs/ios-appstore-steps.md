# Submitting Milon to the App Store

Do this after Claude says the new build is uploaded and the privacy and support pages are live. The menu names are Apple's as last known; a few may be worded differently on screen.

All the texts to copy are in `ios/store/listing.md`, the pictures in `ios/store/screenshots/` (both only on this computer, not in git).

## Step 1: Things asked once (App Store Connect → Apps → מילון הראיה)

1. **App Information** (left list):
   - **Subtitle:** from `listing.md`.
   - **Category:** Primary **Reference**, secondary **Books**.
   - **Content Rights:** the app contains third-party content: **Yes**, and you have the rights to it: **Yes** (the Rav's permission; keep it in writing, Apple may ask to see it).
   - **Age Rating:** answer **No / None** to everything that isn't in the app. It has no web browser, chat, ads or user content.
2. **App Privacy:**
   - **Privacy Policy URL:** `https://milonhareaya.web.app/privacy.html`
   - **Get Started** → "Do you or your third-party partners collect data from this app?" → **No**. Then **Publish**.
3. **Pricing and Availability:** price **Free** (0), all countries.
4. **Digital Services Act:** if a banner asks for your **trader status** (also under **Business**), answer it. This is your own legal declaration. If you declare yourself a trader, Apple shows your address, phone and email on the store page in the EU.

## Step 2: The version page (left list, under "iOS App", version 1.0)

1. Set the **version number** to `1.0.0`, as the build's.
2. **Screenshots:** drag the four `iphone-…` files into **iPhone 6.9"**, and the four `ipad-…` files into **iPad 13"**, in the order of their numbers. Apple shrinks them for the other sizes.
3. Copy from `listing.md`: **Promotional Text**, **Description**, **Keywords**, **Copyright**.
4. **Support URL:** `https://milonhareaya.web.app/support.html`
5. **Build:** click **+** (Add Build) and choose the newest one, not 585.
6. **App Review Information:**
   - **Sign-in required:** untick.
   - **Contact:** your name, phone and email (only Apple sees these).
   - **Notes:** the English "Note to the reviewer" from `listing.md`.
7. **Version Release:** choose **Manually release this version**.
8. Click **Save**, then **Add for Review**, then **Submit for Review**.

## Step 3: The answer

Most reviews take a day or two; an email comes either way.

- **Approved** ("Pending Developer Release"): open the version and click **Release This Version**. It shows in the store within about a day. Tell Claude: the site's start page then gets the App Store link instead of the TestFlight steps.
- **Rejected:** don't answer yet. Copy Apple's message to Claude. The likeliest reason is guideline 4.2 ("minimum functionality", an app that is only a website), and there is a good answer to it.
