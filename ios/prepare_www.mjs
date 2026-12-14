// The app's www: the site's build with the book, less what only a website needs (docs/plan-ios-app.md 5).
//   node prepare_www.mjs <www> [<the live site's assets-list.json>]
// With the live list: a warning when the site deployed now loads another script than this build (the book was
// downloaded from the live site, and may be older or newer than this commit's code).
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// the service worker and its lists (the app carries the book: no saving), the install manifest, the plain pages (the
// app links to them on the website)
export const WEB_ONLY = ['sw.js', 'manifest.webmanifest', 'assets-list.json', 'data/offline.json', 'privacy.html', 'support.html'];
// Android's proof of owning the website: a dot folder has no place in an iPhone app
const WEB_ONLY_DIRS = ['.well-known'];

export function pruneWww(www) {
  for (const f of WEB_ONLY) fs.rmSync(path.join(www, f), { force: true });
  for (const d of WEB_ONLY_DIRS) fs.rmSync(path.join(www, d), { recursive: true, force: true });
}

// the build's own script, as its assets-list.json names it (read before pruning)
export function indexOf(www) {
  try { return JSON.parse(fs.readFileSync(path.join(www, 'assets-list.json'), 'utf8')).index || ''; } catch { return ''; }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [www, live] = process.argv.slice(2);
  if (!www) { console.error('usage: node prepare_www.mjs <www> [<live assets-list.json>]'); process.exit(2); }
  if (live && fs.existsSync(live)) {
    const mine = indexOf(www);
    const theirs = JSON.parse(fs.readFileSync(live, 'utf8')).index || '';
    if (mine !== theirs) {
      console.warn('WARNING: the live site loads ' + theirs + ', this build ' + mine + ': the book was downloaded from a '
        + 'site built from other code (deployed before or after this commit). Check the book\'s data fits it.');
    }
  }
  pruneWww(www);
  console.log('pruned', www);
}
