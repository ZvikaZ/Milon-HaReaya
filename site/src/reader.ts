import { hoverMove } from './peek';
import { byId, byNum, chunkHtml, chunks, letterName, loadToc, placeName, sectionOf, totalEntries, type ChunkInfo } from './data';

// The continuous reader: the book's chunks (pre-rendered HTML from the parser) one after another in the page,
// loaded as the reader nears either end and dropped far from it, so a weak phone holds a few hundred entries at most.
// The window scrolls (not an inner box), so the mobile address bar and the bars' hiding behave natively.

const KEEP = 5;          // chunks kept in the page (more while they are small: see trim())
const AHEAD = 1600;      // px before an end at which the next chunk loads
// px under the fixed bars (header, and the tab strip on wide screens) where the "current" entry is read: the page's
// top padding, which the stylesheet keeps equal to the bars' height
function headOffset(): number {
  const m = document.querySelector('.main');
  return (m && parseFloat(getComputedStyle(m).paddingTop)) || 64;
}

// the id of the entry an element of the text is in
const articleOf = (el: Element) => {
  const a = el.closest<HTMLElement>('article.e');
  return a ? a.id : undefined;
};

// Marks the words of `root`'s text that `match` takes, each in <mark class="qm">: in its text nodes only, never
// across an element (a word Word printed in two runs, <b>ה</b>אידיאה, is matched per piece), never inside a note
// mark's number. Returns how many.
function textNodes(root: Element): Text[] {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const nodes: Text[] = [];
  for (let t = walker.nextNode(); t; t = walker.nextNode()) {
    const p = (t as Text).parentElement;
    if (p && !p.closest('sup, mark.qm, .stam.l')) nodes.push(t as Text);
  }
  return nodes;
}
// A letter's headword (אל"ף) opens with its Stam letter in a span of its own (webber.py stam_head): one word all the
// same. The letter before the text node `t`, '' elsewhere.
const stamEl = (t: Text) => {
  const p = t.previousSibling as Element | null;
  return p && p.nodeType === 1 && p.matches('.stam.l') ? p : null;
};
const stamBefore = (t: Text) => stamEl(t)?.textContent || '';
// What to mark, given a stretch's words (search.ts markerFor: per query word its strongest form there)
export type Marker = (words: string[]) => (word: string) => boolean;
export function markWith(root: Element, mk: Marker): number {
  const words: string[] = [];
  for (const t of textNodes(root)) for (const w of (stamBefore(t) + (t.data || '')).split(/\s+/)) if (w) words.push(w);
  return markIn(root, mk(words));
}
export function markIn(root: Element, match: (word: string) => boolean): number {
  const nodes = textNodes(root);
  let n = 0;
  for (const t of nodes) {
    const parts = (t.data || '').split(/(\s+)/);
    const letter = stamEl(t);
    const hit = (w: string, i: number) => i % 2 === 0 && !!w && match((i === 0 && letter?.textContent || '') + w);
    if (!parts.some(hit)) continue;
    const frag = document.createDocumentFragment();
    parts.forEach((w, i) => {
      if (hit(w, i)) {
        const m = document.createElement('mark');
        m.className = 'qm';
        if (i === 0 && letter) m.appendChild(letter);     // (the letter goes into the mark with its word)
        m.appendChild(document.createTextNode(w));
        frag.appendChild(m);
        n++;
      } else if (w) frag.appendChild(document.createTextNode(w));
    });
    t.parentNode!.replaceChild(frag, t);
  }
  return n;
}

export type PlaceInfo ={ id: string; n: number; hw: string | null; sec: string; letter: string | null; frac: number };
export type ReaderEvents = {
  place(p: PlaceInfo): void;
  ref(id: string, el: HTMLElement): void;
  refNewTab(id: string): void;          // Ctrl/⌘+click or the middle button on a reference
  note(html: string, num: string, el: HTMLElement, entry?: string): void;   // entry: the article's id, for a link
  // the mouse resting on a reference or a note mark (null: it left); wide screens open a card (peek.ts)
  hover(h: { kind: 'ref'; id: string; el: HTMLElement }
    | { kind: 'note'; html: string; num: string; el: HTMLElement; entry?: string }
    | { kind: 'src'; el: HTMLElement } | null): void;
  entry(id: string, hw: string | null, sec: string): void;
  source(text: string, el: HTMLElement): void;   // a source that names a book (sources.ts)
  tap(): void;
  scrollDir(down: boolean): void;
};

