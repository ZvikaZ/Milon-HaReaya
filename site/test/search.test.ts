// Layer 2: the search engine's behaviour (search.ts), on the book's own data: the queries are generated from its
// headwords and its index (seeded, the seed in the test names), on the spec book and, when parser/webdata is
// there, on the full book (docs/site-tests.md, "Search behaviour").
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterAll, describe, expect, it } from 'vitest';
import { FULL_DATA, SPEC_DATA, hasFull, net } from './setup';

type HeadRow = [string, string, number, number];
type Post = [number, number, number];   // entry, field (0 head, 1 body, 2 footnote, 3 source), weight
const SEED = 20261117;

function rng(seed: number) {
  let s = seed >>> 0;
  return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296;
}
function sample<T>(arr: T[], n: number, seed: number): T[] {
  const r = rng(seed), a = arr.slice(), out: T[] = [];
  while (a.length && out.length < n) out.push(a.splice(Math.floor(r() * a.length), 1)[0]);
  return out;
}

const books = new Map<string, ReturnType<typeof readBook>>();
function readBook(root: string) {
  const read = (rel: string) => JSON.parse(fs.readFileSync(path.join(root, rel), 'utf8'));
  const heads: HeadRow[] = read('search/heads.json');
  const stop: string[] = read('search/stop.json');
  const terms = new Map<string, Post[]>();
  for (const code of read('search/manifest.json') as string[]) {
    const obj = read('search/' + code + '.json') as Record<string, Post[]>;
    for (const t of Object.keys(obj)) terms.set(t, obj[t]);
  }
  const idxOfKey = new Map<string, Set<number>>();
  for (const r of heads) if (r[3] === 0) { const s = idxOfKey.get(r[0]) || new Set(); s.add(r[2]); idxOfKey.set(r[0], s); }
  return { heads, stop, terms, idxOfKey };
}
const book = (root: string) => { if (!books.has(root)) books.set(root, readBook(root)); return books.get(root)!; };

async function engine(root: string) {
  net.root = root;
  const S = await import('../src/search');
  const D = await import('../src/data');
  await Promise.all([S.loadHeads(), D.loadIndex(), D.loadToc()]);
  return S;
}
const ids = (hits: { idx: number }[]) => new Set(hits.map((h) => h.idx));
const shardsFetched = () => net.log.filter((u) => /\/search\/[0-9a-f]+\.json/.test(u)).length;

