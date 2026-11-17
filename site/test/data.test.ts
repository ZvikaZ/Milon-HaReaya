// Layer 2: loading the book's data (data.ts). Every file but toc.json carries the build's stamp, a failed load is
// not kept (a phone offline at the start can still read once it is back), a missing file is an error.
import { describe, expect, it } from 'vitest';
import { net } from './setup';

const load = () => import('../src/data');

describe('data loading', () => {
  it('fetches toc.json fresh and every other file with ?v=<built>', async () => {
    const D = await load();
    await D.loadToc();
    await D.loadIndex();
    await D.chunkHtml(D.chunks[0].n);
    expect(D.built).toBe('fixture');
    expect(net.log[0]).toBe('/data/toc.json');
    for (const u of net.log.slice(1)) expect(u).toMatch(/\?v=fixture$/);
  });

  it('throws on a missing file', async () => {
    const D = await load();
    await expect(D.dataFetch('chunks/999.html')).rejects.toThrow(/404/);
  });

  it('tries toc.json again after a failure', async () => {
    const D = await load();
    net.fail = (rel) => rel === 'toc.json';
    await expect(D.loadToc()).rejects.toThrow();
    net.fail = null;
    await D.loadToc();
    expect(D.chunks.length).toBeGreaterThan(0);
  });

  it('tries the entries index again after a failure', async () => {
    const D = await load();
    net.fail = (rel) => rel === 'index/entries.json';
    await expect(D.loadIndex()).rejects.toThrow();
    net.fail = null;
    const rows = await D.loadIndex();
    expect(rows.length).toBeGreaterThan(0);
    expect(await D.entryIndex(rows[3][0])).toBe(3);
  });

  it('tries a chunk again after a failure, and keeps one that loaded', async () => {
    const D = await load();
    await D.loadToc();
    const n = D.chunks[1].n;
    net.fail = (rel) => rel.startsWith('chunks/');
    await expect(D.chunkHtml(n)).rejects.toThrow();
    net.fail = null;
    const html = await D.chunkHtml(n);
    expect(html).toContain('<article');
    const before = net.log.length;
    await D.chunkHtml(n);
    expect(net.log.length).toBe(before);
  });

  it('numbers the chunks in book order with continuous entry numbers', async () => {
    const D = await load();
    await D.loadToc();
    let e = 0;
    D.chunks.forEach((c, i) => {
      expect(c.pos).toBe(i);
      expect(c.e0).toBe(e);
      expect(D.byNum.get(c.n)).toBe(c);
      e += c.count;
    });
    expect(D.totalEntries).toBe(e);
  });

  it('finds an entry in its chunk', async () => {
    const D = await load();
    const rows = await D.loadIndex();
    const row = rows.find((r) => r[1]) || rows[0];
    const a = await D.entryArticle(row[0]);
    expect(a && a.el.id).toBe(row[0]);
  });
});
