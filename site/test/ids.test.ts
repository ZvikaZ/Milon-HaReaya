// F7, stable ids (docs/plan-stable-ids.md, section 7, "Site"): an id from before this build is led to its entry
// (data.ts resolveId), and the device's stored ids are brought up to a new build (migrate.ts). On the spec book,
// whose index/aliases.json qa/web_fixtures.py makes up: an old id that leads to an entry, one that leads to nothing.
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { describe, expect, it, vi } from 'vitest';
import { SPEC_DATA, heldCount, net } from './setup';

const ALIASES: Record<string, string | null> =
  JSON.parse(fs.readFileSync(path.join(SPEC_DATA, 'index/aliases.json'), 'utf8'));
const ROWS: [string, string | null, number, number, number][] =
  JSON.parse(fs.readFileSync(path.join(SPEC_DATA, 'index/entries.json'), 'utf8'));
const OLD = Object.keys(ALIASES).find((k) => ALIASES[k] !== null)!;
const NOW = ALIASES[OLD]!;
const GONE = Object.keys(ALIASES).find((k) => ALIASES[k] === null)!;
const OTHER = ROWS.find((r) => r[1] && r[0] !== NOW)![0];
const chunkOf = (id: string) => ROWS.find((r) => r[0] === id)![2];

const store = (k: string, v: unknown) => localStorage.setItem('milon.' + k, JSON.stringify(v));
const stored = (k: string) => JSON.parse(localStorage.getItem('milon.' + k) || 'null');

describe('old ids (resolveId)', () => {
  it('the fixture holds both kinds of alias', () => {
    expect(OLD && GONE).toBeTruthy();
    expect(ROWS.some((r) => r[0] === NOW)).toBe(true);
    expect(ROWS.some((r) => r[0] === OLD || r[0] === GONE)).toBe(false);
  });

  it('a live id is itself; an alias leads on; null, unknown and an alias to no entry are gone', async () => {
    const D = await import('../src/data');
    expect(await D.resolveId(NOW)).toEqual({ id: NOW });
    expect(await D.resolveId(OLD)).toEqual({ id: NOW });
    expect(await D.resolveId(GONE)).toEqual({ gone: true });
    expect(await D.resolveId('ערכים כלליים/אין-כזה')).toEqual({ gone: true });
    // an alias whose target this index lacks (a partial build's file, T4): gone, never a guess
    net.root = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-als-'));
    fs.cpSync(SPEC_DATA, net.root, { recursive: true });
    fs.writeFileSync(path.join(net.root, 'index/aliases.json'), JSON.stringify({ [OLD]: 'ערכים כלליים/אין-כזה' }));
    const D2 = await reimport();
    expect(await D2.resolveId(OLD)).toEqual({ gone: true });
  }, 20_000);   // the first test of the file (a cold import) copies the book: under the full run's load it took >5 s

  it('a failed fetch is "failed", not gone, and is tried again', async () => {
    const D = await import('../src/data');
    net.fail = (rel) => rel === 'index/aliases.json';
    expect(await D.resolveId(OLD)).toEqual({ failed: true });
    expect(await D.resolveId(NOW)).toEqual({ id: NOW });       // a live id needs no aliases
    net.fail = (rel) => rel === 'index/entries.json';
    const D2 = await reimport();
    expect(await D2.resolveId(NOW)).toEqual({ failed: true });
    net.fail = null;
    expect(await D2.resolveId(OLD)).toEqual({ id: NOW });
  });

  it('entryArticle through an alias gives the entry, with its id now', async () => {
    const D = await import('../src/data');
    const a = await D.entryArticle(OLD);
    expect(a && a.id).toBe(NOW);
    expect(a && a.el.id).toBe(NOW);
    expect(await D.entryArticle(GONE)).toBeNull();
    net.fail = (rel) => rel === 'index/aliases.json';
    const D2 = await reimport();
    await expect(D2.entryArticle(OLD)).rejects.toThrow();
  });

  it('the headword an id names: a headword id\'s, without its number; none for a headless or front id', async () => {
    const D = await import('../src/data');
    expect(D.headwordOfId('ערכים כלליים/חושך~90')).toBe('חושך');
    expect(D.headwordOfId('מדרגות אישיות/אור-ישר')).toBe('אור ישר');
    expect(D.headwordOfId('ערכים כלליים/א/#3')).toBeNull();
    expect(D.headwordOfId('פתיחה/הקדמה/#1')).toBeNull();
  });
});

// data.ts afresh (its caches empty), as at the next start
function reimport() {
  vi.resetModules();
  return import('../src/data');
}

