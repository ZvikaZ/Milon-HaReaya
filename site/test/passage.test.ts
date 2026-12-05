// F8 + #60 (docs/plan-result-text.md): a search result shows the entry's opening words and the words found, in the
// text or in a note. The matchers follow the index's rules (search.ts tokenCounts against webber's search()); the
// passage is chosen and cut by shownOf. Made-up texts for the rules; the spec and the full book against an oracle
// that is the index itself (the shards' postings), not the matcher.
import fs from 'node:fs';
import path from 'node:path';
import { describe, expect, it } from 'vitest';
import { FULL_DATA, SPEC_DATA, hasFull, net } from './setup';

type S = typeof import('../src/search');
const load = () => import('../src/search') as Promise<S>;
const read = (root: string, rel: string) => JSON.parse(fs.readFileSync(path.join(root, rel), 'utf8'));
const fill = (n: number, w = 'מלה') => Array.from({ length: n }, (_, i) => w + i).join(' ');

async function predsFor(S: S, q: string) {
  return S.predsOf(await S.prepareQuery(q));
}
// the words of a Shown that count for the query (opening and passage)
const marked = (s: { lead: string; pass: string | null }, f: (w: string) => unknown) =>
  (s.lead + ' ' + (s.pass || '')).split(/\s+/).filter((w) => w && f(w));

describe('the matchers: the index\'s rules', () => {
  it('another spelling behind a prefix letter of the text: רשם marks הרושם, חוכמה marks והחכמה', async () => {
    const S = await load();
    expect((await predsFor(S, 'רשם'))[0]('הרושם')).toBe(1);
    expect((await predsFor(S, 'חוכמה'))[0]('והחכמה')).toBe(1);
    expect((await predsFor(S, 'חוכמה'))[0]('חכמים')).toBe(0);
  });

  it('a stop word is not indexed in the text: a query of stop words alone shows no passage', async () => {
    const S = await load();
    const stop: string[] = read(SPEC_DATA, 'search/stop.json');
    const w = stop.find((t) => t.length >= 2)!;
    const preds = await predsFor(S, w);
    expect(preds[0](w)).toBe(0);
    const s = S.shownOf([fill(5) + ' ' + w + ' ' + fill(5), []], preds);
    expect(s.pass).toBeNull();
  });

  it('an exact word: as written, also behind a prefix letter of the text; never another form', async () => {
    const S = await load();
    const [f] = await predsFor(S, '"לשם"');
    expect(f('לשם')).toBe(2);
    expect(f('ולשם,')).toBe(2);
    expect(f('לשמה')).toBe(0);
    expect(f('שם')).toBe(0);
  });

  it('the word as typed counts more than a looser form: לשם 2, ושם (the query\'s ל taken off) 1', async () => {
    const S = await load();
    const [f] = await predsFor(S, 'לשם');
    expect(f('לשם')).toBe(2);
    expect(f('ולשם')).toBe(2);
    expect(f('ושם')).toBe(1);
    expect(f('שם')).toBe(1);
  });

  // 19/11: an entry opened from "לשם רמח"ל" had its first mark on a bare שם ("לענין שם המאמר")
  it('marks: per query word its strongest form in the stretch; looser forms only where nothing stronger is', async () => {
    const S = await load();
    const preds = await predsFor(S, 'לשם רמח"ל');
    const words = 'לענין שם המאמר ולשם כך כתב הרמח"ל'.split(' ');
    const mk = S.markerFor(preds, words);
    expect(words.filter(mk)).toEqual(['ולשם', 'הרמח"ל']);
    const loose = 'לענין שם המאמר וכתב הרמח"ל'.split(' ');
    expect(loose.filter(S.markerFor(preds, loose))).toEqual(['שם', 'הרמח"ל']);
  });

  it('the last word, unfinished, counts its completions', async () => {
    const S = await load();
    const [f] = await predsFor(S, 'אמונ');
    expect(f('האמונה')).toBe(2);
  });
});

