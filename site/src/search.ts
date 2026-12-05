// The search engine: headword suggestions (a binary search in search/heads.json) and full text (shards by the first
// two letters of a term, snippets from snip/). The formats are webber.py's (its docstring, normalize, variants,
// skeleton, hex2): a query is normalized exactly as the book's text was.
import { dataFetch, entryRow, loadIndex, loadToc, placeName } from './data';
import { edit1, letters, shown } from './fuzzy';

const PREF1 = 'והבלמשכ';
const PREF2 = ['וה', 'וב', 'ול', 'ומ', 'וש', 'שה', 'שב', 'של', 'מה', 'בה', 'לה', 'כש', 'וכ'];
const PREFIXES = PREF2.concat(PREF1.split(''));
const FINAL: { [k: string]: string } = { 'ך': 'כ', 'ם': 'מ', 'ן': 'נ', 'ף': 'פ', 'ץ': 'צ' };
const DROP = '"\'׳״’‘“”⁦⁧⁨⁩‎‏';
const FW = [10, 1, 0.5, 0.3];            // field weights: head, body, footnote, source
const SNIP_ENTRIES = 25;

// Python's str.isalpha (a Unicode letter: Lu Ll Lt Lm Lo). A browser without Unicode property escapes (Chrome < 64,
// Safari < 11.1) falls back to "has a case", which is the same for Hebrew, Latin, Greek and Cyrillic.
const LETTER: RegExp | null = (() => { try { return new RegExp('^\\p{L}$', 'u'); } catch { return null; } })();
const isLetter = (ch: string) => (LETTER ? LETTER.test(ch) : ch.toLowerCase() !== ch.toUpperCase());

// Lengths and positions in code points, as Python counts (a character beyond U+FFFF is two UTF-16 units).
export const cpLen = (s: string) => { let n = 0; for (const _ of s) n++; return n; };   // eslint-disable-line @typescript-eslint/no-unused-vars

// webber.normalize: final letters folded, points and cantillation dropped (maqaf and the like = a space), quotes
// dropped, other letters lower-cased, everything else a space. The contract test (test/parity.test.ts) holds it to
// webber's output on crafted strings.
export function normalize(text: string): string[] {
  let out = '';
  for (const ch of text) {
    const c = ch.codePointAt(0)!;
    if (c >= 0x5d0 && c <= 0x5ea) out += FINAL[ch] || ch;
    else if (c >= 0x591 && c <= 0x5c7) out += (c === 0x5be || c === 0x5c0 || c === 0x5c3 || c === 0x5c6) ? ' ' : '';
    else if (DROP.indexOf(ch) >= 0) continue;
    else if (isLetter(ch)) out += ch.toLowerCase();
    else out += ' ';
  }
  return out.split(/\s+/).filter(Boolean);
}

export function variants(tok: string): string[] {
  const res: string[] = [];
  const n = cpLen(tok);
  if (n < 3) return res;
  for (const p of PREFIXES) {
    if (tok.indexOf(p) === 0 && n - p.length >= 2) {   // the prefixes are Hebrew: one code point a letter
      const r = tok.slice(p.length);
      if (res.indexOf(r) < 0) res.push(r);
    }
  }
  return res;
}

// The spelling skeleton: without ו and י (full and defective spelling meet).
export function skeleton(tok: string): string | null {
  const sk = tok.replace(/[וי]/g, '');
  return sk !== tok && cpLen(sk) >= 2 ? sk : null;
}