export class Reader {
  private list: HTMLDivElement;
  private top: HTMLDivElement;
  private bottom: HTMLDivElement;
  private io: IntersectionObserver;
  private lo = 0;
  private hi = -1;
  private gen = 0;
  private busy = { up: false, down: false };
  private lastY = 0;
  private ticking = false;
  private current = '';
  // what the reader is looking at: an element and its distance from the window's top. When the text's height
  // changes (the web font arriving after the first layout, a new text size in the settings), the text above moves
  // it; it is put back. Until Nov 2026 the first visit opened the dictionary with the end of the book's opening
  // above its title: the place was set in the fallback font, and Frank Ruhl Libre then made the chunk above taller.
  private pin: { el: Element; top: number } | null = null;
  private ro: ResizeObserver | null = null;

  constructor(private root: HTMLElement, private ev: ReaderEvents) {
    root.innerHTML = '';
    this.top = document.createElement('div');
    this.bottom = document.createElement('div');
    this.list = document.createElement('div');
    this.top.className = this.bottom.className = 'sentinel';
    root.append(this.top, this.list, this.bottom);
    this.io = new IntersectionObserver((es) => es.forEach((e) => {
      if (!e.isIntersecting) return;
      if (e.target === this.top) this.prev(); else this.next();
    }), { rootMargin: AHEAD + 'px 0px' });
    this.io.observe(this.top);
    this.io.observe(this.bottom);
    root.addEventListener('click', this.click);
    root.addEventListener('auxclick', this.aux);
    root.addEventListener('pointerover', this.hoverIn);
    root.addEventListener('pointerout', this.hoverOut);
    root.addEventListener('pointermove', this.hoverMove, { passive: true });
    window.addEventListener('scroll', this.scroll, { passive: true });
    window.addEventListener('online', this.online);
    if (typeof ResizeObserver !== 'undefined') {
      this.ro = new ResizeObserver(() => { if (this.pin) this.keepAnchor(this.pin); });
      this.ro.observe(this.list);
    }
  }

  // the first chunk could not load (offline): open it again when the connection is back
  private last: [number, string | undefined, number, boolean] | null = null;
  private again: (() => void) | null = null;
  private online = () => {
    const again = this.again;
    if (this.root.dataset.state === 'offline' && again) { this.again = null; again(); }
    else if (this.root.dataset.state === 'offline' && this.last) this.open(...this.last);
    else this.fill();
  };

  /** The data that says which chunk to open could not be fetched (an entry's id, F7's resolveId): the "no
   *  connection" state, and `again` when the connection is back. */
  offline(again: () => void) {
    this.gen++;
    this.last = null;
    this.again = again;
    this.root.dataset.state = 'offline';
  }

  destroy() {
    this.gen++;
    window.clearTimeout(this.retry);
    this.io.disconnect();
    if (this.ro) this.ro.disconnect();
    this.pin = null;
    this.root.removeEventListener('click', this.click);
    this.root.removeEventListener('auxclick', this.aux);
    this.root.removeEventListener('pointerover', this.hoverIn);
    this.root.removeEventListener('pointerout', this.hoverOut);
    this.root.removeEventListener('pointermove', this.hoverMove);
    window.removeEventListener('scroll', this.scroll);
    window.removeEventListener('online', this.online);
  }

  /** Show chunk n, at entry id (or at the chunk's start), `offset` px below the header. */
  async open(n: number, id?: string, offset = 0, flash = false) {
    this.last = [n, id, offset, flash];
    this.again = null;
    this.clearMarks();
    const gen = ++this.gen;
    // a load still on its way belongs to the old generation: it will be dropped, so it no longer blocks new ones
    this.busy.up = this.busy.down = false;
    window.clearTimeout(this.retry);
    await loadToc();
    const c = byNum.get(n) || chunks[0];
    if (!c) return;
    if (c.pos < this.lo || c.pos > this.hi) {
      let html: string;
      try { html = await chunkHtml(c.n); } catch {
        if (gen === this.gen) this.root.dataset.state = 'offline';
        return;
      }
      if (gen !== this.gen) return;
      delete this.root.dataset.state;
      this.list.innerHTML = '';
      this.list.append(this.render(c, html));
      this.lo = this.hi = c.pos;
      this.busy.up = this.busy.down = false;
    }
    const chunkEl = this.list.querySelector<HTMLElement>(`.chunk[data-n="${c.n}"]`);
    const el = (id && chunkEl && byId(chunkEl, id)) || chunkEl;
    if (el) {
      window.scrollTo(0, el.getBoundingClientRect().top + window.pageYOffset - headOffset() - 8 + offset);
      this.pin = { el, top: el.getBoundingClientRect().top };
      if (flash && id && el !== chunkEl) {
        el.classList.remove('flash');
        void el.offsetWidth;
        el.classList.add('flash');
      }
    }
    this.current = '';
    this.lastY = window.pageYOffset;
    this.fill();
    this.read();
  }

