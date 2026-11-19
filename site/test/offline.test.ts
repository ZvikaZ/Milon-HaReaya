// F9 (docs/plan-offline-book.md 5): saving the whole book, with a fake Cache API and a fake network.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const ORIGIN = location.origin;
const abs = (u: string) => new URL(u, ORIGIN).href;

class FakeCache {
  m = new Map<string, string>();
  quota = Infinity;
  async put(u: string | { url: string }, r: Response) {
    const body = await r.text();
    if (this.m.size >= this.quota) { const e = new Error('full'); e.name = 'QuotaExceededError'; throw e; }
    this.m.set(abs(typeof u === 'string' ? u : u.url), body);
  }
  async keys() { return [...this.m.keys()].map((url) => ({ url })); }
  async delete(r: { url: string }) { return this.m.delete(r.url); }
  paths() { return [...this.m.keys()].map((u) => u.slice(ORIGIN.length)).sort(); }
}
let stores: Map<string, FakeCache>;
const cache = (n: string) => { if (!stores.has(n)) stores.set(n, new FakeCache()); return stores.get(n)!; };

let files: Record<string, string>;
let failing: Set<string>;
let log: string[];
const STAMP = '2026-11-19T08:17:04';
const V = '?v=' + encodeURIComponent(STAMP);

function network() {
  return vi.fn(async (u: string) => {
    const url = new URL(u, ORIGIN);
    log.push(url.pathname + url.search);
    if (failing.has(url.pathname)) throw new TypeError('Failed to fetch');
    const body = files[url.pathname];
    return body === undefined ? new Response('nf', { status: 404 }) : new Response(body, { status: 200 });
  });
}

async function mod() {
  vi.resetModules();
  return import('../src/offline');
}

beforeEach(() => {
  stores = new Map();
  failing = new Set();
  log = [];
  localStorage.clear();
  files = {
    '/data/toc.json': JSON.stringify({ built: STAMP, sections: [] }),
    '/data/offline.json': JSON.stringify({ files: [['chunks/001.html', 10], ['chunks/002.html', 20], ['search/heads.json', 70]], bytes: 100 }),
    '/data/chunks/001.html': 'c1', '/data/chunks/002.html': 'c2', '/data/search/heads.json': 'h',
    '/assets-list.json': JSON.stringify({ index: 'index-AAA.js', files: ['index-AAA.js', 'index-AAA.css', 'font.woff2'] }),
    '/': '<html>', '/assets/index-AAA.js': 'js', '/assets/index-AAA.css': 'css', '/assets/font.woff2': 'f',
  };
  vi.stubGlobal('caches', { open: async (n: string) => cache(n) });
  vi.stubGlobal('fetch', network());
  document.head.insertAdjacentHTML('beforeend', '<script src="/assets/index-AAA.js" id="t-script"></script>');
});
afterEach(() => {
  vi.unstubAllGlobals();
  document.getElementById('t-script')?.remove();
});