// ---- the query: exact words (17/11/2026, the user: "לשם רמחל" should find the entries holding exactly the word לשם
// and exactly the word רמחל, רמח"ל too, the closer the two the better) ----
// A word inside quotes ("לשם רמחל", the whole query when the "מדויק" switch is on: the switch adds the quotes) is
// exact: as written, never another spelling, never a longer word that begins with it, never the word behind its own
// first letter (לשם is not שם). The text's word may still carry a prefix letter (ולשם, הרמח"ל: the index lists a
// word under its forms behind a prefix letter, webber.variants). A quote mark inside a word is the word's own
// (רמח"ל), and like every quote mark it is dropped (normalize). An opening quote without its closing one: exact
// to the end (the closing one may not be typed yet).
// Each word keeps its place in the query, counted as webber counts the text's (every token of normalize, stop words
// and one-letter words too), for how close the text's words are to each other in the query's order.
const QUOTE = '"״“”„';
const isQuote = (ch: string | undefined) => !!ch && QUOTE.indexOf(ch) >= 0;
export type QWord = { t: string; off: number; exact: boolean };
export function parseQuery(q: string): { words: QWord[]; exact: boolean } {
  const words: QWord[] = [];
  let off = 0, inQ = false, any = false;
  for (const raw of q.split(/\s+/)) {
    if (!raw) continue;
    let w = raw;
    if (inQ && Array.from(w).every(isQuote)) { inQ = false; continue; }     // a closing quote standing alone
    if (!inQ && isQuote(w[0])) { inQ = true; any = true; w = w.replace(/^["״“”„]+/, ''); }
    let close = false;
    if (inQ && isQuote(w[w.length - 1])) { close = true; w = w.replace(/["״“”„]+$/, ''); }
    for (const t of normalize(w)) words.push({ t, off: off++, exact: inQ });
    if (close) inQ = false;
  }
  return { words, exact: any };
}
export const isExact = (q: string) => parseQuery(q).exact;
// the query without its phrase quotes (a word's own quote mark stays: רמח"ל), for the switch
export const unquote = (q: string) => q.replace(/(^|\s)["״“”„]+/g, '$1').replace(/["״“”„]+(?=\s|$)/g, '');

// a shard's name: the first two characters' code points (webber.hex2)
export function hex2(term: string): string {
  let o = '', i = 0;
  for (const ch of term) {
    if (i++ === 2) break;
    const h = ch.codePointAt(0)!.toString(16);
    o += h.length < 4 ? ('0000' + h).slice(-4) : h;   // Python's %04x pads, never cuts
  }
  return o;
}

// A data file, cached by its promise; a failed fetch (a phone that lost its signal) is not kept, so the next search
// tries it again, and this one goes on with `dflt`.
const files = new Map<string, Promise<unknown>>();
function getJson<T>(url: string, dflt: T): Promise<T> {
  let p = files.get(url) as Promise<T> | undefined;
  if (!p) {
    p = dataFetch(url).then((r) => r.json() as Promise<T>);
    files.set(url, p);
    p.catch(() => files.delete(url));
  }
  return p.catch(() => dflt);
}

// ---- headwords ----
type HeadRow = [string, string, number, number];   // key, display, idx, flag (1 = key is a prefix-stripped variant)
let heads: HeadRow[] | null = null;
let headsP: Promise<void> | null = null;
export function loadHeads(): Promise<void> {
  if (!headsP) {
    headsP = getJson<HeadRow[] | null>('search/heads.json', null).then((h) => {
      if (h) { heads = h; skel = null; } else headsP = null;     // failed: try again next time
    });
  }
  return headsP;
}
export const headsReady = () => heads !== null;

// the first row whose key is not below `key` (heads.json is sorted by key; the tests check JS's order agrees)
export function lower(arr: HeadRow[], key: string): number {
  let lo = 0, hi = arr.length;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    if (arr[m][0] < key) lo = m + 1; else hi = m;
  }
  return lo;
}

// `fuzzy`: found one edit away (a typo), only when nothing else was found
export type Sugg = { idx: number; hw: string; sec: string; id: string; fuzzy?: boolean };

// The headwords by their spelling skeleton (without ו and י), sorted, made once on the first need.
const skelOf = (s: string) => s.replace(/[וי]/g, '');
let skel: [string, number][] | null = null;
function skelHeads(): [string, number][] {
  if (!skel) {
    skel = (heads || []).filter((r) => r[3] === 0).map((r) => [skelOf(r[0]), r[2]] as [string, number]);
    skel.sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[1] - b[1]));
  }
  return skel;
}
function lowerSkel(arr: [string, number][], key: string): number {
  let lo = 0, hi = arr.length;
  while (lo < hi) {
    const m = (lo + hi) >> 1;
    if (arr[m][0] < key) lo = m + 1; else hi = m;
  }
  return lo;
}

// Headword suggestions for the query as typed: the exact headword first, then headwords it begins, then the same
// through a prefix letter (the query's or the headword's); at most `max`.
export function suggest(q: string, max = 8): Sugg[] {
  const pq = parseQuery(q);
  if (pq.exact) return suggestExact(pq.words.map((w) => w.t).join(' '), max);
  const toks = normalize(q);
  if (!heads || !toks.length) return [];
  const cands = [{ k: toks.join(' '), qv: 0 }];
  for (const v of variants(toks[0])) cands.push({ k: [v].concat(toks.slice(1)).join(' '), qv: 1 });
  const seen = new Map<number, { rank: number; len: number; idx: number }>();
  for (const c of cands) {
    let i = lower(heads, c.k), n = 0;
    for (; i < heads.length && heads[i][0].indexOf(c.k) === 0 && n < 300; i++, n++) {
      const r = heads[i];
      const alt = c.qv || r[3];
      const rank = r[0] === c.k ? (alt ? 2 : 0) : (alt ? 3 : 1);
      const prev = seen.get(r[2]);
      if (!prev || prev.rank > rank) seen.set(r[2], { rank, len: r[0].length, idx: r[2] });
    }
  }
  // the other spellings (level 1): חוכמה finds the headword חכמה and the other way round
  const sq = skelOf(toks.join(' '));
  const sk = skelHeads();
  if (sq.length >= 2) {
    let i = lowerSkel(sk, sq), n = 0;
    for (; i < sk.length && sk[i][0].indexOf(sq) === 0 && n < 300; i++, n++) {
      const rank = sk[i][0] === sq ? 4 : 5;
      const prev = seen.get(sk[i][1]);
      if (!prev || prev.rank > rank) seen.set(sk[i][1], { rank, len: sk[i][0].length, idx: sk[i][1] });
    }
  }
  const found: { rank: number; len: number; idx: number }[] = [];
  seen.forEach((o) => found.push(o));
  if (!found.length) return fuzzyHeads(toks.join(' '), max);
  found.sort((a, b) => a.rank - b.rank || a.len - b.len || a.idx - b.idx);
  const out: Sugg[] = [];
  for (const f of found.slice(0, max)) {
    const row = entryRow(f.idx);
    if (!row) continue;
    out.push({ idx: f.idx, id: row[0], hw: row[1] || '', sec: placeName(row[3], row[2]) });
  }
  return out;
}

// One typo in a headword (#9, docs/plan-typos.md 2), only when the rules above found nothing: so no "בכתיב קרוב"
// shows while a headword is typed letter by letter, and a near headword never stands beside a found one. Every key
// of heads.json (both kinds: a typo behind a prefix letter is found too) of a fitting length is tried, whole (rank
// 6) or its beginning (rank 7); a query of 3 letters takes only the cheap edits. The screen shows three, so the
// order among equal costs matters: the same first letter (a typo is rarer there), the closest length, the key more
// entries share, the book's order.
function fuzzyHeads(k: string, max: number): Sugg[] {
  if (!heads || letters(k) < 3) return [];
  const n = k.length, cheap = letters(k) <= 3;
  type F = { rank: number; cost: number; first: number; dlen: number; key: string; idx: number };
  const better = (a: F, b: F) => a.rank - b.rank || a.cost - b.cost || a.first - b.first || a.dlen - b.dlen;
  const best = new Map<number, F>();
  for (const r of heads) {
    const m = r[0].length;
    let rank = 0, cost = -1;
    if (m - n <= 1 && n - m <= 1) { const c = edit1(k, r[0], true); if (c > 0) { rank = 6; cost = c; } }
    if (cost < 0 && m >= n - 1) { const c = edit1(k, r[0], false); if (c > 0) { rank = 7; cost = c; } }
    if (cost < 0 || (cheap && cost > 0.5)) continue;
    const f: F = { rank, cost, first: r[0][0] === k[0] ? 0 : 1, dlen: Math.abs(m - n), key: r[0], idx: r[2] };
    const prev = best.get(r[2]);
    if (!prev || better(f, prev) < 0) best.set(r[2], f);
  }
  const perKey = new Map<string, number>();
  best.forEach((f) => perKey.set(f.key, (perKey.get(f.key) || 0) + 1));
  const all: F[] = [];
  best.forEach((f) => all.push(f));
  all.sort((a, b) => better(a, b) || perKey.get(b.key)! - perKey.get(a.key)! || a.idx - b.idx);
  const out: Sugg[] = [];
  for (const f of all.slice(0, max)) {
    const row = entryRow(f.idx);
    if (row) out.push({ idx: f.idx, id: row[0], hw: row[1] || '', sec: placeName(row[3], row[2]), fuzzy: true });
  }
  return out;
}

// An exact query's headwords: the headwords that are its words, nothing longer, no other spelling. A headword may
// carry a prefix letter before them (its key without the letter, flag 1), as a word of the text may.
function suggestExact(k: string, max: number): Sugg[] {
  if (!heads || !k) return [];
  const found: { rank: number; idx: number }[] = [];
  for (let i = lower(heads, k); i < heads.length && heads[i][0] === k; i++) found.push({ rank: heads[i][3], idx: heads[i][2] });
  found.sort((a, b) => a.rank - b.rank || a.idx - b.idx);
  const out: Sugg[] = [];
  const seen = new Set<number>();
  for (const f of found) {
    if (seen.has(f.idx) || out.length >= max) continue;
    seen.add(f.idx);
    const row = entryRow(f.idx);
    if (row) out.push({ idx: f.idx, id: row[0], hw: row[1] || '', sec: placeName(row[3], row[2]) });
  }
  return out;
}


// ---- full text ----
type Shard = { obj: { [term: string]: number[][] }; keys: string[] };
const shardKeys = new Map<string, string[]>();   // a shard's sorted keys, made once per loaded shard
async function shard(code: string): Promise<Shard> {
  // search/manifest.json lists the shards there are: no fetch for two letters no term starts with
  const have = await getJson<string[] | null>('search/manifest.json', null);
  if (have && have.indexOf(code) < 0) return { obj: {}, keys: [] };
  const obj = await getJson<Shard['obj']>('search/' + code + '.json', {});
  let keys = shardKeys.get(code);
  if (!keys) {
    keys = Object.keys(obj);
    if (keys.length) shardKeys.set(code, keys);
  }
  return { obj, keys };
}
function loadStop(): Promise<Set<string>> {
  return getJson<string[]>('search/stop.json', []).then((a) => new Set(a));
}

// `strict`: a file that did not come rejects, instead of reading as entries without a text
function snipFile(n: number, strict = false): Promise<string[]> {
  const u = 'snip/' + ('00' + n).slice(-3) + '.json';
  if (!strict) return getJson<string[]>(u, []);
  return getJson<string[] | null>(u, null).then((a) => { if (!a) throw new Error(u); return a; });
}

// The opening words of these entries (by their place in the book), '' for one without a text. `strict`: rejects
// when a file did not come (a headword row's entries, 5/12/2026: a lost signal is not "no text", and is retried).
export async function snippetsOf(idxs: number[], strict = false): Promise<string[]> {
  const files = Array.from(new Set(idxs.map((i) => Math.floor(i / SNIP_ENTRIES))));
  const got = new Map(await Promise.all(files.map(async (f) => [f, await snipFile(f, strict)] as const)));
  return idxs.map((i) => (got.get(Math.floor(i / SNIP_ENTRIES)) || [])[i % SNIP_ENTRIES] || '');
}

// ---- a result's text around its words (F8 + #60, docs/plan-result-text.md 5) ----
// text/NNN.json (webber): per entry [its text as printed after the headword, [[note number, note text], ...]]
export type TextEntry = [string, [string, string][]];
export const TEXT_ENTRIES = 10;
export const WINDOW = 18;          // a passage's most words (about today's 120-character snippet)
export const OPENING_WORDS = 8;    // the opening shown before a passage
const JOIN_WITHIN = OPENING_WORDS + 4;   // a passage starting this near the text's start is shown from the start
const LONG_STRETCH = 12;           // a passage whose matched words span more words drops the opening (the clamp)
export const TEXT_TIMEOUT = 1500;  // ms: a text file slower than this leaves the row with its snippet for now

// What a result shows: `lead`, the entry's opening words ("…" after them when `leadCut`), then `pass`, the words
// found (from the text or from note `note`), "…" before or after where cut. No passage: the opening alone, longer.
export type Shown = { lead: string; leadCut: boolean; pass: string | null; cutStart: boolean; cutEnd: boolean; note?: string };

type Win = { s: number; e: number; distinct: number; count: number; first: number; last: number };
// The best window of the words: the most query words, then the strongest (each by its strongest form in the window:
// the word as typed 2, a looser form 1), then the most matched words (by strength), the earliest on a tie; then
// trimmed to up to 3 words before its first match and 2 after its last
function bestWindow(words: string[], preds: Preds): Win | null {
  const hit = words.map((w) => preds.map((f) => f(w)));
  const any = (h: number[]) => h.some((x) => x > 0);
  let best: Win | null = null;
  for (let i = 0; i < words.length; i++) {
    if (!any(hit[i])) continue;                      // a best window may as well start at a match
    const end = Math.min(words.length, i + WINDOW);
    const seen = preds.map(() => 0);
    let count = 0, last = i;
    for (let j = i; j < end; j++) {
      if (!any(hit[j])) continue;
      count += Math.max(...hit[j]);
      last = j;
      hit[j].forEach((b, k) => { if (b > seen[k]) seen[k] = b; });
    }
    // how many query words first, then how strongly
    const distinct = seen.filter((x) => x > 0).length * 10 + seen.reduce((a, b) => a + b, 0);
    if (!best || distinct > best.distinct || (distinct === best.distinct && count > best.count)) {
      best = { s: i, e: last, distinct, count, first: i, last };
    }
  }
  if (!best) return null;
  best.s = Math.max(0, best.first - 3);
  best.e = Math.min(words.length - 1, best.last + 2);
  if (best.e - best.s + 1 > WINDOW) best.s = best.first;
  return best;
}

const better = (a: Win, b: Win | null) => !b || a.distinct > b.distinct || (a.distinct === b.distinct && a.count > b.count);

export function shownOf(entry: TextEntry, preds: Preds): Shown {
  const words = entry[0].split(/\s+/).filter(Boolean);
  const opening = (n: number) => ({ lead: words.slice(0, n).join(' '), leadCut: words.length > n });
  let best: Win | null = null, where = -1;                 // -1: the text; k: note k
  const tw = bestWindow(words, preds);
  if (tw) best = tw;
  const notes = entry[1].map((n) => n[1].split(/\s+/).filter(Boolean));
  notes.forEach((nw, k) => {
    const w = bestWindow(nw, preds);
    if (w && better(w, best)) { best = w; where = k; }
  });
  if (!best) return { ...opening(WINDOW), pass: null, cutStart: false, cutEnd: false };
  const b: Win = best;
  const src = where < 0 ? words : notes[where];
  const pass = src.slice(b.s, b.e + 1).join(' ');
  const cutEnd = b.e < src.length - 1;
  const long = b.last - b.first + 1 > LONG_STRETCH;
  if (where < 0) {
    // a passage near the start: one stretch from the start, nothing between
    if (b.s <= JOIN_WITHIN) return { lead: '', leadCut: false, pass: words.slice(0, b.e + 1).join(' '), cutStart: false, cutEnd };
    const o = long ? { lead: '', leadCut: false } : opening(OPENING_WORDS);
    return { ...o, pass, cutStart: true, cutEnd };
  }
  const o = long || !words.length ? { lead: '', leadCut: false } : opening(OPENING_WORDS);
  return { ...o, pass, cutStart: b.s > 0, cutEnd, note: entry[1][where][0] };
}

function textFile(n: number): Promise<TextEntry[] | null> {
  return getJson<TextEntry[] | null>('text/' + ('00' + n).slice(-3) + '.json', null);
}
const timeout = <T>(p: Promise<T>, ms: number, dflt: T) =>
  Promise.race([p, new Promise<T>((r) => setTimeout(() => r(dflt), ms))]);

// What these entries' results show; null for one whose text file failed or (with `ms`) came too late
export async function shownFor(idxs: number[], preds: Preds, ms?: number): Promise<(Shown | null)[]> {
  const nums = Array.from(new Set(idxs.map((i) => Math.floor(i / TEXT_ENTRIES))));
  const got = new Map(await Promise.all(nums.map(async (n) => {
    const f = textFile(n);
    return [n, await (ms === undefined ? f : timeout(f, ms, null))] as const;
  })));
  return idxs.map((i) => {
    const file = got.get(Math.floor(i / TEXT_ENTRIES));
    const e = file && file[i % TEXT_ENTRIES];
    return e ? shownOf(e, preds) : null;
  });
}

type Cand = { term: string; v: number; prefix: boolean };

// `near`: how far the entry's words stand from the query's order (0: as typed, side by side; 1: one word between
// them, ...; Infinity: not measured, a one-word query or a word found only through another spelling or completion)
// `asWritten`: every word of a query of two words or more is in the entry as written (maybe behind a prefix letter
// of the text); such hits come first. Always true in an exact search.
// `shown`: what the row shows (F8), for the first FIRST_SHOWN hits when their text came in time; the rest get it
// when in view (shownFor), and until then show `snip`
export type Hit = { idx: number; id: string; hw: string; sec: string; snip: string; score: number; near: number; asWritten: boolean; shown?: Shown };
export type Result = { hits: Hit[]; total: number; match: (word: string) => boolean; preds: Preds; exact: boolean };

// ---- word positions (pos/<shard>.json, webber: {term: [[entry, first position, gaps to the next...]]}), fetched
// only for a query of two words or more ----
type PosObj = { [term: string]: number[][] };
async function posShard(code: string): Promise<PosObj> {
  const have = await getJson<string[] | null>('search/manifest.json', null);
  if (have && have.indexOf(code) < 0) return {};
  return getJson<PosObj>('pos/' + code + '.json', {});
}

// The smallest spread of the text's words against the query's order: from each list (a word's positions in the
// entry less the word's place in the query, sorted) one value, as close together as can be; the spread is the
// largest less the smallest. 0 = the words stand as typed, side by side.
export function spread(lists: number[][]): number {
  const k = lists.length;
  if (!k || lists.some((l) => !l.length)) return Infinity;
  const at = new Array<number>(k).fill(0);
  let best = Infinity;
  for (;;) {
    let lo = Infinity, hi = -Infinity, li = 0;
    for (let i = 0; i < k; i++) {
      const v = lists[i][at[i]];
      if (v < lo) { lo = v; li = i; }
      if (v > hi) hi = v;
    }
    if (hi - lo < best) best = hi - lo;
    if (best === 0 || ++at[li] >= lists[li].length) return best;
  }
}
// an exact search's order: the spread in steps (side by side, one word between, two, a few, a sentence, further),
// then the score
const nearStep = (d: number) => (d <= 2 ? d : d <= 5 ? 3 : d <= 15 ? 4 : d <= 40 ? 5 : 6);

// ---- the query, apart from the index (F8, docs/plan-result-text.md 4): the words searched and, per word, what a
// word of the text must be to count for it. Used by the search (collect) and by the reader, which marks the words
// of an entry opened from a result: it fetches stop.json only, never a shard. ----
export type QueryWord = {
  t: string; off: number; exact: boolean;
  terms: Set<string>;   // the text's terms that count: the word, its forms behind a prefix letter of the query, and
                        // its skeleton as a plain term (a text word with no ו/י)
  prefixes: string[];   // the last, unfinished word (3 letters or more): every term beginning with these
  skel: string | null;  // the text's words of this spelling skeleton (their ~skeleton terms)
};
export type Prepared = { exact: boolean; words: QueryWord[]; stop: Set<string> };

export async function prepareQuery(q: string): Promise<Prepared> {
  const stop = await loadStop();
  const pq = parseQuery(q);
  let ws = pq.words.filter((w) => w.t.length >= 2);
  const real = ws.filter((w) => !stop.has(w.t));
  if (ws.length > 1 && real.length) ws = real;
  const last = ws.length - 1;
  const words = ws.map((w, i): QueryWord => {
    if (w.exact) return { ...w, terms: new Set([w.t]), prefixes: [], skel: null };
    const vs = variants(w.t);
    const sk = skeleton(w.t) || w.t;
    const terms = new Set([w.t].concat(vs));
    if (sk.length >= 2 && sk !== w.t) terms.add(sk);
    return {
      ...w, terms, prefixes: i === last && w.t.length >= 3 ? [w.t].concat(vs) : [],
      skel: sk.length >= 2 ? sk : null,
    };
  });
  return { exact: pq.exact, words, stop };
}

// Whether a token of the text (normalized) counts for a query word: the index's own rules (webber search()). A
// token under 2 letters or a stop word is not indexed. Its forms are the token and the token behind each prefix
// letter; a form that is a stop word has no posting of its own, but its skeleton is indexed all the same. A
// completion of the last word is not capped here as the search caps it (MAXKEYS): a completion past the cap is
// marked though it didn't count, a few extra marks at most.
// How strongly: 2 the word as typed (behind a prefix letter of the text too, or completed when it is the last), 1 a
// looser form (the query word without its prefix letter: לשם → שם; another spelling), 0 not at all. The index
// weighs them so (webber, search.ts collect: v 1 / 0.5 / 0.4), and a passage prefers the word itself: until
// 19/11/2026 (before F8 shipped) "לשם רמח"ל" showed rows of three ושם over the entry's one לשם.
export function tokenCounts(w: QueryWord, tok: string, stop: Set<string>): 0 | 1 | 2 {
  if (tok.length < 2 || stop.has(tok)) return 0;
  const forms = [tok].concat(variants(tok));
  let best: 0 | 1 | 2 = 0;
  for (let i = 0; i < forms.length; i++) {
    const f = forms[i];
    if (i === 0 || !stop.has(f)) {
      if (f === w.t) return 2;
      if (w.prefixes.length && f.indexOf(w.t) === 0) return 2;
      if (w.terms.has(f)) best = 1;
      else for (const p of w.prefixes) if (f.indexOf(p) === 0) best = 1;
    }
    if (!best && w.skel) {
      const s = skeleton(f);
      if (s && s === w.skel) best = 1;
    }
  }
  return best;
}

// per query word, how strongly a word of the text (as printed: punctuation, quotes) counts for it (0: not)
export type Preds = ((word: string) => number)[];
export function predsOf(p: Prepared): Preds {
  return p.words.map((w) => (word: string) => {
    let best = 0;
    for (const t of normalize(word)) best = Math.max(best, tokenCounts(w, t, p.stop));
    return best;
  });
}
const unionOf = (preds: Preds) => (word: string) => preds.some((f) => f(word) > 0);

// What to mark in a stretch of text (a row, an entry, a note): per query word its strongest form there only. Where
// the entry has לשם, its bare שם (the search's looser form) is noise, and the first mark, where the reader goes, is
// the word itself; an entry found by looser forms alone has those marked.
export function markerFor(preds: Preds, words: string[]): (word: string) => boolean {
  const top = preds.map(() => 0);
  for (const w of words) preds.forEach((f, k) => { const v = f(w); if (v > top[k]) top[k] = v; });
  return (word: string) => preds.some((f, k) => top[k] > 0 && f(word) === top[k]);
}

const MAXKEYS = 400;

// What a query finds, before ordering (shared by searchText, countText and didYouMean, so that "a word finds
// nothing" means exactly what the search did): the words searched (one-letter words dropped; stop words too when
// other words remain), each word's entries with their score (`maps`; empty = the word finds nothing), the entries
// holding it as written (`written`), and the entries holding every word (`list`).
type Collected = {
  pq: { words: QWord[]; exact: boolean };
  prep: Prepared;
  words: QWord[];
  toks: string[];
  maps: Map<number, number>[];
  written: Set<number>[];
  list: [number, number][];
};

// Level 1 of the inexact search: exact terms, prefix variants, the ו/י-free skeleton, and (for the last token,
// which the user may not have finished) every term that begins with it. An entry must match every token.
// A word in quotes is exact (parseQuery): the term as written only.
async function collect(q: string): Promise<Collected> {
  const prep = await prepareQuery(q);
  await Promise.all([loadToc(), loadIndex()]);
  const words: QWord[] = prep.words;
  const toks = words.map((w) => w.t);
  const out: Collected = { pq: { words: parseQuery(q).words, exact: prep.exact }, prep, words, toks, maps: [], written: [], list: [] };
  if (!words.length) return out;
  const perTok: Cand[][] = prep.words.map((w) => {
    const t = w.t;
    if (w.exact) return [{ term: t, v: 1, prefix: false }];
    const pre = w.prefixes.length > 0;
    const cs: Cand[] = [{ term: t, v: 1, prefix: pre }];
    for (const v of variants(t)) cs.push({ term: v, v: 0.5, prefix: pre });
    // the other spellings: "~skeleton" holds the text's words that have a ו or י (חוכמה, תיקון); the text's words
    // with none (חכמה, תקון) are under the skeleton itself. Exact only: a skeleton prefix would match too much.
    const sk = w.skel;
    if (sk) {
      cs.push({ term: '~' + sk, v: 1, prefix: false });
      if (sk !== t) cs.push({ term: sk, v: 0.4, prefix: false });
    }
    return cs;
  });

  const need: { [c: string]: 1 } = {};
  perTok.forEach((cs) => cs.forEach((c) => { need[hex2(c.term.replace(/^~/, ''))] = 1; }));
  const codes = Object.keys(need);
  const loaded = await Promise.all(codes.map(shard));
  const byCode: { [c: string]: Shard } = {};
  codes.forEach((c, i) => { byCode[c] = loaded[i]; });

  // per word, the entries holding it as written (its own term: the word, or the word behind a prefix letter of the
  // text), apart from those found only through another spelling, a longer word or the word without its first letter
  const written: Set<number>[] = toks.map(() => new Set<number>());
  const maps: Map<number, number>[] = perTok.map((cs, ti) => {
    const m = new Map<number, number>();
    for (const c of cs) {
      const sh = byCode[hex2(c.term.replace(/^~/, ''))];
      if (!sh) continue;
      const add = (term: string, bonus: number) => {
        const ps = sh.obj[term];
        if (!ps) return;
        for (const p of ps) m.set(p[0], (m.get(p[0]) || 0) + FW[p[1]] * p[2] * bonus * c.v);
        if (term === toks[ti]) for (const p of ps) written[ti].add(p[0]);
      };
      if (!c.prefix) { add(c.term, 2); continue; }
      // the keys are sorted: find the first that is >= the term and walk while they begin with it
      let lo = 0, hi = sh.keys.length;
      while (lo < hi) { const mid = (lo + hi) >> 1; if (sh.keys[mid] < c.term) lo = mid + 1; else hi = mid; }
      for (let n = 0; lo < sh.keys.length && sh.keys[lo].indexOf(c.term) === 0 && n < MAXKEYS; lo++, n++) {
        add(sh.keys[lo], sh.keys[lo] === c.term ? 2 : 1);
      }
    }
    return m;
  });

  let small = maps[0];
  for (const m of maps) if (m.size < small.size) small = m;
  const list: [number, number][] = [];
  small.forEach((_, idx) => {
    let s = 0;
    for (const m of maps) {
      const v = m.get(idx);
      if (v === undefined) return;
      s += v;
    }
    list.push([idx, s]);
  });
  out.maps = maps;
  out.written = written;
  out.list = list;
  return out;
}

// How many entries a query finds, without ordering them, their positions or snippets ("did you mean" checks its
// suggestions with it)
export async function countText(q: string): Promise<number> {
  return (await collect(q)).list.length;
}

// With two words or more, the entries holding every word as written come first, ordered by how close the words
// stand in the query's order (nearStep), then by the score; an exact search has only those. After them, the rest,
// by the score raised for closeness.
export async function searchText(q: string, limit = 50): Promise<Result> {
  const { pq, prep, words, toks, written, list } = await collect(q);
  if (!words.length) return { hits: [], total: 0, match: () => false, preds: [], exact: pq.exact };

  // how close: each word's positions in each entry (the word as written and, for an inexact word, behind a prefix
  // letter of the query: the terms the score came from, completions and other spellings aside)
  const near = new Map<number, number>();
  if (toks.length > 1 && list.length) {
    const termsOf = toks.map((t, i) => (words[i].exact ? [t] : [t].concat(variants(t))));
    const codes2: string[] = [];
    termsOf.forEach((ts) => ts.forEach((t) => { const c = hex2(t); if (codes2.indexOf(c) < 0) codes2.push(c); }));
    const got = await Promise.all(codes2.map(posShard));
    const objOf: { [c: string]: PosObj } = {};
    codes2.forEach((c, i) => { objOf[c] = got[i]; });
    const want = new Set(list.map((x) => x[0]));
    const at = termsOf.map((ts, i) => {
      const m = new Map<number, number[]>();
      for (const t of ts) {
        for (const row of objOf[hex2(t)][t] || []) {
          if (!want.has(row[0])) continue;
          const l = m.get(row[0]) || [];
          let p = row[1];
          l.push(p - words[i].off);
          for (let j = 2; j < row.length; j++) { p += row[j]; l.push(p - words[i].off); }
          m.set(row[0], l);
        }
      }
      if (ts.length > 1) m.forEach((l) => l.sort((a, b) => a - b));
      return m;
    });
    for (const [idx] of list) near.set(idx, spread(at.map((m) => m.get(idx) || [])));
  }
  const d = (idx: number) => { const v = near.get(idx); return v === undefined ? Infinity : v; };
  // With two words or more, typed without quotes too (the user, 18/11: "I'd type it without the quotes"): first the
  // entries holding every word as written, the closest first, as an exact search orders them; then the rest, by
  // the score raised for closeness (twice for the words side by side, less the further apart). One word: by score.
  const asWritten = new Set<number>();
  if (toks.length > 1 || pq.exact) for (const [idx] of list) if (written.every((s) => s.has(idx))) asWritten.add(idx);
  if (!pq.exact) for (const x of list) x[1] *= 1 + 1 / (1 + d(x[0]));
  list.sort((a, b) => {
    const wa = asWritten.has(a[0]) ? 0 : 1, wb = asWritten.has(b[0]) ? 0 : 1;
    if (wa !== wb) return wa - wb;
    if (!wa) { const s = nearStep(d(a[0])) - nearStep(d(b[0])); if (s) return s; }
    return b[1] - a[1] || a[0] - b[0];
  });
  const top = list.slice(0, limit);

  // the snippets of all (the fallback), and in the same round what the first FIRST_SHOWN show (F8: their rows come
  // with their words found, never the opening words first)
  const preds = predsOf(prep);
  const files: { [n: number]: string[] } = {};
  const need2: number[] = [];
  for (const [idx] of top) { const f = Math.floor(idx / SNIP_ENTRIES); if (!(f in files)) { files[f] = []; need2.push(f); } }
  const firstIdx = top.slice(0, FIRST_SHOWN).map((x) => x[0]);
  const [got, shown] = await Promise.all([Promise.all(need2.map((f) => snipFile(f))), shownFor(firstIdx, preds, TEXT_TIMEOUT)]);
  need2.forEach((f, i) => { files[f] = got[i]; });

  const hits: Hit[] = [];
  top.forEach(([idx, score], k) => {
    const row = entryRow(idx);
    if (!row) return;
    const f = Math.floor(idx / SNIP_ENTRIES);
    const h: Hit = { idx, id: row[0], hw: row[1] || '', sec: placeName(row[3], row[2]), snip: (files[f] && files[f][idx - f * SNIP_ENTRIES]) || '', score, near: d(idx), asWritten: asWritten.has(idx) };
    if (k < FIRST_SHOWN && shown[k]) h.shown = shown[k]!;
    hits.push(h);
  });
  return { hits, total: list.length, match: unionOf(preds), preds, exact: pq.exact };
}
export const FIRST_SHOWN = 10;

// ---- "did you mean…" (#9, docs/plan-typos.md 3) ----
// When the text finds nothing: each word that finds nothing on its own is matched against the book's terms one edit
// away (search/terms/<n>.json, a file per length, the most common first; fetched only now: the word's length and
// its neighbours). The suggestions are whole queries, each checked to find something (countText), at most `max`.
// An exact query gets none: its words are as the user wants them.
const MAX_CHECKS = 8;
async function corrections(w: string, lens: number[]): Promise<{ t: string; cost: number }[]> {
  const cands: { t: string; cost: number; ord: number }[] = [];
  const near = async (core: string, pre: string, extra: number) => {
    const n = cpLen(core);
    const want = [n - 1, n, n + 1].filter((k) => k >= 2 && lens.indexOf(k) >= 0);
    const files = await Promise.all(want.map((k) => getJson<string[]>('search/terms/' + k + '.json', [])));
    for (const ts of files) {
      ts.forEach((t, ord) => {
        const e = edit1(core, t, true);
        // a word of 3 letters: the cheap edits only (any edit reaches too many). The order: the edit's cost and how
        // common the word is (its place in its file, the most common first: by Zipf, log of the place ~ minus log of
        // its count), half a point of cost for a word ten times as common. Until 18/11/2026 the cost alone
        // decided, and "אחבה" offered החבה and אחוה (cheap pairs) before אהבה.
        if (e > 0 && (n > 3 || e <= 0.5)) cands.push({ t: pre + t, cost: e + extra + 0.5 * Math.log10(1 + ord), ord });
      });
    }
  };
  await near(w, '', 0);
  // behind a prefix letter: ולאחבה → ולאהבה, where the text has only אהבה
  for (const v of variants(w)) await near(v, w.slice(0, w.length - v.length), 0.1);
  cands.sort((a, b) => a.cost - b.cost || a.ord - b.ord);
  const out: { t: string; cost: number }[] = [];
  for (const c of cands) if (!out.some((o) => o.t === c.t)) out.push({ t: c.t, cost: c.cost });
  return out.slice(0, 5);
}

export async function didYouMean(q: string, max = 3): Promise<string[]> {
  const c = await collect(q);
  if (c.pq.exact || !c.words.length || c.list.length) return [];
  const wrong = c.maps.map((m, i) => (m.size ? -1 : i)).filter((i) => i >= 0);
  if (!wrong.length) return [];         // every word is in the book, only not together: not a matter of spelling
  const lens = await getJson<number[] | null>('search/terms/manifest.json', null);
  if (!lens) return [];
  const fixes = await Promise.all(wrong.map((i) => corrections(c.toks[i], lens)));
  // a query: the typed words (all of them, stop words too) with these words replaced
  const base = c.pq.words.map((w) => w.t);
  const make = (repl: [number, string][]) => {
    const ws = base.slice();
    for (const [i, t] of repl) ws[c.words[i].off] = t;
    return ws.join(' ');
  };
  const cands: string[] = [];
  const add = (s: string) => { if (cands.indexOf(s) < 0) cands.push(s); };
  if (wrong.length === 1) fixes[0].forEach((f) => add(make([[wrong[0], f.t]])));
  else {
    if (fixes.every((f) => f.length)) add(make(wrong.map((i, k) => [i, fixes[k][0].t] as [number, string])));
    wrong.forEach((i, k) => { if (fixes[k].length) add(make([[i, fixes[k][0].t]])); });
    if (fixes[0].length > 1) add(make([[wrong[0], fixes[0][1].t]]));
  }
  const out: string[] = [];
  for (let k = 0; k < cands.length && k < MAX_CHECKS && out.length < max; k++) {
    if (await countText(cands[k])) out.push(shown(cands[k]));
  }
  return out;
}
