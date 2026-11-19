# Milon HaRe'aya: the Android app

The Play Store app "מילון הראיה" (`com.haramaty.zvika.milon`) is a **Trusted Web Activity** of the site,
https://milonhareaya.web.app: the phone's browser (Chrome, or another that supports it) shows the site full-screen
inside the app, with the site's own offline copy, storage and updates. There is no app code beyond the configuration;
everything the reader sees is the site (`../site/`). Plan and reasons: `../docs/plan-android-twa.md`.
Until 19/11/2026 the app was a WebView of a 2022 server (`http://18.159.236.82/milon`).

## How the app proves it owns the site

The browser shows the site without a URL bar only when the site's `/.well-known/assetlinks.json`
(`../site/public/.well-known/assetlinks.json`) names this package and the SHA-256 of the certificate the installed app
is signed with; the app names the site in `res/values/strings.xml` (`asset_statements`). The site's build refuses a
file without the app's certificates (`../site/assetlinks-guard.ts`). A new signing key means a new fingerprint there.

Check after a deploy:
`https://digitalassetlinks.googleapis.com/v1/statements:list?source.web.site=https://milonhareaya.web.app&relation=delegate_permission/common.handle_all_urls`

## Setup (secrets, not in git)

- `keystore.properties`: `storeFile` (relative to `android/`, `key/zvika.keystore`), `storePassword`, `keyAlias`
  (`Zvika`), `keyPassword`. Signing other APKs with it: `APK_SIGNING.md`.
- `key/service-account.json`: the Google Play publishing API's service account.

## Commands (from `android/`; on Windows `gradlew.bat`)

```bash
./gradlew assembleRelease lint     # the signed APK: app/build/outputs/apk/release/app-release.apk
./gradlew signingReport            # the certificates' SHA-256 (the release one goes into assetlinks.json)
./gradlew publishReleaseApk        # upload to Play's internal testing track (play { track } in app/build.gradle)
./gradlew promoteReleaseArtifact --from-track internal --promote-track production   # after testing
./gradlew bootstrapListing         # download the store listing into app/src/main/play/
./gradlew publishReleaseListing    # upload the listing (text, screenshots, graphics)
```

Bump `versionCode` (and `versionName`) in `app/build.gradle` before every upload: Play refuses a reused one.

## Files

- `app/src/main/AndroidManifest.xml`: the whole app: `MainActivity` (a one-line subclass of android-browser-helper's
  `LauncherActivity`, keeping the old launcher's name for home-screen icons) with the site's URL, bar colours (the
  site's paper, light and dark), the splash, the WebView fallback for phones without a TWA browser, and the verified
  link filter (a shared site link opens in the app).
- `res/drawable/`, `res/mipmap-anydpi/`: the icon, as vectors drawn from `../site/public/icon.svg`.
- `res/values/themes.xml`: the see-through launcher theme (nothing flashes before the browser opens).