describe('the device\'s ids at a new build (migrate.ts)', () => {
  const setUp = () => {
    store('saved', [
      { id: NOW, hw: 'חדש', sec: 'ס', t: 5 },
      { id: OLD, hw: 'ישן', sec: 'ס', t: 2, note: 'הערה שלי' },
      { id: GONE, hw: 'נעלם', sec: 'ס', t: 3 },
      { id: OTHER, hw: 'חזר', sec: 'ס', t: 4, gone: true },
    ]);
    store('visits', [{ id: OLD, hw: 'ישן', sec: 'ס', t: 9 }, { id: NOW, hw: 'חדש', sec: 'ס', t: 1 }]);
    store('place', { id: OLD, n: 999, hw: 'ישן', sec: 'ס', letter: null, frac: 0.5 });
    store('tabs', [
      { key: 't1', hash: '#/read', title: 'קריאה' },
      { key: 't2', hash: '#/e/' + encodeURIComponent(OLD).replace(/%2F/g, '/') + '?n=2', title: 'ישן' },
      { key: 't3', hash: '#/e/' + encodeURIComponent(GONE).replace(/%2F/g, '/'), title: 'נעלם' },
    ]);
  };

  it('rewrites saved, history, the place and the tabs; marks the gone, unmarks the back; merges keeping the note', async () => {
    setUp();
    const M = await import('../src/migrate');
    const R = await import('../src/route');
    expect(await M.migrate()).toBe(true);
    expect(stored('saved')).toEqual([
      { id: NOW, hw: 'חדש', sec: 'ס', t: 5, note: 'הערה שלי' },      // the newer row, the note from the older
      { id: GONE, hw: 'נעלם', sec: 'ס', t: 3, gone: true },
      { id: OTHER, hw: 'חזר', sec: 'ס', t: 4 },                       // back: unmarked
    ]);
    expect(stored('visits')).toEqual([{ id: NOW, hw: 'ישן', sec: 'ס', t: 9 }]);
    expect(stored('place')).toMatchObject({ id: NOW, n: chunkOf(NOW), frac: 0.5 });
    expect(stored('tabs').map((t: { hash: string }) => t.hash)).toEqual([
      '#/read', R.noteHash(NOW, '2'), R.entryHash(GONE)]);              // a gone tab keeps its address
    expect(stored('built')).toBe('fixture');
    expect(M.migrated()).toBe(true);
  });

  it('a gone place is dropped', async () => {
    store('place', { id: GONE, n: 3, hw: 'נעלם', sec: 'ס', letter: null, frac: 0.5 });
    const M = await import('../src/migrate');
    expect(await M.migrate()).toBe(true);
    expect(stored('place')).toBeNull();
  });

  it('a failed fetch writes nothing and stores no stamp; the next run does it', async () => {
    setUp();
    const before = { ...localStorage };
    const M = await import('../src/migrate');
    net.fail = (rel) => rel === 'index/aliases.json';
    expect(await M.migrate()).toBe(false);
    expect({ ...localStorage }).toEqual(before);
    expect(stored('built')).toBeNull();
    expect(M.migrated()).toBe(false);
    net.fail = null;
    expect(await M.migrate()).toBe(true);
    expect(stored('built')).toBe('fixture');
    expect(stored('place').id).toBe(NOW);
  });

  it('the stamp is stored after the writes, and the writes go to the stores as they are then', async () => {
    setUp();
    const M = await import('../src/migrate');
    const S = await import('../src/state');
    net.hold = true;
    const run = M.migrate();
    const held = await heldCount(1);
    expect(held[0].rel).toBe('toc.json');
    held.shift()!.release();
    await heldCount(1);
    // a save while the migration waits for the network: kept, and not lost to the migration's writes
    const fresh = ROWS.find((r) => r[1] && ![NOW, OTHER].includes(r[0]))!;
    S.toggleSaved({ id: fresh[0], hw: fresh[1], sec: 'ס' });
    expect(stored('built')).toBeNull();
    let done = false;
    run.then(() => { done = true; });
    while (!done) {
      for (const h of net.held.splice(0)) h.release();
      await new Promise((r) => setTimeout(r, 1));
    }
    expect(await run).toBe(true);
    expect(stored('saved').map((s: { id: string }) => s.id)).toEqual([fresh[0], NOW, GONE, OTHER]);
    expect(stored('built')).toBe('fixture');
  });

  it('writes no store that nothing changed in: a first visit stores only the stamp', async () => {
    const M = await import('../src/migrate');
    const S = await import('../src/state');
    let writes = 0;
    for (const s of [S.saved, S.visits, S.place, S.tabs] as { sub(f: () => void): () => void }[]) s.sub(() => { writes++; });
    expect(await M.migrate()).toBe(true);
    expect(writes).toBe(0);
    expect(Object.keys(localStorage)).toEqual(['milon.built']);
  });

  it('does nothing when the stamp is this build\'s', async () => {
    setUp();
    store('built', 'fixture');
    const before = { ...localStorage };
    const M = await import('../src/migrate');
    expect(await M.migrate()).toBe(true);
    expect(net.log).toEqual(['/data/toc.json']);
    expect({ ...localStorage }).toEqual(before);
  });
});
