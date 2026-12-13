# Plan: the iPhone app for the App Store (11/12/2026)

Round 2, after the reviewer's REJECT (12 points): every "must" taken (1-5), and the "nice" ones 6-9 and 11; 10 and 12
as noted in their places.

## 1. Goal and decisions

An App Store app "מילון הראיה", the user's request of 11/12/2026 (they opened an Apple developer account). It replaces the
earlier "iPhone: a PWA only" (`docs/next-phase-web-apps.md`); the PWA stays for who uses it.

- **Scope of the user's OK (11/12): plan and build locally. No push, no upload.** Both wait for their word.
- **Capacitor 8.6.0** around the site's own build, as the user's other app (ma-roim, branch `ios`) does: its simulator
  build works on GitHub's Macs. The latest Capacitor is 9; we stay on the version already proven there.
- **The whole book is inside the app** (38 MB), so it works with no network from the first launch. Apple rejects an app
  that is only a repackaged website (guideline 4.2): offline content and the native parts (3) are the answer.
- Bundle id `com.haramaty.zvika.milon`, as on Android. iPhone and iPad (the template's `TARGETED_DEVICE_FAMILY 1,2`),
  iOS 15 or later (the template's minimum).
- No Mac here: Swift can't be compiled on this machine. Everything else is built and tested locally; Swift compiles for
  the first time on GitHub, after the user allows a push.

## 2. The site inside the app (`site/src/native.ts`)

The same site code runs in both places. `inApp()` is true when Capacitor's bridge is there (`window.Capacitor` with
`isNativePlatform()`, native-bridge.js), asked at run time: no second build mode, no npm dependency in the site (the
bridge puts every native plugin on `window.Capacitor.Plugins`, JSExport.swift). In a browser nothing changes.

In the app:

| What | Why |
|---|---|
| A shared or copied link starts with `https://milonhareaya.web.app/` | `location.origin` is `capacitor://localhost` |
| Share through the `Share` plugin; a cancel ("Share canceled") copies nothing | today's browser fallback copies after a cancel (kept in browsers) |
| Copy with `navigator.clipboard.writeText` (from a tap: works in WKWebView since iOS 13.4); the Clipboard plugin only if the simulator says otherwise | one plugin less |
| No "add to home screen", no "install", no "save the book offline" row; no service worker, no `startOffline` | it is the app, and the book is in it |
| Status bar `SystemBars.setStyle`: light and sepia `LIGHT`, dark `DARK`, system `DEFAULT` | Capacitor's names (SystemBars.swift: `DARK` = light text) |
| Saved entries, history, place, tabs, settings are copied to `Preferences` | iOS may wipe a web view's `localStorage` when space is short |
| An entry opened from the phone's search (3) goes through `navigate()` | a sheet that is open closes first |

**The copy (review 5, round 3 point 1): restore before anything reads the storage.** `state.ts` makes its stores at
import, and a static import runs before `main.tsx`'s own code. So `main.tsx` statically imports only what holds no
stored state (the CSS and fonts, `install.ts`'s `startInstall`, `native.ts`); both paths then run
`await (inApp() ? restoreIfWiped() : null)`, then `import('./state')` and `import('./app')` (dynamic), then render. In
browsers this costs one more script request before the first paint (the chunk is in `assets/`, so `assets-list.json`
and the offline shell keep it); the existing e2e suites (offline reload, install) must still pass. `restoreIfWiped`: the marker
`milon.here` missing from `localStorage` while the preference `milon.backup` exists = the storage was wiped: every key
of the backup is written back; then the marker is set. No reload. After it, every `save()` of `store.ts` schedules
(500 ms) one JSON of all `milon.*` keys but the marker into `milon.backup`, and it is written at once when the page is
hidden (`visibilitychange`). No backup is written before `restoreIfWiped` ended.

## 3. The native part (`ios/SceneDelegate.swift`, replaces the template's file)

- The template's scene delegate, still forwarding every call to `SceneDelegateProxy.shared`; its root view controller
  is ours, `MainViewController`: the web view with the back swipe (`allowsBackForwardNavigationGestures`). Whether the
  swipe is from the side a Hebrew reader expects is checked on the simulator in Hebrew (review 10); if not, it is
  turned off (the site has its own back and sheet closing).
- **The dictionary in the phone's search (Core Spotlight):** in the background, when the book's `built` stamp differs
  from the one indexed last: delete ours, then add every entry that has a headword (`public/data/index/entries.json`
  and the section names of `toc.json`), in batches of 500; the stamp is stored only after the last batch succeeded.
  Title = the headword, description = "מילון הראיה · section". The item's id is the entry id.
- **A tap on a result (review 1):** Capacitor's proxy drops every user activity but web browsing
  (CAPSceneDelegateProxy.swift), and on a cold start the plugin does not exist yet. So the scene delegate itself takes
  `CSSearchableItemActionType` from `scene(_:continue:)` and from `connectionOptions.userActivities` in
  `willConnectTo`, keeps the id in a static `pendingOpen`, and hands it to the plugin `Milon` if loaded; the plugin's
  `load()` sends a pending one. To the page it is the event `open` with `retainUntilConsumed: true` (a listener added later
  still gets it).
- **For the simulator test only (round 3 point 2):** `simctl` can't send a user activity, so in Debug builds
  (`#if DEBUG`) a launch argument `-milonOpen <id>` feeds the same `pendingOpen`. The real tap differs only in reading
  `CSSearchableItemActivityIdentifier`; it is tried by hand once on TestFlight.
- **Later, not now:** shared links opening in the app (universal links): they need the Team ID, a file on the site and a
  signing capability.

## 4. The Xcode project (`ios/configure.mjs`, Node, so it runs and is tested on Windows)

Works on the project `cap add ios --packagemanager SPM` generates; any change that does not find its place stops the
build.

- `App/SceneDelegate.swift` replaced by ours (same file, so the project's source entry stays).
- `AppIcon-512@2x.png`: ours, 1024×1024, no transparency (`ios/icon-1024.png`, made from `site/public/icon-512.png`'s
  design at full size).
- `Info.plist`: `CFBundleDisplayName` "מילון הראיה", `CFBundleDevelopmentRegion` `he`, `CFBundleLocalizations` [he],
  `UIRequiredDeviceCapabilities` [arm64], `ITSAppUsesNonExemptEncryption` false.
- `project.pbxproj` (review 3): `developmentRegion = he`, `knownRegions` (he, Base); and `PrivacyInfo.xcprivacy` at the
  bundle's root, by four entries: a `PBXFileReference`, a `PBXBuildFile`, a child of the App group, a line in the
  Resources build phase. Its content: no tracking, no data collected, `UserDefaults` reason CA92.1 (the Preferences
  plugin uses `UserDefaults.standard` and ships no manifest).
- The launch screen: no picture, the site's paper colour (light is the site's default; a dark-theme reader sees it for a
  moment: accepted, review 12).

## 5. Building (`ios/build.sh`, bash, macOS)

In a work folder `ios/build/` (ignored by `ios/.gitignore`):

1. The book's data: `MILON_DATA` when set; else `ios/fetch_book.mjs` downloads the live site's data by its
   `data/offline.json` (each file's size checked) and `toc.json`, so the book's text is never in the public repo. It
   refuses a `toc.json` whose `ids` is not `registered`, prints the `built` stamp, and warns when the live
   `assets-list.json` names another script than the local build (the deployed data may be older or newer than this
   commit's code; review 9).
2. The site's build with that data into `ios/build/www`, with `MILON_APP=1`: `vite.config.ts` then holds the data to the
   stable-ids guard as a deploy does (`idsProblem(…, true)`; review 2). Then the web-only files are removed from it:
   `sw.js`, `manifest.webmanifest`, `assets-list.json`, `.well-known/`, `data/offline.json` (review 8).
3. A throwaway `package.json` in the work folder and `npm install` of `@capacitor/core`, `cli`, `ios` 8.6.0,
   `@capacitor/share` 8.0.3, `@capacitor/preferences` 8.0.1 (the site's `package.json` untouched); a
   `capacitor.config.json` (`appId`, `appName`, `webDir` www, `backgroundColor` the paper colour); `cap add ios
   --packagemanager SPM`, `cap sync ios`, `node configure.mjs`.
4. Version: `MARKETING_VERSION` 1.0.0 (the user's later choice); build number `git rev-list --count HEAD` (grows with
   every commit, as ma-roim), both given to `xcodebuild`.
5. Without a key: a simulator build. With `ASC_KEY_FILE`, `ASC_KEY_ID`, `ASC_ISSUER_ID`, `APPLE_TEAM_ID`: archive and
   upload to App Store Connect (TestFlight); nothing goes to review.

Workflows (written now, run only after a push the user allows; by hand only, `workflow_dispatch`, which GitHub
offers only on the default branch): `ios-check.yml` (simulator build and test) and `ios-upload.yml` (signed upload).
Results as a workflow artifact, which in a public repo any signed-in GitHub user can download: harmless (the text is on
the live site), but not private (review 11).

## 6. Tests

- **Vitest** (`site/test/native.test.ts`), red first: in a browser nothing changes (links, hints, worker); in the app
  (a fake bridge): link base, share with no copy after a cancel, copy, no hints, no offline row, the status bar per theme
  (the four rows above), the backup (written, debounced, at hiding, without the marker), restore after a wipe before
  any store is made, no `milon.*` key read before `restoreIfWiped` resolves, no restore on a normal start, no backup
  before the check, `open` navigates.
- **The ids guard** (`site/test/ids.test.ts` or a node test): `MILON_APP=1` with a non-registered `toc.json` fails the
  build.
- **The generated project, on Windows** (`ios/configure.test.mjs`, `node --test`): `configure.mjs` on the real template
  of `@capacitor/cli` 8.6.0: the plist keys, the four pbxproj entries of the privacy file, `developmentRegion`, the
  privacy file's content, the icon (1024, no alpha), the scene delegate replaced; a template without an expected place
  fails. And a www folder after step 2 holds none of the web-only files.
- **The app's pages, locally:** Playwright WebKit on the app's build with a fake bridge: start page without hints,
  search, an entry, no request outside the app's own files.
- **On the simulator** (GitHub, later; `ios/sim_test.sh` + `sim_test.js`): first launch, second launch, a launch after
  `localStorage` was cleared (restored); search and an entry; plugins present; Spotlight indexed; an entry opened by
  `-milonOpen <id>` from a cold start (and `configure.test.mjs` checks the argument is inside `#if DEBUG`); the back swipe in Hebrew; screenshots.
- All existing site checks still pass (`qa/check_web.py`).

## 7. The store

Prepared now, in Hebrew, in `ios/store/` (gitignored, as Play's listing is): name, subtitle (30 characters), description,
keywords (100), promotional text, the note to the reviewer (English), and screenshots from Playwright at Apple's sizes:
iPhone 6.9" 1320×2868 and iPad 13" 2064×2752. Waiting for the user: the API key (Apple's error, 11/12), the app record in
App Store Connect, written permission for the book's text, the EU trader status, a **Support URL** and a hosted **Privacy
Policy URL** (proposed: a `privacy.html` on the site, Hebrew and English, the user's wording to approve:
`PRIVACY_POLICY.md` speaks of Android only).

## 8. Risks

- **4.2 rejection:** possible in spite of 2-3; then a reply to the reviewer, and universal links or a widget as more.
- **Swift not compiled yet:** small, and copies patterns that work in ma-roim; the first GitHub build tells.
- **The book ages inside the app:** a new DOCX needs a new app version. Accepted for 1.0; an update over the network is a
  later question for the user.
- **The same saved entries are not shared** between the PWA and the app (separate storage). Accepted.

## 9. Built (13/12/2026), and where it departs from the plan

- `ios/package.json` (with its lock) holds the pinned Capacitor packages instead of a throwaway one: `npm ci` in
  `build.sh`, and the tests on Windows read Capacitor's template from it. The site's `package.json` gains only the
  script `e2e:ios`.
- The icon is the design's master `design/icons/icon-1024.png` (`parser/lab/scripts/make_icons.py`, RGB, no alpha),
  not a copy in `ios/`.
- No Clipboard plugin: the copy uses `navigator.clipboard` (the simulator test is where it would show otherwise).
- The site's start: `main.tsx` (fonts, styles, `install.ts`, `native.ts`) and `boot.tsx` (everything else, imported
  after the restore).
- Tests: `site/test/native.test.ts` (17), `site/test/ids-guard.test.ts` (+3), `ios/configure.test.mjs` (6, on the real
  template), `site/e2e/app.ios.ts` (4, the app's build in WebKit with a fake bridge: `npm --prefix site run e2e:ios`
  after `build.sh` step 2), `ios/sim_test.sh` (GitHub, not run yet).
- Not run yet (needs a push): `build.sh` steps 3-5, Swift's compilation, the simulator test.
