// The lists the "save the whole book" button reads (docs/plan-offline-book.md 2, 5a.1), written by the build
// (vite.config.ts). The site cannot list a folder, and the search shards' names are in no other file.
//   data/offline.json: every data file but toc.json (fetched network-first, saved apart), report.txt and itself,
//     with its size: {"files": [[path, bytes], ...], "bytes": total}
//   assets-list.json: the app's own files of this build: {"index": "<the index-*.js the page loads>", "files": [...]}
//     (every file in assets/, besides "/" saved apart), so an offline reload starts with its script, style and fonts
import fs from 'node:fs';
import path from 'node:path';

export type OfflineList = { files: [string, number][]; bytes: number };
export type AssetsList = { index: string; files: string[] };

const SKIP = new Set(['toc.json', 'report.txt', 'offline.json']);

export function offlineList(dataDir: string): OfflineList {
  const files: [string, number][] = [];
  const walk = (dir: string, rel: string) => {
    for (const e of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => (a.name < b.name ? -1 : 1))) {
      const r = rel ? rel + '/' + e.name : e.name;
      if (e.isDirectory()) walk(path.join(dir, e.name), r);
      else if (!SKIP.has(r)) files.push([r, fs.statSync(path.join(dir, e.name)).size]);
    }
  };
  walk(dataDir, '');
  return { files, bytes: files.reduce((s, [, b]) => s + b, 0) };
}

export function assetsList(outDir: string): AssetsList {
  const dir = path.join(outDir, 'assets');
  const files = fs.existsSync(dir) ? fs.readdirSync(dir).sort() : [];
  const html = fs.readFileSync(path.join(outDir, 'index.html'), 'utf8');
  const m = html.match(/\/assets\/(index-[\w-]+\.js)/);
  if (!m) throw new Error(outDir + '/index.html names no index-*.js');
  return { index: m[1], files };
}
