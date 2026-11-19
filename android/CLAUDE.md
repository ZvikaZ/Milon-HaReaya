# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this directory is

The Android app of the Milon HaRe'aya monorepo (see `../CLAUDE.md`): a **Trusted Web Activity** of
https://milonhareaya.web.app, built from Google's `com.google.androidbrowserhelper:androidbrowserhelper`. The app has
no logic: `MainActivity` is an empty subclass of the library's `LauncherActivity`, configured entirely in
`AndroidManifest.xml`. Behaviour changes belong in the site (`../site/`). `README.md` has the commands; the plan, the
review that shaped it and the Play steps are in `../docs/plan-android-twa.md`.

## Rules

- **Keep the launcher activity's name `.MainActivity`**: home-screen icons point at it.
- **`targetSdk`/`compileSdk` 36**: Play refuses updates targeting less since 31/8/2026. Bump `versionCode` before
  every upload.
- **Signing**: release builds use `keystore.properties` → `key/zvika.keystore` (alias `Zvika`), the key the app has
  always been signed with. Never let Play generate a new key: an update signed otherwise does not install over the
  old app. The certificates' SHA-256 must be in `../site/public/.well-known/assetlinks.json` and in `APP_CERTS` of
  `../site/assetlinks-guard.ts` (the site's build checks it); otherwise the app shows a URL bar.
- **Publishing**: `com.github.triplet.play` 3.8.4, APKs (`defaultToAppBundles = false`), track `internal`; production
  only by promoting a tested internal release, and only with the user's OK.
- Secrets (`keystore.properties`, `key/`) are gitignored; `.gitignore` ignores `*.json`.
- Build: `gradlew.bat -p android assembleRelease lint` from the repo root (Java 17, AGP 8.10.1).