describe('the passage (shownOf)', () => {
  it('a word far into the text: the opening, "…", the words around it; the window ends 2 words after it', async () => {
    const S = await load();
    const preds = await predsFor(S, 'אמונה');
    const s = S.shownOf([fill(40) + ' האמונה א1 א2 א3 א4 ' + fill(10, 'סוף'), []], preds);
    expect(s.lead.split(' ')).toHaveLength(S.OPENING_WORDS);
    expect(s.leadCut).toBe(true);
    expect(s.cutStart).toBe(true);
    expect(s.pass).toBe('מלה37 מלה38 מלה39 האמונה א1 א2');
    expect(s.cutEnd).toBe(true);
    expect(s.note).toBeUndefined();
  });

  it('a word near the start: one stretch from the start, nothing between', async () => {
    const S = await load();
    const s = S.shownOf([fill(6) + ' אמונה ' + fill(30), []], await predsFor(S, 'אמונה'));
    expect(s.lead).toBe('');
    expect(s.cutStart).toBe(false);
    expect(s.pass!.split(' ').slice(0, 3)).toEqual(['מלה0', 'מלה1', 'מלה2']);
    expect(s.pass!.split(' ')).toContain('אמונה');
  });

  it('two words: the window with both, wherever each also stands alone', async () => {
    const S = await load();
    const preds = await predsFor(S, 'אמונה בטחון');
    const s = S.shownOf([fill(20) + ' אמונה ' + fill(30) + ' בטחון ' + fill(20) + ' האמונה והבטחון ' + fill(20), []], preds);
    expect(s.pass).toContain('האמונה והבטחון');
  });

  // found on the first look at the rows (19/11): "לשם רמח"ל" showed three ושם, the entry's one לשם left out
  it('the word itself beats more of its looser forms', async () => {
    const S = await load();
    const preds = await predsFor(S, 'לשם');
    const s = S.shownOf([fill(20) + ' ושם א ושם ב ושם ' + fill(30) + ' לשם ' + fill(20), []], preds);
    expect(s.pass!.split(' ')).toContain('לשם');
  });

  it('two query words beat one word as typed', async () => {
    const S = await load();
    const preds = await predsFor(S, 'לשם קדושה');
    const s = S.shownOf([fill(20) + ' לשם ' + fill(30) + ' ושם הקדושה ' + fill(20), []], preds);
    expect(s.pass).toContain('ושם הקדושה');
  });

  it('a long stretch between the words found drops the opening (the clamp)', async () => {
    const S = await load();
    const preds = await predsFor(S, 'אמונה בטחון');
    const s = S.shownOf([fill(30) + ' אמונה ' + fill(14) + ' בטחון ' + fill(10), []], preds);
    expect(s.lead).toBe('');
    expect(s.cutStart).toBe(true);
    expect(marked(s, preds[0]).length && marked(s, preds[1]).length).toBeTruthy();
  });

  it('a word only in a note: the note, its number; the text\'s opening above it', async () => {
    const S = await load();
    const s = S.shownOf([fill(30), [['1', fill(5, 'ה')], ['3', fill(12, 'ה') + ' הגאולה ' + fill(3, 'ה')]]], await predsFor(S, 'גאולה'));
    expect(s.note).toBe('3');
    expect(s.pass).toContain('הגאולה');
    expect(s.cutStart).toBe(true);
    expect(s.lead.split(' ')).toHaveLength(S.OPENING_WORDS);
  });

  it('the text beats a note on a tie, and a note with more of the words beats the text', async () => {
    const S = await load();
    const p1 = await predsFor(S, 'גאולה');
    expect(S.shownOf([fill(30) + ' גאולה', [['2', 'גאולה']]], p1).note).toBeUndefined();
    const p2 = await predsFor(S, 'גאולה שלמה');
    expect(S.shownOf([fill(5) + ' גאולה ' + fill(30) + ' שלמה', [['2', 'גאולה שלמה']]], p2).note).toBe('2');
  });

  it('no text, a note match: the note alone, no opening and no "…" before it', async () => {
    const S = await load();
    const s = S.shownOf(['', [['4', 'גאולה ' + fill(3)]]], await predsFor(S, 'גאולה'));
    expect(s.lead).toBe('');
    expect(s.note).toBe('4');
    expect(s.cutStart).toBe(false);
  });

  it('nothing in the text or the notes (a headword match): the opening alone, 18 words', async () => {
    const S = await load();
    const s = S.shownOf([fill(30), [['1', fill(4)]]], await predsFor(S, 'גאולה'));
    expect(s.pass).toBeNull();
    expect(s.lead.split(' ')).toHaveLength(S.WINDOW);
    expect(s.leadCut).toBe(true);
  });

  it('a failed text file gives nothing, and the next try fetches it again', async () => {
    const S = await load();
    const preds = await predsFor(S, 'אמונה');
    net.fail = (rel) => rel.startsWith('text/');
    expect(await S.shownFor([0, 1], preds)).toEqual([null, null]);
    net.fail = null;
    const got = await S.shownFor([0, 1], preds);
    expect(got.every((s) => s !== null)).toBe(true);
  });

  it('a headword row\'s opening words (strict): a failed snip file rejects, and the next try fetches it again', async () => {
    const S = await load();
    net.fail = (rel) => rel.startsWith('snip/');
    await expect(S.snippetsOf([0, 1], true)).rejects.toThrow('snip/000.json');
    expect(await S.snippetsOf([0, 1])).toEqual(['', '']);      // not strict: as entries without a text
    net.fail = null;
    const got = await S.snippetsOf([0, 1], true);
    expect(got.every((s) => s.length > 0)).toBe(true);
  });

  it('prepareQuery fetches no shard: an opened entry\'s marks cost stop.json only', async () => {
    const S = await load();
    await S.prepareQuery('אמונה ובטחון');
    expect(net.log.every((u) => /\/(toc|search\/stop)\.json/.test(u))).toBe(true);
  });
});

