// Layer 2: hash routes (route.ts). Every kind of address parses, an entry id survives the trip through the
// address, an unknown address goes home.
import { describe, expect, it } from 'vitest';

const load = (hash = '') => {
  location.hash = hash;   // route.ts reads location.hash when it loads
  return import('../src/route');
};

const IDS = [
  'ערכים כלליים/אהבה',
  'ערכים כלליים/אהבה~2',
  'פתיחה/הקדמה/#3',
  'ערכים כלליים/אהבה~2/#3',
  'ערך עם "מרכאות" ו\'גרש\'',
  'ערך עם ״גרשיים״ ו׳גרש׳',
  'אור־החיים',
  'שני  רווחים   ומעלה',
  'a/b c~10/#12',
  '100%/50% & a=b?c',
];

describe('entry ids in the address', () => {
  for (const id of IDS) {
    it(`round-trips ${JSON.stringify(id)}`, async () => {
      const R = await load();
      const r = R.parse(R.entryHash(id));
      expect(r).toEqual({ name: 'entry', id });
    });
  }

  it('keeps the slash readable and never puts a raw # inside the id', async () => {
    const R = await load();
    const h = R.entryHash('פתיחה/הקדמה/#3');
    expect(h.startsWith('#/e/')).toBe(true);
    expect(h.slice(1)).not.toContain('#');
    expect(h).toContain('/');
  });

  // the user, 17/11/2026: "a link to a footnote, not only to an entry"
  it('a note\'s link: the entry and the note\'s number, for every kind of id', async () => {
    const R = await load();
    for (const id of IDS) {
      expect(R.parse(R.noteHash(id, '3'))).toEqual({ name: 'entry', id, note: '3' });
      location.hash = R.noteHash(id, '12');
      expect(R.parse(location.hash)).toEqual({ name: 'entry', id, note: '12' });
    }
    expect(R.parse('#/e/abc?n=')).toEqual({ name: 'entry', id: 'abc' });
    expect(R.parse('#/e/abc?x=1&n=4')).toEqual({ name: 'entry', id: 'abc', note: '4' });
    expect(R.isReader(R.parse(R.noteHash('a/b', '1')))).toBe(true);
  });

  // F8: an entry opened from a search result carries the query (and the note its words are in)
  it('a result\'s link: the entry, the query and the note, for every kind of id and query', async () => {
    const R = await load();
    for (const id of IDS) {
      for (const q of ['אמונה', '"לשם רמח"ל"', 'a&n=5 ?x#y', 'אור  חדש']) {
        expect(R.parse(R.resultHash(id, q))).toEqual({ name: 'entry', id, q });
        location.hash = R.resultHash(id, q, '7');
        expect(R.parse(location.hash)).toEqual({ name: 'entry', id, q, note: '7' });
      }
    }
  });

  it('survives a real trip through location.hash', async () => {
    const R = await load();
    for (const id of IDS) {
      location.hash = R.entryHash(id);
      expect(R.parse(location.hash)).toEqual({ name: 'entry', id });
    }
  });
});

describe('route kinds', () => {
  it('parses home', async () => {
    const R = await load();
    expect(R.parse('#/')).toEqual({ name: 'home' });
    expect(R.parse('')).toEqual({ name: 'home' });
    expect(R.parse('#')).toEqual({ name: 'home' });
  });

  it('parses the reader at the saved place', async () => {
    const R = await load();
    expect(R.parse('#/read')).toEqual({ name: 'read' });
  });

  it('parses an entry', async () => {
    const R = await load();
    expect(R.parse('#/e/abc')).toEqual({ name: 'entry', id: 'abc' });
  });

  it('parses a chunk number', async () => {
    const R = await load();
    expect(R.parse('#/c/12')).toEqual({ name: 'chunk', n: 12 });
  });

  it('turns a chunk without a number into chunk 0', async () => {
    const R = await load();
    expect(R.parse('#/c/xyz')).toEqual({ name: 'chunk', n: 0 });
  });

  it('parses a Hebrew search query', async () => {
    const R = await load();
    const q = 'אהבת ישראל';
    expect(R.parse('#/search?q=' + encodeURIComponent(q))).toEqual({ name: 'search', q });
  });

  it('parses a search with no query as an empty query', async () => {
    const R = await load();
    expect(R.parse('#/search')).toEqual({ name: 'search', q: '' });
  });

  it('parses saved and history', async () => {
    const R = await load();
    expect(R.parse('#/saved')).toEqual({ name: 'saved' });
    expect(R.parse('#/history')).toEqual({ name: 'history' });
  });

  it('sends an unknown address home', async () => {
    const R = await load();
    for (const h of ['#/nowhere', '#/readx', '#/saved/more', '#whatever', '#/E/abc']) {
      expect(R.parse(h)).toEqual({ name: 'home' });
    }
  });

  it('starts at the route in the address', async () => {
    const R = await load('#/saved');
    expect(R.route.get()).toEqual({ name: 'saved' });
  });

  it('starts at home on an unknown address', async () => {
    const R = await load('#/garbage');
    expect(R.route.get()).toEqual({ name: 'home' });
  });

  it('knows which routes are the reader', async () => {
    const R = await load();
    expect(R.isReader(R.parse('#/read'))).toBe(true);
    expect(R.isReader(R.parse('#/e/x'))).toBe(true);
    expect(R.isReader(R.parse('#/c/3'))).toBe(true);
    expect(R.isReader(R.parse('#/'))).toBe(false);
    expect(R.isReader(R.parse('#/saved'))).toBe(false);
    expect(R.isReader(R.parse('#/search?q=a'))).toBe(false);
  });
});

describe('moving', () => {
  it('go() sets the address and the route follows the hashchange', async () => {
    const R = await load();
    R.go('#/history');
    expect(location.hash).toBe('#/history');
    await new Promise((r) => setTimeout(r, 20));
    expect(R.route.get()).toEqual({ name: 'history' });
  });

  it('go() to the current address still sets the route', async () => {
    const R = await load('#/saved');
    R.route.set({ name: 'home' });
    R.go('#/saved');
    expect(R.route.get()).toEqual({ name: 'saved' });
  });

  it('quietHash() changes the address without a history step', async () => {
    const R = await load('#/read');
    const n = history.length;
    R.quietHash('#/e/abc');
    expect(location.hash).toBe('#/e/abc');
    expect(history.length).toBe(n);
  });

  it('quietHash() never writes over a link just followed, whose hashchange is on its way', async () => {
    const R = await load('#/read');
    R.quietHash('#/e/abc');
    location.hash = '#/c/5';
    R.quietHash('#/e/def');
    expect(location.hash).toBe('#/c/5');
    await new Promise((r) => setTimeout(r, 20));
    expect(R.route.get()).toEqual({ name: 'chunk', n: 5 });
    R.quietHash('#/e/def');                  // the link followed: the reader names its place again
    expect(location.hash).toBe('#/e/def');
    R.replaceHash('#/search?q=a');           // the app's own writes don't stop it
    R.quietHash('#/e/ghi');
    expect(location.hash).toBe('#/e/ghi');
  });
});
