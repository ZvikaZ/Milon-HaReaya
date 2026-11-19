// The book's data, as written by the parser's webber.py (see its docstring): toc.json, index/entries.json,
// chunks/NNN.html, search/, snip/. Everything is fetched lazily and cached.

export type ChunkInfo = {
  file: string; letter: string | null; first: string | null; last: string | null; count: number; e0: number;
  n: number;      // the chunk's number (its file name), the entries index's "chunk" column
  pos: number;    // its place in book order
  sec: number;
  part?: number;  // in a section made of parts: the part it is in
};
// A section that opens with its own contents (the appendices): its parts, each with its title, its first chunk,
// the word its letters are named by ("מכתב": "מכתב א") and how many names its list of names has (index/names.json)
export type Part = { t: string; n: number; lw?: string; short?: string; names?: number };
export type Section = { sec: number; title: string; short: string; kind: string; chunks: ChunkInfo[]; parts?: Part[] };
export type EntryRow = [string, string | null, number, number, number];   // id, headword, chunk, section, snippet file

export const DATA = '/data/';

export let sections: Section[] = [];
export let chunks: ChunkInfo[] = [];          // book order
export const byNum = new Map<number, ChunkInfo>();
export let totalEntries = 1;
export let built = '';   // the build's stamp (toc.json): every other data file is fetched with ?v=<built>

// A data file's URL in this build: the one URL the app fetches it by, and the key it is saved under when the whole
// book is saved (offline.ts), so the service worker finds it (the stamp holds ':', encoded once, here)
export const dataUrl = (path: string) => DATA + path + '?v=' + encodeURIComponent(built);

// Fetch a data file of this build of the book. The stamp makes its URL unique to the build, so the service worker
// (public/sw.js) and the browser can keep it, and an old chunk never meets a new index.
export async function dataFetch(path: string): Promise<Response> {
  await loadToc();
  const r = await fetch(dataUrl(path));
  if (!r.ok) throw new Error(path + ': ' + r.status);
  return r;
}

// toc.json and the entries index are loaded once; a failed load (offline at the start) is not kept, so the next
// call tries again.
let tocP: Promise<void> | null = null;
export function loadToc(): Promise<void> {
  if (!tocP) {
    tocP = fetch(DATA + 'toc.json', { cache: 'no-cache' }).then((r) => {
      if (!r.ok) throw new Error('toc.json: ' + r.status);
      return r.json();
    }).then((t: { built: string; sections: Section[] }) => {
      built = String(t.built || '');
      sections = t.sections;
      chunks = [];
      for (const s of sections) for (const c of s.chunks) {
        c.sec = s.sec;
        c.pos = chunks.length;
        c.n = parseInt(c.file.replace(/\D/g, ''), 10);
        chunks.push(c);
        byNum.set(c.n, c);
      }
      const last = chunks[chunks.length - 1];
      totalEntries = last ? last.e0 + last.count : 1;
    });
    tocP.catch(() => { tocP = null; });
  }
  return tocP;
}

// A chunk's letter as the reader is shown it: in a part whose letters have a name, "מכתב א" (not "א")
export function letterName(c: ChunkInfo): string | null {
  const s = sections[c.sec];
  const p = s && s.parts && c.part !== undefined ? s.parts[c.part] : undefined;
  return p && p.lw && c.letter ? p.lw + ' ' + c.letter : c.letter;
}

// The parts' lists of names: "<section>.<part>" -> [name, entry id or null, 1 for a sub-topic]. Loaded when a part
// with names is shown in the contents; a failed load is not kept.
export type NameRow = [string, string | null, number];
let namesP: Promise<Record<string, NameRow[]>> | null = null;
export function loadNames(): Promise<Record<string, NameRow[]>> {
  if (!namesP) {
    namesP = dataFetch('index/names.json').then((r) => r.json());
    namesP.catch(() => { namesP = null; });
  }
  return namesP;
}

let rows: EntryRow[] | null = null;
const rowById = new Map<string, number>();
let indexP: Promise<EntryRow[]> | null = null;
export function loadIndex(): Promise<EntryRow[]> {
  if (!indexP) {
    indexP = dataFetch('index/entries.json').then((r) => r.json()).then((r: EntryRow[]) => {
      rows = r;
      r.forEach((row, i) => rowById.set(row[0], i));
      return r;
    });
    indexP.catch(() => { indexP = null; });
  }
  return indexP;
}
export function entryRow(idx: number): EntryRow | undefined { return rows ? rows[idx] : undefined; }
export async function entryIndex(id: string): Promise<number | undefined> {
  await loadIndex();
  return rowById.get(id);
}

