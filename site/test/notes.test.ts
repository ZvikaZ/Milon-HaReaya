// A reader, 18/11/2026: "the search doesn't work in the notes: search the notes too; weight: headword high, text
// medium, note low; and always show the matching text in the result". Words found only in footnotes, on the spec
// book and (when parser/webdata is there) the full book.
import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { FULL_DATA, SPEC_DATA, hasFull, net } from './setup';

const read = (root: string, rel: string) => JSON.parse(fs.readFileSync(path.join(root, rel), 'utf8'));

// terms of 4 letters or more whose every posting is in a footnote (field 2), in 1-3 entries
function noteOnly(root: string, max = 40): string[] {
  const out: string[] = [];
  for (const code of read(root, 'search/manifest.json') as string[]) {
    const obj = read(root, 'search/' + code + '.json') as Record<string, [number, number, number][]>;
    for (const [t, ps] of Object.entries(obj)) {
      if (t[0] === '~' || !/^[א-ת]{4,}$/.test(t)) continue;
      const ents = new Set(ps.map((p) => p[0]));
      if (ps.every((p) => p[1] === 2) && ents.size <= 3) out.push(t);
    }
  }
  return out.sort().slice(0, max);
}

function suite(name: string, root: string) {
  describe('notes: ' + name, () => {
    it('a word found only in footnotes finds its entries', async () => {
      net.root = root;
      const S = await import('../src/search');
      const D = await import('../src/data');
      await Promise.all([S.loadHeads(), D.loadIndex(), D.loadToc()]);
      const words = noteOnly(root);
      expect(words.length).toBeGreaterThan(5);
      const missed: string[] = [];
      for (const w of words) {
        const r = await S.searchText(w);
        if (!r.total) missed.push(w);
      }
      console.log('  ' + name + ': ' + words.length + ' note-only words, not found: ' + missed.length + ' ' + missed.slice(0, 5).join(', '));
      expect(missed).toEqual([]);
    }, 20_000);   // the full book's 40 searches: 5.2 s on a busy machine (21/11/2026)
  });
}

suite('the spec book', SPEC_DATA);
if (hasFull) suite('the full book', FULL_DATA);
