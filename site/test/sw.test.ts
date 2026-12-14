// Layer 2: the service worker (public/sw.js), run in a Node vm context with fake caches and a fake network. A
// "restart" is a new context over the same caches (the browser stops idle workers and their variables are lost).
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const SRC = fs.readFileSync(path.join(__dirname, '../public/sw.js'), 'utf8');
const ORIGIN = 'https://milon.test';
const abs = (u: string) => new URL(u, ORIGIN).href;

type Req = { url: string; method: string; mode: string };
class FakeRequest implements Req {
  url: string; method: string; mode: string;
  constructor(u: string | { url: string }, init: { method?: string; mode?: string } = {}) {
    this.url = abs(typeof u === 'string' ? u : u.url);
    this.method = init.method || 'GET';
    this.mode = init.mode || 'cors';
  }
}

class FakeCache {
  m = new Map<string, Response>();
  private key(r: string | { url: string }) { return abs(typeof r === 'string' ? r : r.url); }
  async put(r: string | { url: string }, res: Response) { this.m.set(this.key(r), res); }
  async addAll(urls: string[]) {   // as browsers do: all or nothing
    const rs = await Promise.all(urls.map((u) => fakeFetch(u)));
    if (rs.some((r) => !r.ok)) throw new TypeError('addAll: a response was not ok');
    rs.forEach((r, i) => this.m.set(this.key(urls[i]), r));
  }
  async match(r: string | { url: string }, o?: { ignoreSearch?: boolean }) {
    const k = this.key(r);
    let hit = this.m.get(k);
    if (!hit && o && o.ignoreSearch) for (const [kk, v] of this.m) if (kk.split('?')[0] === k.split('?')[0]) { hit = v; break; }
    return hit ? hit.clone() : undefined;
  }
  async keys() { return [...this.m.keys()].map((url) => new FakeRequest(url)); }
  async delete(r: string | { url: string }) { return this.m.delete(this.key(r)); }
  paths() { return [...this.m.keys()].map((u) => u.slice(ORIGIN.length)).sort(); }
}

let stores: Map<string, FakeCache>;
const cacheStorage = {
  open: async (n: string) => { if (!stores.has(n)) stores.set(n, new FakeCache()); return stores.get(n)!; },
  keys: async () => [...stores.keys()],
  delete: async (n: string) => stores.delete(n),
};
const cache = (n: string) => { if (!stores.has(n)) stores.set(n, new FakeCache()); return stores.get(n)!; };

// the network: files by path (the query string is ignored, as by the host), on or off
let files: Record<string, string>;
let online: boolean;
let log: string[];
async function fakeFetch(r: string | { url: string }) {
  const u = new URL(typeof r === 'string' ? r : r.url, ORIGIN);
  log.push(u.pathname + u.search);
  if (!online) throw new TypeError('Failed to fetch');
  const body = files[u.pathname];
  return body === undefined ? new Response('not found', { status: 404 }) : new Response(body, { status: 200 });
}

function boot() {
  const handlers: Record<string, ((e: unknown) => void)[]> = {};
  const self = {
    addEventListener: (t: string, f: (e: unknown) => void) => { (handlers[t] = handlers[t] || []).push(f); },
    skipWaiting: vi.fn(async () => {}),
    clients: { claim: vi.fn(async () => {}) },
  };
  const ctx = vm.createContext({ self, caches: cacheStorage, fetch: fakeFetch, Request: FakeRequest, Response, URL, location: { origin: ORIGIN }, console });
  vm.runInContext(SRC, ctx);
  return { handlers, self };
}
type Worker = ReturnType<typeof boot>;

