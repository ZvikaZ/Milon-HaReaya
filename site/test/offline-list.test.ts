// F9: the lists the build writes for "save the whole book" (offline-list.ts)
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { afterEach, describe, expect, it } from 'vitest';
import { assetsList, offlineList } from '../offline-list';

const SPEC = path.join(__dirname, 'fixtures/spec-webdata');
let dir = '';
afterEach(() => { if (dir) fs.rmSync(dir, { recursive: true, force: true }); dir = ''; });

// every file under a folder, relative, with '/'
function walk(d: string, rel = ''): string[] {
  return fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory()
    ? walk(path.join(d, e.name), rel + e.name + '/') : [rel + e.name]));
}

describe('offline.json', () => {
  it('every data file but toc.json, report.txt and itself, each with its size, and the total', () => {
    const l = offlineList(SPEC);
    const want = walk(SPEC).filter((f) => !['toc.json', 'report.txt', 'offline.json'].includes(f)).sort();
    expect(l.files.map(([f]) => f).sort()).toEqual(want);
    for (const [f, b] of l.files) expect(b).toBe(fs.statSync(path.join(SPEC, f)).size);
    expect(l.bytes).toBe(l.files.reduce((s, [, b]) => s + b, 0));
    expect(l.files.some(([f]) => f.startsWith('search/'))).toBe(true);
  });
});

describe('assets-list.json', () => {
  it("the build's files and the script the page loads", () => {
    dir = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-assets-'));
    fs.mkdirSync(path.join(dir, 'assets'));
    for (const f of ['index-Ab_1.js', 'index-Cd.css', 'font-x.woff2']) fs.writeFileSync(path.join(dir, 'assets', f), '');
    fs.writeFileSync(path.join(dir, 'index.html'), '<script type="module" src="/assets/index-Ab_1.js"></script>');
    expect(assetsList(dir)).toEqual({ index: 'index-Ab_1.js', files: ['font-x.woff2', 'index-Ab_1.js', 'index-Cd.css'] });
  });

  it('a page that names no script stops the build', () => {
    dir = fs.mkdtempSync(path.join(os.tmpdir(), 'milon-assets-'));
    fs.writeFileSync(path.join(dir, 'index.html'), '<html>');
    expect(() => assetsList(dir)).toThrow(/index-\*\.js/);
  });
});