describe('saving the whole book', () => {
  it('saves every listed file under the URL the app fetches it by, toc.json, the list, and the app\'s files', async () => {
    const O = await mod();
    await O.saveBook();
    expect(O.book.get()).toEqual({ k: 'saved' });
    expect(cache('data-v1').paths()).toEqual([
      '/data/chunks/001.html' + V, '/data/chunks/002.html' + V, '/data/offline.json' + V, '/data/search/heads.json' + V, '/data/toc.json',
    ]);
    expect(cache('shell-v1').paths()).toEqual(['/', '/assets/font.woff2', '/assets/index-AAA.css', '/assets/index-AAA.js']);
    expect(localStorage.getItem('milon.offline')).toBe(JSON.stringify(STAMP));
    expect(await O.bookState()).toEqual({ k: 'saved' });
  });

  it('skips files already saved (a second press, a resumed save)', async () => {
    await cache('data-v1').put('/data/chunks/001.html' + V, new Response('c1'));
    const O = await mod();
    await O.saveBook();
    expect(log).not.toContain('/data/chunks/001.html' + V);
    expect(log).toContain('/data/chunks/002.html' + V);
  });

  it('progress is the bytes saved of the total', async () => {
    const O = await mod();
    const seen: number[] = [];
    O.book.sub((s) => { if (s.k === 'saving') seen.push(s.p); });
    await O.saveBook();
    expect(seen[0]).toBe(0);
    expect(seen[seen.length - 1]).toBe(1);
    expect(seen.every((p, i) => i === 0 || p >= seen[i - 1])).toBe(true);
  });

  it('a file that keeps failing stops the save: the saved part stays, a second press finishes', async () => {
    failing.add('/data/search/heads.json');
    const O = await mod();
    await O.saveBook();
    const s = O.book.get();
    expect(s.k).toBe('partial');
    expect(s.k === 'partial' && s.err).toBe('net');
    expect(s.k === 'partial' && s.p).toBeCloseTo(0.3);
    expect(log.filter((l) => l.startsWith('/data/search/heads.json')).length).toBe(3);   // tried three times
    failing.clear();
    await O.saveBook();
    expect(O.book.get()).toEqual({ k: 'saved' });
  });

  it('a full device: the save stops and says so', async () => {
    cache('data-v1').quota = 3;
    const O = await mod();
    await O.saveBook();
    const s = O.book.get();
    expect(s).toMatchObject({ k: 'partial', err: 'quota' });
  });

  it("the app's files are not saved when the build's list is of another build than the running page", async () => {
    files['/assets-list.json'] = JSON.stringify({ index: 'index-BBB.js', files: ['index-BBB.js'] });
    const O = await mod();
    await O.saveBook();
    expect(O.book.get()).toEqual({ k: 'saved' });
    expect(cache('shell-v1').paths()).toEqual([]);
  });

  it('remove: the saved files go, the choice is cleared', async () => {
    const O = await mod();
    await O.saveBook();
    await O.removeBook();
    expect(cache('data-v1').paths()).toEqual(['/data/toc.json']);
    expect(localStorage.getItem('milon.offline')).toBe(JSON.stringify(''));
    expect(await O.bookState()).toEqual({ k: 'none' });
  });

  it('the state: none before a press; partial when files are missing (a browser that wiped some)', async () => {
    const O = await mod();
    expect(await O.bookState()).toEqual({ k: 'none' });
    await O.saveBook();
    await cache('data-v1').delete({ url: abs('/data/search/heads.json' + V) });
    const s = await O.bookState();
    expect(s.k).toBe('partial');
    expect(s.k === 'partial' && s.p).toBeCloseTo(0.3);
  });

  it('a new version of the book: saved again at start when the choice is on, not when off', async () => {
    localStorage.setItem('milon.offline', JSON.stringify('2026-11-01T00:00:00'));
    let O = await mod();
    await O.startOffline();
    expect(O.book.get()).toEqual({ k: 'saved' });
    expect(cache('data-v1').paths()).toContain('/data/chunks/002.html' + V);

    stores = new Map();
    localStorage.clear();
    O = await mod();
    await O.startOffline();
    expect(cache('data-v1').paths()).toEqual([]);
  });

  it('on an iPhone\'s browser tab: says to save from the home-screen app', async () => {
    Object.defineProperty(navigator, 'userAgent', { configurable: true, value: 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15' });
    try {
      const O = await mod();
      expect(await O.bookState()).toEqual({ k: 'iosTab' });
    } finally {
      delete (navigator as unknown as Record<string, unknown>).userAgent;
    }
  });

  it('a look at the device that ends after a save began does not overwrite the save\'s state', async () => {
    localStorage.setItem('milon.offline', JSON.stringify(STAMP));   // so the look reads the list
    const net = network();
    let first = true;
    // the look's list comes late and fails (a lost connection): without the guard it would show "partial 0%"
    vi.stubGlobal('fetch', vi.fn(async (u: string) => {
      if (first && u.includes('offline.json')) {
        first = false;
        await new Promise((r) => setTimeout(r, 60));
        throw new TypeError('Failed to fetch');
      }
      return net(u);
    }));
    const O = await mod();
    const look = O.refreshBook();
    await new Promise((r) => setTimeout(r, 5));
    await O.saveBook();
    expect(O.book.get()).toEqual({ k: 'saved' });
    await look;
    expect(O.book.get()).toEqual({ k: 'saved' });
  });

  it('no Cache API: nothing shown', async () => {
    vi.stubGlobal('caches', undefined);
    const O = await mod();
    expect(await O.bookState()).toEqual({ k: 'unsupported' });
  });
});
