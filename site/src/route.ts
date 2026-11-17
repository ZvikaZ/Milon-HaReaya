import { store } from './store';

// Hash routes (static hosting needs no rewrites, and the Android WebView keeps its history):
//   #/            home              #/read        the reader at the saved place
//   #/e/<id>      the reader at an entry          #/c/<n>      the reader at a chunk's start
//   #/search?q=   search            #/saved, #/history
export type Route =
  | { name: 'home' } | { name: 'read' } | { name: 'entry'; id: string } | { name: 'chunk'; n: number }
  | { name: 'search'; q: string } | { name: 'saved' } | { name: 'history' };

export function parse(hash: string): Route {
  const h = hash.replace(/^#/, '');
  if (h.startsWith('/e/')) return { name: 'entry', id: decodeURIComponent(h.slice(3)) };
  if (h.startsWith('/c/')) return { name: 'chunk', n: parseInt(h.slice(3), 10) || 0 };
  if (h.startsWith('/search')) {
    const m = /[?&]q=([^&]*)/.exec(h);
    return { name: 'search', q: m ? decodeURIComponent(m[1]) : '' };
  }
  if (h === '/read') return { name: 'read' };
  if (h === '/saved') return { name: 'saved' };
  if (h === '/history') return { name: 'history' };
  return { name: 'home' };
}

export const entryHash = (id: string) => '#/e/' + encodeURIComponent(id).replace(/%2F/g, '/');
export const isReader = (r: Route) => r.name === 'read' || r.name === 'entry' || r.name === 'chunk';

export const route = store<Route>(parse(location.hash));
window.addEventListener('hashchange', () => route.set(parse(location.hash)));

export function go(hash: string) {
  if (location.hash === hash) route.set(parse(hash));
  else location.hash = hash;
}

// The reader keeps the address on the entry being read, without adding history steps.
export function quietHash(hash: string) {
  if (location.hash !== hash) history.replaceState(history.state, '', hash);
}
