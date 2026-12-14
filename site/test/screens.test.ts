// Layer 3 of docs/site-tests.md: the screens as components, rendered whole (App) in happy-dom on the spec book's
// data. Search as you type, the sheets, Home / Saved / History and the tab strip. No layout here: the reader is a
// stub (layer 2 tests it, layer 4 in real browsers).
//
// Everything is imported after the per-test vi.resetModules() (setup.ts), Preact included, so the components and
// the test share one Preact. Screens are driven as a person would: input events, key presses, clicks.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { FULL_DATA, SPEC_DATA, hasFull, net, reset } from './setup';

// search.ts's searchText, counted and, when the test opens a gate, held until the test releases it: results can
// then arrive in any order
const ctl = vi.hoisted(() => ({
  calls: [] as string[],
  results: new Map<string, { hits: { id: string }[]; total: number }>(),
  gate: null as Map<string, () => void> | null,
  opened: [] as number[],
  notes: [] as [string, string][],
  marks: [] as { id: string; match: (w: string) => boolean; note?: boolean }[],
  noText: false,
}));
vi.mock('../src/search', async (importOriginal) => {
  const m = await importOriginal<typeof import('../src/search')>();
  return {
    ...m,
    async searchText(q: string, limit?: number) {
      ctl.calls.push(q);
      const r = await m.searchText(q, limit);
      // the text files that did not come (search.ts keeps its files across tests here: the mock's module outlives
      // vi.resetModules, so a failing fetch can't be staged; passage.test.ts fails them for real)
      if (ctl.noText) r.hits.forEach((h) => { delete h.shown; });
      ctl.results.set(q, r);
      if (ctl.gate) await new Promise<void>((res) => ctl.gate!.set(q, res));
      return r;
    },
  };
});
// the reader needs layout; here it only has to exist, and say which chunk it was asked to open
vi.mock('../src/reader', () => ({
  Reader: class {
    open(n: number) { ctl.opened.push(n); return Promise.resolve(); }
    // a marker asked about one word alone: whether any form of it counts
    openNote(id: string, num: string, mk?: (ws: string[]) => (w: string) => boolean) {
      ctl.notes.push([id, num]);
      if (mk) ctl.marks.push({ id, match: (w) => mk([w])(w), note: true });
      return true;
    }
    markWords(id: string, mk: (ws: string[]) => (w: string) => boolean) {
      ctl.marks.push({ id, match: (w) => mk([w])(w) });
      return 1;
    }
    offline() { ctl.opened.push(-1); }
    destroy() {}
  },
}));

// the screen's width: (min-width: 960px) matches when `wide`
const media = vi.hoisted(() => ({ wide: false }));

type Mods = {
  P: typeof import('preact');
  S: typeof import('../src/state');
  R: typeof import('../src/route');
  D: typeof import('../src/data');
  Q: typeof import('../src/search');
  root: HTMLElement;
};
let mounted: Mods | null = null;

const ROWS: [string, string | null, number, number, number][] =
  JSON.parse(fs.readFileSync(path.join(SPEC_DATA, 'index/entries.json'), 'utf8'));
// the made-up old ids of the spec fixture (qa/web_fixtures.py): one led to an entry, one to nothing (F7)
const ALIASES: Record<string, string | null> =
  JSON.parse(fs.readFileSync(path.join(SPEC_DATA, 'index/aliases.json'), 'utf8'));
const OLD = Object.keys(ALIASES).find((k) => ALIASES[k] !== null)!;
const NOW = ALIASES[OLD]!;
const GONE = Object.keys(ALIASES).find((k) => ALIASES[k] === null)!;
const HW = 'אמונה';          // a headword of the spec book that its text uses too
const HW2 = 'חושך';
const NONSENSE = 'זזזקקקטטט';

const tick = (ms = 10) => new Promise((r) => setTimeout(r, ms));
async function until(cond: () => unknown, what: string, ms = 4000) {
  const t0 = Date.now();
  while (!cond()) {
    if (Date.now() - t0 > ms) throw new Error('timed out waiting for ' + what);
    await tick(5);
  }
}
const $ = (sel: string) => mounted!.root.querySelector(sel) as HTMLElement | null;
const $$ = (sel: string) => Array.from(mounted!.root.querySelectorAll(sel)) as HTMLElement[];
const text = (sel: string) => ($(sel) ? $(sel)!.textContent!.trim() : null);
const button = (label: string) => $$('button').find((b) => b.textContent!.trim() === label) || null;

function type(input: HTMLInputElement, v: string) {
  input.value = v;
  input.dispatchEvent(new Event('input', { bubbles: true }));
}
function key(el: EventTarget, k: string) {
  el.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true }));
}
function click(el: HTMLElement, init: MouseEventInit = {}) {
  el.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, button: 0, ...init }));
}
function store(k: string, v: unknown) { localStorage.setItem('milon.' + k, JSON.stringify(v)); }

/** The whole app at `hash`, stores taken from localStorage as set before. */
async function app(hash: string, wide = false): Promise<Mods> {
  media.wide = wide;
  location.hash = hash;
  const P = await import('preact');
  const A = await import('../src/app');
  const m: Mods = {
    P, S: await import('../src/state'), R: await import('../src/route'), D: await import('../src/data'),
    Q: await import('../src/search'), root: document.createElement('div'),
  };
  document.body.appendChild(m.root);
  P.render(P.h(A.App, null), m.root);
  mounted = m;
  return m;
}

/** The search screen is ready: its data loaded and the effects run. */
async function searchReady(m: Mods) {
  await until(() => m.Q.headsReady() && m.D.entryRow(0), 'the search data');
  await tick(30);
}
const pageBox = () => $('.sbox input') as HTMLInputElement;
const headerBox = () => $('.searchpill input') as HTMLInputElement;
// the entries a result list links to (a link of a text hit carries the query too: F8)
const hitIds = () => $$('a.hit').map((a) => (a.getAttribute('href') || '').replace(/\?.*$/, ''));
// a headword row: a link (one entry) or a button that opens in place (several, 5/12/2026); HW's is a button
const ROW = 'ul.sugg > li > a, ul.sugg > li > button.grp';

beforeEach(() => {
  ctl.calls = [];
  ctl.results.clear();
  ctl.gate = null;
  ctl.opened = [];
  ctl.notes = [];
  ctl.marks = [];
  ctl.noText = false;
  // the device's ids are this build's (migrate.ts): the made-up ids the tests store stay as they are. The tests of
  // a new build ("old ids") remove it.
  store('built', 'fixture');
  vi.stubGlobal('matchMedia', (q: string) => ({
    media: q,
    get matches() { return /min-width:\s*960px/.test(q) ? media.wide : false; },
    addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {},
  }));
});
afterEach(() => {
  if (mounted) {
    mounted.P.render(null, mounted.root);
    mounted.root.remove();
    mounted = null;
  }
  if (ctl.gate) ctl.gate.forEach((open) => open());
  delete document.documentElement.dataset.typing;
});