function suite(name: string, root: string, nHeads: number, nTerms: number) {
  describe('search: ' + name + ' (seed ' + SEED + ')', () => {
    const B = book(root);
    const keys = sample([...B.idxOfKey.keys()], nHeads, SEED);
    const single = keys.filter((k) => k.indexOf(' ') < 0);
    const body = [...B.terms.entries()].filter(([t, ps]) =>
      t[0] !== '~' && t.length >= 3 && !B.stop.includes(t) && ps.length <= 150 && ps.some((p) => p[1] === 1));
    const bodyTerms = sample(body, nTerms, SEED + 1);

    it('the exact headword comes first', async () => {
      const S = await engine(root);
      const bad = keys.filter((k) => { const s = S.suggest(k, 8); return !s.length || !B.idxOfKey.get(k)!.has(s[0].idx); });
      expect(bad).toEqual([]);
    });

    it('a headword typed all but its last letter is suggested', async () => {
      const S = await engine(root);
      const bad = keys.filter((k) => k.length >= 4).filter((k) => {
        const got = ids(S.suggest(k.slice(0, -1), 100000));
        return ![...B.idxOfKey.get(k)!].some((i) => got.has(i));
      });
      expect(bad).toEqual([]);
    });

    it('a prefix letter before a headword still finds it', async () => {
      const S = await engine(root);
      const bad: string[] = [];
      for (const k of single.filter((x) => x.length >= 2)) {
        for (const p of ['ו', 'ה', 'ב', 'ל', 'מ', 'ש', 'כ', 'וה', 'שב']) {
          const got = ids(S.suggest(p + k, 100000));
          if (![...B.idxOfKey.get(k)!].some((i) => got.has(i))) bad.push(p + '+' + k);
        }
      }
      expect(bad).toEqual([]);
    });

    it('the other ו/י spelling of a headword finds it, both ways', async () => {
      const S = await engine(root);
      const bad: string[] = [];
      for (const k of single) {
        const sk = k.replace(/[וי]/g, '');
        const other = sk !== k ? sk : k.length >= 2 ? k[0] + 'ו' + k.slice(1) : '';
        if (!other || other.replace(/[וי]/g, '').length < 2) continue;
        const got = ids(S.suggest(other, 100000));
        if (![...B.idxOfKey.get(k)!].some((i) => got.has(i))) bad.push(k + ' as ' + other);
      }
      expect(bad).toEqual([]);
    });

    it('a word of the text finds every entry that has it', async () => {
      const S = await engine(root);
      const bad: string[] = [];
      for (const [t, ps] of bodyTerms) {
        const got = ids((await S.searchText(t, 100000)).hits);
        const missed = ps.filter((p) => !got.has(p[0]));
        if (missed.length) bad.push(t + ': ' + missed.length + ' of ' + ps.length);
      }
      expect(bad).toEqual([]);
    });

    it('a word only in a footnote is found', async () => {
      const S = await engine(root);
      const fnOnly = sample([...B.terms.entries()].filter(([t, ps]) =>
        t[0] !== '~' && t.length >= 3 && !B.stop.includes(t) && ps.length <= 60 && ps.every((p) => p[1] === 2)), 15, SEED + 2);
      expect(fnOnly.length).toBeGreaterThan(0);
      for (const [t, ps] of fnOnly) {
        const got = ids((await S.searchText(t, 100000)).hits);
        expect(ps.every((p) => got.has(p[0])), t).toBe(true);
      }
    });

    it('two words: every result has both', async () => {
      const S = await engine(root);
      const byEntry = new Map<number, string[]>();
      for (const [t, ps] of body) for (const p of ps) if (p[1] === 1) { const l = byEntry.get(p[0]) || []; l.push(t); byEntry.set(p[0], l); }
      const pairs = sample([...byEntry.entries()].filter(([, l]) => l.length >= 2), 12, SEED + 4)
        .map(([e, l]) => [e, sample(l, 2, e)] as [number, string[]]);
      for (const [e, [t1, t2]] of pairs) {
        const both = await S.searchText(t1 + ' ' + t2, 100000);
        const a = ids((await S.searchText(t1, 100000)).hits), b = ids((await S.searchText(t2, 100000)).hits);
        expect(ids(both.hits).has(e), t1 + ' ' + t2).toBe(true);
        for (const h of both.hits) expect(a.has(h.idx) && b.has(h.idx), t1 + ' ' + t2 + ': ' + h.id).toBe(true);
      }
    });

    it('a stop word in a query is ignored', async () => {
      const S = await engine(root);
      if (!B.stop.length) return;
      for (const [t] of bodyTerms.slice(0, 8)) {
        const a = (await S.searchText(t, 100000)).hits.map((h) => h.idx).sort();
        const b = (await S.searchText(B.stop[0] + ' ' + t, 100000)).hits.map((h) => h.idx).sort();
        expect(b, B.stop[0] + ' ' + t).toEqual(a);
      }
    });

    it('nonsense, a single letter and punctuation find nothing and do not throw', async () => {
      const S = await engine(root);
      for (const q of ['קקקקזזזזטטט', 'א', '!!!', '', '   ', '״', '⁦⁩', '(((']) {
        const r = await S.searchText(q);
        expect(r.total, JSON.stringify(q)).toBe(0);
        if (q !== 'א') expect(S.suggest(q).length, JSON.stringify(q)).toBe(0);
      }
      // one letter typed already suggests headwords (the walk is capped, the list is short)
      expect(S.suggest('א').length).toBeGreaterThan(0);
      expect(S.suggest('א').length).toBeLessThanOrEqual(8);
    });

    it('the highlighter marks the matched words and no others', async () => {
      const S = await engine(root);
      for (const [t] of bodyTerms.slice(0, 10)) {
        const r = await S.searchText(t);
        expect(r.match(t), t).toBe(true);
        expect(r.match('ו' + t), 'ו' + t).toBe(true);
        expect(r.match('קקקקזזזז'), t).toBe(false);
      }
    });

    it('fetches few shards per word (deterministic cost)', async () => {
      const S = await engine(root);
      let worst = 0;
      for (const [t] of bodyTerms) {
        const before = shardsFetched();
        await S.searchText(t);
        worst = Math.max(worst, shardsFetched() - before);
      }
      console.log('  ' + name + ': at most ' + worst + ' shard files fetched for a one-word query');
      expect(worst).toBeLessThanOrEqual(5);
    });
  });
}

