// Exact search (the user, 17/11/2026: "לשם רמחל" finds the entries holding exactly the word לשם and exactly the
// word רמחל, רמח"ל too, the closer the two the better; docs/status.md #52, #52b): the query's quotes, the word
// positions (pos/, webber.py), the order by closeness. A made-up book pins each rule; the spec book and the full
// book (when parser/webdata is there) are checked for the same properties on their own words.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, describe, expect, it } from 'vitest';
import { FULL_DATA, SPEC_DATA, hasFull, net } from './setup';

async function engine(root: string) {
  net.root = root;
  const S = await import('../src/search');
  const D = await import('../src/data');
  await Promise.all([S.loadHeads(), D.loadIndex(), D.loadToc()]);
  return S;
}

describe('the query', () => {
  it('words in quotes are exact; a quote mark inside a word is the word\'s own', async () => {
    const S = await import('../src/search');
    const w = (q: string) => S.parseQuery(q).words.map((x) => (x.exact ? '=' : '~') + x.t + '@' + x.off).join(' ');
    expect(w('"לשם רמחל"')).toBe('=לשמ@0 =רמחל@1');
    expect(w('"לשם רמח"ל"')).toBe('=לשמ@0 =רמחל@1');
    expect(w('לשם רמח"ל')).toBe('~לשמ@0 ~רמחל@1');
    expect(w('לשם "רמחל"')).toBe('~לשמ@0 =רמחל@1');
    expect(w('״אהבת חנם״ גדולה')).toBe('=אהבת@0 =חנמ@1 ~גדולה@2');
    expect(w('"לשם רמחל')).toBe('=לשמ@0 =רמחל@1');            // the closing quote not typed yet
    expect(w('" לשם רמחל "')).toBe('=לשמ@0 =רמחל@1');
    expect(w('אהבת ד\' "עולם"')).toBe('~אהבת@0 ~ד@1 =עולמ@2');   // a one-letter word keeps its place
    expect(S.parseQuery('לשם רמח"ל').exact).toBe(false);
    expect(S.parseQuery('"לשם"').exact).toBe(true);
  });

  it('the switch takes the phrase quotes away and leaves a word\'s own', async () => {
    const S = await import('../src/search');
    expect(S.unquote('"לשם רמח"ל"')).toBe('לשם רמח"ל');
    expect(S.unquote('לשם "רמחל" עוד')).toBe('לשם רמחל עוד');
    expect(S.unquote('ע"פ')).toBe('ע"פ');
    expect(S.isExact(S.unquote('"אהבה"'))).toBe(false);
  });

  it('the spread: 0 for the words as typed, side by side', async () => {
    const S = await import('../src/search');
    expect(S.spread([[5], [5]])).toBe(0);
    expect(S.spread([[1, 9, 30], [7, 12]])).toBe(2);
    expect(S.spread([[1], [], [3]])).toBe(Infinity);
    expect(S.spread([[10, 20], [20, 40], [19, 21]])).toBe(1);
  });
});

