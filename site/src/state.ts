import { load, persisted, store } from './store';
import { entryHash, go, parse, route } from './route';
import type { Book } from './sources';
import { statusBar } from './native';

// ---- reader settings (CSS variables on <html>, no re-render) ----
// The background is light unless chosen otherwise (the user, 18/11/2026: "make light mode the default"; until then
// it followed the device, and a phone in dark mode opened the site dark). `v` 2: settings stored before then said
// 'system' whether or not anyone chose it (changing the text size stored it too), so a stored 'system' without `v`
// becomes light, once; one chosen since is kept.
export type Settings = { size: number; spacing: number; theme: 'system' | 'light' | 'sepia' | 'dark'; sources: boolean; v: number };
export const SIZES = [16, 17.5, 19, 21, 23.5];
export const SPACINGS = [1.6, 1.85, 2.1];
const before = load<Record<string, unknown> | null>('settings', null);
export const settings = persisted<Settings>('settings', { size: 2, spacing: 1, theme: 'light', sources: true, v: 2 });
if (before && before.v === undefined && before.theme === 'system') settings.set({ ...settings.get(), theme: 'light' });

function applySettings(s: Settings) {
  const d = document.documentElement;
  d.style.setProperty('--fs', SIZES[s.size] + 'px');
  d.style.setProperty('--lh', String(SPACINGS[s.spacing]));
  const dark = s.theme === 'dark' || (s.theme === 'system' && matchMedia('(prefers-color-scheme: dark)').matches);
  d.dataset.theme = s.theme === 'sepia' ? 'sepia' : dark ? 'dark' : 'light';
  d.dataset.sources = s.sources ? 'on' : 'off';
  statusBar(s.theme);   // the iPhone app's status bar (native.ts)
  const meta = document.querySelector('meta[name=theme-color]');
  if (meta) meta.setAttribute('content', getComputedStyle(d).getPropertyValue('--paper').trim() || '#FAFBFC');
}
applySettings(settings.get());
settings.sub(applySettings);
try { matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => applySettings(settings.get())); } catch { /* old Safari */ }

// ---- the reading place: the entry at the top of the screen ----
export type Place = { id: string; n: number; hw: string | null; sec: string; letter: string | null; frac: number };
export const place = persisted<Place | null>('place', null);

// ---- history and saved entries ----
// gone: the entry is not in this version of the book (migrate.ts, F7); kept, as it may come back
export type Visit = { id: string; hw: string | null; sec: string; t: number; gone?: boolean };
export const visits = persisted<Visit[]>('visits', []);
export function addVisit(v: Omit<Visit, 't'>) {
  const list = visits.get().filter((x) => x.id !== v.id);
  list.unshift({ ...v, t: Date.now() });
  visits.set(list.slice(0, 200));
}
export const searches = persisted<{ q: string; t: number }[]>('searches', []);
export function addSearch(q: string) {
  q = q.trim();
  if (!q) return;
  searches.set([{ q, t: Date.now() }, ...searches.get().filter((x) => x.q !== q)].slice(0, 50));
}
export type Saved = { id: string; hw: string | null; sec: string; note?: string; t: number; gone?: boolean };
export const saved = persisted<Saved[]>('saved', []);
export const isSaved = (id: string) => saved.get().some((s) => s.id === id);
export function toggleSaved(s: Omit<Saved, 't'>) {
  const list = saved.get();
  saved.set(list.some((x) => x.id === s.id) ? list.filter((x) => x.id !== s.id) : [{ ...s, t: Date.now() }, ...list]);
}

// ---- tabs: each one a place in the book (a hash) ----
export type Tab = { key: string; hash: string; title: string };
export const tabs = persisted<Tab[]>('tabs', [{ key: 't1', hash: '#/read', title: 'קריאה' }]);
export const activeTab = persisted<string>('tab', 't1');
export const MAX_TABS = 6;

