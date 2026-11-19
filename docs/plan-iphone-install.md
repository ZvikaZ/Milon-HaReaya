# Plan: the iPhone "add to home screen" hint (19/11/2026)

Approved by the reviewer (19/11) with changes, all taken: storage through `store.ts`'s `load`/`save` (key
`milon.iosHint` = `true`); detection read at render time; `matchMedia` guarded; `aria-label` on ✕; the card's tq
border so it is not a second "continue" card; a browser check for sideways overflow; the iPad-as-Mac, Mac and
standalone cases. The menu item's exact Hebrew label could not be verified, so the text describes the action
("ובחרו בהוספה למסך הבית") instead of quoting it. Built: "(at the bottom or the top)" was dropped (4 lines on a
phone), and the share icon made inline (the icons' style is a block).

## 1. Goal

`docs/status.md`: "iPhone: 'add to home screen' (the PWA), with a short how-to on the site". The user, 19/11:
"iphone is good". An iPhone has no Play app and no install prompt: Safari never offers to install a site, so
a person must know to press Share → "Add to Home Screen". The site is ready for it (`index.html`: apple-touch-icon,
`apple-mobile-web-app-capable`, title; the manifest's `display: standalone`), only the how-to is missing.

## 2. What shows, where

On the start page (`Home`, `views.tsx`), right under the "continue reading" card, a small card:

> **מילון הראיה כאפליקציה באייפון**
> לחצו על כפתור השיתוף [the share icon] ובחרו "הוספה למסך הבית". המילון ייפתח מהמסך הבית, במסך מלא.
> [✕ close]

- Only on iOS/iPadOS (`/iPhone|iPad|iPod/` in the user agent, or `Macintosh` with `navigator.maxTouchPoints > 1`
  for an iPad that reports a Mac), and only when not already running from the home screen
  (`navigator.standalone !== true` and not `matchMedia('(display-mode: standalone)')`).
- Any iOS browser (Safari, Chrome and others since iOS 16.4 can all add to the home screen from their share
  button), so the text names the share button, not Safari.
- ✕ hides it for good on this device: `localStorage` key `milon.iosHint` = `"closed"` (read and written in
  try/catch; storage that throws means the card can show again: harmless).
- Nothing on Android or desktop: Chrome offers its own install there, and the Android app exists.
- The share icon: a small inline SVG (a box with an arrow up), added to `icons.tsx` as `share`.

## 3. Code

- `site/src/install.ts`: `isIos(nav)`, `isStandalone(win)`, `showIosHint(win)` (pure, with the window passed in,
  for the tests), `closeIosHint()`.
- `views.tsx` `Home`: `<IosHint />` after the continue card; its state in a `useState` so ✕ hides it at once.
- `styles.css`: `.ioshint` in the existing card style (the tokens already used by `.continue`), the close button
  44 px for a finger.

## 4. Tests

- `site/test/install.test.ts`: iPhone Safari UA → shown; iPad reporting Macintosh with touch → shown; Mac without
  touch, Android, Windows → not; standalone (`navigator.standalone` true, or display-mode standalone) → not; closed
  in storage → not; storage that throws → shown, no exception.
- `site/test/screens.test.ts`: on an iPhone UA the start page has `.ioshint` with the text; ✕ removes it and it stays
  gone after a re-render; on the default UA there is none.
- Browser (Playwright, iPhone UA on Chrome, the spec book's build): the card shows on the start page and ✕ hides it
  across a reload. Real WebKit tests stay a separate item (status: "iPhone browser tests").
