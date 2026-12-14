import { store } from './store';

// Hash routes (static hosting needs no rewrites, and the Android WebView keeps its history):
//   #/            home              #/read        the reader at the saved place
//   #/e/<id>      the reader at an entry          #/c/<n>      the reader at a chunk's start
//   #/e/<id>?n=3  the entry with its note 3 open (a link to a footnote: the user, 17/11/2026)
//   #/search?q=   search            #/saved, #/history
// A note is named by the number the reader sees in the entry, not by webber's keys (they hold the DOCX's page
// numbers, which a new version of the book moves).
export type Route =
  | { name: 'home' } | { name: 'read' } | { name: 'entry'; id: string; note?: string; q?: string } | { name: 'chunk'; n: number }
  | { name: 'search'; q: string } | { name: 'saved' } | { name: 'history' };

export function parse(hash: string): Route {
  const h = hash.replace(/^#/, '');
  if (h.startsWith('/e/')) {
    // an id never holds a raw "?" (entryHash encodes it), so the first one starts the query
    const rest = h.slice(3);
    const q = rest.indexOf('?');
    const id = decodeURIComponent(q < 0 ? rest : rest.slice(0, q));
    const m = q < 0 ? null : /[?&]n=([^&]+)/.exec(rest.slice(q));
    // ?q=: opened from a search result, its words to be marked (F8)
    const s = q < 0 ? null : /[?&]q=([^&]+)/.exec(rest.slice(q));
    const r: Route = { name: 'entry', id };
    if (m) r.note = decodeURIComponent(m[1]);
    if (s) r.q = decodeURIComponent(s[1]);
    return r;
  }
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
export const noteHash = (id: string, num: string) => entryHash(id) + '?n=' + encodeURIComponent(num);
// an entry opened from a search result: its words marked, and the note's card when they are in note `num` (F8)
export const resultHash = (id: string, q: string, num?: string) =>
  entryHash(id) + '?q=' + encodeURIComponent(q) + (num ? '&n=' + encodeURIComponent(num) : '');
export const isReader = (r: Route) => r.name === 'read' || r.name === 'entry' || r.name === 'chunk';

export const route = store<Route>(parse(location.hash));
// the address the app has followed or written itself. Another one in location.hash is a link just followed, whose
// hashchange is still on its way.
let known = location.hash;
window.addEventListener('hashchange', () => { known = location.hash; route.set(parse(known)); });

/** Writes the address in place of the current history step (no hashchange comes of it). */
export function replaceHash(hash: string, state: unknown = history.state) {
  history.replaceState(state, '', hash);
  known = location.hash;
}

export function go(hash: string) {
  if (location.hash === hash) route.set(parse(hash));
  else location.hash = hash;
}

// The reader keeps the address on the entry being read, without adding history steps. Never over a link just followed:
// until 14/12/2026 the entry at the top, named between the click and its hashchange, undid the click.
export function quietHash(hash: string) {
  if (location.hash === known && known !== hash) replaceHash(hash);
}