async function fire(w: Worker, type: string, extra: object = {}) {
  const waits: Promise<unknown>[] = [];
  let answer: Promise<Response> | undefined;
  const ev = { ...extra, waitUntil: (p: Promise<unknown>) => { waits.push(p); }, respondWith: (p: Promise<Response>) => { answer = p; } };
  (w.handlers[type] || []).forEach((f) => f(ev));
  let res: Response | undefined;
  let err: unknown;
  if (answer) { try { res = await answer; } catch (e) { err = e; } }
  await Promise.all(waits);
  if (err) throw err;
  return { res, answered: !!answer };
}
const get = (w: Worker, url: string, mode = 'cors', method = 'GET') =>
  fire(w, 'fetch', { request: new FakeRequest(url, { mode, method }) });
const text = async (r: { res?: Response }) => (r.res ? r.res.text() : undefined);

beforeEach(() => {
  stores = new Map();
  online = true;
  log = [];
  files = {
    '/': '<script src="/assets/index-NEW.js"></script><link href="/assets/index-NEW.css">',
    '/manifest.webmanifest': '{}', '/icon-192.png': 'png',
    '/assets/index-NEW.js': 'import("./chunk-NEW.js")', '/assets/index-NEW.css': 'body{}', '/assets/chunk-NEW.js': '1',
    '/data/toc.json': '{"built":"A"}', '/data/chunks/001.html': 'chunk 1 of A', '/data/index/entries.json': '[]',
  };
});

