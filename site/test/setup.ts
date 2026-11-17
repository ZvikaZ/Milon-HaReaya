// The tests' network: `fetch` reads the book's data from a folder on disk, never from the dev copy in
// public/data (docs/site-tests.md, "Data for the tests"). A test can make requests fail, or hold them and
// release them in any order.
import fs from 'node:fs';
import path from 'node:path';
import { afterEach, beforeEach, vi } from 'vitest';

export const SPEC_DATA = path.resolve(__dirname, 'fixtures/spec-webdata');
export const FULL_DATA = path.resolve(__dirname, '../../parser/webdata');
export const hasFull = fs.existsSync(path.join(FULL_DATA, 'toc.json'));

type Held = { rel: string; release(): void; fail(): void };

export const net = {
  root: SPEC_DATA,
  log: [] as string[],                       // every request, as fetched (with ?v=)
  fail: null as ((rel: string) => boolean) | null,   // true = a network error for this file
  hold: false,                               // true = each request waits in `held` for the test
  held: [] as Held[],
};

export function reset(root = SPEC_DATA) {
  net.root = root;
  net.log = [];
  net.fail = null;
  net.hold = false;
  net.held = [];
}

function answer(rel: string): Response {
  const file = path.join(net.root, rel);
  if (!file.startsWith(net.root) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    return new Response('not found', { status: 404 });
  }
  const type = file.endsWith('.json') ? 'application/json' : 'text/html';
  return new Response(fs.readFileSync(file), { status: 200, headers: { 'Content-Type': type } });
}

async function stubFetch(input: RequestInfo | URL): Promise<Response> {
  const url = String(input instanceof Request ? input.url : input);
  net.log.push(url);
  const m = /^(?:https?:\/\/[^/]+)?\/data\/([^?]*)/.exec(url);
  if (!m) throw new Error('the tests fetch only /data/: ' + url);
  const rel = decodeURIComponent(m[1]);
  if (net.root.indexOf(path.join('public', 'data')) >= 0) throw new Error('tests must not read public/data');
  const go = () => {
    if (net.fail && net.fail(rel)) throw new TypeError('Failed to fetch ' + rel);
    return answer(rel);
  };
  if (!net.hold) return go();
  return new Promise<Response>((resolve, reject) => {
    net.held.push({
      rel,
      release: () => { try { resolve(go()); } catch (e) { reject(e); } },
      fail: () => reject(new TypeError('Failed to fetch ' + rel)),
    });
  });
}

/** Wait until `n` requests are held (they start inside promise chains, a few ticks after the call). */
export async function heldCount(n: number, tries = 200): Promise<Held[]> {
  for (let i = 0; i < tries && net.held.length < n; i++) await new Promise((r) => setTimeout(r, 1));
  return net.held;
}

beforeEach(() => {
  reset();
  vi.stubGlobal('fetch', stubFetch);
  vi.resetModules();   // every test starts with empty module caches (toc, index, shards)
  try { localStorage.clear(); } catch { /* ignore */ }
});
afterEach(() => { vi.unstubAllGlobals(); });