export function currentTab(): Tab {
  const list = tabs.get();
  return list.find((t) => t.key === activeTab.get()) || list[0];
}
export function updateTab(hash: string, title: string) {
  const key = activeTab.get();
  tabs.set(tabs.get().map((t) => (t.key === key ? { ...t, hash, title } : t)));
}
let seq = 0;
const newKey = () => 't' + Date.now().toString(36) + (seq++).toString(36);   // unique even within one millisecond

export function openTab(hash: string, title: string) {
  let list = tabs.get();
  const key = newKey();
  list = [...list, { key, hash, title }];
  while (list.length > MAX_TABS) {   // the oldest tab that isn't the one being read goes
    const i = list.findIndex((t) => t.key !== key && t.key !== activeTab.get());
    list.splice(i < 0 ? 0 : i, 1);
  }
  tabs.set(list);
  activeTab.set(key);
  navigate(hash);
}
export function switchTab(key: string) {
  const t = tabs.get().find((x) => x.key === key);
  if (!t) return;
  activeTab.set(key);
  navigate(t.hash);
}
// Closing the tab being read moves to its neighbour (the one after it, or before it when it was the last), as in a
// browser; closing the only tab leaves a fresh one at the reading place.
export function closeTab(key: string) {
  const old = tabs.get();
  const at = old.findIndex((t) => t.key === key);
  if (at < 0) return;
  let list = old.filter((t) => t.key !== key);
  if (!list.length) list = [{ key: newKey(), hash: '#/read', title: 'קריאה' }];
  tabs.set(list);
  if (activeTab.get() === key) switchTab(list[Math.min(at, list.length - 1)].key);
}
export const openEntryInNewTab = (id: string, hw: string | null) => openTab(entryHash(id), hw || 'קריאה');

// ---- sheets (one at a time) ----
// `peek`: a card the mouse opened by resting on a reference or a note (wide screens); it is not a history step,
// doesn't cover the page, and goes when the mouse leaves (peek.ts). A click turns it into an ordinary card.
export type SheetState =
  | { kind: 'ref'; id: string; anchor?: DOMRect; peek?: boolean; hw?: string | null }   // hw: for the search, if gone
  | { kind: 'note'; html: string; num: string; anchor?: DOMRect; peek?: boolean; entry?: string }
  | { kind: 'entry'; id: string; hw: string | null; sec: string }
  | { kind: 'src'; text: string; books: Book[]; anchor?: DOMRect; peek?: boolean }   // a source's books (sources.ts)
  | { kind: 'toc' } | { kind: 'settings' } | { kind: 'tabs' };
export const sheet = store<SheetState | null>(null);
export const isPeek = (s: SheetState | null) => !!s && 'peek' in s && !!s.peek;

// Back (the Android button, a swipe) closes the sheet before it leaves the page.
let sheetPushed = false;
export function openSheet(s: SheetState) {
  if (!sheetPushed) { history.pushState({ sheet: 1 }, ''); sheetPushed = true; }
  sheet.set(s);
}
export function closeSheet() {
  if (sheetPushed) { sheetPushed = false; history.back(); }
  sheet.set(null);
}
// a card the mouse opens: never over a card that was opened by a click (or any other sheet)
export function peekSheet(s: SheetState & { peek: true }) {
  const cur = sheet.get();
  if (sheetPushed || (cur && !isPeek(cur))) return;
  sheet.set(s);
}
export function unpeek() {
  if (isPeek(sheet.get())) sheet.set(null);
}
window.addEventListener('popstate', () => {
  if (sheetPushed) { sheetPushed = false; sheet.set(null); }
});

// Going somewhere from inside a sheet: the sheet's history step becomes the new place (going back from it with
// history.back() would race the new hash).
export function navigate(hash: string) {
  if (sheetPushed) {
    sheetPushed = false;
    sheet.set(null);
    history.replaceState(null, '', hash);
    route.set(parse(hash));
  } else {
    sheet.set(null);             // a card the mouse opened (no history step of its own)
    go(hash);
  }
}
