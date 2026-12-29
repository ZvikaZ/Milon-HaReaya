// Layer 2: the continuous reader's logic (reader.ts): chunks loaded and dropped as the reader scrolls, the place
// kept, loads that arrive late or fail. happy-dom has no layout, so this file gives the page a simple one: every
// entry is AH px tall, chunks stack in page order, the window scrolls over them; the IntersectionObserver is a
// fake that reports what that layout puts within its margin when the test scrolls. Timers are fake.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { net } from './setup';

let AH = 300;            // an entry's height
const VIEW = 700;        // the window's height
const HEAD = 64;         // the bars (reader.ts reads the .main padding; with no .main, 64)
const AHEAD = 1600;      // reader.ts's loading margin
let Y = 0;               // the window's scroll position

type R = import('../src/reader').Reader;
let readers: R[] = [];

function chunkEls(root: Element) { return Array.from(root.querySelectorAll<HTMLElement>('.chunk')); }
function inReader(el: Element) { return el.isConnected && !!el.closest('.reader-root'); }
function height(el: Element): number {
  if (el.classList.contains('chunk')) return el.querySelectorAll('article.e').length * AH;
  if (el.matches('article.e')) return AH;
  return 1;
}
// the page: the top sentinel (1px), the chunks, the bottom sentinel
function absTop(el: Element): number {
  const root = el.closest('.reader-root')!;
  if (el === root.children[0]) return 0;
  let y = 1;
  if (el === root.children[2]) { for (const c of chunkEls(root)) y += height(c); return y; }
  const chunk = el.classList.contains('chunk') ? el : el.closest('.chunk');
  if (!chunk) return 0;
  for (const c of chunkEls(root)) { if (c === chunk) break; y += height(c); }
  if (el === chunk) return y;
  const arts = Array.from(chunk.querySelectorAll('article.e'));
  return y + Math.max(0, arts.indexOf(el.closest('article.e')!)) * AH;
}
function rect(el: Element) {
  const top = inReader(el) ? absTop(el) - Y : 0;
  const h = inReader(el) ? height(el) : 0;
  return { top, bottom: top + h, left: 0, right: 360, width: 360, height: h, x: 0, y: top, toJSON() { return this; } } as DOMRect;
}
const theRoot = () => document.querySelector('.reader-root');
function docHeight() { const r = theRoot(); return r ? absTop(r.children[2]) + 1 : 0; }
function clampY() { Y = Math.max(0, Math.min(Y, docHeight() - VIEW)); }

class FakeIO {
  static all: FakeIO[] = [];
  targets: Element[] = [];
  margin: number;
  constructor(private cb: IntersectionObserverCallback, opts?: IntersectionObserverInit) {
    this.margin = parseFloat(String((opts && opts.rootMargin) || '0'));
    FakeIO.all.push(this);
  }
  observe(t: Element) { this.targets.push(t); }
  unobserve() {}
  disconnect() { this.targets = []; FakeIO.all = FakeIO.all.filter((o) => o !== this); }
  takeRecords() { return []; }
  check() {
    const es = this.targets.filter(inReader).map((t) => {
      const r = rect(t);
      return { target: t, isIntersecting: r.bottom >= -this.margin && r.top <= VIEW + this.margin } as unknown as IntersectionObserverEntry;
    });
    if (es.length) this.cb(es, this as unknown as IntersectionObserver);
  }
}

const events = () => ({
  place: vi.fn(), ref: vi.fn(), refNewTab: vi.fn(), note: vi.fn(), hover: vi.fn(), entry: vi.fn(), tap: vi.fn(),
  scrollDir: vi.fn(),
});

async function settle(n = 40) { for (let i = 0; i < n; i++) await vi.advanceTimersByTimeAsync(2); }
async function held(n: number) {
  for (let i = 0; i < 200 && net.held.length < n; i++) await vi.advanceTimersByTimeAsync(1);
  return net.held.slice();
}

