// The whole book on the device (F9, docs/plan-offline-book.md): every data file of this build, the app's own files,
// saved into the service worker's caches from the page itself (it works before the worker controls the page). The
// worker (public/sw.js) then answers them from the cache: every part readable and the search working offline.
import { DATA, built, dataUrl, loadToc } from './data';
import { isIos, isStandalone } from './install';
import { load, save, store } from './store';
import { inApp } from './native';

const DATA_CACHE = 'data-v1';
const SHELL_CACHE = 'shell-v1';
const AT_ONCE = 6;
const TRIES = 3;

// none: not saved (the button); saving: p of 1; partial: stopped at p (the button continues); saved: all of it;
// iosTab: an iPhone's browser tab (its storage is not the home-screen app's: save from there); unsupported: no
// Cache API. `update`: the save is of a new version of the book, in the background.
export type BookState =
  | { k: 'none' } | { k: 'saving'; p: number; update?: boolean } | { k: 'partial'; p: number; err?: string }
  | { k: 'saved' } | { k: 'iosTab' } | { k: 'unsupported' };
export const book = store<BookState>({ k: 'none' });

type List = { files: [string, number][]; bytes: number };

// the iPhone app carries the whole book inside it (docs/plan-ios-app.md 2): nothing to save
const hasCaches = () => typeof caches !== 'undefined' && !inApp();
// an iPhone's or iPad's browser tab: Safari keeps its storage apart from the home-screen app's (plan 5a.6)
const isIosTab = () => typeof navigator !== 'undefined' && isIos(navigator)
  && !isStandalone(navigator, typeof matchMedia === 'function' ? (q) => matchMedia(q) : undefined);
// the device's choice: the build the whole book was (or is being) saved for; '' when not chosen
const choice = () => load('offline', '');

// the book's size on the device, from the build (vite.config.ts writes it into the page), in MB; 0 when unknown
export function bookMB(): number {
  if (typeof document === 'undefined') return 0;
  const m = document.querySelector('meta[name="book-bytes"]');
  const b = m ? parseInt(m.getAttribute('content') || '', 10) : 0;
  return b > 0 ? Math.round(b / 1e6) : 0;
}

async function getList(): Promise<List> {
  const r = await fetch(dataUrl('offline.json'));
  if (!r.ok) throw new Error('offline.json: ' + r.status);
  return r.json();
}

// What the device holds: read from the cache (one keys() call), so a book the browser wiped shows "save" again.
export async function bookState(): Promise<BookState> {
  if (!hasCaches()) return { k: 'unsupported' };
  if (isIosTab()) return { k: 'iosTab' };
  if (!choice()) return { k: 'none' };
  try {
    await loadToc();
    const list = await getList();
    const have = new Set((await (await caches.open(DATA_CACHE)).keys()).map((r) => new URL(r.url).pathname + new URL(r.url).search));
    let got = 0;
    for (const [f, b] of list.files) if (have.has(dataUrl(f))) got += b;
    return got >= list.bytes ? { k: 'saved' } : { k: 'partial', p: list.bytes ? got / list.bytes : 0 };
  } catch {
    return { k: 'partial', p: 0 };
  }
}

// a look at the device, dropped when a save or a removal began meanwhile (it would show a state older than theirs)
let gen = 0;
export async function refreshBook() {
  if (running) return;
  const g = gen;
  const s = await bookState();
  if (g === gen && !running) book.set(s);
}

let running = false;
let stopAsked = false;
export function stopSaving() { stopAsked = true; }

async function getRetried(url: string, init?: RequestInit): Promise<Response> {
  let err: unknown;
  for (let i = 0; i < TRIES; i++) {
    try {
      const r = await fetch(url, init);
      if (r.ok) return r;
      err = new Error(url + ': ' + r.status);
    } catch (e) { err = e; }
  }
  throw err;
}

// the running page's script, as its <script> names it: the app's files are saved only when the build's list is of
// this very build (never a mix of two builds)
function runningIndex(): string {
  const s = document.querySelector('script[src*="/assets/index-"]');
  const m = s && (s.getAttribute('src') || '').match(/index-[\w-]+\.js/);
  return m ? m[0] : '';
}