describe('the service worker', () => {
  it('install caches the shell and takes over at once', async () => {
    const w = boot();
    await fire(w, 'install');
    expect(cache('shell-v1').paths()).toEqual(['/', '/icon-192.png', '/manifest.webmanifest']);
    expect(w.self.skipWaiting).toHaveBeenCalled();
  });

  it('install succeeds with a shell file missing, and caches the others', async () => {
    delete files['/icon-192.png'];
    const w = boot();
    await fire(w, 'install');
    expect(cache('shell-v1').paths()).toEqual(['/', '/manifest.webmanifest']);
    expect(w.self.skipWaiting).toHaveBeenCalled();
  });

  it('install succeeds offline', async () => {
    online = false;
    const w = boot();
    await fire(w, 'install');
    expect(w.self.skipWaiting).toHaveBeenCalled();
  });

  it('activate drops other caches and claims the open pages', async () => {
    cache('shell-v0'); cache('shell-v1'); cache('data-v1'); cache('something');
    const w = boot();
    await fire(w, 'activate');
    expect([...stores.keys()].sort()).toEqual(['data-v1', 'shell-v1']);
    expect(w.self.clients.claim).toHaveBeenCalled();
  });

  it('a page is fetched from the network, and offline any address gets the cached page', async () => {
    const w = boot();
    expect(await text(await get(w, '/', 'navigate'))).toBe(files['/']);
    online = false;
    expect(await text(await get(w, '/', 'navigate'))).toBe(files['/']);
    expect(await text(await get(w, '/some/where?x=1', 'navigate'))).toBe(files['/']);
    // the plain pages (the App Store's privacy and support addresses) are not the app: the worker leaves them alone
    for (const u of ['/privacy.html', '/support.html']) expect((await get(w, u, 'navigate')).answered).toBe(false);
  });

  it('offline with nothing cached, a page fails as the network did', async () => {
    online = false;
    const w = boot();
    await expect(get(w, '/', 'navigate')).rejects.toThrow(/fetch/);
  });

  it('toc.json comes from the network first; offline, the cached one whatever its query', async () => {
    const w = boot();
    expect(await text(await get(w, '/data/toc.json'))).toBe('{"built":"A"}');
    files['/data/toc.json'] = '{"built":"B"}';
    expect(await text(await get(w, '/data/toc.json'))).toBe('{"built":"B"}');
    online = false;
    expect(await text(await get(w, '/data/toc.json?t=5'))).toBe('{"built":"B"}');
  });

  it('a data file of a build comes from the cache once fetched, also offline', async () => {
    const w = boot();
    await get(w, '/data/chunks/001.html?v=A');
    log = [];
    expect(await text(await get(w, '/data/chunks/001.html?v=A'))).toBe('chunk 1 of A');
    expect(log).toEqual([]);
    online = false;
    expect(await text(await get(w, '/data/chunks/001.html?v=A'))).toBe('chunk 1 of A');
  });

  it("a new build's file drops the old build's files and keeps toc.json", async () => {
    const w = boot();
    await get(w, '/data/toc.json');
    await get(w, '/data/chunks/001.html?v=A');
    await get(w, '/data/index/entries.json?v=A');
    await get(w, '/data/chunks/001.html?v=B');
    expect(cache('data-v1').paths()).toEqual(['/data/chunks/001.html?v=B', '/data/toc.json']);
  });

  it("after a restart, the first file of a new build still drops the old build's files", async () => {
    let w = boot();
    await get(w, '/data/chunks/001.html?v=A');
    await get(w, '/data/index/entries.json?v=A');
    w = boot();   // a new context: the worker's `stamp` is empty again
    await get(w, '/data/index/entries.json?v=B');
    expect(cache('data-v1').paths()).toEqual(['/data/index/entries.json?v=B']);
  });

  // docs/plan-offline-book.md 5a.3: a page open since before the new build fetches with its old stamp
  it("a file of an older build drops nothing: the newer build's files stay", async () => {
    const w = boot();
    await get(w, '/data/chunks/001.html?v=B');
    await get(w, '/data/index/entries.json?v=B');
    await get(w, '/data/chunks/001.html?v=A');
    expect(cache('data-v1').paths()).toEqual(['/data/chunks/001.html?v=A', '/data/chunks/001.html?v=B', '/data/index/entries.json?v=B']);
  });

  it('after a restart, a file of an older build still drops nothing', async () => {
    let w = boot();
    await get(w, '/data/chunks/001.html?v=B');
    w = boot();
    await get(w, '/data/index/entries.json?v=A');
    expect(cache('data-v1').paths()).toEqual(['/data/chunks/001.html?v=B', '/data/index/entries.json?v=A']);
  });

  it('a page saved by the page itself (the whole book) is answered from the cache', async () => {
    await cache('data-v1').put('/data/chunks/002.html?v=A', new Response('saved chunk 2'));
    online = false;
    const w = boot();
    expect(await text(await get(w, '/data/chunks/002.html?v=A'))).toBe('saved chunk 2');
  });

  it("a page from the network drops the old builds' assets, keeping what the page and its scripts name", async () => {
    const shell = cache('shell-v1');
    for (const a of ['index-OLD.js', 'index-OLD.css', 'chunk-OLD.js', 'index-NEW.js', 'chunk-NEW.js']) {
      await shell.put('/assets/' + a, new Response(files['/assets/' + a] || 'old'));
    }
    const w = boot();
    await get(w, '/', 'navigate');
    expect(shell.paths()).toEqual(['/', '/assets/chunk-NEW.js', '/assets/index-NEW.js']);
  });

  it('a page from the cache (offline) drops nothing', async () => {
    const w = boot();
    await get(w, '/', 'navigate');
    await cache('shell-v1').put('/assets/index-OLD.js', new Response('old'));
    online = false;
    await get(w, '/', 'navigate');
    expect(cache('shell-v1').paths()).toContain('/assets/index-OLD.js');
  });

  it('assets come from the cache once fetched', async () => {
    const w = boot();
    await get(w, '/assets/index-NEW.js');
    log = [];
    online = false;
    expect(await text(await get(w, '/assets/index-NEW.js'))).toBe(files['/assets/index-NEW.js']);
    expect(log).toEqual([]);
  });

  it('leaves alone other methods, other sites, and data files without a build stamp', async () => {
    const w = boot();
    expect((await get(w, '/data/chunks/001.html?v=A', 'cors', 'POST')).answered).toBe(false);
    expect((await get(w, 'https://elsewhere.test/x.js')).answered).toBe(false);
    expect((await get(w, '/data/chunks/001.html')).answered).toBe(false);
    expect((await get(w, '/other.txt')).answered).toBe(false);
  });
});
