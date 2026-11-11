# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this directory is

The Android client of the Milon HaRe'aya monorepo (see `../CLAUDE.md` for the whole pipeline). It is a thin WebView wrapper: a single `MainActivity` (Java) shows a toolbar titled "מילון הראיה" above a `WebView` that loads the website. There is no native app logic; all dictionary features (search, navigation) come from the web frontend in `../frontend/`, so behavior changes usually belong there, not here.

## Commands

Run from `android/` (on Windows use `gradlew.bat` or `./gradlew` from Git Bash):

```bash
./gradlew assembleDebug        # -> app/build/outputs/apk/debug/app-debug.apk
./gradlew installDebug         # install on a connected device/emulator
./gradlew assembleRelease      # signed release APK -> app/build/outputs/apk/release/app-release.apk
./gradlew publishReleaseApk    # build + upload to Google Play (production track)
./gradlew lint
./gradlew test                 # only the template ExampleUnitTest exists
```

## Build configuration notes

- Single module `:app`, Groovy Gradle, AGP 8.10.1, Java 8 source/target, `compileSdk 35`, `targetSdk 34`, `minSdk 26`. Dependencies: only appcompat and material.
- Package / applicationId / namespace: `com.haramaty.zvika.milon`.
- **Bump `versionCode` (and usually `versionName`) in `app/build.gradle` before any Play upload** — Play rejects a reused versionCode.
- Release signing reads `keystore.properties` (keys `storeFile`, `storePassword`, `keyAlias`, `keyPassword`; `storeFile` is relative to `android/`, currently `key/zvika.keystore`, alias `Zvika`; see `APK_SIGNING.md` for signing other APKs with it). Play publishing uses `key/service-account.json` via the `com.github.triplet.play` plugin, configured for APK (`defaultToAppBundles = false`), not AAB. These secret files are gitignored and must exist locally for release tasks.
- `.gitignore` ignores all `*.json`, so any new JSON file you add won't be tracked unless force-added.

## WebView specifics

- The URL is hard-coded in `MainActivity.java` (`http://18.159.236.82/milon`) — plain HTTP to an IP, which is why the manifest sets `android:usesCleartextTraffic="true"`. Note this differs from the GitHub Pages deployment described in `../CLAUDE.md`; check with the user before changing the target.
- JavaScript, DOM storage and database storage are enabled; a default `WebViewClient` keeps link navigation inside the app. Only the `INTERNET` permission is requested (recent commits were about Google Play policy compliance — keep permissions minimal).
- The toolbar title is set in `res/layout/activity_main.xml`; the launcher icons are the `milon` / `milon_round` mipmaps; `app/src/main/milon-playstore.png` is the Play Store listing icon.