  private render(c: ChunkInfo, html: string): HTMLElement {
    const el = document.createElement('div');
    el.className = 'chunk';
    el.dataset.n = String(c.n);
    el.innerHTML = html;
    let i = c.e0;
    el.querySelectorAll<HTMLElement>('article.e').forEach((a) => { a.dataset.i = String(i++); });
    return el;
  }

  // load neighbours while an end is within reach (the observer only reports changes)
  private fill() {
    requestAnimationFrame(() => {
      if (this.top.getBoundingClientRect().bottom > -AHEAD) this.prev();
      if (this.bottom.getBoundingClientRect().top < window.innerHeight + AHEAD) this.next();
    });
  }

  private anchor(): { el: Element; top: number } | null {
    const el = (this.pin && this.pin.el.isConnected && this.pin.el) || this.atTop() || this.list.firstElementChild;
    return el ? { el, top: el.getBoundingClientRect().top } : null;
  }

  private keepAnchor(a: { el: Element; top: number } | null) {
    if (a && a.el.isConnected) {
      const dy = a.el.getBoundingClientRect().top - a.top;
      if (dy) window.scrollBy(0, dy);
      this.pin = a;                    // back where it was
    }
    this.lastY = window.pageYOffset;   // our own jump, not the reader's scrolling
  }

  private async prev() {
    if (this.busy.up || this.lo <= 0 || this.hi < this.lo) return;
    this.busy.up = true;
    const gen = this.gen;
    const c = chunks[this.lo - 1];
    try {
      const html = await chunkHtml(c.n);
      if (gen !== this.gen) return;
      const a = this.anchor();
      this.list.prepend(this.render(c, html));
      this.lo--;
      this.keepAnchor(a);
      this.trim();
    } catch { this.later(gen); return; } finally { if (gen === this.gen) this.busy.up = false; }
    this.fill();
  }

  // Past KEEP chunks, drop those out of reach: more than twice the loading margin beyond the screen. A chunk dropped
  // within reach would load again at once, and with small chunks (a letter of a few entries) both ends are within
  // reach: the reader loaded on top, dropped at the bottom, loaded the bottom again, dropped on top, without end.
  private trim() {
    const far = 2 * AHEAD;
    while (this.hi - this.lo + 1 > KEEP) {
      const last = this.list.lastElementChild!;
      if (last.getBoundingClientRect().top > window.innerHeight + far) { last.remove(); this.hi--; continue; }
      const first = this.list.firstElementChild!;
      if (first.getBoundingClientRect().bottom < -far) {
        const a = this.anchor();
        first.remove();
        this.lo++;
        this.keepAnchor(a);
        continue;
      }
      break;
    }
  }

  // a chunk that failed to load (no signal): try again in a while; the observer won't tell us, the sentinel is
  // still in view
  private retry = 0;
  private later(gen: number) {
    if (gen !== this.gen) return;
    window.clearTimeout(this.retry);
    this.retry = window.setTimeout(() => { if (gen === this.gen) this.fill(); }, 3000);
  }

  private async next() {
    if (this.busy.down || this.hi >= chunks.length - 1 || this.hi < this.lo) return;
    this.busy.down = true;
    const gen = this.gen;
    const c = chunks[this.hi + 1];
    try {
      const html = await chunkHtml(c.n);
      if (gen !== this.gen) return;
      this.list.append(this.render(c, html));
      this.hi++;
      this.trim();
    } catch { this.later(gen); return; } finally { if (gen === this.gen) this.busy.down = false; }
    this.fill();
  }