describe('search as you type', () => {
  it('the spec book has the words these tests type', () => {
    expect(ROWS.some((r) => r[1] === HW)).toBe(true);
    expect(ROWS.some((r) => r[1] === HW2)).toBe(true);
  });

  it('searches the text once, after the pause, not on every key', async () => {
    const m = await app('#/search');
    await searchReady(m);
    for (let i = 1; i <= HW.length; i++) {
      type(pageBox(), HW.slice(0, i));
      await tick(25);
    }
    await until(() => ctl.calls.includes(HW), 'the search of the whole word');
    await tick(250);
    // the first key may search at once (nothing is shown yet); the keys after it wait for the pause
    expect(ctl.calls.filter((c) => c === HW).length).toBe(1);
    for (let i = 2; i < HW.length; i++) expect(ctl.calls).not.toContain(HW.slice(0, i));
    expect(ctl.calls.length).toBeLessThanOrEqual(2);
  });

  it('a slow old result never replaces a newer one', async () => {
    ctl.gate = new Map();
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), HW);
    await until(() => ctl.gate!.has(HW), 'the first search at the gate');
    type(pageBox(), HW2);
    await until(() => ctl.gate!.has(HW2), 'the second search at the gate');
    const a = ctl.results.get(HW)!, b = ctl.results.get(HW2)!;
    expect(a.total).toBeGreaterThan(0);
    expect(b.total).toBeGreaterThan(0);
    const want = b.hits.map((h) => m.R.entryHash(h.id));
    expect(want).not.toEqual(a.hits.map((h) => m.R.entryHash(h.id)));

    ctl.gate!.get(HW2)!();                     // the newer answer first
    await until(() => hitIds().length > 0, 'the newer results');
    expect(hitIds()).toEqual(want);
    ctl.gate!.get(HW)!();                      // then the old one
    await tick(80);
    expect(hitIds()).toEqual(want);
    expect(pageBox().value).toBe(HW2);
  });

  it('shows headwords first, then the text, with the count', async () => {
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), HW);
    await until(() => $$('a.hit').length > 0, 'the text results');
    const first = $(ROW)!;
    expect(first.querySelector('mark')!.textContent).toBe(HW);
    const r = ctl.results.get(HW)!;
    expect(text('section:last-of-type h2')).toContain(String(r.total));
    expect($$('a.hit').length).toBe(r.hits.length);
  });

  it('Enter opens the first result and remembers the search', async () => {
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), HW);
    await until(() => $(ROW), 'the headwords');
    // the first row's first entry (HW's row holds two: Enter opens the first, as before)
    const V = await import('../src/searchview');
    const href = m.R.entryHash(V.headRows(HW)[0].id);
    key(pageBox(), 'Enter');
    expect(location.hash).toBe(href);
    expect(m.S.searches.get()[0].q).toBe(HW);
  });

  // the user, 5/12/2026 ("דמיון, ערכים כלליים, 2 ערכים" opened the first, with no way to the second):
  // a row of several entries opens in place, each entry with its opening words (docs/plan-search-groups.md)
  it('a row of several entries opens in place and lists them; a click on one opens it', async () => {
    const m = await app('#/search');
    await searchReady(m);
    const V = await import('../src/searchview');
    const q = Array.from(new Set(ROWS.map((r) => r[1] || ''))).find((h) => h && V.headRows(h)[0]?.n > 1);
    expect(q).toBeTruthy();
    const g = V.headRows(q!)[0];
    type(pageBox(), q!);
    await until(() => $('ul.sugg li'), 'the headwords');
    const row = $('ul.sugg li button.grp') as HTMLButtonElement;
    expect(row).not.toBeNull();
    expect(row.getAttribute('aria-expanded')).toBe('false');
    expect(row.textContent).toContain(g.n + ' ערכים');
    expect($('ul.sugg .members')).toBeNull();
    const before = location.hash;
    click(row);
    expect(location.hash).toBe(before);
    await until(() => $$('ul.sugg .members a').length === g.n
      && $$('ul.sugg .members a').every((a) => a.textContent!.trim() && a.textContent!.trim() !== '…'), 'the members');
    expect(row.getAttribute('aria-expanded')).toBe('true');
    // aria-controls names the list (one id: entry ids hold spaces)
    expect(row.getAttribute('aria-controls')).not.toMatch(/\s/);
    expect($('ul.sugg .members')!.id).toBe(row.getAttribute('aria-controls'));
    const links = $$('ul.sugg .members a');
    expect(links.map((a) => a.getAttribute('href'))).toEqual(g.members.map((x) => m.R.entryHash(x.id)));
    expect(new Set(links.map((a) => a.getAttribute('href'))).size).toBe(g.n);
    expect(links.every((a) => a.querySelector('span')!.textContent!.trim().length > 0)).toBe(true);
    click(row);
    await until(() => !$('ul.sugg .members'), 'the row closed');
    expect(row.getAttribute('aria-expanded')).toBe('false');
    click(row);
    await until(() => $$('ul.sugg .members a').length === g.n, 'the members again');
    const second = $$('ul.sugg .members a')[1];
    const href = second.getAttribute('href');
    click(second);
    expect(location.hash).toBe(href);
    expect(m.S.searches.get()[0].q).toBe(q);
  });

  it('a new query closes an open row; a row of one entry stays a link', async () => {
    const m = await app('#/search');
    await searchReady(m);
    const V = await import('../src/searchview');
    const q = Array.from(new Set(ROWS.map((r) => r[1] || ''))).find((h) => h && V.headRows(h)[0]?.n > 1)!;
    type(pageBox(), q);
    await until(() => $('ul.sugg li button.grp'), 'the grouped row');
    click($('ul.sugg li button.grp')!);
    await until(() => $('ul.sugg .members'), 'the members');
    expect(V.headRows(HW2).every((x) => x.n === 1)).toBe(true);
    type(pageBox(), HW2);
    await until(() => $('ul.sugg > li > a') && !$('ul.sugg .members'), 'the single rows');
    expect($('ul.sugg li button.grp')).toBeNull();
    type(pageBox(), q);
    await until(() => $('ul.sugg li button.grp'), 'the grouped row again');
    expect($('ul.sugg li button.grp')!.getAttribute('aria-expanded')).toBe('false');
    expect($('ul.sugg .members')).toBeNull();
  });

  it('Escape clears the query', async () => {
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), HW);
    await until(() => $(ROW), 'the headwords');
    key(pageBox(), 'Escape');
    expect(location.hash).toBe('#/search');
    await until(() => pageBox().value === '' && !$('ul.sugg'), 'the cleared screen');
    expect(m.R.route.get()).toEqual({ name: 'search', q: '' });
  });

  it('the address follows the query without history steps', async () => {
    const m = await app('#/search');
    await searchReady(m);
    const n = history.length;
    for (const v of ['א', 'אמ', HW]) { type(pageBox(), v); await tick(15); }
    expect(location.hash).toBe('#/search?q=' + encodeURIComponent(HW));
    expect(history.length).toBe(n);
    expect(m.R.route.get()).toEqual({ name: 'search', q: HW });
  });

  it('says so when nothing is found', async () => {
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), NONSENSE);
    await until(() => (text('.results .empty') || '').includes('לא נמצא'), 'the nothing-found text');
    expect(text('.results .empty')).toBe('לא נמצא דבר עבור "' + NONSENSE + '". נסו מילה קצרה יותר, צורה אחרת של המילה או כתיב אחר.');
    expect($('ul.sugg')).toBeNull();
    expect($('a.hit')).toBeNull();
  });

  it('the exact switch puts the query in quotes and takes them away', async () => {
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), 'אור');
    await until(() => $$('a.hit').length > 0, 'the text results');
    // inside the search box, not above the results (the user, 19/11)
    const sw = () => $('form.sbox .exact') as HTMLButtonElement;
    expect(sw().getAttribute('aria-pressed')).toBe('false');
    expect($$('ul.sugg li .t').length).toBeGreaterThan(1);
    click(sw());
    expect(location.hash).toBe('#/search?q=' + encodeURIComponent('"אור"'));
    await until(() => ctl.calls.includes('"אור"') && $$('ul.sugg li .t').length === 1, 'the exact results');
    expect(sw().getAttribute('aria-pressed')).toBe('true');
    expect(text('.smode')).toBe('חיפוש מדויק: המילים כפי שנכתבו, כולן; הקרובות זו לזו קודם');
    expect(text('ul.sugg li .t')).toBe('אור');
    const loose = new Set(ctl.results.get('אור')!.hits.map((h) => h.id));
    await until(() => $$('a.hit').length > 0 && !$('.hits.stale'), 'the exact text results');
    expect(ctl.results.get('"אור"')!.hits.every((h) => loose.has(h.id))).toBe(true);
    click(sw());
    expect(location.hash).toBe('#/search?q=' + encodeURIComponent('אור'));
    await until(() => sw().getAttribute('aria-pressed') === 'false', 'the switch off');
    expect($('.smode')).toBeNull();
  });

  it('two words typed without quotes: a line where the hits holding both as written end', async () => {
    const m = await app('#/search');
    await searchReady(m);
    // a two-word headword of the spec book whose search has both kinds of hits
    let q = '';
    for (const k of ROWS.map((r) => r[1] || '').filter((h) => /^[א-ת]+ [א-ת]+$/.test(h))) {
      const r = await m.Q.searchText(k, 1000);
      if (r.hits.some((h) => h.asWritten) && r.hits.some((h) => !h.asWritten)) { q = k; break; }
    }
    expect(q).not.toBe('');
    type(pageBox(), q);
    await until(() => $$('a.hit').length > 0 && !$('.hits.stale') && ctl.results.has(q), 'the text results');
    const r = ctl.results.get(q)! as unknown as { hits: { asWritten: boolean }[] };
    const n = r.hits.filter((h) => h.asWritten).length;
    const kids = Array.from($('.results section.hits')!.children).filter((e) => e.matches('a.hit, h3.tier'));
    expect(kids.map((e) => e.tagName)).toEqual([...Array(n).fill('A'), 'H3', ...Array(r.hits.length - n).fill('A')]);
    expect(text('.hits h3.tier')).toBe('גם בצורות אחרות');
  });

  it('an exact search that finds nothing says so and offers the inexact one', async () => {
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), '"' + NONSENSE + '"');
    await until(() => (text('.results .empty') || '').includes('לא נמצא'), 'the nothing-found text');
    expect(text('.results .empty')).toBe('לא נמצא דבר עבור "' + NONSENSE + '" בחיפוש מדויק. חיפוש לא מדויק מוצא גם צורות וכתיב אחרים.');
    click(button('חיפוש לא מדויק')!);
    expect(location.hash).toBe('#/search?q=' + encodeURIComponent(NONSENSE));
  });

  it('the empty box shows the recent searches; a chip searches again; the list clears', async () => {
    store('searches', [{ q: HW, t: 2 }, { q: HW2, t: 1 }]);
    const m = await app('#/search');
    await searchReady(m);
    expect($$('.recent .chips button').map((b) => b.textContent)).toEqual([HW, HW2]);
    click($$('.recent .chips button')[1]);
    expect(location.hash).toBe('#/search?q=' + encodeURIComponent(HW2));
    await until(() => pageBox().value === HW2, 'the chip in the box');
    type(pageBox(), '');
    await until(() => $('.recent'), 'the recent searches again');
    click(button('נקה חיפושים אחרונים')!);
    await until(() => !$('.recent'), 'the list cleared');
    expect(text('.results .empty')).toContain('הקלידו ערך או מילה');
    expect(m.S.searches.get()).toEqual([]);
  });

  it('a phone focuses the page box; a wide screen the header box', async () => {
    let m = await app('#/search', false);
    await until(() => document.activeElement === pageBox(), 'the page box focused');
    m.P.render(null, m.root);
    m.root.remove();
    mounted = null;
    m = await app('#/search', true);
    await until(() => document.activeElement === headerBox(), 'the header box focused');
  });

  it('the header box and the page box drive the same query', async () => {
    const m = await app('#/search', true);
    await searchReady(m);
    type(headerBox(), HW);
    await until(() => pageBox().value === HW, 'the page box following the header box');
    await until(() => $(ROW), 'results from the header box');
    type(pageBox(), HW2);
    await until(() => headerBox().value === HW2, 'the header box following the page box');
    expect(m.R.route.get()).toEqual({ name: 'search', q: HW2 });
    // elsewhere the header box is empty, and typing in it goes to the search screen
    m.R.go('#/saved');
    await until(() => headerBox().value === '' && !$('.page.search'), 'the saved screen');
    type(headerBox(), HW);
    await until(() => $('.page.search'), 'the search screen');
    expect(m.R.route.get()).toEqual({ name: 'search', q: HW });
  });

  // the search's files over a slow network (17/11/2026: on the deployed site the first letters found nothing, and
  // the screen said nothing). The search module is mocked, and vitest keeps a mocked module across tests (its
  // headwords stay loaded); the entry index is data.ts's, new in every test, so these tests hold or fail that file.
  async function releaseAll(cond: () => unknown, what: string) {
    for (let i = 0; i < 400 && !cond(); i++) {
      for (const h of net.held.splice(0)) h.release();
      await tick(5);
    }
    if (!cond()) throw new Error('timed out waiting for ' + what);
  }

  // until 14/12/2026 the search loaded between the screen's first render and its effect stayed on "loading" for good
  it('its files come just as the screen opens: the results, not "loading" for ever', async () => {
    const turn = () => new Promise((r) => setImmediate(r));
    net.hold = true;
    const m = await app('#/');
    const V = await import('../src/searchview');
    let loaded = false;
    V.prepareSearch().then(() => { loaded = true; });
    // everything but the last file
    const t0 = Date.now();
    while (!net.held.some((h) => h.rel.startsWith('index/entries'))) {
      if (Date.now() - t0 > 4000) throw new Error('timed out waiting for the entry index\'s request');
      for (const h of net.held.splice(0)) { if (h.rel.startsWith('index/entries')) net.held.push(h); else h.release(); }
      await turn();
    }
    await tick(50);
    for (const h of net.held.splice(0)) { if (h.rel.startsWith('index/entries')) net.held.push(h); else h.release(); }
    await tick(50);
    // the effects wait, as they do until the browser paints
    const waiting: (() => void)[] = [];
    const opts = m.P.options as unknown as { requestAnimationFrame?: (cb: () => void) => void };
    const was = opts.requestAnimationFrame;
    opts.requestAnimationFrame = (cb) => { waiting.push(cb); };
    try {
      m.R.route.set({ name: 'search', q: HW });
      await turn();
      expect($('.results .loading')).not.toBeNull();
      net.hold = false;
      net.held.splice(0).forEach((h) => h.release());
      while (!loaded) await turn();
    } finally {
      opts.requestAnimationFrame = was;
    }
    waiting.forEach((cb) => cb());
    await until(() => $(ROW), 'the headwords');
    expect($('.results .loading')).toBeNull();
  });

  // until 14/12/2026 the headwords came after a paint: between "loading" and the results one frame held neither
  it('from "loading" to the headwords with no blank moment between them', async () => {
    await app('#/search?q=' + encodeURIComponent(HW));
    const seen = new Set<string>();
    const t0 = Date.now();
    while (!seen.has('rows')) {
      if (Date.now() - t0 > 4000) throw new Error('timed out waiting for the rows');
      if ($('.results')) seen.add($('.sugg li') ? 'rows' : $('.results .loading') ? 'loading' : 'blank');
      await new Promise((r) => setImmediate(r));      // every turn of the event loop: what a paint could show
    }
    expect([...seen]).toEqual(['loading', 'rows']);
  });

  it('while its files load, the screen says so; then the results of what was typed meanwhile', async () => {
    net.hold = true;
    await app('#/search');
    await tick(20);
    type(pageBox(), HW);
    await until(() => $('.results .loading'), 'the loading notice');
    expect(text('.results .loading')).toBe('טוען את החיפוש…');
    expect($('.sbox .spin')).not.toBeNull();
    expect($('.results')!.getAttribute('aria-busy')).toBe('true');
    expect($('ul.sugg')).toBeNull();
    await releaseAll(() => $(ROW), 'the headwords');
    expect($('ul.sugg li .t mark')!.textContent).toBe(HW);
    expect($('.results .loading')).toBeNull();
    expect($('.results')!.getAttribute('aria-busy')).toBe('false');
    await releaseAll(() => $$('a.hit').length > 0, 'the text results');
  });

  it('a lost connection: says so, and "נסו שוב" loads it', async () => {
    net.fail = (rel) => rel.startsWith('search/heads') || rel.startsWith('index/entries');
    await app('#/search');
    type(pageBox(), HW);
    await until(() => (text('.results .empty') || '').includes('לא נטען'), 'the failure notice');
    expect($('.results .loading')).toBeNull();
    expect($('.sbox .spin')).toBeNull();
    net.fail = null;
    click(button('נסו שוב')!);
    await until(() => $(ROW), 'the headwords after the retry');
    expect(text('.results .empty')).toBeNull();
  });

  it('the search tab, the search button and the header box start loading its files before the screen opens', async () => {
    const asked = () => net.log.some((u) => u.includes('index/entries.json'));
    for (const [wide, start] of [[false, (() => $('.tabbar a[href="#/search"]')!.dispatchEvent(new Event('pointerdown', { bubbles: true })))],
      [false, (() => $('.act-search')!.dispatchEvent(new Event('pointerdown', { bubbles: true })))],
      [true, (() => headerBox().dispatchEvent(new FocusEvent('focus')))]] as [boolean, () => void][]) {
      if (mounted) { mounted.P.render(null, mounted.root); mounted.root.remove(); mounted = null; }
      vi.resetModules();
      net.log = [];
      await app('#/saved', wide);
      await tick(30);
      expect(asked()).toBe(false);
      start();
      await until(asked, 'the search\'s files requested');
      expect(location.hash).toBe('#/saved');
    }
  });

  it('Ctrl+click on a result opens it in a new tab', async () => {
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), HW);
    // HW's row holds two entries: open it, then each entry opens in a tab (Ctrl+click, the middle button)
    await until(() => $('ul.sugg li button.grp'), 'the headwords');
    click($('ul.sugg li button.grp')!);
    await until(() => $$('ul.sugg .members a').length === 2, 'the row\'s entries');
    const [a, b] = $$('ul.sugg .members a');
    const n = m.S.tabs.get().length;
    click(a, { ctrlKey: true });
    expect(m.S.tabs.get().length).toBe(n + 1);
    expect(m.S.currentTab().hash).toBe(a.getAttribute('href'));
    expect(m.S.searches.get()[0].q).toBe(HW);
    b.dispatchEvent(new MouseEvent('auxclick', { bubbles: true, cancelable: true, button: 1 }));
    expect(m.S.tabs.get().length).toBe(n + 2);
    expect(m.S.currentTab().hash).toBe(b.getAttribute('href'));
  });
});