// The oracle: a hit's postings, read from the shards, for the very terms the search took for a one-word query (the
// word, its forms behind a prefix letter, its skeleton both ways, and the completions of the word and its forms)
function oracle(root: string, S: S, t: string): Map<number, boolean> {
  const terms = new Set<string>([t].concat(S.variants(t)));
  const sk = S.skeleton(t) || t;
  const pre = t.length >= 3 ? [t].concat(S.variants(t)) : [];
  const out = new Map<number, boolean>();
  const shards = new Map<string, Record<string, [number, number, number][]>>();
  const shard = (code: string) => {
    if (!shards.has(code)) {
      const f = path.join(root, 'search', code + '.json');
      shards.set(code, fs.existsSync(f) ? JSON.parse(fs.readFileSync(f, 'utf8')) : {});
    }
    return shards.get(code)!;
  };
  const take = (term: string) => {
    for (const p of shard(S.hex2(term.replace(/^~/, '')))[term] || []) out.set(p[0], (out.get(p[0]) || false) || p[1] > 0);
  };
  terms.forEach(take);
  if (sk.length >= 2) { take('~' + sk); if (sk !== t) take(sk); }
  for (const p of pre) for (const k of Object.keys(shard(S.hex2(p)))) if (k !== p && k.indexOf(p) === 0) take(k);
  return out;
}

// a seeded choice of the book's text words (from text/), 3 letters or more
function sampleWords(root: string, S: S, n: number): string[] {
  const files = fs.readdirSync(path.join(root, 'text')).sort();
  const all: string[] = [];
  for (const f of files) for (const [text] of read(root, 'text/' + f) as [string, unknown][]) {
    for (const t of S.normalize(text)) if (/^[א-ת]{3,}$/.test(t)) all.push(t);
  }
  let seed = 20261119;
  const rnd = () => { seed = (seed * 1103515245 + 12345) % 2147483648; return seed / 2147483648; };
  const out = new Set<string>();
  while (out.size < n && out.size < all.length) out.add(all[Math.floor(rnd() * all.length)]);
  return Array.from(out);
}

