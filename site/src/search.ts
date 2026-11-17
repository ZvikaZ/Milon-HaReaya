// The search engine: headword suggestions (a binary search in search/heads.json) and full text (shards by the first
// two letters of a term, snippets from snip/). The formats are webber.py's (its docstring, normalize, variants,
// skeleton, hex2): a query is normalized exactly as the book's text was.
import { dataFetch, entryRow, loadIndex, loadToc, sections } from './data';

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
const cpLen = (s: string) => { let n = 0; for (const _ of s) n++; return n; };   // eslint-disable-line @typescript-eslint/no-unused-vars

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

export type Sugg = { idx: number; hw: string; sec: string; id: string };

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
  found.sort((a, b) => a.rank - b.rank || a.len - b.len || a.idx - b.idx);
  const out: Sugg[] = [];
  for (const f of found.slice(0, max)) {
    const row = entryRow(f.idx);
    if (!row) continue;
    out.push({ idx: f.idx, id: row[0], hw: row[1] || '', sec: secName(row[3]) });
  }
  return out;
}

const secName = (i: number) => (sections[i] ? sections[i].short : '');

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

function snipFile(n: number): Promise<string[]> {
  return getJson<string[]>('snip/' + ('00' + n).slice(-3) + '.json', []);
}

type Cand = { term: string; v: number; prefix: boolean };

export type Hit = { idx: number; id: string; hw: string; sec: string; snip: string; score: number };
export type Result = { hits: Hit[]; total: number; match: (word: string) => boolean };

// What a word of a snippet must be to count as matched: one of the terms (or a prefix of it, for the last,
// unfinished token), the same behind a prefix letter, or the same spelling skeleton.
function makeMatcher(exact: Set<string>, prefixes: string[], skels: Set<string>) {
  return (word: string) => {
    for (const n of normalize(word)) {
      if (exact.has(n)) return true;
      for (const p of prefixes) if (n.indexOf(p) === 0) return true;
      for (const v of variants(n)) {
        if (exact.has(v)) return true;
        for (const p of prefixes) if (v.indexOf(p) === 0) return true;
      }
      const sk = skeleton(n) || n;
      if (skels.has(sk)) return true;
    }
    return false;
  };
}

const MAXKEYS = 400;

// Level 1 of the inexact search: exact terms, prefix variants, the ו/י-free skeleton, and (for the last token,
// which the user may not have finished) every term that begins with it. An entry must match every token.
export async function searchText(q: string, limit = 50): Promise<Result> {
  const stop = await loadStop();
  await Promise.all([loadToc(), loadIndex()]);
  let toks = normalize(q).filter((t) => t.length >= 2);
  const none: Result = { hits: [], total: 0, match: () => false };
  if (!toks.length) return none;
  const real = toks.filter((t) => !stop.has(t));
  if (toks.length > 1 && real.length) toks = real;
  const last = toks.length - 1;

  const exact = new Set<string>(), prefixes: string[] = [], skels = new Set<string>();
  const perTok: Cand[][] = toks.map((t, i) => {
    const pre = i === last && t.length >= 3;
    const cs: Cand[] = [{ term: t, v: 1, prefix: pre }];
    exact.add(t);
    if (pre) prefixes.push(t);
    for (const v of variants(t)) { cs.push({ term: v, v: 0.5, prefix: pre }); exact.add(v); }
    // the other spellings: "~skeleton" holds the text's words that have a ו or י (חוכמה, תיקון); the text's words
    // with none (חכמה, תקון) are under the skeleton itself. Exact only: a skeleton prefix would match too much.
    const sk = skeleton(t) || t;
    if (sk.length >= 2) {
      cs.push({ term: '~' + sk, v: 1, prefix: false });
      if (sk !== t) cs.push({ term: sk, v: 0.4, prefix: false });
      skels.add(sk);
    }
    return cs;
  });

  const need: { [c: string]: 1 } = {};
  perTok.forEach((cs) => cs.forEach((c) => { need[hex2(c.term.replace(/^~/, ''))] = 1; }));
  const codes = Object.keys(need);
  const loaded = await Promise.all(codes.map(shard));
  const byCode: { [c: string]: Shard } = {};
  codes.forEach((c, i) => { byCode[c] = loaded[i]; });

  const maps: Map<number, number>[] = perTok.map((cs) => {
    const m = new Map<number, number>();
    for (const c of cs) {
      const sh = byCode[hex2(c.term.replace(/^~/, ''))];
      if (!sh) continue;
      const add = (term: string, bonus: number) => {
        const ps = sh.obj[term];
        if (!ps) return;
        for (const p of ps) m.set(p[0], (m.get(p[0]) || 0) + FW[p[1]] * p[2] * bonus * c.v);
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
  list.sort((a, b) => b[1] - a[1] || a[0] - b[0]);
  const top = list.slice(0, limit);

  const files: { [n: number]: string[] } = {};
  const need2: number[] = [];
  for (const [idx] of top) { const f = Math.floor(idx / SNIP_ENTRIES); if (!(f in files)) { files[f] = []; need2.push(f); } }
  const got = await Promise.all(need2.map(snipFile));
  need2.forEach((f, i) => { files[f] = got[i]; });

  const hits: Hit[] = [];
  for (const [idx, score] of top) {
    const row = entryRow(idx);
    if (!row) continue;
    const f = Math.floor(idx / SNIP_ENTRIES);
    hits.push({ idx, id: row[0], hw: row[1] || '', sec: secName(row[3]), snip: (files[f] && files[f][idx - f * SNIP_ENTRIES]) || '', score });
  }
  return { hits, total: list.length, match: makeMatcher(exact, prefixes, skels) };
}
