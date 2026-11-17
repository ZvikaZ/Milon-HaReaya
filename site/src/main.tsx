import { render } from 'preact';
import './styles.css';
import './state';
import { App } from './app';

render(<App />, document.getElementById('app')!);

// public/sw.js: the app on a bad connection, and what was read offline (not in dev: it would hide Vite's updates)
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => { navigator.serviceWorker.register('/sw.js').catch(() => { /* no offline */ }); });
}