async function saveShell() {
  const r = await fetch('/assets-list.json', { cache: 'no-cache' });
  if (!r.ok) return;
  const list: { index: string; files: string[] } = await r.json();
  if (!list.index || list.index !== runningIndex()) return;
  const shell = await caches.open(SHELL_CACHE);
  const have = new Set((await shell.keys()).map((k) => new URL(k.url).pathname));
  for (const u of ['/', ...list.files.map((f) => '/assets/' + f)]) {
    if (u !== '/' && have.has(u)) continue;
    await shell.put(u, await getRetried(u, u === '/' ? { cache: 'no-cache' } : undefined));
  }
}

// Save every file of this build not saved yet, AT_ONCE at a time; progress = bytes saved / total. A file that fails
// TRIES times stops the save, what was saved stays ("partial": the button continues). `update`: a new build saved in
// the background (the row says so).
export async function saveBook(update = false): Promise<void> {
  if (running || !hasCaches()) return;
  running = true;
  gen++;
  stopAsked = false;
  try {
    await loadToc();
    save('offline', built);
    const nav = navigator as Navigator & { storage?: { persist?: () => Promise<boolean> } };
    if (nav.storage && nav.storage.persist) nav.storage.persist().catch(() => false);
    const list = await getList();
    const cache = await caches.open(DATA_CACHE);
    const have = new Set((await cache.keys()).map((r) => new URL(r.url).pathname + new URL(r.url).search));
    const todo = list.files.filter(([f]) => !have.has(dataUrl(f)));
    let done = list.bytes - todo.reduce((s, [, b]) => s + b, 0);
    const show = () => book.set({ k: 'saving', p: list.bytes ? done / list.bytes : 1, update });
    show();
    await cache.put(DATA + 'toc.json', await getRetried(DATA + 'toc.json', { cache: 'no-cache' }));
    await cache.put(dataUrl('offline.json'), await getRetried(dataUrl('offline.json')));
    let next = 0;
    let failed: unknown = null;
    const worker = async () => {
      while (next < todo.length && !failed && !stopAsked) {
        const [f, b] = todo[next++];
        try {
          const u = dataUrl(f);
          await cache.put(u, await getRetried(u));
          done += b;
          show();
        } catch (e) { failed = e; }
      }
    };
    await Promise.all(Array.from({ length: AT_ONCE }, worker));
    if (failed) throw failed;
    if (stopAsked) { book.set({ k: 'partial', p: list.bytes ? done / list.bytes : 0 }); return; }
    await saveShell().catch(() => undefined);   // the app's files: best effort (the worker caches them as used too)
    book.set({ k: 'saved' });
  } catch (e) {
    const quota = e instanceof Error && e.name === 'QuotaExceededError';
    const s = await bookState();
    book.set({ k: 'partial', p: s.k === 'partial' ? s.p : 0, err: quota ? 'quota' : 'net' });
  } finally {
    running = false;
  }
}

// Remove the saved book: this build's data files go (the worker caches again what is read); the choice is cleared.
// The app's own files stay (small, and the worker's anyway).
export async function removeBook(): Promise<void> {
  if (!hasCaches() || running) return;
  gen++;
  save('offline', '');
  const cache = await caches.open(DATA_CACHE);
  await Promise.all((await cache.keys()).filter((r) => new URL(r.url).searchParams.has('v')).map((r) => cache.delete(r)));
  book.set({ k: 'none' });
}

// At start: the book was saved for an older build and this is a new one: save the new build in the background
// (the worker drops the old build's files as the new ones come). Not on a data-saving connection: the row then
// offers to continue.
export async function startOffline(): Promise<void> {
  if (!hasCaches()) return;
  const c = choice();
  if (!c) return;
  try { await loadToc(); } catch { return; }
  const conn = (navigator as Navigator & { connection?: { saveData?: boolean } }).connection;
  if (c !== built && !(conn && conn.saveData) && !isIosTab()) await saveBook(true);
}
