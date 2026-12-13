// The app's start, after main.tsx: the stores (state.ts) are made when this module is imported, so main.tsx imports
// it only after the iPhone app's restore (docs/plan-ios-app.md 2, native.ts restoreIfWiped).
import { render } from 'preact';
import { navigate } from './state';
import { App } from './app';
import { prepareSearch } from './searchview';
import { startOffline } from './offline';
import { startSources } from './sources';
import { entryHash } from './route';
import { inApp, onOpen } from './native';

export function boot() {
  render(<App />, document.getElementById('app')!);

  // public/sw.js: the app on a bad connection, and what was read offline (not in dev: it would hide Vite's updates;
  // not in the iPhone app, which carries the book)
  if (import.meta.env.PROD && 'serviceWorker' in navigator && !inApp()) {
    const reg = () => { navigator.serviceWorker.register('/sw.js').catch(() => { /* no offline */ }); };
    // this module loads after main.tsx: the page may be loaded already
    if (document.readyState === 'complete') reg(); else window.addEventListener('load', reg);
  }

  // an entry chosen in the phone's search (the iPhone app; native.ts)
  onOpen((id) => navigate(entryHash(id)));

  // the whole book saved for an older version: save this version in the background (offline.ts, F9)
  window.setTimeout(() => { startOffline().catch(() => undefined); }, 4000);

  // the abbreviation lists (6 KB): the sources that name a book become clickable when they arrive (sources.ts, S1)
  startSources();

  // the search's files once the first screen has settled and the browser is idle, so the first search finds them
  // here (searchview.tsx, prepareSearch)
  type Idle = (f: () => void, o?: { timeout: number }) => number;
  const idle: Idle = (window as unknown as { requestIdleCallback?: Idle }).requestIdleCallback || ((f) => window.setTimeout(f, 1));
  window.setTimeout(() => idle(() => { prepareSearch().catch(() => undefined); }, { timeout: 5000 }), 2500);
}