// F8 + #60 (docs/plan-result-text.md 8): a result shows the words found, in the text or in a note, and opens the
// entry with them marked
const spShard = (code: string): Record<string, [number, number, number][]> =>
  JSON.parse(fs.readFileSync(path.join(SPEC_DATA, 'search', code + '.json'), 'utf8'));
function noteOnlyWord(): string {
  for (const code of JSON.parse(fs.readFileSync(path.join(SPEC_DATA, 'search/manifest.json'), 'utf8')) as string[]) {
    for (const [t, ps] of Object.entries(spShard(code))) {
      if (/^[א-ת]{4,}$/.test(t) && ps.every((p) => p[1] === 2)) return t;
    }
  }
  throw new Error('no word found in notes only');
}
// an IntersectionObserver the test drives: `show()` reports every observed row as in view
const io = vi.hoisted(() => ({ list: [] as { cb: IntersectionObserverCallback; els: Set<Element> }[] }));
class FakeIO {
  els = new Set<Element>();
  constructor(public cb: IntersectionObserverCallback) { io.list.push(this); }
  observe(el: Element) { this.els.add(el); }
  unobserve(el: Element) { this.els.delete(el); }
  disconnect() { this.els.clear(); }
}
function showAll() {
  for (const o of io.list) {
    const es = Array.from(o.els).map((target) => ({ target, isIntersecting: true }) as unknown as IntersectionObserverEntry);
    if (es.length) o.cb(es, o as unknown as IntersectionObserver);
  }
}

describe('the words found (F8)', () => {
  beforeEach(() => { io.list = []; vi.stubGlobal('IntersectionObserver', FakeIO); });

  it('the first 10 rows come with their words found, the opening and the passage, no snippet first', async () => {
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), HW);
    await until(() => $$('a.hit').length > 0, 'the text results');
    const r = ctl.results.get(HW)!;
    const rows = $$('a.hit');
    const first = Math.min(10, rows.length);
    for (let k = 0; k < first; k++) {
      const h = (r.hits as import('../src/search').Hit[])[k];
      expect(h.shown, h.id).toBeTruthy();
      const s = h.shown!;
      const shownText = rows[k].textContent!.replace(/\s+/g, ' ');
      if (s.pass !== null) expect(shownText, h.id).toContain(s.pass.split(' ').slice(0, 3).join(' '));
      if (s.lead) expect(shownText, h.id).toContain(s.lead.split(' ').slice(0, 3).join(' '));
    }
    expect(rows.slice(0, first).some((a) => a.querySelector('mark'))).toBe(true);
    // one "…" between the opening and the words found (19/11: the opening's and the passage's both printed)
    for (const a of rows) expect(a.textContent).not.toMatch(/…\s*…/);
  });

  it('a word found in a note: a block of its own, "הערה N", the word marked; click and Enter open the note', async () => {
    const w = noteOnlyWord();
    const q = '"' + w + '"';
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), q);
    await until(() => $$('a.hit').length > 0, 'the text results');
    const h = (ctl.results.get(q)!.hits as import('../src/search').Hit[])[0];
    const num = h.shown!.note!;
    expect(num).toBeTruthy();
    const row = $$('a.hit')[0];
    const note = row.querySelector('.p-note')!;
    expect(note.querySelector('.n-lab')!.textContent).toBe('הערה ' + num);
    expect(note.querySelector('mark')).not.toBeNull();
    expect(row.getAttribute('href')).toBe(m.R.resultHash(h.id, q, num));
    key(pageBox(), 'Enter');
    expect(location.hash).toBe(m.R.resultHash(h.id, q, num));
  });

  it('a click on a text hit opens its entry with the query in the address', async () => {
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), HW);
    await until(() => $$('a.hit').length > 0, 'the text results');
    const h = ctl.results.get(HW)!.hits[0] as import('../src/search').Hit;
    click($$('a.hit')[0]);
    expect(location.hash).toBe(m.R.resultHash(h.id, HW, h.shown && h.shown.note));
  });

  it('rows whose text did not come show their snippets, and open as text hits', async () => {
    ctl.noText = true;
    const m = await app('#/search');
    await searchReady(m);
    type(pageBox(), HW);
    await until(() => $$('a.hit').length > 0, 'the text results');
    const hits = ctl.results.get(HW)!.hits as import('../src/search').Hit[];
    expect($$('a.hit .p')[0].textContent).toBe(hits[0].snip);
    expect($('a.hit .p-note')).toBeNull();
    expect($$('a.hit')[0].getAttribute('href')).toBe(m.R.resultHash(hits[0].id, HW));
  });

  it('rows past the 10th show their snippet, then their words found when they come into view', async () => {
    const m = await app('#/search');
    await searchReady(m);
    // a word of the spec book with more than 10 hits
    let q = '';
    for (const w of ['אור', 'קודש', 'אמונה', 'נשמה', 'תורה', 'עולם']) {
      if ((await m.Q.searchText(w)).hits.length > 12) { q = w; break; }
    }
    expect(q).not.toBe('');
    type(pageBox(), q);
    await until(() => $$('a.hit').length > 10, 'more than 10 results');
    const hits = ctl.results.get(q)!.hits as import('../src/search').Hit[];
    expect(hits[10].shown).toBeUndefined();
    expect($$('a.hit')[10].querySelector('.p')!.textContent).toBe(hits[10].snip);
    showAll();
    const want = (await m.Q.shownFor([hits[10].idx], ctl.results.get(q)!.preds as import('../src/search').Preds))[0]!;
    await until(() => $$('a.hit')[10].textContent !== hits[10].hw + hits[10].sec + hits[10].snip, 'the 11th row\'s words');
    expect($$('a.hit')[10].textContent).toContain((want.pass || want.lead).split(' ')[0]);
  });

  it('an entry opened from a result: its words marked, the address without the query', async () => {
    const id = ROWS[5][0];
    const m = await app(m0hash(id) + '?q=' + encodeURIComponent(HW));
    await until(() => ctl.marks.length > 0, 'the marks');
    expect(ctl.marks[0].id).toBe(id);
    expect(ctl.marks[0].match(HW)).toBe(true);
    expect(ctl.marks[0].match('ו' + HW)).toBe(true);
    expect(ctl.marks[0].match(NONSENSE)).toBe(false);
    expect(location.hash).toBe(m.R.entryHash(id));
    expect(ctl.notes).toEqual([]);
  });

  it('an old id opened from a result (F7): its entry now, still marked', async () => {
    await app(m0hash(OLD) + '?q=' + encodeURIComponent(HW));
    await until(() => ctl.marks.length > 0, 'the marks');
    expect(ctl.marks[0].id).toBe(NOW);
    expect(ctl.marks[0].match(HW)).toBe(true);
  });

  it('opened from a note\'s result: the entry marked, and its note\'s card with the words marked', async () => {
    const id = ROWS[5][0];
    const m = await app(m0hash(id) + '?q=' + encodeURIComponent(HW) + '&n=2');
    await until(() => ctl.notes.length > 0, 'the note');
    expect(ctl.notes).toEqual([[id, '2']]);
    expect(ctl.marks.map((x) => !!x.note)).toEqual([false, true]);
    expect(location.hash).toBe(m.R.entryHash(id));
  });
});

