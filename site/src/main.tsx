import { render } from 'preact';
import './styles.css';
import './state';
import { App } from './app';
import { prepareSearch } from './searchview';

render(<App />, document.getElementById('app')!);

// public/sw.js: the app on a bad connection, and what was read offline (not in dev: it would hide Vite's updates)
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(() => { /* no offline */ }); });
}

// the search's files once the first screen has settled and the browser is idle, so the first search finds them
// here (searchview.tsx, prepareSearch)
type Idle = (f: () => void, o?: { timeout: number }) => number;
const idle: Idle = (window as unknown as { requestIdleCallback?: Idle }).requestIdleCallback || ((f) => window.setTimeout(f, 1));
window.setTimeout(() => idle(() => { prepareSearch().catch(() => undefined); }, { timeout: 5000 }), 2500);