  // The entry at the top of the screen, or, where the book's headings fill the top, the first entry below them.
  // Until 17/11/2026 a section opened at its start had no entry at the top (its title and letter heading fill the
  // band looked at), so no place until the first scroll: the phone's letter rail and the place in the header were
  // missing (the user: "they don't always appear"). Something else under the probes (a sheet) is no place.
  private atTop(): HTMLElement | null {
    const x = Math.round(window.innerWidth / 2);
    const top = headOffset();
    let heading = false;
    for (const dy of [12, 48, 96, 160]) {
      const hit = document.elementFromPoint(x, top + dy);
      const a = hit && (hit.closest('article.e') as HTMLElement | null);
      if (a && this.list.contains(a)) return a;
      if (hit && this.list.contains(hit)) heading = true;
    }
    return heading ? this.firstEntryShown() : null;
  }

  // the first chunk that reaches below the bars
  private firstShown(): Element | null {
    const top = headOffset();
    for (const c of Array.from(this.list.children)) if (c.getBoundingClientRect().bottom > top) return c;
    return null;
  }

  // the first entry below the bars, however far down
  private firstEntryShown(): HTMLElement | null {
    const top = headOffset();
    const c = this.firstShown();
    if (!c) return null;
    for (const a of Array.from(c.querySelectorAll<HTMLElement>('article.e'))) if (a.getBoundingClientRect().bottom > top) return a;
    const next = c.nextElementSibling;
    return next ? next.querySelector<HTMLElement>('article.e') : null;
  }

  private read(a = this.atTop()) {
    if (!a || a.id === this.current) return;
    this.current = a.id;
    const chunkEl = a.closest<HTMLElement>('.chunk');
    const c = chunkEl && byNum.get(Number(chunkEl.dataset.n));
    if (!c) return;
    const hw = a.querySelector('.hw');
    this.ev.place({
      id: a.id, n: c.n, hw: hw ? hw.textContent!.trim() : null, sec: placeName(c.sec, c.n) || sectionOf(c).title,
      letter: letterName(c), frac: Number(a.dataset.i || 0) / totalEntries,
    });
  }

  private scroll = () => {
    if (this.ticking) return;
    this.ticking = true;
    requestAnimationFrame(() => {
      this.ticking = false;
      const y = window.pageYOffset;
      const dy = y - this.lastY;
      if (Math.abs(dy) > 6) { this.ev.scrollDir(dy > 0 && y > 80); this.lastY = y; }
      const a = this.atTop();
      // the reader scrolled: what is at the top now is the place to keep. Our own jumps (open, keepAnchor) leave
      // lastY where they land, so they don't move it: the pin stays exact (a chunk's start has no entry at the top)
      if (dy) {
        const el = a || this.firstShown();
        this.pin = el ? { el, top: el.getBoundingClientRect().top } : null;
      }
      this.read(a);
    });
  };

  private aux = (e: MouseEvent) => {
    if (e.button !== 1) return;
    const x = (e.target as HTMLElement).closest<HTMLElement>('a.x');
    if (x && x.dataset.to) { e.preventDefault(); this.ev.refNewTab(x.dataset.to); }
  };

  // a note mark's text: its chunk's <template id="fn-N">
  private noteOf(fn: HTMLElement | null): string | null {
    if (!fn || !fn.dataset.fn) return null;
    const chunkEl = fn.closest('.chunk');
    const tpl = chunkEl && chunkEl.querySelector<HTMLTemplateElement>(`template[id="fn-${fn.dataset.fn}"]`);
    return tpl ? tpl.innerHTML : null;
  }

  // the mouse (not a finger or a pen) on a reference or a note mark, and off it: hover previews (peek.ts)
  private hoverIn = (e: PointerEvent) => {
    if (e.pointerType !== 'mouse') return;
    const t = e.target as HTMLElement;
    const x = t.closest<HTMLElement>('a.x');
    if (x && x.dataset.to) { this.ev.hover({ kind: 'ref', id: x.dataset.to, el: x }); return; }
    const fn = t.closest<HTMLElement>('sup.fn, sup.fnr');
    const html = this.noteOf(fn);
    if (fn && html !== null) { this.ev.hover({ kind: 'note', html, num: fn.textContent || '', el: fn, entry: articleOf(fn) }); return; }
    // a source that names a book (sources.ts; the user, 21/11/2026: "show it also on hover")
    const src = t.closest<HTMLElement>('span.src.bk');
    if (src) this.ev.hover({ kind: 'src', el: src });
  };