describe('sheets', () => {
  /** an entry whose headword other entries share, and one with more than 3 paragraphs */
  async function pick(m: Mods) {
    await m.D.loadToc();
    const rows = await m.D.loadIndex();
    const count = (hw: string) => rows.filter((r) => r[1] && r[1].trim() === hw).length;
    let shared: string | null = null, long: string | null = null;
    for (const r of rows) {
      if (shared && long) break;
      if (!r[1]) continue;
      const art = await m.D.entryArticle(r[0]);
      if (!art || !art.el.querySelector('.hw')) continue;
      const hw = art.el.querySelector('.hw')!.textContent!.trim();
      if (!shared && count(hw) > 1) shared = r[0];
      if (!long && art.el.querySelectorAll('p').length > 3) long = r[0];
    }
    expect(shared, 'an entry whose headword is shared').not.toBeNull();
    expect(long, 'an entry of more than 3 paragraphs').not.toBeNull();
    return { shared: shared!, long: long!, rows };
  }

  it('a reference preview: the entry without its headword, 3 paragraphs, "ועוד N ערכים"', async () => {
    const m = await app('#/saved');
    const { shared, long, rows } = await pick(m);
    for (const id of [shared, long]) {
      const art = (await m.D.entryArticle(id))!;
      const hw = art.el.querySelector('.hw')!.textContent!.trim();
      const ps = Array.from(art.el.querySelectorAll('p')).slice(0, 3);
      // the headword is the title, so it leaves the text; one repeated inside it (a sub-entry: the spec's "טבע",
      // "(במובן המדעי הרגיל)") stays, as the book prints it
      const inner = ps.reduce((k, p) => k + p.querySelectorAll('.hw').length, 0) - 1;
      const others = rows.filter((r) => r[1] && r[1].trim() === hw && r[0] !== id).length;
      m.S.openSheet({ kind: 'ref', id });
      await until(() => $('.sheet-ref .sh-text'), 'the preview of ' + id);
      expect(text('.sheet-ref .sh-hw')).toBe(hw);
      expect($$('.sheet-ref .sh-text .hw').length).toBe(inner);
      expect($('.sheet-ref .sh-text p')!.querySelector('.hw')).toBeNull();
      expect($$('.sheet-ref .sh-text p').length).toBe(ps.length);
      if (others) {
        await until(() => $('.sheet-ref .sh-more'), 'the other entries\' button');
        expect(text('.sheet-ref .sh-more')).toBe(`ועוד ${others} ערכים בשם "${hw}"`);
      } else {
        await tick(50);
        expect($('.sheet-ref .sh-more')).toBeNull();
      }
      m.S.closeSheet();
      await until(() => !$('.sheethost'), 'the sheet closed');
    }
  });

  // the user, 18/11/2026: "very nice that there are 8 more entries named מוסר. how does one see them? it must be
  // accessible". Until then a line of text, leading nowhere.
  it('"ועוד N ערכים": a button opens their list, each with its section and opening words; a click shows that one', async () => {
    const m = await app('#/saved');
    const { shared, rows } = await pick(m);
    const hw = rows.find((r) => r[0] === shared)![1]!.trim();
    const others = rows.map((r, i) => [r, i] as const).filter(([r]) => r[1] && r[1].trim() === hw && r[0] !== shared);
    const anchor = { top: 300, left: 500, bottom: 320, right: 560, width: 60, height: 20, x: 500, y: 300 } as DOMRect;
    m.S.openSheet({ kind: 'ref', id: shared, anchor });
    await until(() => $('.sheet-ref .sh-more'), 'the button');
    const btn = $('.sheet-ref .sh-more')!;
    expect(btn.tagName).toBe('BUTTON');
    expect(btn.getAttribute('aria-expanded')).toBe('false');
    expect($('.sheet-ref .sh-others li')).toBeNull();
    click(btn);
    await until(() => $$('.sheet-ref .sh-others li').length, 'the list');
    expect(btn.getAttribute('aria-expanded')).toBe('true');
    const items = $$('.sheet-ref .sh-others li a');
    expect(items.map((a) => a.getAttribute('href'))).toEqual(others.map(([r]) => m.R.entryHash(r[0])));
    // every row names its section, the card's own too (the user, 18/11, on "ועוד 13 ערכים בשם קדושה": "better to
    // say on each option which section it is from"; until then only where it was not the card's)
    const own = m.D.sections[rows.find((r) => r[0] === shared)![3]].short;
    expect(items.map((a) => (a.querySelector('.o-sec') ? a.querySelector('.o-sec')!.textContent : null)))
      .toEqual(others.map(([r]) => m.D.sections[r[3]].short));
    expect(others.some(([r]) => m.D.sections[r[3]].short === own), 'a row in the card\'s own section').toBe(true);
    // the opening words: the search's snippet of each
    const snips = await m.Q.snippetsOf(others.map(([, i]) => i));
    expect(items.map((a) => a.querySelector('.o-snip')!.textContent)).toEqual(snips.map((s) => s || '—'));
    expect(snips.some((s) => s.length > 0)).toBe(true);
    // a click: that entry in the same card, its own list holding the first one
    const to = others[0][0][0];
    const n = history.length;
    click(items[0]);
    expect(m.S.sheet.get()).toMatchObject({ kind: 'ref', id: to, anchor });
    expect(history.length).toBe(n);
    await until(() => $$('.sheet-ref .sh-more').length && $('.sheet-ref .sh-more')!.getAttribute('aria-expanded') === 'false', 'the next card');
    click($('.sheet-ref .sh-more')!);
    await until(() => $$('.sheet-ref .sh-others li').length, 'its list');
    expect($$('.sheet-ref .sh-others li a').map((a) => a.getAttribute('href'))).toContain(m.R.entryHash(shared));
    // Ctrl+click: a new tab
    const tabs0 = m.S.tabs.get().length;
    click($$('.sheet-ref .sh-others li a')[0], { ctrlKey: true });
    await until(() => m.S.tabs.get().length === tabs0 + 1, 'the new tab');
  });

  it('"פתח כאן" goes to the entry in place of the sheet\'s history step', async () => {
    const m = await app('#/saved');
    const { shared } = await pick(m);
    m.S.openSheet({ kind: 'ref', id: shared });
    expect(history.state).toEqual({ sheet: 1 });   // the sheet's own step, for Back
    const n = history.length;
    await until(() => button('פתח כאן'), 'the preview');
    click(button('פתח כאן')!);
    expect(m.S.sheet.get()).toBeNull();
    expect(location.hash).toBe(m.R.entryHash(shared));
    expect(history.state).toBeNull();              // the entry took the sheet's step
    expect(history.length).toBe(n);
    await until(() => !$('.sheethost'), 'the sheet gone');
  });

  // the user, 17/11/2026: a click on a reference inside a preview did nothing
  it('a reference inside a card opens its own preview in the card; Ctrl+click or the middle button a new tab', async () => {
    const m = await app('#/saved');
    await m.D.loadToc();
    const rows = await m.D.loadIndex();
    // an entry whose first paragraphs hold a reference to another entry
    let from: string | null = null, to: string | null = null;
    for (const r of rows) {
      const art = await m.D.entryArticle(r[0]);
      const ps = art ? Array.from(art.el.querySelectorAll('p')).slice(0, 3) : [];
      const x = ps.map((p) => p.querySelector<HTMLElement>('a.x[data-to]')).find((a) => a && a.dataset.to !== r[0]);
      if (x) { from = r[0]; to = x.dataset.to!; break; }
    }
    expect(from, 'an entry with a reference in its preview').not.toBeNull();
    const anchor = { top: 300, left: 500, bottom: 320, right: 560, width: 60, height: 20, x: 500, y: 300 } as DOMRect;
    const link = () => $$('.sheet-ref .sh-text a.x').find((a) => a.dataset.to === to)!;
    const card = async () => {
      m.S.openSheet({ kind: 'ref', id: from!, anchor });
      await until(() => $('.sheet-ref .sh-text a.x') && m.S.sheet.get()!.kind === 'ref', 'the preview with its reference');
    };
    // Ctrl+click and the middle button: a tab for the referenced entry
    const tabs0 = m.S.tabs.get().length;
    await card();
    click(link(), { ctrlKey: true });
    await until(() => m.S.tabs.get().length === tabs0 + 1, 'the new tab from Ctrl+click');
    expect(m.S.tabs.get()[tabs0].hash).toBe(m.R.entryHash(to!));
    await card();
    link().dispatchEvent(new MouseEvent('auxclick', { bubbles: true, cancelable: true, button: 1 }));
    await until(() => m.S.tabs.get().length === tabs0 + 2, 'the new tab from the middle button');
    // a click: the referenced entry's preview, in the same card and place, no new history step
    await card();
    const n = history.length;
    click(link());
    expect(m.S.sheet.get()).toMatchObject({ kind: 'ref', id: to, anchor });
    expect(history.length).toBe(n);
    const art = (await m.D.entryArticle(to!))!;
    const hw = art.el.querySelector('.hw') ? art.el.querySelector('.hw')!.textContent!.trim() : 'ערך';
    await until(() => text('.sheet-ref .sh-hw') === hw, 'the referenced entry\'s preview');
    // and in a note too
    m.S.openSheet({ kind: 'note', html: `<p>ראה <a class="x" data-to="${to}">שם°</a></p>`, num: '3', anchor });
    await until(() => $('.sheet-note .sh-text a.x'), 'the note');
    click($('.sheet-note .sh-text a.x')!);
    expect(m.S.sheet.get()).toMatchObject({ kind: 'ref', id: to });
  });

  it('a reference to an entry this version lacks says so', async () => {
    const m = await app('#/saved');
    m.S.openSheet({ kind: 'ref', id: 'אין/כזה' });
    await until(() => text('.sheet-ref .sheet-body p') && !text('.sheet-ref .sheet-body p')!.startsWith('טוען'), 'the answer');
    expect(text('.sheet-ref .sheet-body p')).toBe('הערך אינו בגרסה זו של הספר.');   // F7's wording
  });

  it('a note sheet shows the note and its number', async () => {
    const m = await app('#/saved');
    m.S.openSheet({ kind: 'note', html: '<p>גוף <b>ההערה</b></p>', num: '7' });
    await until(() => $('.sheet-note'), 'the note');
    expect(text('.sheet-note .sh-sec')).toBe('הערה 7');
    expect($('.sheet-note .sh-text.note')!.innerHTML).toBe('<p>גוף <b>ההערה</b></p>');
  });

  // the user, 17/11/2026: "a link to a footnote, not only to an entry"
  it('a note\'s card copies the note with its own link; a link to a note opens the entry and then the note', async () => {
    const id = ROWS.find((r) => r[1] === HW)![0];
    const m = await app('#/saved');
    // the entry in the page, as the reader would have it (the reader is a stub here)
    const art = document.createElement('article');
    art.className = 'e';
    art.id = id;
    art.innerHTML = `<p><b class="hw">${HW}</b> - טקסט<sup class="fn" data-fn="1-3">3</sup></p>`;
    document.body.appendChild(art);
    const writeText = vi.fn(async () => {});
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    m.S.openSheet({ kind: 'note', html: '<p>גוף <b>ההערה</b></p>', num: '3', entry: id });
    await until(() => button('העתק עם קישור'), 'the copy button');
    expect(button('שתף')).not.toBeNull();
    click(button('העתק עם קישור')!);
    await until(() => button('הועתק'), 'the copied label');
    expect(writeText).toHaveBeenCalledWith(`${HW}, הערה 3\nגוף ההערה\n` + location.origin + location.pathname + m.R.noteHash(id, '3'));
    art.remove();
    // a note whose entry isn't known (a note opened from elsewhere) has no link to give
    m.S.openSheet({ kind: 'note', html: '<p>א</p>', num: '1' });
    await until(() => text('.sheet-note .sh-text') === 'א', 'the other note');
    expect(button('העתק עם קישור')).toBeNull();
    m.S.closeSheet();

    // opening the link: the reader goes to the entry, then the note opens; the address keeps the entry only, so
    // closing the card doesn't open it again
    location.hash = m.R.noteHash(id, '3');
    await until(() => ctl.notes.length === 1, 'the note opened');
    expect(ctl.notes[0]).toEqual([id, '3']);
    expect(location.hash).toBe(m.R.entryHash(id));
  });

  it('the entry menu saves and unsaves, and copies the text with its link', async () => {
    const m = await app('#/saved');
    const id = ROWS.find((r) => r[1] === HW)![0];
    m.S.openSheet({ kind: 'entry', id, hw: HW, sec: 'ערכים כלליים' });
    await until(() => button('שמור'), 'the menu');
    click(button('שמור')!);
    expect(m.S.isSaved(id)).toBe(true);
    await until(() => button('הסר מהשמורים'), 'the unsave button');
    click(button('הסר מהשמורים')!);
    expect(m.S.isSaved(id)).toBe(false);

    const writeText = vi.fn(async () => {});
    Object.defineProperty(navigator, 'clipboard', { value: { writeText }, configurable: true });
    click(button('העתק עם קישור')!);
    await until(() => button('הועתק'), 'the copied label');
    expect(writeText).toHaveBeenCalledWith(HW + '\n' + location.origin + location.pathname + m.R.entryHash(id));
  });

  it('Escape closes a sheet, and so does a tap outside it', async () => {
    const m = await app('#/saved');
    m.S.openSheet({ kind: 'note', html: '<p>א</p>', num: '1' });
    await until(() => $('.sheethost'), 'the sheet');
    key(window, 'Escape');
    expect(m.S.sheet.get()).toBeNull();
    await until(() => !$('.sheethost'), 'the sheet closed by Escape');
    m.S.openSheet({ kind: 'note', html: '<p>א</p>', num: '1' });
    await until(() => $('.scrim'), 'the sheet again');
    click($('.scrim')!);
    expect(m.S.sheet.get()).toBeNull();
    await until(() => !$('.sheethost'), 'the sheet closed by the scrim');
  });
});

// The user, 17/11/2026: "when hovering over a note or a reference, can it open the popup window?" The reader reports
// the mouse (reader.test.ts); here the card's life: peek.ts and SheetHost.
describe('hover cards', () => {
  const note = (el: HTMLElement) => () =>
    ({ kind: 'note' as const, html: '<p>גוף ההערה</p>', num: '4', anchor: el.getBoundingClientRect(), peek: true as const });
  async function setup(wide = true) {
    const m = await app('#/saved', wide);
    const K = await import('../src/peek');
    const mark = document.createElement('sup');
    document.body.appendChild(mark);
    return { m, K, mark };
  }
  const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

  it('resting on a mark opens its card beside the text: no history step, nothing covering the page', async () => {
    const { m, K, mark } = await setup();
    const n = history.length, st = history.state;
    K.hoverOn(mark, note(mark));
    await wait(K.OPEN_MS - 150);
    expect(m.S.sheet.get(), 'not yet: the mouse may be passing over').toBeNull();
    await until(() => $('.sheethost.peek .sheet-note'), 'the card');
    expect(text('.sheet-note .sh-text')).toBe('גוף ההערה');
    expect($('.scrim'), 'no scrim: the page stays live').toBeNull();
    expect($('.sheet')!.getAttribute('aria-modal')).toBeNull();
    expect(history.length).toBe(n);
    expect(history.state).toEqual(st);
    // leaving it closes the card, after the time to reach the card
    K.hoverOff();
    await wait(K.CLOSE_MS - 200);
    expect(m.S.sheet.get()).not.toBeNull();
    await until(() => !$('.sheethost'), 'the card closed');
  });

  it('passing over a mark opens nothing', async () => {
    const { m, K, mark } = await setup();
    K.hoverOn(mark, note(mark));
    await wait(100);
    K.hoverOff();
    await wait(K.OPEN_MS + 100);
    expect(m.S.sheet.get()).toBeNull();
  });

  it('the mouse moving into the card keeps it; out of the card closes it', async () => {
    const { m, K, mark } = await setup();
    K.hoverOn(mark, note(mark));
    await until(() => $('.sheethost.peek'), 'the card');
    K.hoverOff();
    $('.sheet')!.dispatchEvent(new MouseEvent('mouseenter'));
    await wait(K.CLOSE_MS + 150);
    expect(m.S.sheet.get(), 'kept while the mouse is on it').not.toBeNull();
    $('.sheet')!.dispatchEvent(new MouseEvent('mouseleave'));
    await until(() => !$('.sheethost'), 'closed when the mouse left it');
  });

  it('a click turns the card into an ordinary one, which the mouse leaving doesn\'t close', async () => {
    const { m, K, mark } = await setup();
    K.hoverOn(mark, note(mark));
    await until(() => $('.sheethost.peek'), 'the card');
    // what the reader's click does
    K.hoverReset();
    m.S.openSheet({ kind: 'note', html: '<p>גוף ההערה</p>', num: '4', anchor: mark.getBoundingClientRect() });
    await until(() => $('.sheethost:not(.peek) .scrim'), 'the ordinary card');
    expect(history.state).toEqual({ sheet: 1 });
    $('.sheet')!.dispatchEvent(new MouseEvent('mouseenter'));
    $('.sheet')!.dispatchEvent(new MouseEvent('mouseleave'));
    await wait(K.CLOSE_MS + 150);
    expect(m.S.sheet.get()).not.toBeNull();
    // and the mouse resting on another mark doesn't replace it
    const other = document.createElement('sup');
    document.body.appendChild(other);
    K.hoverOn(other, () => ({ kind: 'note', html: '<p>אחרת</p>', num: '5', peek: true }));
    await wait(K.OPEN_MS + 100);
    expect(text('.sheet-note .sh-text')).toBe('גוף ההערה');
  });

  // 21/11/2026: on the way from a reference to its card the mouse rested on a source, whose card took its place
  it('a card open: a link the mouse moves across doesn\'t replace it, one it rests on does; reaching the card cancels', async () => {
    const { m, K, mark } = await setup();
    K.hoverOn(mark, note(mark));
    await until(() => $('.sheethost.peek'), 'the card');
    const other = document.createElement('sup');
    document.body.appendChild(other);
    const otherCard = () => ({ kind: 'note' as const, html: '<p>אחרת</p>', num: '5', peek: true as const });
    K.hoverOn(other, otherCard);
    for (let k = 0; k < 6; k++) { await wait(K.OPEN_MS / 2); K.hoverMove(); }   // moving over it, slowly
    expect(text('.sheet-note .sh-text'), 'not replaced while the mouse moves').toBe('גוף ההערה');
    $('.sheet')!.dispatchEvent(new MouseEvent('mouseenter'));       // the mouse reaches the card
    await wait(K.OPEN_MS + 150);
    expect(text('.sheet-note .sh-text'), 'reaching the card cancelled it').toBe('גוף ההערה');
    $('.sheet')!.dispatchEvent(new MouseEvent('mouseleave'));
    K.hoverOn(other, otherCard);                                     // resting on the other link: it replaces the card
    await until(() => text('.sheet-note .sh-text') === 'אחרת', 'replaced when the mouse rests', K.OPEN_MS + 1000);
    expect(m.S.isPeek(m.S.sheet.get())).toBe(true);
  });

  it('scrolling the page or going elsewhere takes the card away', async () => {
    const { m, K, mark } = await setup();
    K.hoverOn(mark, note(mark));
    await until(() => $('.sheethost.peek'), 'the card');
    window.dispatchEvent(new Event('scroll'));
    expect(m.S.sheet.get()).toBeNull();
    K.hoverOn(document.createElement('sup'), note(mark));
    await until(() => $('.sheethost.peek'), 'the card again');
    m.S.navigate('#/history');
    expect(m.S.sheet.get()).toBeNull();
    expect(location.hash).toBe('#/history');
  });

  it('a narrow screen (and so a phone) opens no card on hover', async () => {
    const { m, K, mark } = await setup(false);
    K.hoverOn(mark, note(mark));
    await wait(K.OPEN_MS + 100);
    expect(m.S.sheet.get()).toBeNull();
  });
});