// A book of entries holding the user's two words in known places, indexed the way webber.search indexes (the
// site's normalize and variants, which test/parity.test.ts holds to webber's): each entry's text is its body
// field; the empty headword field before it, then webber.POS_GAP.
const POS_GAP = 50;
const made: string[] = [];
afterAll(() => { for (const d of made) fs.rmSync(d, { recursive: true, force: true }); });
async function makeBook(texts: string[], stop: string[]): Promise<string> {
  const S = await import('../src/search');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-exact-'));
  made.push(dir);
  const put = (rel: string, obj: unknown) => {
    fs.mkdirSync(path.dirname(path.join(dir, rel)), { recursive: true });
    fs.writeFileSync(path.join(dir, rel), JSON.stringify(obj));
  };
  const index = new Map<string, Map<number, number>>(), pos = new Map<string, Map<number, number[]>>();
  const add = (t: string, i: number, w: number) => {
    const m = index.get(t) || new Map<number, number>();
    if ((m.get(i) || 0) < w) m.set(i, w);
    index.set(t, m);
  };
  const at = (t: string, i: number, p: number) => {
    const m = pos.get(t) || new Map<number, number[]>();
    const l = m.get(i) || [];
    if (l[l.length - 1] !== p) l.push(p);
    m.set(i, l);
    pos.set(t, m);
  };
  texts.forEach((text, i) => {
    let p = POS_GAP;
    for (const tok of S.normalize(text)) {
      p++;
      if (tok.length < 2 || stop.includes(tok)) continue;
      add(tok, i, 1); at(tok, i, p);
      for (const v of S.variants(tok)) {
        if (stop.includes(v)) continue;
        add(v, i, 0.5); at(v, i, p);
        const skv = S.skeleton(v);
        if (skv) add('~' + skv, i, 0.2);
      }
      const sk = S.skeleton(tok);
      if (sk) add('~' + sk, i, 0.4);
    }
  });
  const shards = new Map<string, Record<string, number[][]>>(), pshards = new Map<string, Record<string, number[][]>>();
  for (const t of [...index.keys()].sort()) {
    const c = S.hex2(t.replace(/^~/, ''));
    const sh = shards.get(c) || {};
    sh[t] = [...index.get(t)!].sort((a, b) => a[0] - b[0]).map(([i, w]) => [i, 1, w]);
    shards.set(c, sh);
    if (!pshards.has(c)) pshards.set(c, {});
    if (pos.has(t)) {
      pshards.get(c)![t] = [...pos.get(t)!].sort((a, b) => a[0] - b[0])
        .map(([i, ps]) => [i, ps[0]].concat(ps.slice(1).map((q, j) => q - ps[j])));
    }
  }
  const n = texts.length;
  put('toc.json', { built: 'exact', sections: [{ sec: 0, title: 'S', short: 'S', kind: 'dict',
    chunks: [{ file: 'chunks/000.html', letter: null, first: null, last: null, count: n, e0: 0 }] }] });
  put('index/entries.json', Array.from({ length: n }, (_, i) => ['S/e' + i, 'ערך ' + i, 0, 0, 0]));
  put('search/manifest.json', [...shards.keys()].sort());
  shards.forEach((d, c) => put('search/' + c + '.json', d));
  pshards.forEach((d, c) => put('pos/' + c + '.json', d));
  put('search/stop.json', stop);
  put('search/heads.json', []);
  put('snip/000.json', texts);
  return dir;
}

describe('exact search (a made-up book)', () => {
  const far = 'לשם ' + 'מילה '.repeat(20) + 'רמחל';
  const TEXTS = [
    far,                       // 0: far apart
    'רמח"ל לשם',               // 1: side by side, the other order
    'לשם דבר אחד רמחל',        // 2: two words between
    'אמר לשם רמח"ל',           // 3: as typed
    'ולשם הרמח"ל',             // 4: as typed, each behind a prefix letter
    'שם רמחל',                 // 5: שם, not לשם
    'לשמה רמחל',               // 6: לשמה, not לשם
    'לשם רמחלים',              // 7: a longer word
    'לשם של רמחל',             // 8: a stop word between
  ];
  const order = (r: { hits: { idx: number }[] }) => r.hits.map((h) => h.idx);

  it('finds the words as written, a prefix letter of the text allowed, ordered by how close they stand', async () => {
    const S = await engine(await makeBook(TEXTS, ['של']));
    const r = await S.searchText('"לשם רמחל"');
    expect(r.exact).toBe(true);
    // as typed (3; 4 scores less, behind prefix letters), one word between (8: the stop word), the other order or
    // two words between (1, 2), far (0)
    expect(order(r)).toEqual([3, 4, 8, 1, 2, 0]);
    expect(r.hits.map((h) => h.near)).toEqual([0, 0, 1, 2, 2, 20]);
  });

  it('a stop word typed keeps its place: the phrase with it comes first', async () => {
    const S = await engine(await makeBook(TEXTS, ['של']));
    const r = await S.searchText('"לשם של רמחל"');
    expect(order(r)[0]).toBe(8);
    expect(r.hits[0].near).toBe(0);
    // one word off each: "אמר לשם רמח"ל" (one word fewer between them), "לשם דבר אחד רמחל" (one more)
    expect(r.hits.filter((h) => h.idx === 3 || h.idx === 2).map((h) => h.near)).toEqual([1, 1]);
  });

  it('typed without quotes (the user: "I\'d type it without"): the exact hits first, in their order, then the rest', async () => {
    const S = await engine(await makeBook(TEXTS, ['של']));
    const loose = await S.searchText('לשם רמחל');
    expect(loose.exact).toBe(false);
    // as the exact search orders them, then שם רמחל (5) and לשם רמחלים (7); never לשמה (6)
    expect(order(loose)).toEqual([3, 4, 8, 1, 2, 0, 5, 7]);
    expect(loose.hits.map((h) => h.asWritten)).toEqual([true, true, true, true, true, true, false, false]);
  });

  it('the looser hits, too, are raised by closeness', async () => {
    // שם רמחל side by side (0) and far apart (1): the same words, only their distance tells them apart
    const S = await engine(await makeBook(['שם ' + 'מילה '.repeat(20) + 'רמחל', 'שם רמחל'], []));
    expect(order(await S.searchText('לשם רמחל'))).toEqual([1, 0]);
  });

  it('one word: by score alone, no tiers', async () => {
    const S = await engine(await makeBook(TEXTS, ['של']));
    const r = await S.searchText('רמחל');
    expect(r.hits.every((h) => !h.asWritten && h.near === Infinity)).toBe(true);
  });

  it('marks the exact words only', async () => {
    const S = await engine(await makeBook(TEXTS, ['של']));
    const r = await S.searchText('"לשם רמחל"');
    for (const w of ['לשם', 'ולשם', 'רמח"ל', 'הרמח"ל']) expect(r.match(w), w).toBe(true);
    for (const w of ['שם', 'לשמה', 'רמחלים']) expect(r.match(w), w).toBe(false);
  });

  it('positions that fail to load: the same results, by score', async () => {
    const S = await engine(await makeBook(TEXTS, ['של']));
    net.fail = (rel) => rel.startsWith('pos/');
    const r = await S.searchText('"לשם רמחל"');
    expect(order(r).sort()).toEqual([0, 1, 2, 3, 4, 8]);
  });

  it('one word: no positions fetched', async () => {
    const S = await engine(await makeBook(TEXTS, ['של']));
    await S.searchText('"לשם"');
    expect(net.log.some((u) => u.indexOf('/pos/') >= 0)).toBe(false);
  });
});

