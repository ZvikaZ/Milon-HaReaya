// #9 (docs/plan-typos.md): one typo in a headword, and "did you mean…" when the text finds nothing. The edit itself
// on made-up words; the engine on the spec book and, when parser/webdata is there, on the full book, with typos
// generated from the book's own headwords and terms (seeded, the seed in the test names).
import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it, vi } from 'vitest';
import { FULL_DATA, SPEC_DATA, hasFull, net } from './setup';
import { edit1, shown } from '../src/fuzzy';

type HeadRow = [string, string, number, number];
const SEED = 20261118;
const LETTERS = 'אבגדהוזחטיכלמנסעפצקרשת';

function rng(seed: number) {
  let s = seed >>> 0;
  return () => (s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296;
}
function sample<T>(arr: T[], n: number, seed: number): T[] {
  const r = rng(seed), a = arr.slice(), out: T[] = [];
  while (a.length && out.length < n) out.push(a.splice(Math.floor(r() * a.length), 1)[0]);
  return out;
}

// one typo in `w`, at a seeded place and of a seeded kind: a letter for another, a letter dropped, one added, two
// side by side swapped (spaces are never touched); null when the word gives none
function typo(w: string, seed: number): string | null {
  const r = rng(seed);
  for (let tries = 0; tries < 10; tries++) {
    const kind = Math.floor(r() * 4), p = Math.floor(r() * w.length);
    const other = () => { let c = w[p]; while (c === w[p]) c = LETTERS[Math.floor(r() * LETTERS.length)]; return c; };
    if (w[p] === ' ') continue;
    if (kind === 0) return w.slice(0, p) + other() + w.slice(p + 1);
    if (kind === 1) return w.slice(0, p) + w.slice(p + 1);
    if (kind === 2) return w.slice(0, p) + LETTERS[Math.floor(r() * LETTERS.length)] + w.slice(p);
    if (p + 1 < w.length && w[p + 1] !== ' ' && w[p + 1] !== w[p]) return w.slice(0, p) + w[p + 1] + w[p] + w.slice(p + 2);
  }
  return null;
}

const read = (root: string, rel: string) => JSON.parse(fs.readFileSync(path.join(root, rel), 'utf8'));
function readBook(root: string) {
  const heads: HeadRow[] = read(root, 'search/heads.json');
  const stop: string[] = read(root, 'search/stop.json');
  const terms = new Map<string, number>();     // term -> entries
  for (const code of read(root, 'search/manifest.json') as string[]) {
    const obj = read(root, 'search/' + code + '.json') as Record<string, [number, number, number][]>;
    for (const t of Object.keys(obj)) if (t[0] !== '~') terms.set(t, new Set(obj[t].map((p) => p[0])).size);
  }
  const keys = [...new Set(heads.filter((r) => r[3] === 0).map((r) => r[0]))];
  return { heads, stop, terms, keys, allKeys: heads.map((r) => r[0]) };
}

async function engine(root: string) {
  net.root = root;
  const S = await import('../src/search');
  const D = await import('../src/data');
  await Promise.all([S.loadHeads(), D.loadIndex(), D.loadToc()]);
  const V = await import('../src/searchview');
  return { S, V };
}

describe('the edit (fuzzy.ts)', () => {
  it('one edit of each kind, and what each costs', () => {
    expect(edit1('אהבה', 'אהבה', true)).toBe(0);
    expect(edit1('אהבע', 'אהבה', true)).toBe(1);            // a letter for another
    expect(edit1('תבע', 'טבע', true)).toBe(0.5);             // ט/ת sound alike
    expect(edit1('חסד', 'כסד', true)).toBe(0.5);             // כ/ח
    expect(edit1('אחבה', 'אהבה', true)).toBe(1);             // ח/ה: not a pair
    expect(edit1('אהבבה', 'אהבה', true)).toBe(1);            // a letter too many
    expect(edit1('אהה', 'אהבה', true)).toBe(1);              // a letter too few
    expect(edit1('אבהה', 'אהבה', true)).toBe(1);             // two side by side swapped
    expect(edit1('תיקון', 'תקון', true)).toBe(0.5);          // a י too many
    expect(edit1('אהבההעליונה', 'אהבה העליונה', true)).toBe(1);   // a space missing
  });

  it('two edits are not one', () => {
    expect(edit1('אבגד', 'אהבה', true)).toBe(-1);
    expect(edit1('בהאה', 'אהבה', true)).toBe(-1);            // a swap of letters apart
    expect(edit1('אה', 'אהבה', true)).toBe(-1);
  });

  it('the whole key, or its beginning', () => {
    expect(edit1('אהב', 'אהבה', false)).toBe(0);
    expect(edit1('אהב', 'אהבה', true)).toBe(1);
    expect(edit1('אחב', 'אהבה העליונה', false)).toBe(1);
    expect(edit1('אחב', 'אהבה העליונה', true)).toBe(-1);
    expect(edit1('אהבז', 'אהבה', false)).toBe(1);
    expect(edit1('אהבהז', 'אהבה', false)).toBe(1);          // a letter too many at the end
  });

  it('a word is shown with its last letter in its final form, and normalizes back to itself', () => {
    expect(shown('שלומ עליכמ')).toBe('שלום עליכם');
    expect(shown('ממנו')).toBe('ממנו');
    expect(shown('ארצ כנענ')).toBe('ארץ כנען');
  });
});

function suite(name: string, root: string, nHeads: number, nTerms: number) {
  describe('typos: ' + name + ' (seed ' + SEED + ')', () => {
    const B = readBook(root);
    const keySet = new Set(B.allKeys);
    const begins = (t: string) => B.allKeys.some((k) => k.indexOf(t) === 0);

    // test 2: a typo of a headword (4 letters or more) the rules as typed do not find; it is among the rows shown
    it('a headword with one typo is among the rows shown, under "בכתיב קרוב"', async () => {
      const { S, V } = await engine(root);
      const cands = sample(B.keys.filter((k) => k.replace(/ /g, '').length >= 4), nHeads, SEED);
      let tried = 0, shownOk = 0;
      const missed: string[] = [];
      for (const [i, k] of cands.entries()) {
        const t = typo(k, SEED + i);
        if (!t || keySet.has(t) || begins(t)) continue;
        const s = S.suggest(t, 80);
        if (s.some((x) => !x.fuzzy)) continue;           // found as typed (another spelling, a prefix letter)
        tried++;
        const rows = V.headRows(t);
        expect(rows.length, t).toBeLessThanOrEqual(3);
        if (rows.some((g) => S.normalize(g.hw).join(' ') === k)) shownOk++; else missed.push(k + ' as ' + t);
      }
      const frac = shownOk / tried;
      console.log('  ' + name + ': ' + tried + ' of ' + cands.length + ' typos go the fuzzy way; the headword shown for '
        + Math.round(frac * 100) + '%' + (missed.length ? '; missed e.g. ' + missed.slice(0, 4).join(', ') : ''));
      expect(tried / cands.length).toBeGreaterThanOrEqual(0.7);
      expect(frac).toBeGreaterThanOrEqual(0.8);
    });

    // test 3: a found headword never has a fuzzy row beside it; in quotes a typo finds nothing
    it('exact first: no fuzzy row where the query is found, none at all in quotes', async () => {
      const { S } = await engine(root);
      for (const k of sample(B.keys, 60, SEED + 1)) expect(S.suggest(k, 80).some((x) => x.fuzzy), k).toBe(false);
      let fuzzyRows = 0;
      for (const [i, k] of sample(B.keys.filter((x) => x.length >= 5), 30, SEED + 2).entries()) {
        const t = typo(k, SEED + 100 + i);
        if (!t || keySet.has(t) || begins(t)) continue;
        if (S.suggest(t, 80).some((x) => x.fuzzy)) fuzzyRows++;
        expect(S.suggest('"' + t + '"', 80), t).toEqual([]);
      }
      expect(fuzzyRows).toBeGreaterThan(0);            // the same typos do give fuzzy rows unquoted
    });

    // test 4: nonsense is far from every headword
    it('nonsense still suggests nothing', async () => {
      const { S } = await engine(root);
      for (const q of ['קקקקזזזזטטט', 'זזזקקקטטט', '!!!', '', '״']) expect(S.suggest(q).length, q).toBe(0);
    });

    // test 6: "did you mean"
    it('a word of the text with one typo: "did you mean" gives it, and every suggestion finds something', async () => {
      const { S } = await engine(root);
      const pool = [...B.terms.keys()].filter((t) => /^[א-ת]+$/.test(t) && t.length >= 5 && !B.stop.includes(t));
      const cands = sample(pool, nTerms, SEED + 3);
      let tried = 0, found = 0;
      const missed: string[] = [];
      for (const [i, w] of cands.entries()) {
        const t = typo(w, SEED + 200 + i);
        if (!t || B.terms.has(t)) continue;
        if (await S.countText(t)) continue;             // the typo finds something as typed
        tried++;
        const dym = await S.didYouMean(t);
        expect(dym.length, t).toBeLessThanOrEqual(3);
        for (const s of dym) expect(await S.countText(s), t + ' → ' + s).toBeGreaterThan(0);
        if (dym.some((s) => S.normalize(s).join(' ') === w)) found++; else missed.push(w + ' as ' + t + ' → ' + dym.join('/'));
        if (i < 3) {
          expect(await S.didYouMean(w), w).toEqual([]);                // it finds something
          expect(await S.didYouMean('"' + t + '"'), t).toEqual([]);    // exact: never corrected
        }
      }
      const frac = found / tried;
      console.log('  ' + name + ': ' + tried + ' of ' + cands.length + ' typos find nothing; the word suggested for '
        + Math.round(frac * 100) + '%' + (missed.length ? '; missed e.g. ' + missed.slice(0, 3).join(', ') : ''));
      expect(tried / cands.length).toBeGreaterThanOrEqual(0.7);
      expect(frac).toBeGreaterThanOrEqual(0.7);
    });

    // 18/11: "אחבה" offered החבה and אחוה (half-cost pairs) before אהבה, a word far more common
    it('"did you mean" puts a common word before rare ones a cheaper edit away', async () => {
      if (!B.terms.has('אהבה') || !B.terms.has('החבה')) return;
      const { S } = await engine(root);
      const dym = await S.didYouMean('אחבה');
      expect(dym[0], dym.join('/')).toBe('אהבה');
    });

    it('a suggestion normalizes back to the terms it was made of', async () => {
      const { S } = await engine(root);
      for (const t of sample([...B.terms.keys()].filter((x) => /^[א-ת]+$/.test(x)), 300, SEED + 4)) {
        expect(S.normalize(shown(t)).join(' '), t).toBe(t);
      }
    });

    it('"did you mean" fetches only the terms of the word\'s length and its neighbours', async () => {
      const { S } = await engine(root);
      const pool = [...B.terms.keys()].filter((t) => /^[אגדזחטינסעפצקרת][א-ת]{4,}$/.test(t));   // no prefix letter first
      for (const [i, w] of sample(pool, 10, SEED + 5).entries()) {
        const t = typo(w, SEED + 300 + i);
        if (!t || B.terms.has(t) || 'והבלמשכ'.indexOf(t[0]) >= 0 || await S.countText(t)) continue;
        const from = net.log.length;
        await S.didYouMean(t);
        const got = net.log.slice(from).map((u) => /\/search\/terms\/(\w+)\.json/.exec(u)).filter(Boolean).map((m) => m![1]);
        const n = t.length;
        for (const g of got) expect(['manifest', String(n - 1), String(n), String(n + 1)], t).toContain(g);
      }
    });
  });
}

suite('the spec book', SPEC_DATA, 60, 60);
if (hasFull) suite('the full book', FULL_DATA, 300, 120);

describe('typos: failures and speed', () => {
  it('a terms file that failed gives no suggestion, and is fetched again by the next search', async () => {
    const B = readBook(SPEC_DATA);
    const { S } = await engine(SPEC_DATA);
    // a typo of a term of the spec book that finds nothing, and has a suggestion
    let t: string | null = null;
    for (const [i, x] of sample([...B.terms.keys()].filter((y) => /^[א-ת]{5,}$/.test(y)), 50, SEED + 6).entries()) {
      const y = typo(x, SEED + 400 + i);
      if (y && !B.terms.has(y) && !(await S.countText(y)) && (await S.didYouMean(y)).length) { t = y; break; }
    }
    expect(t).not.toBeNull();
    vi.resetModules();                                   // nothing cached
    const fresh = (await engine(SPEC_DATA)).S;
    net.fail = (rel) => rel.startsWith('search/terms/');
    expect(await fresh.didYouMean(t!)).toEqual([]);
    net.fail = null;
    expect((await fresh.didYouMean(t!)).length).toBeGreaterThan(0);
  });

  it('the fuzzy headwords are quick on the full book (a warm engine)', async () => {
    if (!hasFull) return;
    const B = readBook(FULL_DATA);
    const { S } = await engine(FULL_DATA);
    const qs = sample(B.keys.filter((k) => k.length >= 5), 50, SEED + 7).map((k, i) => typo(k, SEED + 500 + i)!).filter(Boolean);
    S.suggest(qs[0], 80);
    const t0 = performance.now();
    for (const q of qs) S.suggest(q, 80);
    const avg = (performance.now() - t0) / qs.length;
    console.log('  the full book: a typo\'s headwords in ' + avg.toFixed(2) + ' ms on average');
    expect(avg).toBeLessThan(25);
  });
});