// The letter rail on phones (the user, 17/11/2026: "too small to be useful in phone, and they don't always appear")
describe('the letter rail', () => {
  type Sec = import('../src/data').Section;
  type Row = import('../src/data').EntryRow;
  const sec = (n: number, lettered: boolean): Sec => ({
    sec: n, title: 's' + n, short: 's' + n, kind: 'main',
    chunks: [{ file: 'chunks/001.html', letter: lettered ? 'א' : null, n: 1 }, { file: 'chunks/002.html', letter: lettered ? 'ב' : null, n: 2 }],
  } as unknown as Sec);
  const rowsOf = (n: number, hws: string[]): Row[] => hws.map((h, i) => ['s/' + i, h, 1, n, 0]);
  const ABC = ['אהבה', 'אור', 'בינה', 'גבורה', 'דעת', 'הוד', 'ודאי', 'זך', 'חסד', 'טוב', 'ים', 'כתר', 'לב'];

  it('a section with letter headings: its letters, each to its chunk', async () => {
    const { railLetters } = await import('../src/sheets');
    expect(railLetters(sec(1, true), null)).toEqual([
      { l: 'א', href: '#/c/1', byHw: false }, { l: 'ב', href: '#/c/2', byHw: false }]);
  });

  it('an alphabetical section without them: the headwords\' first letters, each to its first entry', async () => {
    const { railLetters } = await import('../src/sheets');
    const R = await import('../src/route');
    const rows = rowsOf(2, ABC);
    const got = railLetters(sec(2, false), rows);
    expect(got.map((x) => x.l)).toEqual(['א', 'ב', 'ג', 'ד', 'ה', 'ו', 'ז', 'ח', 'ט', 'י', 'כ', 'ל']);
    expect(got[0].href).toBe(R.entryHash('s/0'));          // אהבה, the first of א, not אור
    expect(got.every((x) => x.byHw)).toBe(true);
    // a final letter counts as its letter; a quote mark or a space before the first letter is skipped
    expect(railLetters(sec(3, false), rowsOf(3, ['"אמת"', ...ABC.slice(1, 11), 'ךך'])).map((x) => x.l)).toContain('כ');
    // before the index arrives: no rail yet
    expect(railLetters(sec(4, false), null)).toEqual([]);
  });

  it('a section by subject, or of few letters, has none', async () => {
    const { railLetters } = await import('../src/sheets');
    const shuffled = [...ABC].reverse();                   // every headword before the one above it
    expect(railLetters(sec(5, false), rowsOf(5, shuffled))).toEqual([]);
    expect(railLetters(sec(6, false), rowsOf(6, ABC.slice(0, 7)))).toEqual([]);   // 7 letters
    // a few out of order is still alphabetical (תורה: 1 of 186)
    expect(railLetters(sec(7, false), rowsOf(7, [...ABC.slice(0, 5), 'אחרית', ...ABC.slice(5)])).length).toBe(12);
  });

  it.skipIf(!hasFull)('the book: a rail in the lettered sections and the alphabetical ones, not in those by subject', async () => {
    reset(FULL_DATA);
    const D = await import('../src/data');
    const { railLetters, firstLetter } = await import('../src/sheets');
    await D.loadToc();
    const rows = await D.loadIndex();
    const by = (short: string) => D.sections.find((s) => s.short === short)!;
    for (const s of ['ערכים כלליים', 'פסוקים', 'קבלה']) expect(railLetters(by(s), rows)[0].byHw, s).toBe(false);
    for (const s of ['תורה', 'בעלי חיים', 'מדרגות אישיותיות', 'תיאורים אלהיים']) {
      const r = railLetters(by(s), rows);
      expect(r.length, s).toBeGreaterThanOrEqual(8);
      // each letter goes to an entry of the section whose headword starts with it
      for (const x of r) {
        const id = decodeURIComponent(x.href.replace('#/e/', ''));
        const row = rows.find((y) => y[0] === id)!;
        expect(row[3]).toBe(by(s).sec);
        expect(firstLetter(row[1])).toBe(x.l);
      }
    }
    for (const s of ['אישים', 'האבות', 'משה']) expect(railLetters(by(s), rows), s).toEqual([]);
  });

  it('on the screen: the place\'s letter marked; a finger on it shows the bubble, and lifting goes there', async () => {
    const m = await app('#/c/1');
    await m.D.loadToc();
    const rows = await m.D.loadIndex();
    const { railLetters } = await import('../src/sheets');
    const s = m.D.sections.find((x) => railLetters(x, rows).length >= 2);
    expect(s, 'a section of the spec book with a rail').toBeTruthy();
    const letters = railLetters(s!, rows);
    const c = s!.chunks[s!.chunks.length - 1];
    m.S.place.set({ id: 'x', n: c.n, hw: null, sec: s!.short, letter: c.letter, frac: 0 });
    await until(() => $$('.rail a').length === letters.length, 'the rail');
    expect($$('.rail a').map((a) => a.textContent)).toEqual(letters.map((x) => x.l));
    if (c.letter) expect(text('.rail a.cur')).toBe(c.letter);
    // happy-dom lays nothing out: each letter 28px high, one under the other
    const rail = $('.rail')!;
    $$('.rail a').forEach((a, i) => {
      a.getBoundingClientRect = () => ({ top: i * 28, bottom: i * 28 + 28, height: 28, left: 0, right: 30, width: 30, x: 0, y: i * 28 } as DOMRect);
    });
    const ev = (type: string, y: number) => new PointerEvent(type, { bubbles: true, cancelable: true, pointerId: 1, pointerType: 'touch', clientY: y });
    rail.setPointerCapture = () => {};
    const last = letters.length - 1;
    rail.dispatchEvent(ev('pointerdown', 5));                       // the finger on the first letter
    await until(() => $('.rail-bubble'), 'the bubble');
    expect(text('.rail-bubble')).toBe(letters[0].l);
    expect($('.rail a.on')!.textContent).toBe(letters[0].l);
    rail.dispatchEvent(ev('pointermove', last * 28 + 10));          // slides to the last
    await until(() => text('.rail-bubble') === letters[last].l, 'the bubble following the finger');
    expect(location.hash).toBe('#/c/1');                            // nothing moves before the finger lifts
    rail.dispatchEvent(ev('pointerup', last * 28 + 10));
    await until(() => !$('.rail-bubble'), 'the bubble gone');
    expect(location.hash).toBe(letters[last].href);
  });
});

/** The spec book with its first section made the book's opening (the spec book has no front matter). */
async function withFront() {
  const D = await import('../src/data');
  await D.loadToc();
  D.sections[0].kind = 'front';
  return D;
}
const tocRows = () => $$('.page.home .toclist > .tl-row');
const rowButton = (r: HTMLElement) => r.querySelector('.tl-sec') as HTMLElement;

// A copy of the spec book's data whose second section is made of parts, as the full book's appendices are (the
// spec book has none): a part with a list of names (a name, a sub-topic, a name of no entry), then a part whose
// letter (chunk 5's ב) is "מכתב ב". The tests read it as their network (setup.ts reset).
function partsBook() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-parts-'));
  fs.cpSync(SPEC_DATA, dir, { recursive: true });
  const toc = JSON.parse(fs.readFileSync(path.join(dir, 'toc.json'), 'utf8'));
  const s = toc.sections[1];
  s.parts = [{ t: 'מחקרים והשוואות', n: 4, names: 3 }, { t: 'שני מכתבים לבירור', n: 5, lw: 'מכתב', short: 'פרושי הרב טאו' }];
  s.chunks[0].part = 0;
  s.chunks[1].part = 1;
  fs.writeFileSync(path.join(dir, 'toc.json'), JSON.stringify(toc));
  const row = ROWS.find((r) => r[3] === 1 && r[1])!;
  const names: [string, string | null, number][] = [[row[1]!, row[0], 0], ['תת־נושא', row[0], 1], ['שם בלי ערך', null, 0]];
  fs.writeFileSync(path.join(dir, 'index', 'names.json'), JSON.stringify({ '1.0': names }));
  reset(dir);
  return { dir, title: s.title as string, names };
}

// the user, 17/11/2026: "נספחות in the menu leads to פתח, א, ב. Not clear enough"; "the מחקרים start with a kind of
// contents too ... worth putting it at the side"
describe('a section made of parts (the appendices)', () => {
  let dir = '';
  afterEach(() => { if (dir) fs.rmSync(dir, { recursive: true, force: true }); dir = ''; });

  it('its row opens to its parts; a part opens its chunk; a part\'s letter is named by its word ("מכתב ב")', async () => {
    const b = partsBook();
    dir = b.dir;
    await app('#/');
    await until(() => tocRows().length, 'the contents');
    const row = tocRows().find((r) => rowButton(r).textContent!.trim() === b.title)!;
    expect(row.querySelector('.tl-parts')).toBeNull();
    click(rowButton(row));
    await until(() => row.querySelector('.tl-parts'), 'the parts');
    const titles = Array.from(row.querySelectorAll('.tl-part > button:first-child')) as HTMLElement[];
    expect(titles.map((t) => t.textContent)).toEqual(['מחקרים והשוואות', 'שני מכתבים לבירור']);
    // no "פתח", no bare letters
    expect(text('.tl-parts')).not.toContain('פתח');
    const tiles = Array.from(row.querySelectorAll('.tl-letters .tile')) as HTMLElement[];
    expect(tiles.map((t) => t.textContent)).toEqual(['מכתב ב']);
    expect(tiles[0].closest('.tl-part')).toBe(titles[1].closest('.tl-part'));
    click(titles[1]);
    expect(location.hash).toBe('#/c/5');
    click(tiles[0]);
    expect(location.hash).toBe('#/c/5');
    click(titles[0]);
    expect(location.hash).toBe('#/c/4');
  });

  it('a part\'s list of names: folded until opened, each name a link to its entry, a sub-topic indented', async () => {
    const b = partsBook();
    dir = b.dir;
    const m = await app('#/');
    await until(() => tocRows().length, 'the contents');
    const row = tocRows().find((r) => rowButton(r).textContent!.trim() === b.title)!;
    click(rowButton(row));
    await until(() => row.querySelector('.tl-names-t'), 'the names button');
    const t = row.querySelector('.tl-names-t') as HTMLElement;
    expect(t.textContent).toBe('שמות הערכים (3)');
    expect(t.getAttribute('aria-expanded')).toBe('false');
    expect(row.querySelector('.tl-names')).toBeNull();
    click(t);
    await until(() => row.querySelectorAll('.tl-names li').length, 'the names');
    const lis = Array.from(row.querySelectorAll('.tl-names li')) as HTMLElement[];
    expect(lis.map((li) => li.textContent)).toEqual(b.names.map((r) => r[0]));
    expect(lis.map((li) => li.classList.contains('sub'))).toEqual([false, true, false]);
    expect(lis.map((li) => (li.querySelector('a') ? li.querySelector('a')!.getAttribute('href') : null)))
      .toEqual(b.names.map((r) => (r[1] ? m.R.entryHash(r[1]) : null)));
    click(t);
    await until(() => !row.querySelector('.tl-names'), 'folded again');
  });

  it('read in a part, the contents shows it: its row open, the part marked, its names open', async () => {
    const b = partsBook();
    dir = b.dir;
    store('place', { id: 'x/1', n: 4, hw: null, sec: 'קבלה', letter: null, frac: 0.5 });
    const m = await app('#/saved');
    await m.D.loadToc();
    m.S.openSheet({ kind: 'toc' });
    await until(() => $('.sheet .tl-names li'), 'the names, open');
    expect(text('.sheet .tl-row.cur .tl-sec')).toBe(b.title);
    expect(text('.sheet .tl-part > button.cur')).toBe('מחקרים והשוואות');
    expect($$('.sheet .tl-names li').length).toBe(3);
  });

  it('no letter rail for it; the reader names its letter "מכתב ב"', async () => {
    partsBook();
    dir = net.root;
    const D = await import('../src/data');
    const { railLetters } = await import('../src/sheets');
    await D.loadToc();
    expect(railLetters(D.sections[1], ROWS)).toEqual([]);
    expect(D.letterName(D.byNum.get(5)!)).toBe('מכתב ב');
    expect(D.letterName(D.byNum.get(4)!)).toBeNull();
    expect(D.letterName(D.byNum.get(1)!)).toBe('ב');        // a letter of a section without parts, as it was
  });

  // the user, 20/11/2026: a result of Rav Tau's glossary said "נספחות"; it is his part's name (webber's PART_SHORT)
  // (the search results: search.test.ts, which runs the real engine)
  it('an entry of a part with a short name is placed by it; other entries by their section', async () => {
    partsBook();
    dir = net.root;
    const D = await import('../src/data');
    await D.loadToc();
    expect(D.placeName(1, 5)).toBe('פרושי הרב טאו');
    expect(D.placeName(1, 4)).toBe(D.sections[1].short);     // a part with no short name
    expect(D.placeName(0, 1)).toBe(D.sections[0].short);     // a section without parts
    expect(D.placeName(1)).toBe(D.sections[1].short);
  });
});