// The real books: the properties on their own words. Each entry's words are read back from pos/ (the longest term
// at a position is the word as written: the others are it behind a prefix letter; parser/qa/web_check.py checks that
// they are the entry's printed text).
type PosObj = Record<string, number[][]>;
function readBook(root: string) {
  const read = (rel: string) => JSON.parse(fs.readFileSync(path.join(root, rel), 'utf8'));
  const entriesOf = new Map<string, Set<number>>();
  for (const code of read('search/manifest.json') as string[]) {
    const obj = read('search/' + code + '.json') as Record<string, number[][]>;
    for (const t of Object.keys(obj)) if (t[0] !== '~') entriesOf.set(t, new Set(obj[t].map((p) => p[0])));
  }
  const words = new Map<number, Map<number, string>>();     // entry -> position -> the word as written
  for (const f of fs.readdirSync(path.join(root, 'pos'))) {
    const obj = read('pos/' + f) as PosObj;
    for (const t of Object.keys(obj)) {
      for (const r of obj[t]) {
        const m = words.get(r[0]) || new Map<number, string>();
        let p = r[1];
        for (let j = 1; j < r.length; j++) {
          if (j > 1) p += r[j];
          const cur = m.get(p);
          if (!cur || t.length > cur.length) m.set(p, t);
        }
        words.set(r[0], m);
      }
    }
  }
  const stop: string[] = read('search/stop.json');
  return { entriesOf, words, stop };
}

function rng(seed: number) {
  let s = seed >>> 0;
  return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296;
}