suite('the spec book', SPEC_DATA, 1000, 60);
if (hasFull) suite('the full book', FULL_DATA, 300, 80);

// A book of six entries holding one word in known places: the ranking rule alone, without the real book's prefix
// expansions (on the real book nearly every word's results also come through its expansions).
describe('search ranking (a made-up book)', () => {
  const W = 'זהב';
  const made: string[] = [];
  afterAll(() => { for (const d of made) fs.rmSync(d, { recursive: true, force: true }); });
  function makeBook(posts: Post[], front = false): string {
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-rank-'));
    made.push(dir);
    const put = (rel: string, obj: unknown) => {
      fs.mkdirSync(path.dirname(path.join(dir, rel)), { recursive: true });
      fs.writeFileSync(path.join(dir, rel), JSON.stringify(obj));
    };
    const n = 6;
    put('toc.json', { built: 'rank', sections: [{ sec: 0, title: 'S', short: 'S', kind: front ? 'front' : 'dict',
      chunks: [{ file: 'chunks/000.html', letter: null, first: null, last: null, count: n, e0: 0 }] }] });
    put('index/entries.json', Array.from({ length: n }, (_, i) => ['S/e' + i, 'ערך ' + i, 0, 0, 0]));
    put('search/manifest.json', [hexOf(W)]);
    put('search/' + hexOf(W) + '.json', { [W]: posts });
    put('search/stop.json', []);
    put('search/heads.json', []);
    put('snip/000.json', Array.from({ length: n }, (_, i) => 'snippet ' + i));
    return dir;
  }
  const hexOf = (t: string) => Array.from(t.slice(0, 2)).map((c) => c.codePointAt(0)!.toString(16).padStart(4, '0')).join('');

  it('the headword first, then the body, a footnote, a source', async () => {
    const S = await engine(makeBook([[0, 3, 1], [1, 2, 1], [2, 1, 1], [3, 0, 1]]));
    const r = await S.searchText(W);
    expect(r.hits.map((h) => h.idx)).toEqual([3, 2, 1, 0]);
  });

  it('the word behind a prefix letter in the body ties with the word as written in a footnote', async () => {
    const S = await engine(makeBook([[4, 1, 0.5], [5, 2, 1]]));
    const r = await S.searchText(W);
    expect(r.hits.map((h) => h.idx)).toEqual([4, 5]);
    expect(r.hits[0].score).toBeCloseTo(r.hits[1].score);
  });

  it('the front matter (weight 0.6) ranks below the dictionary for the same place', async () => {
    const S = await engine(makeBook([[0, 1, 0.6], [1, 1, 1]]));
    const r = await S.searchText(W);
    expect(r.hits.map((h) => h.idx)).toEqual([1, 0]);
  });
});

describe('search failures', () => {
  it('a shard that failed is fetched again by the next search', async () => {
    const S = await engine(SPEC_DATA);
    const [t] = sample([...book(SPEC_DATA).terms.keys()].filter((x) => x[0] !== '~' && x.length >= 3), 1, SEED);
    net.fail = (rel) => rel.startsWith('search/') && !/heads|stop|manifest/.test(rel);
    const first = await S.searchText(t);
    expect(first.total).toBe(0);
    net.fail = null;
    const second = await S.searchText(t);
    expect(second.total).toBeGreaterThan(0);
  });

  it('heads.json that failed is fetched again', async () => {
    net.fail = (rel) => rel === 'search/heads.json';
    const S = await import('../src/search');
    await S.loadHeads();
    expect(S.headsReady()).toBe(false);
    net.fail = null;
    await S.loadHeads();
    expect(S.headsReady()).toBe(true);
  });

  it('two letters no term starts with are not fetched (the manifest)', async () => {
    const S = await engine(SPEC_DATA);
    const manifest: string[] = JSON.parse(fs.readFileSync(path.join(SPEC_DATA, 'search/manifest.json'), 'utf8'));
    const q = 'qzqz';
    expect(manifest).not.toContain(S.hex2(q));
    await S.searchText(q);
    expect(net.log.some((u) => u.indexOf(S.hex2(q)) >= 0)).toBe(false);
  });
});