// #9 (docs/plan-typos.md): headwords one typo away, Enter, and "did you mean". The cases are found in the spec book
// as the test starts: a word of its text that is no headword but one edit from one; a typo of a headword that finds
// nothing in the text; a typo of a word of the text that finds nothing and has a suggestion.
describe('typos on the search screen', () => {
  const read = (rel: string) => JSON.parse(fs.readFileSync(path.join(SPEC_DATA, rel), 'utf8'));
  const terms = (): string[] => (read('search/terms/manifest.json') as number[]).flatMap((n) => read('search/terms/' + n + '.json'));
  const keys = (): string[] => [...new Set((read('search/heads.json') as [string, string, number, number][]).filter((r) => r[3] === 0).map((r) => r[0]))];
  // one letter for another, at each place in turn
  const typos = (w: string) => Array.from(w).flatMap((c, i) => (c === ' ' ? [] : ['ק', 'ש'].filter((x) => x !== c).map((x) => w.slice(0, i) + x + w.slice(i + 1))));
  async function cases(m: Mods) {
    const out = { inText: '', none: '', dym: '' };
    for (const t of terms()) {
      if (/^[א-ת]{4,}$/.test(t)) { const s = m.Q.suggest(t, 80); if (s.length && s.every((x) => x.fuzzy)) { out.inText = t; break; } }
    }
    for (const k of keys().filter((x) => x.length >= 4)) {
      for (const t of typos(k)) {
        const s = m.Q.suggest(t, 80);
        if (s.length && s.every((x) => x.fuzzy) && !(await m.Q.countText(t))) { out.none = t; break; }
      }
      if (out.none) break;
    }
    for (const w of terms().filter((x) => /^[א-ת]{5,}$/.test(x)).slice(0, 200)) {
      for (const t of typos(w)) {
        if (!(await m.Q.countText(t)) && (await m.Q.didYouMean(t)).length) { out.dym = t; break; }
      }
      if (out.dym) break;
    }
    expect(out.inText && out.none && out.dym).toBeTruthy();
    return out;
  }

  it('headwords one typo away stand under "בכתיב קרוב", three at most', async () => {
    const m = await app('#/search');
    await searchReady(m);
    const c = await cases(m);
    type(pageBox(), c.none);
    await until(() => $('ul.sugg.near'), 'the near headwords');
    expect(text('.results section h3.tier')).toBe('בכתיב קרוב');
    expect($$('ul.sugg li').length).toBeLessThanOrEqual(3);
    // a headword as typed: no such line
    type(pageBox(), HW);
    await until(() => $('ul.sugg') && !$('ul.sugg.near'), 'the headwords as typed');
    expect($('.results section h3.tier')).toBeNull();
  });

  it('Enter while only near headwords show opens nothing until the text answers, then its first hit', async () => {
    const m = await app('#/search');
    await searchReady(m);
    const c = await cases(m);
    ctl.gate = new Map();
    type(pageBox(), c.inText);
    await until(() => $('ul.sugg.near') && ctl.gate!.has(c.inText), 'the near headwords, the text held');
    key(pageBox(), 'Enter');
    expect(location.hash).toBe('#/search?q=' + encodeURIComponent(c.inText));
    ctl.gate!.get(c.inText)!();
    await until(() => $$('a.hit').length > 0, 'the text results');
    const href = $('a.hit')!.getAttribute('href');
    key(pageBox(), 'Enter');
    expect(location.hash).toBe(href);
  });

  it('Enter opens the near headword when the text found nothing', async () => {
    const m = await app('#/search');
    await searchReady(m);
    const c = await cases(m);
    type(pageBox(), c.none);
    await until(() => $('ul.sugg.near') && ctl.results.has(c.none) && !$('.spin'), 'the search done');
    const href = $('ul.sugg li a')!.getAttribute('href');
    key(pageBox(), 'Enter');
    expect(location.hash).toBe(href);
  });

  it('"did you mean": shown when the search is done, a click searches it; typing on takes it away at once', async () => {
    const m = await app('#/search');
    await searchReady(m);
    const c = await cases(m);
    type(pageBox(), c.dym);
    await until(() => $('.dym'), 'the "did you mean" line');
    expect($('.spin')).toBeNull();
    expect(text('.dym')).toContain('האם התכוונת');
    const want = (await m.Q.didYouMean(c.dym))[0];
    const b = $$('.dym button')[0];
    expect(b.textContent).toBe(want);
    // typing on: the line for the older query goes before the new search answers
    type(pageBox(), c.dym + 'ק');
    await tick(5);
    expect($('.dym')).toBeNull();
    type(pageBox(), c.dym);
    await until(() => $('.dym'), 'the line again');
    click($$('.dym button')[0]);
    await until(() => pageBox().value === want && $$('a.hit').length > 0, 'the suggestion searched');
    expect($('.dym')).toBeNull();
  });

  it('an exact search is never corrected', async () => {
    const m = await app('#/search');
    await searchReady(m);
    const c = await cases(m);
    type(pageBox(), '"' + c.dym + '"');
    await until(() => (text('.results .empty') || '').includes('בחיפוש מדויק'), 'the exact nothing-found text');
    expect($('.dym')).toBeNull();
    expect($('ul.sugg')).toBeNull();
  });
});

// F7 (docs/plan-stable-ids.md): an address, a card, the saved list and the history with ids of an older build
describe('old ids', () => {
  const nowRow = () => ROWS.find((r) => r[0] === NOW)!;

  it('an old link to a note: the address says the id now, without a history step; the note opens; the history has it', async () => {
    const m = await app('#/saved');
    const n = history.length;
    location.hash = m.R.noteHash(OLD, '2');
    await until(() => ctl.notes.length === 1, 'the note opened');
    expect(ctl.notes[0]).toEqual([NOW, '2']);
    expect(location.hash).toBe(m.R.entryHash(NOW));
    expect(history.length).toBe(n + 1);            // the link's own step only
    expect(ctl.opened[ctl.opened.length - 1]).toBe(nowRow()[2]);
    expect(m.S.visits.get()[0].id).toBe(NOW);
  });

  it('a link to an entry no longer in the book: the start, and a card that says so, with a search for its headword', async () => {
    const m = await app(m0hash(GONE));
    await until(() => text('.sheet-body p') === 'הערך אינו בגרסה זו של הספר.', 'the card');
    const hw = GONE.split('/')[1].replace(/~\d+$/, '');
    const b = button('חפש "' + hw + '"')!;
    expect(b).not.toBeNull();
    click(b);
    expect(m.R.parse(location.hash)).toEqual({ name: 'search', q: hw });
    expect(m.S.visits.get()).toEqual([]);
  });

  it('a headless entry\'s old id: the card, and no search (its id names no headword)', async () => {
    const m = await app('#/saved');
    m.S.openSheet({ kind: 'ref', id: 'ערכים כלליים/א/#999' });
    await until(() => text('.sheet-body p') === 'הערך אינו בגרסה זו של הספר.', 'the card');
    expect($('.sheet-body .btns')).toBeNull();
  });

  it('a card opened by an old id shows the entry, and opens it by its id now', async () => {
    const m = await app('#/saved');
    m.S.openSheet({ kind: 'ref', id: OLD });
    await until(() => text('.sh-hw'), 'the card');
    expect(text('.sh-hw')).toBe(nowRow()[1]);
    click(button('פתח כאן')!);
    expect(location.hash).toBe(m.R.entryHash(NOW));
  });

  it('the saved list shows at once, then its ids now; a gone entry is marked, and still opens', async () => {
    localStorage.removeItem('milon.built');
    net.hold = true;
    store('saved', [{ id: OLD, hw: 'ישן', sec: 'ס', t: 2 }, { id: GONE, hw: 'נעלם', sec: 'ס', t: 1 }]);
    const m = await app('#/saved');
    // the first screen: the stored rows, while the migration waits for the network
    await until(() => $$('.page .list li').length === 2, 'the stored rows');
    expect($$('.page .list a').map((a) => a.getAttribute('href'))).toEqual([m.R.entryHash(OLD), m.R.entryHash(GONE)]);
    expect(localStorage.getItem('milon.built')).toBeNull();
    net.hold = false;
    for (const h of net.held.splice(0)) h.release();
    await until(() => $$('.page .list a.gone').length === 1, 'the gone mark');
    expect($$('.page .list a').map((a) => a.getAttribute('href'))).toEqual([m.R.entryHash(NOW), m.R.entryHash(GONE)]);
    expect(text('.page .list a.gone span')).toContain('אינו בגרסה זו של הספר');
    expect(localStorage.getItem('milon.built')).toBe('"fixture"');
  });

  it('reading at a stored place of an older build opens its entry\'s chunk now, not the stored number', async () => {
    localStorage.removeItem('milon.built');
    store('place', { id: OLD, n: 999, hw: 'ישן', sec: 'ס', letter: null, frac: 0.2 });
    const m = await app('#/read');
    await until(() => ctl.opened.length, 'the reader opened');
    expect(ctl.opened[0]).toBe(nowRow()[2]);
    expect(m.S.place.get()!.id).toBe(NOW);
  });

  it('offline: an old id can\'t be resolved, so the reader says there is no connection (no guess)', async () => {
    localStorage.removeItem('milon.built');
    net.fail = (rel) => rel === 'index/aliases.json';
    await app(m0hash(OLD));
    await until(() => ctl.opened.includes(-1), 'the offline state');
    expect(ctl.notes).toEqual([]);
  });
});
const m0hash = (id: string) => '#/e/' + encodeURIComponent(id).replace(/%2F/g, '/');

