# Plan: an "install on this computer" button (desktop)

The Rav (via the user, 21/11/2026): he doesn't find the browser's install button on his computer. Chrome hides it
as a small icon at the end of the address bar (or deep in its menu); Edge in "Apps" in its menu.

## What

1. **Chrome / Edge on a computer** (the browser fires `beforeinstallprompt`): the start page shows a note like the
   iPhone hint (`aside.ioshint`'s look): **"מילון הראיה כאפליקציה במחשב"**, "פותחים אותו מתפריט התחל או משולחן העבודה,
   בחלון משלו." and a button **"התקנה במחשב"**. The button calls the saved event's `prompt()`; the browser's own
   dialog asks. Accepted (`userChoice.outcome === 'accepted'`, or `appinstalled`): the note goes. A ✕ closes it for
   good (stored, as the iPhone hint).
2. **Safari on a Mac** (no such event; Safari 17+ has File → Add to Dock): the same note, with the words
   "בתפריט File בחרו Add to Dock." instead of a button.
3. **Nowhere else**:
   - phones and tablets: Android has the Play app (installing the site there would make a second icon), iOS has
     its own hint;
   - Firefox: it can't install sites, so no note;
   - the installed app itself (`display-mode: standalone`);
   - any time Chrome sends no event (already installed, or not installable).
   Desktop is told apart by the user agent (no Android/Mobi/iPhone/iPad) and a fine pointer.

## How

- `install.ts`: `startInstall()` (called from main.tsx at start) listens for `beforeinstallprompt`
  (`preventDefault`, kept in a store) and `appinstalled` (clears it, stores "installed").
  - `desktopInstall()` returns `'prompt' | 'safari' | null` by the rules above.
  - `installNow()` runs the prompt and clears the event: Chrome allows `prompt()` only once per event.
  - `closeInstallHint()`.
- `views.tsx`: `InstallHint` on the start page, next to `IosHint`. It re-renders when the event arrives, since the
  event can come after the first render.
- Tests:
  - unit (install.test.ts): the decision on each user agent, the event, and ✕;
  - screens: the note, the button calling `prompt`, and the note going after "accepted";
  - browser: none, since Playwright's Chromium fires no `beforeinstallprompt` reliably.
- Also tell the user the manual ways (done, 21/11).