  /** A link to a note (#/e/<id>?n=3): the note numbered `num` in entry `id`, when the entry is in the page, opens
   *  as if its mark were tapped. The entry's own mark first (sup.fn), else a mention of the note (sup.fnr). */
  openNote(id: string, num: string, mk?: Marker): boolean {
    const art = document.getElementById(id);
    if (!art || !this.list.contains(art)) return false;
    const marks = Array.from(art.querySelectorAll<HTMLElement>('sup.fn, sup.fnr'))
      .filter((s) => (s.textContent || '').trim() === num);
    const fn = marks.find((s) => s.classList.contains('fn')) || marks[0] || null;
    let html = this.noteOf(fn);
    if (!fn || html === null) return false;
    // opened from a search result: the note's words marked, in a copy (the template is never touched, so a later
    // tap shows the note clean; the card's own DOM belongs to Preact)
    if (mk) {
      const div = document.createElement('div');
      div.innerHTML = html;
      markWith(div, mk);
      html = div.innerHTML;
    }
    this.ev.note(html, num, fn, id);
    return true;
  }

  /** Opened from a search result (F8, docs/plan-result-text.md 7): the words of entry `id` that count for the query
   *  marked, and, when the first one is below the screen, the view moved so it stands a third down. The reader's
   *  pin is then that mark, so the view holds it while neighbouring chunks or the font arrive. */
  markWords(id: string, mk: Marker): number {
    const art = document.getElementById(id);
    if (!art || !this.list.contains(art)) return 0;
    const n = markWith(art, mk);
    const first = art.querySelector('mark.qm');
    if (first) {
      const r = first.getBoundingClientRect();
      if (r.bottom > window.innerHeight - 8) {
        window.scrollTo(0, r.top + window.pageYOffset - Math.max(headOffset() + 8, window.innerHeight / 3));
      }
      this.pin = { el: first, top: first.getBoundingClientRect().top };
      this.lastY = window.pageYOffset;
    }
    return n;
  }

  // the marks of an earlier search go when the reader opens anything (unwrapped, the text nodes joined again)
  private clearMarks() {
    this.list.querySelectorAll('mark.qm').forEach((m) => {
      const p = m.parentNode!;
      while (m.firstChild) p.insertBefore(m.firstChild, m);
      p.removeChild(m);
      p.normalize();
    });
  }
  private hoverMove = (e: PointerEvent) => { if (e.pointerType === 'mouse') hoverMove(); };
  private hoverOut = (e: PointerEvent) => {
    if (e.pointerType !== 'mouse') return;
    const from = (e.target as HTMLElement).closest('a.x, sup.fn, sup.fnr, span.src.bk');
    if (!from) return;
    const to = e.relatedTarget as Node | null;
    if (to && from.contains(to)) return;          // still on it (onto a child)
    this.ev.hover(null);
  };

  private click = (e: MouseEvent) => {
    const t = e.target as HTMLElement;
    const x = t.closest<HTMLElement>('a.x');
    if (x && x.dataset.to) {
      e.preventDefault();
      if (e.ctrlKey || e.metaKey) this.ev.refNewTab(x.dataset.to); else this.ev.ref(x.dataset.to, x);
      return;
    }
    const fn = t.closest<HTMLElement>('sup.fn, sup.fnr');
    const html = this.noteOf(fn);
    if (fn && html !== null) { this.ev.note(html, fn.textContent || '', fn, articleOf(fn)); return; }
    const src = t.closest<HTMLElement>('span.src.bk');   // a source that names a book (sources.ts, S1)
    if (src) { this.ev.source(src.textContent || '', src); return; }
    const hw = t.closest<HTMLElement>('.hw');
    const art = t.closest<HTMLElement>('article.e');
    if (hw && art) {
      const c = byNum.get(Number(art.closest<HTMLElement>('.chunk')!.dataset.n));
      this.ev.entry(art.id, hw.textContent!.trim(), c ? placeName(c.sec, c.n) : '');
      return;
    }
    const sel = window.getSelection();
    if (!sel || sel.isCollapsed) this.ev.tap();
  };
}