function bookSuite(name: string, root: string, n: number) {
  describe('the passage on ' + name, () => {
    it(n + ' words: a hit whose words are in its text or notes shows them; one found by its headword alone shows its opening', async () => {
      net.root = root;
      const S = await load();
      const words = sampleWords(root, S, n);
      let hits = 0, shown = 0;
      const bad: string[] = [];
      for (const w of words) {
        const r = await S.searchText(w);
        const or = oracle(root, S, w);
        const got = await S.shownFor(r.hits.slice(0, 10).map((h) => h.idx), r.preds);
        r.hits.slice(0, 10).forEach((h, k) => {
          const s = got[k];
          if (!s) { bad.push(w + ': ' + h.id + ' no text file'); return; }
          hits++;
          const inText = or.get(h.idx);
          if (inText === undefined) { bad.push(w + ': ' + h.id + ' not in the oracle'); return; }
          if (inText && (s.pass === null || !marked(s, r.match).length)) bad.push(w + ': ' + h.id + ' shows no word found');
          if (!inText && s.pass !== null) bad.push(w + ': ' + h.id + ' a passage for a headword match');
          if (s.pass !== null) shown++;
        });
      }
      console.log('  ' + name + ': ' + words.length + ' words, ' + hits + ' hits, ' + shown + ' with a passage; wrong: ' + bad.length + ' ' + bad.slice(0, 5).join(' | '));
      expect(bad).toEqual([]);
      expect(shown).toBeGreaterThan(hits * 0.5);
    }, 120000);

    it('a word found only in notes: its results show the note, with its number and the word', async () => {
      net.root = root;
      const S = await load();
      const words: string[] = [];
      for (const code of read(root, 'search/manifest.json') as string[]) {
        for (const [t, ps] of Object.entries(read(root, 'search/' + code + '.json') as Record<string, [number, number, number][]>)) {
          if (/^[א-ת]{4,}$/.test(t) && ps.every((p) => p[1] === 2) && words.length < 20) words.push(t);
        }
      }
      expect(words.length).toBeGreaterThan(5);
      for (const w of words) {
        const r = await S.searchText('"' + w + '"');
        expect(r.total, w).toBeGreaterThan(0);
        const s = r.hits[0].shown!;
        expect(s, w).toBeTruthy();
        expect(s.note, w).toBeTruthy();
        expect(marked({ lead: '', pass: s.pass }, r.match).length, w).toBeGreaterThan(0);
      }
    }, 60000);
  });
}

bookSuite('the spec book', SPEC_DATA, 60);
if (hasFull) {
  bookSuite('the full book', FULL_DATA, 200);
  describe('F8\'s case on the full book', () => {
    // A result shows one passage: words apart (one in the text, one in a note: שמות אלהיים/אחד) show the better
    // part. Words the search found side by side are shown together.
    it('"לשם רמח"ל" (exact): every result shows a word found, and both where they stand together', async () => {
      net.root = FULL_DATA;
      const S = await load();
      const r = await S.searchText('"לשם רמח"ל"');
      expect(r.total).toBeGreaterThan(0);
      const got = await S.shownFor(r.hits.map((h) => h.idx), r.preds);
      let close = 0;
      got.forEach((s, k) => {
        const h = r.hits[k];
        expect(s, h.id).toBeTruthy();
        expect(marked(s!, r.match).length, h.id).toBeGreaterThan(0);
        if (h.near <= 3) {
          close++;
          for (const f of r.preds) expect(marked(s!, f).length, h.id).toBeGreaterThan(0);
        }
      });
      expect(close).toBeGreaterThan(0);
    });
  });
}