describe('home, saved, history', () => {
  it('home, first visit: start reading, and the table of contents', async () => {
    const m = await app('#/');
    expect(text('.continue')).toContain('התחל לקרוא');
    expect(text('.page.home')).not.toContain('חיפושים אחרונים');
    expect(text('.page.home')).not.toContain('ערכים אחרונים');
    expect(text('.page.home')).not.toContain('לשוניות פתוחות');
    await until(() => tocRows().length, 'the contents');
    expect(text('.contents h2')).toBe('תוכן הספר');
    const secs = m.D.sections;
    expect(tocRows().map((r) => rowButton(r).textContent!.trim())).toEqual(secs.map((s) => s.title));
    expect(text('.continue .c-hw')).toBe(secs[0].title);
    // the credit the Hebrew model's license asks for (CC BY 4.0, docs/plan-xref-nlp-build.md), at the page's foot
    const credit = document.querySelector('.page.home .credit a') as HTMLAnchorElement;
    expect(text('.page.home .credit')).toContain('DictaBERT של דיקטה (CC BY 4.0)');
    expect(credit.href).toBe('https://huggingface.co/dicta-il/dictabert-joint');
    expect(document.querySelector('.page.home')!.lastElementChild!.classList.contains('credit')).toBe(true);

    // the phone apps, above it: Google Play, and the iPhone's trial version with its steps
    const apps = $('.page.home .apps')!;
    expect(apps.nextElementSibling!.classList.contains('credit')).toBe(true);
    // privacy and support, last, by the site's full address: Apple asks for the link inside the app too, and there
    // the pages are not among its files (ios/prepare_www.mjs)
    expect(Array.from(document.querySelectorAll('.page.home .legal a')).map((a) => a.getAttribute('href'))).toEqual([
      'https://milonhareaya.web.app/privacy.html', 'https://milonhareaya.web.app/support.html']);
    expect(Array.from(apps.querySelectorAll('a')).map((a) => a.getAttribute('href'))).toEqual([
      'https://play.google.com/store/apps/details?id=com.haramaty.zvika.milon',
      'https://apps.apple.com/app/testflight/id899247664',
      'https://testflight.apple.com/join/EyKbUhKe']);
    expect(apps.querySelector('details')!.hasAttribute('open')).toBe(false);

    // a section with letters opens to its letters, as tiles; a letter opens its chunk
    const lettered = tocRows()[0];
    expect(lettered.querySelector('.tl-letters')).toBeNull();
    click(rowButton(lettered));
    await until(() => lettered.querySelector('.tl-letters'), 'the letters');
    expect(rowButton(lettered).getAttribute('aria-expanded')).toBe('true');
    const tiles = Array.from(lettered.querySelectorAll('.tl-letters .tile')) as HTMLElement[];
    const starts = (await import('../src/sheets')).letterStarts(secs[0]);
    expect(tiles.map((t) => t.textContent)).toEqual(starts.map(([l]) => l));
    click(tiles[1]);
    expect(location.hash).toBe('#/c/' + starts[1][1]);
  });

  // docs/plan-iphone-install.md: an iPhone is told how to add the app to its home screen; ✕ closes it for good
  it('home on an iPhone: the "add to home screen" hint, until closed', async () => {
    Object.defineProperty(navigator, 'userAgent', { configurable: true,
      value: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1' });
    try {
      const m = await app('#/');
      await until(() => $('.ioshint'), 'the hint');
      expect(text('.ioshint')).toContain('כפתור השיתוף');
      expect(text('.ioshint')).toContain('למסך הבית');
      // under the continue card, before the contents
      expect($('.continue')!.nextElementSibling!.classList.contains('ioshint')).toBe(true);
      click($('.ioshint .close') as HTMLElement);
      await until(() => !$('.ioshint'), 'the hint closed');
      // gone after the app starts again too
      m.P.render(null, m.root);
      m.P.render(m.P.h((await import('../src/app')).App, null), m.root);
      await tick(30);
      expect($('.continue')).not.toBeNull();
      expect($('.ioshint')).toBeNull();
    } finally {
      delete (navigator as unknown as Record<string, unknown>).userAgent;
      localStorage.removeItem('milon.iosHint');
    }
  });

  // F9, docs/plan-offline-book.md 4: the row's states on the start page
  it('home: "קריאה בלי רשת", its states and buttons', async () => {
    vi.stubGlobal('caches', { open: async () => ({ keys: async () => [], put: async () => undefined, delete: async () => true }) });
    try {
      await app('#/');
      await until(() => $('.offline'), 'the offline row');
      expect(text('.offline h2')).toBe('קריאה בלי רשת');
      expect(text('.offline .btn')).toBe('שמירה');
      // under the continue card (and the iPhone hint, when there is one), before the contents
      expect($('.continue')!.nextElementSibling!.classList.contains('offline')).toBe(true);
      const O = await import('../src/offline');
      await tick(50);   // the row's own first look at the device (refreshBook) is done
      O.book.set({ k: 'saving', p: 0.45 });
      await until(() => $('.offline .bar'), 'the progress bar');
      expect(text('.offline p')).toBe('שומר… 45%');
      expect(text('.offline .btn')).toBe('עצירה');
      O.book.set({ k: 'saving', p: 0.3, update: true });
      await until(() => text('.offline p').includes('מעדכן'), 'the update line');
      O.book.set({ k: 'partial', p: 0.45, err: 'net' });
      await until(() => text('.offline .btn') === 'המשך', 'continue');
      expect(text('.offline p')).toBe('נשמר חלק מהספר (45%). ההורדה נעצרה.');
      O.book.set({ k: 'partial', p: 0.5, err: 'quota' });
      await until(() => text('.offline p').includes('אין מספיק מקום'), 'no room');
      O.book.set({ k: 'saved' });
      await until(() => $('.offline .link'), 'remove');
      expect(text('.offline .link')).toBe('הסרה');
      O.book.set({ k: 'iosTab' });
      await until(() => text('.offline p').includes('למסך הבית'), 'the iPhone line');
      expect($('.offline button')).toBeNull();
      O.book.set({ k: 'unsupported' });
      await until(() => !$('.offline'), 'no row');
    } finally {
      vi.unstubAllGlobals();
    }
  });

  // docs/plan-desktop-install.md; the user, 21/11/2026: one who closes the note "but later regrets"
  it('home on a computer: the install note; closed: "בטל" brings it back; the settings offer it always', async () => {
    Object.defineProperty(navigator, 'userAgent', { configurable: true,
      value: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36' });
    const I = await import('../src/install');
    const prompt = vi.fn(() => Promise.resolve());
    const offer = () => I.installEvent.set(Object.assign(new Event('beforeinstallprompt'),
      { prompt, userChoice: Promise.resolve({ outcome: 'dismissed' as const }) }) as never);
    try {
      const m = await app('#/');
      await until(() => $('.continue'), 'the start page');
      expect($('.ioshint'), 'no note before the browser offers it').toBeNull();
      offer();
      await until(() => $('.ioshint .install'), 'the note');
      expect(text('.ioshint b')).toBe('מילון הראיה כאפליקציה במחשב');
      click($('.ioshint .install') as HTMLElement);
      expect(prompt).toHaveBeenCalledTimes(1);
      offer();
      await until(() => $('.ioshint .install'), 'the note, offered again');
      click($('.ioshint .close') as HTMLElement);
      await until(() => $('.installed-off'), 'the line in its place');
      expect(text('.installed-off')).toContain('אפשר להתקין גם מההגדרות');
      expect(localStorage.getItem('milon.installHint')).toBe('true');
      click(button('בטל')!);
      await until(() => $('.ioshint .install'), 'the note back');
      expect(localStorage.getItem('milon.installHint')).toBe('false');
      click($('.ioshint .close') as HTMLElement);
      await until(() => $('.installed-off'), 'closed again');
      // the settings: the install, the note closed or not
      m.S.openSheet({ kind: 'settings' });
      await until(() => button('התקנה במחשב'), 'the settings\' row');
      click(button('התקנה במחשב')!);
      expect(prompt).toHaveBeenCalledTimes(2);
    } finally {
      delete (navigator as unknown as Record<string, unknown>).userAgent;
      localStorage.removeItem('milon.installHint');
      I.installEvent.set(null);
    }
  });

  it('home elsewhere (not iOS): no hint', async () => {
    await app('#/');
    await until(() => $('.continue'), 'the start page');
    expect($('.ioshint')).toBeNull();
  });

  it('home: a section without letters opens at once', async () => {
    const m = await app('#/');
    await until(() => tocRows().length, 'the contents');
    const { letterStarts } = await import('../src/sheets');
    const plain = m.D.sections.findIndex((s) => letterStarts(s).length < 2);
    expect(plain).toBeGreaterThanOrEqual(0);
    expect(rowButton(tocRows()[plain]).hasAttribute('aria-expanded')).toBe(false);
    click(rowButton(tocRows()[plain]));
    expect(location.hash).toBe('#/c/' + m.D.sections[plain].chunks[0].n);
  });

  it('home: the book\'s opening is one row, "הקדמות", that opens to its parts; reading starts after it', async () => {
    const D = await withFront();
    await app('#/');
    await until(() => tocRows().length, 'the contents');
    expect(tocRows().length).toBe(D.sections.length);    // the one front section became the one "הקדמות" row
    expect(rowButton(tocRows()[0]).textContent!.trim()).toBe('הקדמות');
    expect(text('.continue .c-hw')).toBe(D.sections[1].title);
    click(rowButton(tocRows()[0]));
    await until(() => $('.tl-parts button'), 'the parts');
    expect($$('.tl-parts button').map((b) => b.textContent)).toEqual([D.sections[0].title]);
    click($('.tl-parts button')!);
    expect(location.hash).toBe('#/c/' + D.sections[0].chunks[0].n);
  });

  it('a section chosen again goes back to its start, after scrolling and without (the user, 17/11)', async () => {
    const m = await app('#/c/2');
    await until(() => ctl.opened.length, 'the first open');
    await tick(50);                       // app() set the address just before the app loaded: its hashchange may come
    const k = ctl.opened.length;
    history.replaceState(history.state, '', m.R.entryHash('x/1'));   // the reader's quietHash, after scrolling
    m.S.navigate('#/c/2');
    await until(() => ctl.opened.length === k + 1, 'opened again after scrolling');
    expect(ctl.opened[k]).toBe(2);
    m.R.go('#/c/2');                                                  // the very same address
    await until(() => ctl.opened.length === k + 2, 'opened again at the same address');
    expect(ctl.opened[k + 1]).toBe(2);
  });

  it('reading with no place starts at the dictionary, not the book\'s opening', async () => {
    const D = await withFront();
    await app('#/read');
    await until(() => ctl.opened.length, 'the reader opened');
    expect(ctl.opened[0]).toBe(D.sections[1].chunks[0].n);
    expect(D.startChunk()).toBe(D.sections[1].chunks[0]);
  });

  it('home, later: the place, recent searches and entries, the open tabs', async () => {
    store('place', { id: 'x/1', n: 3, hw: HW, sec: 'ערכים כלליים', letter: 'א', frac: 0.2 });
    store('searches', [{ q: HW2, t: 1 }]);
    store('visits', Array.from({ length: 7 }, (_, i) => ({ id: 'v/' + i, hw: 'ערך ' + i, sec: 'ס', t: 1 })));
    store('tabs', [{ key: 't1', hash: '#/', title: 'בית' }, { key: 't2', hash: '#/saved', title: 'שמורים' }]);
    store('tab', 't1');
    const m = await app('#/');
    expect(text('.continue .c-hw')).toBe(HW);
    expect(text('.continue .c-label')).toBe('המשך מ־');
    expect($('.chips a')!.getAttribute('href')).toBe('#/search?q=' + encodeURIComponent(HW2));
    const lists = $$('.page.home section');
    const entries = lists.find((s) => s.querySelector('h2')!.textContent === 'ערכים אחרונים')!;
    expect(entries.querySelectorAll('li').length).toBe(5);
    const open = lists.find((s) => s.querySelector('h2')!.textContent === 'לשוניות פתוחות')!;
    const second = open.querySelectorAll('a')[1] as HTMLElement;
    click(second);
    expect(m.S.activeTab.get()).toBe('t2');
    expect(location.hash).toBe('#/saved');
  });

  it('saved: the empty text, then the list', async () => {
    const m = await app('#/saved');
    expect(text('.page .empty')).toContain('עוד לא נשמרו ערכים');
    m.S.toggleSaved({ id: 'ערכים כלליים/אמונה', hw: HW, sec: 'ערכים כלליים' });
    await until(() => $$('.page .list li').length === 1, 'the saved entry');
    expect($('.page .list a')!.getAttribute('href')).toBe(m.R.entryHash('ערכים כלליים/אמונה'));
    expect(text('.page .list b')).toBe(HW);
  });

  // a reader's suggestion, 18/11/2026: remove a saved entry from the list without opening it
  it('saved: the ✕ of a row removes it without opening it; "בטל" puts it back in its place', async () => {
    store('saved', [{ id: 'a/1', hw: 'אלף', sec: 'מדור', t: 3 }, { id: 'a/2', hw: 'בית', sec: 'מדור', t: 2 },
      { id: 'a/3', hw: 'גימל', sec: 'מדור', t: 1 }]);
    const m = await app('#/saved');
    await until(() => $$('.page .list li button.x').length === 3, 'a ✕ on each row');
    expect($$('.page .list li button.x')[1].getAttribute('aria-label')).toContain('בית');
    click($$('.page .list li button.x')[1]);
    await until(() => $$('.page .list li').length === 2, 'the row removed');
    expect(location.hash).toBe('#/saved');
    expect(ctl.opened).toEqual([]);
    expect(m.S.saved.get().map((s) => s.id)).toEqual(['a/1', 'a/3']);
    expect(JSON.parse(localStorage.getItem('milon.saved')!).map((s: { id: string }) => s.id)).toEqual(['a/1', 'a/3']);
    expect(text('.undo')).toContain('בית');
    click(button('בטל')!);
    await until(() => $$('.page .list li').length === 3, 'the row back');
    expect(m.S.saved.get().map((s) => s.id)).toEqual(['a/1', 'a/2', 'a/3']);
    expect($('.undo')).toBeNull();
    // the last one removed: the empty text, and the undo still there
    for (let k = 3; k > 0; k--) { click($$('.page .list li button.x')[0]); await until(() => $$('.page .list li').length === k - 1, 'removed'); }
    expect(text('.page .empty')).toContain('עוד לא נשמרו ערכים');
    expect(text('.undo')).toContain('גימל');
  });

  it('saved: a stored list shows at once, a headless entry by its section', async () => {
    store('saved', [{ id: 'a/1', hw: null, sec: 'מדור', t: 1 }]);
    await app('#/saved');
    expect(text('.page .list b')).toBe('מדור');
  });

  it('history: grouped by day, and cleared', async () => {
    const now = Date.now();
    store('visits', [
      { id: 'a/1', hw: 'היום-ערך', sec: 'ס', t: now },
      { id: 'a/2', hw: 'אתמול-ערך', sec: 'ס', t: now - 864e5 },
      { id: 'a/3', hw: 'ישן', sec: 'ס', t: now - 10 * 864e5 },
    ]);
    const m = await app('#/history');
    const heads = $$('.page section h2').map((h) => h.textContent);
    expect(heads.slice(0, 2)).toEqual(['היום', 'אתמול']);
    // an older day: its Hebrew date (the user, 24/11/2026), in letters: "ד׳ בכסלו"
    expect(heads[2]).toBe((await import('../src/hebdate')).hebrewDate(new Date(now - 10 * 864e5)));
    expect(heads[2]).toMatch(/^[א-ת]+[׳״][א-ת]? ב[א-ת]/);
    click(button('נקה היסטוריה')!);
    expect(m.S.visits.get()).toEqual([]);
    await until(() => text('.page .empty'), 'the empty text');
    expect(text('.page .empty')).toContain('ערכים שתפתחו מחיפוש או מהפניה');
  });
});

describe('the tab strip', () => {
  it('+ opens a tab, × closes one, the active tab is marked', async () => {
    store('tabs', [{ key: 't1', hash: '#/saved', title: 'שמורים' }]);
    store('tab', 't1');
    const m = await app('#/saved', true);
    expect($$('.ts-tab').length).toBe(1);
    expect($('.ts-x')).toBeNull();               // the only tab has no ×
    expect($('.ts-tab')!.classList.contains('on')).toBe(true);

    click($('.ts-new')!);
    expect(location.hash).toBe('#/');
    await until(() => $$('.ts-tab').length === 2, 'the new tab');
    expect($$('.ts-tab').map((t) => t.classList.contains('on'))).toEqual([false, true]);
    expect($$('.ts-x').length).toBe(2);

    click($$('.ts-go')[0]);                      // back to the first
    expect(location.hash).toBe('#/saved');
    await until(() => $$('.ts-tab')[0].classList.contains('on'), 'the first tab marked');

    click($$('.ts-x')[0]);                       // close the active one: its neighbour takes over
    expect(m.S.tabs.get().length).toBe(1);
    expect(location.hash).toBe('#/');
    await until(() => $$('.ts-tab').length === 1 && $('.ts-tab')!.classList.contains('on'), 'one tab, marked');
    expect(text('.ts-go')).toBe('בית');
  });

  // the user, 17/11/2026: "the tabs aren't communicated well enough in phone. maybe like Chrome, with a plus sign"
  it('phones: a + beside the tabs\' counter opens a new tab at the contents, and the counter shows it', async () => {
    store('tabs', [{ key: 't1', hash: '#/saved', title: 'שמורים' }]);
    store('tab', 't1');
    const m = await app('#/saved');
    const plus = $('.acts .act-new')!;
    expect(plus.getAttribute('aria-label')).toBe('לשונית חדשה');
    // it stands right before the counter, as in Chrome's toolbar
    const counter = plus.nextElementSibling as HTMLElement;
    expect(counter.getAttribute('aria-label')).toBe('לשוניות');
    expect(counter.textContent).toBe('1');
    click(plus);
    expect(location.hash).toBe('#/');
    expect(m.S.tabs.get().length).toBe(2);
    expect(m.S.currentTab().hash).toBe('#/');
    await until(() => counter.textContent === '2', 'the counter showing 2');
  });

  it('the tabs sheet lists the tabs and opens a new one', async () => {
    store('tabs', [{ key: 't1', hash: '#/saved', title: 'שמורים' }, { key: 't2', hash: '#/history', title: 'היסטוריה' }]);
    store('tab', 't2');
    const m = await app('#/history');
    m.S.openSheet({ kind: 'tabs' });
    await until(() => $('.sheet-tabs'), 'the tabs sheet');
    expect($$('.sheet-tabs li').map((l) => l.textContent!.trim())).toEqual(['שמורים', 'היסטוריה']);
    expect($$('.sheet-tabs li')[1].classList.contains('cur')).toBe(true);
    click(button('לשונית חדשה')!);
    expect(m.S.tabs.get().length).toBe(3);
    expect(location.hash).toBe('#/');
    expect(m.S.sheet.get()).toBeNull();
  });
});

// keep `net` in use: the screens fetch only the spec book's data
it('the screens read only /data/ of the spec book', async () => {
  const m = await app('#/');
  await until(() => tocRows().length, 'the contents');
  expect(net.log.length).toBeGreaterThan(0);
  expect(net.log.every((u) => /\/data\//.test(u))).toBe(true);
  void m;
});

// S1 (docs/plan-source-abbreviations.md): a source that names a book is marked when the lists arrive (also those
// shown before), a tap opens its card, "כל הקיצורים" opens the list's line; inside a card too. The spec book has no
// front matter: a copy of it with a two-row list.
describe('a source\'s card (S1)', () => {
  let dir = '';
  afterEach(() => { if (dir) fs.rmSync(dir, { recursive: true, force: true }); dir = ''; });
  const LIST = {
    rows: [['א"ק', 'א־ד', 'אורות הקודש, כרך א, מקום, שנה.', 'כתבי הראי"ה', 'פתיחה/קיצורי-הראי״ה/#10'],
      ['א"ב', '', 'אפיקים בנגב. *', 'כתבי הראי"ה', 'פתיחה/קיצורי-הראי״ה/#4']],
    aliases: { 'קובץ': 'ש"ק' }, star: '* ללא ציון שנת הוצאה.',
  };
  function bookWithList() {
    dir = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-src-'));
    fs.cpSync(SPEC_DATA, dir, { recursive: true });
    fs.writeFileSync(path.join(dir, 'index', 'sources.json'), JSON.stringify(LIST));
    reset(dir);
  }
  const span = (t: string) => { const s = document.createElement('span'); s.className = 'src nb'; s.textContent = t; return s; };

  it('marked when the lists arrive, those already shown and those shown after; "[שם …]" after a book too, alone not', async () => {
    bookWithList();
    await app('#/saved');
    const shown = document.createElement('div');
    shown.className = 'chunk';
    shown.append(span('[א"ק א קפט]'), span('[שם קעב]'), span('[בראשית א ב]'), span('[שם ג]'));
    const other = document.createElement('div');
    other.className = 'chunk';
    other.append(span('[שם קעב]'));              // a chunk's first source: no source before it here
    document.body.append(shown, other);
    const Src = await import('../src/sources');
    Src.startSources();
    await until(() => shown.firstElementChild!.classList.contains('bk'), 'the source shown before, marked', 1500);
    const bk = (el: Element) => el.classList.contains('bk');
    expect(Array.from(shown.children).map(bk)).toEqual([true, true, false, false]);   // שם after a verse: the verse's
    expect(bk(other.firstElementChild!)).toBe(false);
    const later = span('[עפ"י א"ב יב]');
    shown.appendChild(later);
    await until(() => later.classList.contains('bk'), 'a source shown later, marked', 1500);
    shown.remove();
    other.remove();
  });

  it('the card: the source, each book\'s line and list, the footnote of a "*"; "כל הקיצורים" opens the line', async () => {
    bookWithList();
    const m = await app('#/saved');
    const Src = await import('../src/sources');
    await Src.loadSources();
    m.S.openSheet({ kind: 'src', text: '[א"ק א קפט, א"ב יב]', books: Src.booksIn('[א"ק א קפט, א"ב יב]', Src.sourceData()) });
    await until(() => $('.srcs li'), 'the card');
    expect(text('.sh-src')).toBe('[א"ק א קפט, א"ב יב]');
    expect($$('.srcs li .ab').map((b) => b.textContent)).toEqual(['א"ק', 'א"ב']);
    expect(text('.srcs li .bt')).toBe('(א־ד) אורות הקודש, כרך א, מקום, שנה.');
    expect(text('.srcs li .grp')).toBe('הראי"ה');
    expect(text('.sheet-src .sh-sec')).toBe('מקור מכתבי הראי"ה');
    expect(text('.star')).toBe('* ללא ציון שנת הוצאה.');
    const before = m.S.tabs.get().map((t) => t.key);
    click(button('כל הקיצורים ‹')!);
    expect(location.hash).toBe(m.R.entryHash('פתיחה/קיצורי-הראי״ה/#10'));
    // in a new tab (the user, 21/11/2026): the reading tab stays where it was
    const now = m.S.tabs.get();
    expect(now.length).toBe(before.length + 1);
    expect(before).not.toContain(m.S.activeTab.get());
    expect(m.S.currentTab()).toMatchObject({ hash: m.R.entryHash('פתיחה/קיצורי-הראי״ה/#10'), title: 'קיצורים' });
  });

  it('inside a note\'s card: a marked source opens its card in place; "שם" the book before; a plain one nothing', async () => {
    bookWithList();
    const m = await app('#/saved');
    const Src = await import('../src/sources');
    Src.startSources();
    await Src.loadSources();
    m.S.openSheet({ kind: 'note', num: '3',
      html: 'ראה <span class="src">[בראשית א ב]</span> ו<span class="src">[א"ק ב ג]</span> ו<span class="src">[שם ד]</span>' });
    await until(() => $$('.sh-text .src.bk').length === 2, 'the note\'s sources, marked');
    click($$('.sh-text .src').find((s) => !s.classList.contains('bk'))!);
    await tick(20);
    expect(m.S.sheet.get()!.kind).toBe('note');
    click($$('.sh-text .src.bk')[1]);
    await until(() => $('.srcs li'), 'the "שם" card');
    expect(text('.srcs li .ab')).toBe('שם');
    expect(text('.srcs li .bt')).toContain('המקור הקודם, א"ק: (א־ד) אורות הקודש');
    m.S.openSheet({ kind: 'note', num: '3', html: 'ראה <span class="src">[א"ק ב ג]</span>' });
    await until(() => $('.sh-text .src.bk'), 'the note\'s source, marked');
    click($('.sh-text .src.bk')!);
    await until(() => $('.srcs li'), 'the source\'s card');
    expect(m.S.sheet.get()!.kind).toBe('src');
    expect(text('.srcs li .ab')).toBe('א"ק');
  });

  // the user, 21/11/2026: "add the kind of source, ראיה, רציה, הרב הנזיר"
  it('the kind of source: whose writings; הרד"ך is הרב הנזיר; "הרצי"ה על" a book is his; several joined', async () => {
    const Sh = await import('../src/sheets');
    const b = (group: string, rz = false) => ({ abbr: 'x', vols: '', text: '', group, id: '', rz });
    expect(Sh.sourceKind([b('כתבי הראי"ה')])).toBe('מקור מכתבי הראי"ה');
    expect(Sh.sourceKind([b('כתבי הרד"ך')])).toBe('מקור מכתבי הרב הנזיר');
    expect(Sh.sourceKind([b('כתבי הראי"ה', true)])).toBe('מקור מכתבי הרצי"ה');
    expect(Sh.sourceKind([b('כתבי הראי"ה'), b('כתבי הראי"ה'), b('כתבי הרצי"ה'), b('כתבי הרד"ך')]))
      .toBe('מקור מכתבי הראי"ה, הרצי"ה והרב הנזיר');
    expect(Sh.sourceKind([])).toBe('מקור');
  });

  // the user, 21/11/2026: "show it also on hover": wide screens with a mouse, as a reference's card (peek.ts)
  it('on a wide screen, the mouse resting on a marked source opens its card; leaving it, the card goes', async () => {
    bookWithList();
    vi.stubGlobal('matchMedia', (q: string) => ({ matches: /min-width|hover: hover|pointer: fine/.test(q), media: q,
      addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {} }));
    const m = await app('#/saved', true);
    const Src = await import('../src/sources');
    await Src.loadSources();
    const P = await import('../src/peek');
    const s = span('[א"ק א קפט]');
    document.body.appendChild(s);
    P.hoverOn(s, () => ({ kind: 'src', text: s.textContent!, books: Src.booksOf(s), peek: true }));
    await until(() => $('.sheet-src .srcs li'), 'the card on hover', P.OPEN_MS + 1500);
    expect(m.S.isPeek(m.S.sheet.get())).toBe(true);
    s.remove();
  });
});
