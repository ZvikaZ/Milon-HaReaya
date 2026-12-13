// The text's font from the site itself (F1): Frank Ruhl Libre, one variable file per script (Hebrew 18 KB; the
// Latin one, 44 KB, for digits and punctuation), font-display swap, cached by sw.js. Until 18/11/2026 the page
// waited for Google's stylesheet before showing anything: 5 s on a slow connection, and on a weak one the browser
// tests timed out waiting for the page to load.
import '@fontsource-variable/frank-ruhl-libre';
import './styles.css';
import { startInstall } from './install';
import { inApp, restoreIfWiped } from './native';

// Only modules that read no stored value are imported here (docs/plan-ios-app.md 2): in the iPhone app a storage
// that iOS wiped gets its copy back first, and the stores (state.ts, imported by boot.tsx) are made after it. In a
// browser the same order, at the cost of one more script file before the first screen.
startInstall();       // before the first render: Chrome's install event often comes first
(inApp() ? restoreIfWiped() : Promise.resolve())
  .then(() => import('./boot'))
  .then((m) => m.boot());
