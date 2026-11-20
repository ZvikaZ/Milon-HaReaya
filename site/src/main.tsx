import { render } from 'preact';
// The text's font from the site itself (F1): Frank Ruhl Libre, one variable file per script (Hebrew 18 KB; the
// Latin one, 44 KB, for digits and punctuation), font-display swap, cached by sw.js. Until 18/11/2026 the page
// waited for Google's stylesheet before showing anything: 5 s on a slow connection, and on a weak one the browser
// tests timed out waiting for the page to load.
import '@fontsource-variable/frank-ruhl-libre';
import './styles.css';
import './state';
import { App } from './app';
import { prepareSearch } from './searchview';
import { startOffline } from './offline';
import { startSources } from './sources';
import { startInstall } from './install';

startInstall();       // before the first render: Chrome's install event often comes first
render(<App />, document.getElementById('app')!);

// public/sw.js: the app on a bad connection, and what was read offline (not in dev: it would hide Vite's updates)
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(() => { /* no offline */ }); });
}

// the whole book saved for an older version: save this version in the background (offline.ts, F9)
window.setTimeout(() => { startOffline().catch(() => undefined); }, 4000);

// the abbreviation lists (6 KB): the sources that name a book become clickable when they arrive (sources.ts, S1)
startSources();

// the search's files once the first screen has settled and the browser is idle, so the first search finds them
// here (searchview.tsx, prepareSearch)
type Idle = (f: () => void, o?: { timeout: number }) => number;
const idle: Idle = (window as unknown as { requestIdleCallback?: Idle }).requestIdleCallback || ((f) => window.setTimeout(f, 1));
window.setTimeout(() => idle(() => { prepareSearch().catch(() => undefined); }, { timeout: 5000 }), 2500);