async function mount() {
  document.body.innerHTML = '<div class="reader-root"></div>';
  const root = document.querySelector<HTMLElement>('.reader-root')!;
  const D = await import('../src/data');
  const { Reader } = await import('../src/reader');
  const ev = events();
  const R = new Reader(root, ev);
  readers.push(R);
  await D.loadToc();
  await D.loadIndex();
  return { R, D, root, ev };
}
// the reader scrolls by dy (the page stops at its ends); the observer reports; loads settle. Returns the reader's
// move (not the reader.ts's own corrections while chunks come and go).
async function scrollBy(dy: number) {
  const y0 = Y;
  Y += dy;
  clampY();
  const moved = Y - y0;
  window.dispatchEvent(new Event('scroll'));
  FakeIO.all.forEach((o) => o.check());
  await settle();
  return moved;
}
function topArticle(): HTMLElement | null {
  const hit = document.elementFromPoint(180, HEAD + 12);
  return hit ? (hit.closest('article.e') as HTMLElement | null) : null;
}
const nums = (root: Element) => chunkEls(root).map((c) => Number(c.dataset.n));

// what reader.ts promises about the chunks in the page: in book order, one after another, and past KEEP (5) only
// while the outer ones are within twice the loading margin of the screen
function checkChunks(D: typeof import('../src/data'), root: Element) {
  const els = chunkEls(root);
  const pos = els.map((c) => D.byNum.get(Number(c.dataset.n))!.pos);
  pos.forEach((p, i) => { if (i) expect(p, 'chunks in order').toBe(pos[i - 1] + 1); });
  if (els.length > 5) {
    expect(rect(els[0]).bottom, 'a 6th chunk only while the first is within reach').toBeGreaterThanOrEqual(-2 * AHEAD);
    expect(rect(els[els.length - 1]).top, 'a 6th chunk only while the last is within reach').toBeLessThanOrEqual(VIEW + 2 * AHEAD);
  }
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'setInterval', 'clearInterval'] });
  Y = 0;
  AH = 300;
  readers = [];
  FakeIO.all = [];
  vi.stubGlobal('IntersectionObserver', FakeIO);
  vi.stubGlobal('requestAnimationFrame', (cb: FrameRequestCallback) => setTimeout(() => cb(0), 0));
  Object.defineProperty(window, 'innerHeight', { value: VIEW, configurable: true });
  Object.defineProperty(window, 'pageYOffset', { get: () => Y, configurable: true });
  Object.defineProperty(window, 'scrollY', { get: () => Y, configurable: true });
  window.scrollTo = ((x: number | ScrollToOptions, y?: number) => {
    Y = typeof x === 'number' ? (y as number) : (x.top || 0);
    clampY();
  }) as typeof window.scrollTo;
  window.scrollBy = ((x: number | ScrollToOptions, y?: number) => {
    Y += typeof x === 'number' ? (y as number) : (x.top || 0);
  }) as typeof window.scrollBy;
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) { return rect(this); });
  document.elementFromPoint = (_x: number, y: number) => {
    const abs = y + Y;
    for (const a of Array.from(document.querySelectorAll('.reader-root article.e'))) {
      const t = absTop(a);
      if (abs >= t && abs < t + AH) return a;
    }
    return null;
  };
});
afterEach(() => {
  readers.forEach((r) => r.destroy());
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe('the reader', () => {
  it('opens at an entry, just under the bars', async () => {
    const { R, D, root } = await mount();
    const rows = await D.loadIndex();
    const row = rows[Math.floor(rows.length / 2)];
    await R.open(row[2], row[0]);
    await settle();
    const el = root.querySelector('[id="' + CSS.escape(row[0]) + '"]')!;
    expect(rect(el).top).toBe(HEAD + 8);
  });

  // the user, 17/11/2026: the phone's letter rail (and the place in the header) missing until the first scroll
  it('a section opened at its start reports a place at once, though its headings fill the top of the screen', async () => {
    const { R, D, root, ev } = await mount();
    document.elementFromPoint = () => root.querySelector('.chunk');    // a title, not an entry, under every probe
    await R.open(D.chunks[0].n);
    await settle();
    expect(ev.place).toHaveBeenCalled();
    const first = root.querySelector<HTMLElement>('.chunk article.e')!;
    const last = ev.place.mock.calls[ev.place.mock.calls.length - 1][0];
    expect(last.id).toBe(first.id);
    expect(last.n).toBe(D.chunks[0].n);
  });

  it('scrolling down the whole book: chunks in order, few in the page, the entry at the top never jumps', async () => {
    const { R, D, root } = await mount();
    await R.open(D.chunks[0].n);
    await settle();
    const seen = new Set<number>();
    const lastN = D.chunks[D.chunks.length - 1].n;
    for (let step = 0; ; step++) {
      expect(step, 'reached the end').toBeLessThan(2000);
      const a = topArticle();
      const before = a ? rect(a).top : 0;
      const moved = await scrollBy(450);
      if (a && a.isConnected) expect(rect(a).top, a.id).toBeCloseTo(before - moved, 0);
      checkChunks(D, root);
      nums(root).forEach((n) => seen.add(n));
      if (!moved && nums(root).slice(-1)[0] === lastN) break;
    }
    expect(seen.size).toBe(D.chunks.length);
  });

  it('scrolling up from the end: the chunks above load again, the entry at the top never jumps', async () => {
    const { R, D, root } = await mount();
    await R.open(D.chunks[D.chunks.length - 1].n);
    await settle();
    await scrollBy(100000);
    for (let step = 0; ; step++) {
      expect(step, 'reached the start').toBeLessThan(2000);
      const a = topArticle();
      const before = a ? rect(a).top : 0;
      const moved = await scrollBy(-450);
      if (a && a.isConnected) expect(rect(a).top, a.id).toBeCloseTo(before - moved, 0);
      checkChunks(D, root);
      if (!moved && nums(root)[0] === D.chunks[0].n) break;
    }
  });

  it('a short book, every chunk within reach: all are shown, and the reader comes to rest', async () => {
    AH = 20;   // the whole spec book in a couple of screens
    const { R, D, root } = await mount();
    await R.open(D.chunks[3].n);
    await settle(100);
    expect(nums(root)).toEqual(D.chunks.map((c) => c.n));
    const els = chunkEls(root);
    await scrollBy(30);
    await settle(100);
    expect(chunkEls(root)).toEqual(els);   // the same elements: nothing dropped and loaded again
  });

  it('a jump while a chunk is loading: the late chunk is dropped, and loading goes on', async () => {
    const { R, D, root } = await mount();
    await R.open(D.chunks[0].n);
    await settle();
    net.hold = true;
    await scrollBy(100000);                   // the end of chunk 0: the next one is asked for, and held
    const target = D.chunks[D.chunks.length - 1];
    const jump = R.open(target.n);
    const [late, mine] = await held(2);
    expect(late.rel).toBe(D.chunks[1].file);
    expect(mine.rel).toBe(target.file);
    net.hold = false;
    mine.release();
    await jump;
    await settle();
    late.release();
    await settle();
    expect(nums(root)).toContain(target.n);
    expect(nums(root)).not.toContain(D.chunks[1].n);
    checkChunks(D, root);
    const before = nums(root).length;
    await scrollBy(-100000);                  // the chunks above still come
    await scrollBy(-1);
    expect(nums(root).length).toBeGreaterThan(before);
    checkChunks(D, root);
  });

  it('a jump inside the loaded chunks scrolls there without rendering again', async () => {
    const { R, D, root } = await mount();
    await R.open(D.chunks[0].n);
    await settle();
    await scrollBy(100000);                   // near the end of chunk 0: chunk 1 comes
    const second = root.querySelector<HTMLElement>('.chunk[data-n="' + D.chunks[1].n + '"]');
    expect(second).not.toBeNull();
    const id = second!.querySelector('article.e')!.id;
    await R.open(D.chunks[1].n, id);
    await settle();
    expect(root.querySelector('.chunk[data-n="' + D.chunks[1].n + '"]')).toBe(second);
    expect(rect(root.querySelector('[id="' + CSS.escape(id) + '"]')!).top).toBe(HEAD + 8);
  });

  it('offline: the first chunk shows the offline state and opens when the connection is back', async () => {
    const { R, D, root } = await mount();
    net.fail = (rel) => rel.startsWith('chunks/');
    await R.open(D.chunks[2].n);
    await settle();
    expect(root.dataset.state).toBe('offline');
    net.fail = null;
    window.dispatchEvent(new Event('online'));
    await settle();
    expect(root.dataset.state).toBeUndefined();
    expect(nums(root)).toContain(D.chunks[2].n);
  });

  it('a chunk that failed to load is tried again after a pause', async () => {
    const { R, D, root } = await mount();
    await R.open(D.chunks[0].n);
    await settle();
    expect(nums(root)).toEqual([D.chunks[0].n]);
    net.fail = (rel) => rel.startsWith('chunks/');
    await scrollBy(100000);
    expect(nums(root)).toEqual([D.chunks[0].n]);
    net.fail = null;
    await vi.advanceTimersByTimeAsync(3100);
    await settle();
    expect(nums(root).length).toBeGreaterThan(1);
  });

  it('reports the place: the entry at the top, its chunk, section, letter and share of the book', async () => {
    const { R, D, ev } = await mount();
    const rows = await D.loadIndex();
    const i = Math.floor(rows.length / 3);
    await R.open(rows[i][2], rows[i][0]);
    await settle();
    const p = ev.place.mock.calls.at(-1)![0];
    const c = D.byNum.get(rows[i][2])!;
    expect(p.id).toBe(rows[i][0]);
    expect(p.n).toBe(c.n);
    expect(p.letter).toBe(c.letter);
    expect(p.sec).toBe(D.sections[c.sec].short || D.sections[c.sec].title);
    expect(p.frac).toBeCloseTo(i / D.totalEntries, 5);
  });

  it('nothing of the book under the bars: no place reported, no error', async () => {
    const { R, D, ev } = await mount();
    await R.open(D.chunks[0].n);
    await settle();
    const n = ev.place.mock.calls.length;
    document.elementFromPoint = () => document.body;
    await scrollBy(300);
    expect(ev.place.mock.calls.length).toBe(n);
  });

  it('tells the bars to hide when scrolling down and to come back when scrolling up', async () => {
    const { R, D, ev } = await mount();
    await R.open(D.chunks[0].n);
    await settle();
    await scrollBy(400);
    expect(ev.scrollDir.mock.calls.at(-1)![0]).toBe(true);
    await scrollBy(-200);
    expect(ev.scrollDir.mock.calls.at(-1)![0]).toBe(false);
  });

  it('a reference opens its preview; Ctrl+click and the middle button open it in a new tab', async () => {
    const { R, D, root, ev } = await mount();
    for (const c of D.chunks) { await R.open(c.n); await settle(); if (root.querySelector('a.x[data-to]')) break; }
    const a = root.querySelector<HTMLElement>('a.x[data-to]')!;
    expect(a).not.toBeNull();
    a.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
    expect(ev.ref).toHaveBeenCalledWith(a.dataset.to, a);
    a.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true, ctrlKey: true }));
    a.dispatchEvent(new MouseEvent('auxclick', { bubbles: true, cancelable: true, button: 1 }));
    expect(ev.refNewTab).toHaveBeenCalledTimes(2);
    expect(ev.refNewTab).toHaveBeenCalledWith(a.dataset.to);
  });

  it('a footnote mark opens its note, a headword its menu', async () => {
    const { R, D, root, ev } = await mount();
    for (const c of D.chunks) { await R.open(c.n); await settle(); if (root.querySelector('sup.fn[data-fn]')) break; }
    const sup = root.querySelector<HTMLElement>('sup.fn[data-fn]')!;
    expect(sup).not.toBeNull();
    sup.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    expect(ev.note).toHaveBeenCalled();
    expect(ev.note.mock.calls[0][0].length).toBeGreaterThan(0);
    const hw = root.querySelector<HTMLElement>('article.e .hw')!;
    hw.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    expect(ev.entry).toHaveBeenCalledWith(hw.closest('article')!.id, hw.textContent!.trim(), expect.any(String));
  });

  // the user, 17/11/2026: "a link to a footnote, not only to an entry"
  it('a link to a note opens the note of that number in that entry, and says when it can\'t', async () => {
    const { R, D, root, ev } = await mount();
    for (const c of D.chunks) { await R.open(c.n); await settle(); if (root.querySelector('article.e sup.fn[data-fn]')) break; }
    const sup = root.querySelector<HTMLElement>('article.e sup.fn[data-fn]')!;
    const art = sup.closest<HTMLElement>('article.e')!;
    const num = sup.textContent!.trim();
    const tpl = sup.closest('.chunk')!.querySelector<HTMLTemplateElement>(`template[id="fn-${sup.dataset.fn}"]`)!;
    expect(R.openNote(art.id, num)).toBe(true);
    expect(ev.note).toHaveBeenLastCalledWith(tpl.innerHTML, num, sup, art.id);
    // the click on a mark tells its entry too (the card's link needs it)
    ev.note.mockClear();
    sup.dispatchEvent(new MouseEvent('click', { bubbles: true }));
    expect(ev.note).toHaveBeenLastCalledWith(tpl.innerHTML, sup.textContent, sup, art.id);
    // no such number in the entry, or the entry not in the page: nothing opens
    ev.note.mockClear();
    expect(R.openNote(art.id, '999')).toBe(false);
    expect(R.openNote('אין/כזה', num)).toBe(false);
    expect(ev.note).not.toHaveBeenCalled();
  });

  // F8 (docs/plan-result-text.md 7): an entry opened from a search result has the query's words marked
  it('marks the words found in an entry, in its text only; the next open() takes them away and leaves the text as it was', async () => {
    const { R, D, root } = await mount();
    const rows = await D.loadIndex();
    let art: HTMLElement | null = null, word = '';
    for (const row of rows.slice(20)) {
      await R.open(row[2], row[0]);
      await settle();
      art = root.querySelector<HTMLElement>('[id="' + CSS.escape(row[0]) + '"]');
      const w = art && (art.textContent || '').split(/\s+/).find((x) => /^[א-ת]{4,}$/.test(x));
      if (w && art!.querySelector('sup')) { word = w; break; }
    }
    expect(word).not.toBe('');
    const before = art!.innerHTML;
    const textNodes = () => { let n = 0; const tw = document.createTreeWalker(art!, NodeFilter.SHOW_TEXT); while (tw.nextNode()) n++; return n; };
    const nodes0 = textNodes();
    const match = (w: string) => w === word || /^\d+$/.test(w);    // a note mark's number must never be marked
    const n = R.markWords(art!.id, () => match);
    expect(n).toBeGreaterThan(0);
    const marks = Array.from(art!.querySelectorAll('mark.qm'));
    expect(marks.length).toBe(n);
    expect(marks.every((m) => !m.closest('sup'))).toBe(true);
    expect(marks.some((m) => m.textContent === word)).toBe(true);
    expect(art!.textContent).toBe(new DOMParser().parseFromString('<div>' + before + '</div>', 'text/html').body.textContent);
    // reopening (any open: another entry, the same one) unwraps them, the text nodes joined again
    const row = rows.find((r) => r[0] === art!.id)!;
    await R.open(row[2], row[0]);
    await settle();
    expect(art!.querySelector('mark.qm')).toBeNull();
    expect(art!.innerHTML).toBe(before);
    expect(textNodes()).toBe(nodes0);
  });

  it('a letter\'s headword is one word though its Stam letter has a span of its own; unwrapped, it is as it was', async () => {
    const { markWith } = await import('../src/reader');
    const root = document.createElement('div');
    root.innerHTML = '<p><b class="hw">"<span class="stam l">נ</span>ו"ן" </b>- (<span class="stam">ן</span>) ו"ן</p>';
    let asked: string[] = [];
    const n = markWith(root, (ws) => { asked = ws; return (w) => w.replace(/"/g, '') === 'נון'; });
    expect(asked).toContain('נו"ן"');
    expect(n).toBe(1);
    expect(root.querySelector('mark.qm')!.innerHTML).toBe('<span class="stam l">נ</span>ו"ן"');
    expect(root.textContent).toBe('"נו"ן" - (ן) ו"ן');
  });

  it('a first mark below the screen is brought a third down, and the view holds it', async () => {
    const { R, D, root } = await mount();
    const rows = await D.loadIndex();
    const row = rows[Math.floor(rows.length / 2)];
    await R.open(row[2], row[0]);
    await settle();
    const art = root.querySelector<HTMLElement>('[id="' + CSS.escape(row[0]) + '"]')!;
    const word = (art.textContent || '').split(/\s+/).find((x) => /^[א-ת]{3,}$/.test(x))!;
    // in this layout a mark is at its entry's top: put it 2000 px into the entry
    const spy = Element.prototype.getBoundingClientRect as unknown as { mockImplementation(f: (this: Element) => DOMRect): void };
    spy.mockImplementation(function (this: Element) {
      if (this.matches('mark.qm')) {
        const a = rect(this.closest('article.e')!);
        return { ...a, top: a.top + 2000, bottom: a.top + 2020, height: 20 } as DOMRect;
      }
      return rect(this);
    });
    R.markWords(art.id, () => (w) => w === word);
    const first = art.querySelector('mark.qm')!;
    expect(first.getBoundingClientRect().top).toBeCloseTo(VIEW / 3, 0);
  });

  it('a note opened from a result: its words marked in the card, the note itself untouched', async () => {
    const { R, D, root, ev } = await mount();
    for (const c of D.chunks) { await R.open(c.n); await settle(); if (root.querySelector('article.e sup.fn[data-fn]')) break; }
    const sup = root.querySelector<HTMLElement>('article.e sup.fn[data-fn]')!;
    const art = sup.closest<HTMLElement>('article.e')!;
    const tpl = sup.closest('.chunk')!.querySelector<HTMLTemplateElement>(`template[id="fn-${sup.dataset.fn}"]`)!;
    const clean = tpl.innerHTML;
    const word = (tpl.content.textContent || '').split(/\s+/).find((x) => /^[א-ת]{3,}$/.test(x))!;
    // the marker is asked with the note's own words
    let asked: string[] = [];
    expect(R.openNote(art.id, sup.textContent!.trim(), (ws) => { asked = ws; return (w) => w === word; })).toBe(true);
    expect(asked).toContain(word);
    const html: string = ev.note.mock.calls[ev.note.mock.calls.length - 1][0];
    expect(html).toContain('<mark class="qm">' + word + '</mark>');
    expect(tpl.innerHTML).toBe(clean);
  });

  // the user, 17/11/2026: "when hovering over a note or a reference, can it open the popup window?"
  it('the mouse on a reference or a note mark says so, and when it leaves; a finger or a pen doesn\'t', async () => {
    const { R, D, root, ev } = await mount();
    for (const c of D.chunks) {
      await R.open(c.n); await settle();
      if (root.querySelector('a.x[data-to]') && root.querySelector('sup.fn[data-fn]')) break;
    }
    const a = root.querySelector<HTMLElement>('a.x[data-to]')!;
    const sup = root.querySelector<HTMLElement>('sup.fn[data-fn]')!;
    expect(a && sup, 'a chunk with a reference and a note').toBeTruthy();
    const ptr = (type: string, el: Element, pointerType: string, relatedTarget: Element | null = null) =>
      el.dispatchEvent(new PointerEvent(type, { bubbles: true, pointerType, relatedTarget }));
    const p = a.closest('p')!;

    ptr('pointerover', a, 'mouse');
    expect(ev.hover).toHaveBeenLastCalledWith({ kind: 'ref', id: a.dataset.to, el: a });
    ptr('pointerout', a, 'mouse', p);
    expect(ev.hover).toHaveBeenLastCalledWith(null);

    ptr('pointerover', sup, 'mouse');
    const last = ev.hover.mock.calls.at(-1)![0];
    expect(last).toMatchObject({ kind: 'note', num: sup.textContent, el: sup });
    const tpl = sup.closest('.chunk')!.querySelector<HTMLTemplateElement>(`template[id="fn-${sup.dataset.fn}"]`)!;
    expect(last.html).toBe(tpl.innerHTML);
    // moving onto a child of the mark is still on it
    const inner = document.createElement('b');
    sup.appendChild(inner);
    const calls = ev.hover.mock.calls.length;
    ptr('pointerout', sup, 'mouse', inner);
    expect(ev.hover.mock.calls.length).toBe(calls);
    ptr('pointerout', sup, 'mouse', p);
    expect(ev.hover).toHaveBeenLastCalledWith(null);

    // plain text: nothing; a finger or a pen: nothing (a tap opens the card)
    const n = ev.hover.mock.calls.length;
    ptr('pointerover', p, 'mouse');
    ptr('pointerover', a, 'touch');
    ptr('pointerout', a, 'touch', p);
    ptr('pointerover', a, 'pen');
    expect(ev.hover.mock.calls.length).toBe(n);
  });
});
