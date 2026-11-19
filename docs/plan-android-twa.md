# Plan: the Android app as a Trusted Web Activity (19/11/2026)

## 1. Goal and decisions

The Play Store app "מילון הראיה" (`com.haramaty.zvika.milon`, versionCode 401, targetSdk 34) is a WebView that loads
`http://18.159.236.82/milon`, a 2022 EC2 server. Replace it with an update to **the same listing** that shows the
new site, https://milonhareaya.web.app. Then the user shuts EC2 down (a reminder is kept in memory).

The user's decisions (19/11): **a Trusted Web Activity (TWA)**, not a fixed WebView; **EC2 is shut down only after
the new app is in the store** (no "moved" page); **Claude does the Play Console work** (the publishing API through
the service account `android/key/service-account.json`, and the user's Chrome through the Claude-in-Chrome extension
for what the API lacks), the user's OK once before the release reaches everyone; **redundant code goes**.

Play's rules today (checked 19/11): every update must target **API 36** (since 31/8/2026); an app below API 35 is
already hidden from new users on newer phones, so the current app is.

## 2. Why a TWA, and how

A TWA is Chrome (or another browser supporting it) showing the site full-screen, without its address bar, inside the
app: the site's own service worker, storage, fonts and updates; Back goes back in the site's history; no WebView
code of ours. The browser shows the site without a URL bar only when the site proves it owns the app: Digital Asset
Links (`/.well-known/assetlinks.json` on the site naming the app's package and signing certificate fingerprints).
Without that proof it still works, with a thin URL bar (a Custom Tab).

**Built with Google's library, not Bubblewrap.** Bubblewrap (the CLI) generates a whole new Android project and is
interactive; our project already has the package, signing and the Play publishing plugin. The library it generates
code for, `com.google.androidbrowserhelper:androidbrowserhelper` (2.7.4; compileSdk 36, Java 8), does everything from
the manifest: its `LauncherActivity` opens the URL in a TWA. Our only Java is a one-line subclass that keeps the
launcher activity's name (3).

## 3. The app (`android/`)

- **The launcher activity keeps its name** (review R1): home-screen icons point at
  `com.haramaty.zvika.milon.MainActivity`, and some launchers drop a pinned icon whose activity is gone ("things that
  cannot change"). `MainActivity.java` becomes one line, `public class MainActivity extends
  com.google.androidbrowserhelper.trusted.LauncherActivity {}`; all the TWA meta-data and both intent filters sit on
  `.MainActivity`.
- **Delete:** `res/layout/activity_main.xml` (the toolbar that stacked above the site's bars), the template
  `ExampleUnitTest`/`ExampleInstrumentedTest`, the appcompat and material dependencies and the MaterialComponents
  theme, the old launcher icons (`ic_launcher*`, `milon*`), `app/release/output-metadata.json`.
- **`app/build.gradle`:** `compileSdk 36`, `targetSdk 36`, `minSdk 26` (kept), `versionCode 500`, `versionName "3.0"`;
  dependency `androidbrowserhelper:2.7.4`. **Delete the second `compileSdkVersion 35`** at the file's end (R3: the
  later one wins, and the library's AAR metadata would then fail `checkReleaseAarMetadata`). AGP 8.10.1 supports 36.
  Signing as it is; the Play plugin 3.8.4, or 3.13.0 (the last 3.x) if it fails with AGP 8.10.1; its track
  **`internal` first** (6).
- **Theme** (R2): the launcher is a trampoline, so the application theme is the library demo's
  `Theme.LauncherActivity` (parent `android:style/Theme.Translucent.NoTitleBar`, `windowBackground` transparent,
  `backgroundDimEnabled` false, `windowAnimationStyle` @null): no blank window flashes before the browser.
- **`AndroidManifest.xml`** (from the library's `twa-webview-fallback` demo): INTERNET only; no
  `usesCleartextTraffic`; `android:icon`/`roundIcon` the new mipmaps.
  - `application`: `meta-data asset_statements` → `@string/asset_statements` (the site, relation
    `delegate_permission/common.handle_all_urls`).
  - `.MainActivity` (exported, MAIN/LAUNCHER) with meta-data: `DEFAULT_URL` = `https://milonhareaya.web.app/`;
    `STATUS_BAR_COLOR`/`NAVIGATION_BAR_COLOR` = `#FAFBFC` and `STATUS_BAR_COLOR_DARK`/`NAVIGATION_BAR_COLOR_DARK` =
    `#111824` (R4: the site's dark paper; Chrome picks the icons' contrast itself); a splash:
    `SPLASH_IMAGE_DRAWABLE` (the icon), `SPLASH_SCREEN_BACKGROUND_COLOR` (a colour resource, `#FAFBFC`),
    `SPLASH_SCREEN_FADE_OUT_DURATION` 300, `FILE_PROVIDER_AUTHORITY`, with the `androidx.core.content.FileProvider`
    provider (`@string/provider_authority`, `grantUriPermissions`, not exported, `FILE_PROVIDER_PATHS` →
    `res/xml/filepaths.xml`); `FALLBACK_STRATEGY` = `webview` and
    `com.google.androidbrowserhelper.trusted.WebViewFallbackActivity` declared
    (`configChanges="orientation|screenSize"`): a phone with no TWA-capable browser still opens the app.
  - An `intent-filter` `VIEW`/`BROWSABLE` for `https://milonhareaya.web.app` with `autoVerify="true"`: a shared link
    to an entry opens in the app.
  - On Android 12+ the system splash shows the launcher icon first: check on the device for a double splash.
- **Icons:** adaptive launcher icon from the site's `site/public/icon-maskable-512.png` (foreground) on `#FAFBFC`
  (background), with mipmap PNGs at every density and a monochrome layer for themed icons; the Play icon
  (512×512) from `site/public/icon-512.png`. Generated by a script kept in the repo (`android/tools/icons.py`, run
  by `uv run`), so a new site icon is one command.
- **Docs:** `android/CLAUDE.md` and `android/README.md` rewritten for the TWA (commands, the asset-links step,
  the release); `APK_SIGNING.md` kept.

## 4. The site (`site/`)

- `site/public/.well-known/assetlinks.json`: `[{relation: [handle_all_urls], target: {namespace: android_app,
  package_name: com.haramaty.zvika.milon, sha256_cert_fingerprints: [...]}}]` with **both** fingerprints: the
  upload key's (`./gradlew signingReport`, the release config) and **Play's app-signing key** (Play Console →
  App integrity, if the app is enrolled in Play App Signing: then installs from Play carry Google's signature).
- **`site/firebase.json` ignores `**/.*`**, which would leave `.well-known/` out of every deploy: the rule becomes
  `firebase.json` only (the Vite build writes no other dotfiles; a test checks `dist/` holds no dotfile but
  `.well-known/assetlinks.json`). Header for it: `Content-Type: application/json`, no long cache.
- A unit test: the file parses, names the package, holds two well-formed fingerprints; the deploy guard (like
  `ids-guard.ts`) refuses a build without it. After deploying: Google's own check,
  `https://digitalassetlinks.googleapis.com/v1/statements:list?source.web.site=https://milonhareaya.web.app&relation=delegate_permission/common.handle_all_urls`,
  must list the app.

## 5. Tests before any upload

- `./gradlew assembleRelease lint` pass; the merged manifest (`app/build/intermediates/merged_manifests/release`)
  has targetSdk 36, the package, versionCode 500, no cleartext, `.MainActivity` (a LauncherActivity) with the
  meta-data and the verified intent filter, the fallback activity and the provider; the APK's compileSdk is 36
  (`aapt2 dump badging`: `compileSdkVersion='36'`).
- `apksigner verify --print-certs` on the APK: signed with the key whose SHA-256 is in assetlinks.json.
- On a device: an emulator if the SDK has one (`adb install`, launch, screenshot: no URL bar, the site's search
  works, Back goes back in the site, a shared entry link opens in the app). If none, the internal test track (6)
  on the user's phone is the device test.

## 6. Play (Claude, through the API and the user's Chrome)

In this order (R5):

1. `./gradlew bootstrapListing` (read only): the current listing into `app/src/main/play/` (Hebrew `iw-IL` and
   any other language), to edit rather than retype.
2. In Play Console (Chrome): **App integrity**: whether the app is enrolled in Play App Signing, and the app-signing
   key's SHA-256. Then **(b)** `assetlinks.json` with both fingerprints deployed to the main site, **(c)** Google's
   `statements:list` lists the app, and only then **(d)** any upload.
3. The listing: description (what the site is now: the whole dictionary, search in the text and the notes,
   offline reading, the reading place kept), new phone screenshots (Playwright at 1080×1920 on the main site:
   the reader, search, a card, the contents), a 1024×500 feature graphic, the 512 icon; release notes in Hebrew
   (`src/main/play/release-notes/iw-IL/default.txt`). Uploaded with `publishReleaseListing`: `publishReleaseApk`
   sends only the APK and its notes.
4. In Play Console (Chrome): the data safety form (no data collected or shared: the site keeps the reading place
   and history on the device only), a privacy policy URL: a static `privacy.html` on the site, in Hebrew (a crawler
   may not run the app's JavaScript); the internal testing track's tester list with the user's address, and the
   user accepts the opt-in link.
5. Upload to the **internal testing** track (`publishReleaseApk`, track `internal`); the user installs it from the
   internal test link on their phone and checks it (no URL bar, Back, a shared link, no double splash); then, **after
   the user's OK**, `promoteReleaseArtifact --from-track internal --promote-track production`.
   **AAB only if Play refuses an APK** (R6): if the app is then not enrolled in Play App Signing, enrolling must
   upload the existing key ("Export and upload a key from Java keystore", PEPK). Never let Google generate a new
   key: the update would not install over 401. Then re-read the App integrity fingerprint and redo 2(b)-(c).
6. When the production release is live: remind the user to shut down EC2.

## 7. Risks

- **Play App Signing and fingerprints:** a wrong fingerprint does not break the app, it shows a URL bar. The
  internal-track install on the user's phone shows it before production.
- **Play's minimum-functionality policy** for apps that show a website: TWAs of a PWA are Google's sanctioned
  route; the app was already accepted as a WebView of the same content.
- **Old installs** that don't update keep loading EC2 until it is shut down, then show an error. Accepted by the
  user.
- **No TWA browser** (rare: a phone without Chrome or another supporting browser): the WebView fallback.
- **Storage:** in a TWA the site's storage (saved entries, history) is Chrome's for that origin, shared with the
  site opened in Chrome itself: one reading place on the phone. The old app's WebView storage held the old site's
  data only; nothing to migrate.

## 7a. Changed while building (19/11)

- **`ManageDataLauncherActivity` is required**, not optional: library 2.7.4's `LauncherActivity` enables it at every
  launch (its "site settings" shortcut) and the app crashed at once without it (the emulator, API 35). Declared
  with `MANAGE_SPACE_URL`, and the application's `manageSpaceActivity` (Android's "manage storage" opens the
  site's data).
- **Icons are vectors**, no PNGs and no script: the site's icon is three shapes (`site/public/icon.svg`), copied into
  vector drawables (`res/drawable/ic_launcher_*.xml`, `splash.xml`, the letter's path in `res/values/icon.xml`); with
  minSdk 26 every phone draws the adaptive icon. The Play icon (512 PNG) is `site/public/icon-512.png`.
- The site's build checks the ownership file it ships (`site/assetlinks-guard.ts`, in `vite.config.ts`, tests in
  `site/test/assetlinks.test.ts`), and that `dist/` holds no other dotfile now that `firebase.json` deploys them.
- On the emulator, before the file is on the main site: the app opens the site in Chrome with a URL bar, as
  expected; Chrome's first-run screen comes first on a phone where Chrome was never opened.

## 8. Out of scope

iPhone (the PWA "add to home screen", separate item); the Microsoft Store (#55); push notifications (none).