function realBook(name: string, root: string, nPairs: number) {
  describe('exact search: ' + name, () => {
    const B = readBook(root);
    // pairs of words side by side in some entry, both of 3+ letters and not stop words
    const r = rng(20261118);
    const all: [number, string, string][] = [];
    B.words.forEach((m, e) => m.forEach((t, p) => {
      const u = m.get(p + 1);
      if (u && t.length >= 3 && u.length >= 3 && !B.stop.includes(t) && !B.stop.includes(u)) all.push([e, t, u]);
    }));
    const pairs: [number, string, string][] = [];
    while (pairs.length < nPairs && all.length) pairs.push(all.splice(Math.floor(r() * all.length), 1)[0]);

    it('two words side by side: their entry is found, among the first of its closeness, and every result holds both', async () => {
      const S = await engine(root);
      const bad: string[] = [];
      for (const [e, t, u] of pairs) {
        const res = await S.searchText('"' + t + ' ' + u + '"', 100000);
        const h = res.hits.find((x) => x.idx === e);
        if (!h || h.near !== 0) bad.push(t + ' ' + u + ' @' + e + ': ' + (h ? 'near ' + h.near : 'missing'));
        for (const x of res.hits) {
          if (!B.entriesOf.get(t)!.has(x.idx) || !B.entriesOf.get(u)!.has(x.idx)) bad.push(t + ' ' + u + ': ' + x.id + ' lacks a word');
        }
        // ordered by closeness in steps (0, 1, 2, 3-5, 6-15, 16-40, more), then by score
        const st = (d: number) => (d <= 2 ? d : d <= 5 ? 3 : d <= 15 ? 4 : d <= 40 ? 5 : 6);
        const steps = res.hits.map((x) => st(x.near));
        if (steps.some((s, i) => i > 0 && s < steps[i - 1])) bad.push(t + ' ' + u + ': not ordered by closeness');
      }
      expect(bad).toEqual([]);
    }, 120000);

    it('the same two words without quotes: the exact search\'s hits first, then the looser ones', async () => {
      const S = await engine(root);
      const bad: string[] = [];
      for (const [, t, u] of pairs.slice(0, 15)) {
        const ex = new Set((await S.searchText('"' + t + ' ' + u + '"', 100000)).hits.map((h) => h.idx));
        const hits = (await S.searchText(t + ' ' + u, 100000)).hits;
        const head = hits.slice(0, ex.size);
        if (head.some((h) => !ex.has(h.idx) || !h.asWritten)) bad.push(t + ' ' + u + ': the first ' + ex.size + ' are not the exact hits');
        if (hits.slice(ex.size).some((h) => h.asWritten)) bad.push(t + ' ' + u + ': an exact hit after the looser ones');
      }
      expect(bad).toEqual([]);
    }, 120000);

    it('one exact word finds exactly the entries the index lists under it: no other spelling, no longer word', async () => {
      const S = await engine(root);
      const bad: string[] = [];
      for (const [, t] of pairs.slice(0, 15)) {
        const got = new Set((await S.searchText('"' + t + '"', 100000)).hits.map((h) => h.idx));
        const want = B.entriesOf.get(t)!;
        if (got.size !== want.size || [...want].some((i) => !got.has(i))) bad.push(t + ': ' + got.size + ' vs ' + want.size);
        const loose = new Set((await S.searchText(t, 100000)).hits.map((h) => h.idx));
        if ([...got].some((i) => !loose.has(i))) bad.push(t + ': an exact hit the inexact search misses');
      }
      expect(bad).toEqual([]);
    }, 120000);
  });
}

describe('exact headwords (the spec book)', () => {
  it('only the headwords that are the quoted words; a prefix letter of the headword allowed', async () => {
    const S = await engine(SPEC_DATA);
    const loose = S.suggest('אור', 80).map((s) => s.hw);
    expect(loose).toEqual(expect.arrayContaining(['אור', 'אור הגלוי', 'אור וכלים']));
    expect(S.suggest('"אור"', 80).map((s) => s.hw)).toEqual(['אור']);
    expect(S.suggest('"אהבה"', 80).map((s) => s.idx)).toEqual([75]);
    expect(S.suggest('"אהבה העליונה"', 80).map((s) => s.hw)).toEqual(['האהבה העליונה']);
    expect(S.suggest('"אור הגלו"', 80)).toEqual([]);      // no completion
    expect(S.suggest('"אר"', 80)).toEqual([]);            // no other spelling
  });
});

realBook('the spec book', SPEC_DATA, 30);
if (hasFull) {
  realBook('the full book', FULL_DATA, 40);

  // The user's own example. רמח"ל is in the book; whatever the book holds, every result holds both words as written
  // (לשם, not שם), and the closest come first.
  describe('exact search: the user\'s example on the full book', () => {
    it('"לשם רמחל"', async () => {
      const B = readBook(FULL_DATA);
      const S = await engine(FULL_DATA);
      const r = await S.searchText('"לשם רמחל"', 100000);
      const lshm = B.entriesOf.get('לשמ') || new Set<number>(), rmhl = B.entriesOf.get('רמחל') || new Set<number>();
      expect(rmhl.size).toBeGreaterThan(0);
      for (const h of r.hits) {
        expect(lshm.has(h.idx), h.id).toBe(true);
        expect(rmhl.has(h.idx), h.id).toBe(true);
      }
      const both = [...lshm].filter((i) => rmhl.has(i));
      expect(r.total).toBe(both.length);
      const loose = await S.searchText('לשם רמחל', 100000);
      console.log('  "לשם רמחל": exact ' + r.total + ' entries (nearest ' + (r.hits[0] ? r.hits[0].near : '-') + '), inexact ' + loose.total);
      expect(loose.total).toBeGreaterThanOrEqual(r.total);
    }, 60000);
  });
}