// ---- ids from before this build (F7, docs/plan-stable-ids.md) ----
// An id a link, a saved entry, the history or a tab kept may have been retired since: index/aliases.json leads
// it to its entry's id now, or to nothing (null: the entry is not in this version). The site never guesses: an id
// neither in the index nor led anywhere is gone. A failed fetch is "failed", never "gone", and is tried again.
export type Resolved = { id: string } | { gone: true } | { failed: true };
let aliasesP: Promise<Record<string, string | null>> | null = null;
function loadAliases(): Promise<Record<string, string | null>> {
  if (!aliasesP) {
    aliasesP = dataFetch('index/aliases.json').then((r) => r.json());
    aliasesP.catch(() => { aliasesP = null; });
  }
  return aliasesP;
}
export async function resolveId(id: string): Promise<Resolved> {
  try { await loadIndex(); } catch { return { failed: true }; }
  if (rowById.has(id)) return { id };
  let als: Record<string, string | null>;
  try { als = await loadAliases(); } catch { return { failed: true }; }
  const to = als[id];
  return to && rowById.has(to) ? { id: to } : { gone: true };
}
// The headword an id names, for a search when its entry is gone: `<section>/<headword>[~n]`; a headless or front
// matter id (`…/#n`) names none
export function headwordOfId(id: string): string | null {
  const m = /^[^/]+\/([^/#]+?)(?:~\d+)?$/.exec(id);
  return m ? m[1].replace(/-/g, ' ') : null;
}

const chunkText = new Map<number, Promise<string>>();
export function chunkHtml(n: number): Promise<string> {
  let p = chunkText.get(n);
  if (!p) {
    const c = byNum.get(n);
    p = dataFetch(c ? c.file : 'chunks/' + String(n).padStart(3, '0') + '.html').then((r) => r.text());
    p.catch(() => chunkText.delete(n));
    chunkText.set(n, p);
  }
  return p;
}

const esc = (s: string) => (window.CSS && CSS.escape ? CSS.escape(s) : s.replace(/["\\]/g, '\\$&'));
export const byId = (root: ParentNode, id: string) => root.querySelector<HTMLElement>(`[id="${esc(id)}"]`);

// One entry's article, out of its chunk (for previews), by its id now (resolveId: an old id is led to it; `id` in
// the result). Null when the entry is gone; throws when the data could not be fetched.
export async function entryArticle(id: string): Promise<{ el: HTMLElement; chunk: ChunkInfo; tpl: DocumentFragment; id: string } | null> {
  const r = await resolveId(id);
  if ('failed' in r) throw new Error('the book\'s data could not be fetched');
  if ('gone' in r) return null;
  id = r.id;
  const i = await entryIndex(id);
  if (i === undefined || !rows) return null;
  const n = rows[i][2];
  await loadToc();
  const t = document.createElement('template');
  t.innerHTML = await chunkHtml(n);
  const el = byId(t.content, id);
  const chunk = byNum.get(n);
  return el && chunk ? { el, chunk, tpl: t.content, id } : null;
}

export function sectionOf(c: ChunkInfo): Section { return sections[c.sec]; }

// Where an entry is, in a word or two (a search result, the history, a card): its part's short name in a section
// made of parts that names one (webber's PART_SHORT: "פרושי הרב טאו", not "נספחות"; the user, 20/11/2026), else its
// section's short name.
export function placeName(sec: number, chunkN?: number): string {
  const s = sections[sec];
  if (!s) return '';
  const c = chunkN === undefined ? undefined : byNum.get(chunkN);
  const p = c && c.part !== undefined && s.parts ? s.parts[c.part] : undefined;
  return (p && p.short) || s.short;
}

// The book's opening (dedication, approbations, prefaces, abbreviations, signs: webber's sections of kind
// "front") is one row of the table of contents, "הקדמות", and reading with no saved place starts after it, at
// the dictionary itself (the user, 17/11/2026: a first visit shows a clear table of contents, not the dedication).
export const FRONT_TITLE = 'הקדמות';
export const isFront = (s: Section | undefined) => !!s && s.kind === 'front';
export function startChunk(): ChunkInfo {
  const s = sections.find((x) => !isFront(x));
  return s ? s.chunks[0] : chunks[0];
}
