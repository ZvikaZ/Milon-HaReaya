// A source's books, from the book's own abbreviation lists (S1, docs/plan-source-abbreviations.md; webber's
// index/sources.json, parser/src/websources.py). A source that names a book ("[עפ"י א"ק ג רמה]") is marked `bk`
// and a tap on it opens a card naming each book it cites; one that names none ("[שם קעב]") stays plain text.
import { dataFetch } from './data';

export type SourceRow = [string, string, string, string, string];   // abbr, volumes, text, group, entry id
export type SourceData = { rows: SourceRow[]; aliases: Record<string, string>; star: string | null };
// rz: cited after "רצי"ה" (his words on the book); same: "שם", the book of the source before
export type Book = { abbr: string; vols: string; text: string; group: string; id: string; rz: boolean; same?: boolean };

const q = (s: string) => s.replace(/״/g, '"').replace(/׳/g, "'");
// a word right after these is a number, not a book ("השמטות מפנקס מ"א", "הערה א'")
const NUMBERING = new Set(['פנקס', 'סימן', 'הערה', 'פרק', 'אות', "עמ'"]);
// before a book: the רצי"ה's words on it
const RZ = new Set(['רצי"ה', 'הרצי"ה']);
const PREFIXES = ['וב', 'ו', 'ב'];
const SAME = new Set(['שם', 'ושם']);   // not "בשם": "in the name of"

type Index = { keys: Map<string, SourceRow>; data: SourceData };
const indexes = new WeakMap<SourceData, Index>();
function indexOf(d: SourceData): Index {
  let ix = indexes.get(d);
  if (!ix) {
    const keys = new Map<string, SourceRow>();
    for (const r of d.rows) keys.set(q(r[0]), r);
    for (const [a, to] of Object.entries(d.aliases)) {
      const r = keys.get(q(to));
      if (r && !keys.has(q(a))) keys.set(q(a), r);
    }
    ix = { keys, data: d };
    indexes.set(d, ix);
  }
  return ix;
}

const bare = (w: string) => {
  for (const p of ['מ', 'ו', 'ב', 'ה', 'ל']) if (w.startsWith(p) && NUMBERING.has(w.slice(p.length))) return w.slice(p.length);
  return w;
};

// The books a source's text cites, in order, each once (once more if also cited after "רצי"ה"). At each word, the
// longest abbreviation there (two words: "שי' ת"ת", "מא"ה ב"), the word as written first, then without a ו, ב or
// וב before it ("ובע"ר"; "ב"ר" stays itself). "שם" ("ושם", "שם שם") is the book of the source before (`prev`, its
// books: the last one), marked `same` (the user, 21/11/2026: "שם XX means the same book referenced in previous
// citation, but page XX"); without a book before (a Bible verse, none) it names none.
export function booksIn(text: string, d: SourceData | null, prev: Book[] = []): Book[] {
  if (!d) return [];
  const { keys } = indexOf(d);
  const words = q(text).split(/[\s,()[\]<>.;:]+/).filter(Boolean);
  const out: Book[] = [];
  const seen = new Set<string>();
  const find = (w: string, next?: string): [SourceRow, number] | null => {
    const forms = [w, ...PREFIXES.filter((p) => w.startsWith(p) && w.length > p.length + 1).map((p) => w.slice(p.length))];
    for (const f of forms) {
      if (next !== undefined) { const r = keys.get(f + ' ' + next); if (r) return [r, 2]; }
      const r = keys.get(f);
      if (r) return [r, 1];
    }
    return null;
  };
  for (let i = 0; i < words.length; i++) {
    if (i > 0 && NUMBERING.has(bare(words[i - 1]))) continue;
    if (SAME.has(words[i])) {
      const b = prev[prev.length - 1];
      if (b && !seen.has(b.abbr + '|same')) {
        seen.add(b.abbr + '|same');
        out.push({ ...b, same: true });
      }
      continue;
    }
    const m = find(words[i], words[i + 1]);
    if (!m) continue;
    const [r, n] = m;
    const rz = i > 0 && RZ.has(words[i - 1]);
    const key = r[0] + (rz ? '|rz' : '');
    if (!seen.has(key)) {
      seen.add(key);
      out.push({ abbr: r[0], vols: r[1], text: r[2], group: r[3], id: r[4], rz });
    }
    i += n - 1;
  }
  return out;
}

// ---- the list, and the marks on the page ----
let data: SourceData | null = null;
let loading: Promise<SourceData | null> | null = null;
export const sourceData = () => data;

export function loadSources(): Promise<SourceData | null> {
  if (!loading) {
    loading = dataFetch('index/sources.json')
      .then((r) => (r.ok ? r.json() : null))
      .then((d: SourceData | null) => { data = d && Array.isArray(d.rows) ? d : null; return data; })
      .catch(() => { loading = null; return null; });   // offline before the book was saved: try again later
  }
  return loading;
}

// A source's books on the page: "שם" takes the book of the source before it in the same chunk (or card); worked out
// once per source.
const known = new WeakMap<Element, Book[]>();
function sourceBefore(s: HTMLElement): HTMLElement | null {
  const box = s.closest('.chunk, .sh-text');
  if (!box) return null;
  const all = Array.from(box.querySelectorAll<HTMLElement>('span.src'));
  const i = all.indexOf(s);
  return i > 0 ? all[i - 1] : null;
}
export function booksOf(s: HTMLElement): Book[] {
  if (!data) return [];
  let b = known.get(s);
  if (!b) {
    const before = sourceBefore(s);
    b = booksIn(s.textContent || '', data, before ? booksOf(before) : []);
    known.set(s, b);
  }
  return b;
}

// each source under `root` that names a book gets the class bk (looks and acts as a link); checked once
export function markSources(root: ParentNode) {
  if (!data) return;
  const all = Array.from(root.querySelectorAll<HTMLElement>('span.src:not([data-ck])'));
  if (root instanceof HTMLElement && root.matches('span.src:not([data-ck])')) all.push(root);   // the node itself
  all.forEach((s) => {
    s.dataset.ck = '';
    if (booksOf(s).length) s.classList.add('bk');
  });
}

// at start: fetch the list, then mark what is shown and everything shown later (the reader's chunks, the cards)
let observer: MutationObserver | null = null;
export function startSources() {
  loadSources().then((d) => {
    if (!d || observer) return;
    markSources(document.body);
    observer = new MutationObserver((ms) => {
      for (const m of ms) m.addedNodes.forEach((n) => { if (n.nodeType === 1) markSources(n as Element); });
    });
    observer.observe(document.body, { childList: true, subtree: true });
  });
}
