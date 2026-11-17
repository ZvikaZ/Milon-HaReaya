// Layer 2: Python and TypeScript agree. A query is normalized in the browser exactly as webber.py normalized the
// book, or a word in the book is never found. normalize.json is webber's output on crafted strings
// (parser/qa/web_fixtures.py); heads.json and the shards are checked on the spec book, and on the full book when
// parser/webdata and site/test/local/full-heads.json are there.
import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { FULL_DATA, SPEC_DATA, hasFull } from './setup';
import { hex2, lower, normalize, skeleton, variants } from '../src/search';

type Case = { in: string; normalize: string[]; tokens: { t: string; variants: string[]; skeleton: string | null; hex2: string }[] };
const contract: Case[] = JSON.parse(fs.readFileSync(path.join(__dirname, 'fixtures/normalize.json'), 'utf8'));
const show = (s: string) => JSON.stringify(s) + ' [' + Array.from(s).map((c) => c.codePointAt(0)!.toString(16)).join(' ') + ']';

describe('normalization contract (webber.py)', () => {
  it('has the crafted cases', () => { expect(contract.length).toBeGreaterThan(60); });
  for (const c of contract) {
    it('normalize ' + show(c.in), () => {
      expect(normalize(c.in)).toEqual(c.normalize);
      for (const t of c.tokens) {
        expect(variants(t.t), 'variants ' + t.t).toEqual(t.variants);
        expect(skeleton(t.t), 'skeleton ' + t.t).toEqual(t.skeleton);
        expect(hex2(t.t), 'hex2 ' + t.t).toEqual(t.hex2);
      }
    });
  }
});

type HeadRow = [string, string, number, number];
const jsCmp = (a: HeadRow, b: HeadRow) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[3] - b[3] || a[2] - b[2]);

function indexParity(name: string, data: string, headsFile: string) {
  describe('index parity: ' + name, () => {
    const heads: HeadRow[] = JSON.parse(fs.readFileSync(path.join(data, 'search/heads.json'), 'utf8'));
    const texts: [number, string][] = JSON.parse(fs.readFileSync(headsFile, 'utf8'));

    it("heads.json is sorted in JavaScript's string order too", () => {
      const bad: string[] = [];
      for (let i = 1; i < heads.length; i++) if (jsCmp(heads[i - 1], heads[i]) > 0) bad.push(heads[i - 1][0] + ' > ' + heads[i][0]);
      expect(bad).toEqual([]);
    });

    it('every key is found by the binary search', () => {
      const missed = heads.filter((r) => heads[lower(heads, r[0])][0] !== r[0]).map((r) => r[0]);
      expect(missed).toEqual([]);
    });

    it("a headword's key is the TypeScript normalization of its text; its variant keys are the TypeScript variants", () => {
      const byIdx = new Map<number, HeadRow[]>();
      for (const r of heads) { const l = byIdx.get(r[2]) || []; l.push(r); byIdx.set(r[2], l); }
      const bad: string[] = [];
      for (const [idx, text] of texts) {
        const toks = normalize(text);
        const rows = byIdx.get(idx) || [];
        if (!toks.length) { if (rows.length) bad.push(idx + ': no tokens in TS, rows in Python'); continue; }
        const key = toks.join(' ');
        const own = rows.filter((r) => r[3] === 0).map((r) => r[0]);
        if (own.length !== 1 || own[0] !== key) bad.push(idx + ': ' + show(text) + ' TS ' + key + ' / Python ' + own.join('|'));
        const want = new Set(variants(toks[0]).map((v) => [v].concat(toks.slice(1)).join(' ')));
        want.delete(key);
        const got = new Set(rows.filter((r) => r[3] === 1).map((r) => r[0]));
        for (const k of want) if (!got.has(k) && !own.includes(k)) bad.push(idx + ': variant ' + k + ' missing');
        for (const k of got) if (!want.has(k)) bad.push(idx + ': variant ' + k + ' not made by TS');
      }
      expect(bad.slice(0, 20)).toEqual([]);
    });

    it("every shard term is a fixed point of the TypeScript normalization, in the shard its name says", () => {
      const dir = path.join(data, 'search');
      const manifest: string[] = JSON.parse(fs.readFileSync(path.join(dir, 'manifest.json'), 'utf8'));
      const bad: string[] = [];
      for (const code of manifest) {
        const obj: Record<string, unknown> = JSON.parse(fs.readFileSync(path.join(dir, code + '.json'), 'utf8'));
        // the prefix walk binary-searches Object.keys(): it must come back sorted in JS order (true while no term
        // looks like an array index, which JS would put first)
        const keys = Object.keys(obj);
        for (let i = 1; i < keys.length; i++) if (!(keys[i - 1] < keys[i])) bad.push(code + ': keys out of order at ' + keys[i]);
        for (const term of keys) {
          const t = term.replace(/^~/, '');
          if (hex2(t) !== code) bad.push(term + ' in ' + code);
          const n = normalize(t);
          if (n.length !== 1 || n[0] !== t) bad.push(show(term) + ' -> ' + n.join('|'));
          if (term[0] === '~' && /[וי]/.test(t)) bad.push(term + ': a skeleton with ו/י');
        }
      }
      expect(bad.slice(0, 20)).toEqual([]);
    });

    it('the stoplist is of the candidates and short', () => {
      const stop: string[] = JSON.parse(fs.readFileSync(path.join(data, 'search/stop.json'), 'utf8'));
      expect(stop.length).toBeLessThanOrEqual(40);
      for (const w of stop) expect(normalize(w)).toEqual([w]);
    });
  });
}

indexParity('the spec book', SPEC_DATA, path.join(__dirname, 'fixtures/spec-heads.json'));
const fullHeads = path.join(__dirname, 'local/full-heads.json');
if (hasFull && fs.existsSync(fullHeads)) indexParity('the full book', FULL_DATA, fullHeads);
else describe.skip('index parity: the full book (no parser/webdata or site/test/local/full-heads.json)', () => { it('skipped', () => {}); });
