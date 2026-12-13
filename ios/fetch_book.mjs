// The book's data for the app's build, from the live site (docs/plan-ios-app.md 5): the repo is public and never
// holds the book's text (parser/webdata is gitignored), so the Mac that builds the app downloads it.
//   node fetch_book.mjs <folder> [site]          site: https://milonhareaya.web.app by default
// Downloads toc.json, data/offline.json (the list of every data file and its size, written by the site's build)
// and each file on it, checks each size, and the live assets-list.json (into <folder>/../live-assets-list.json, for
// prepare_www.mjs). Refuses a book whose ids are not recorded (the app keeps entry ids: saved entries, Spotlight).
import fs from 'node:fs';
import path from 'node:path';

const AT_ONCE = 8;
const TRIES = 3;

async function get(url) {
  let err;
  for (let i = 0; i < TRIES; i++) {
    try {
      const r = await fetch(url, { cache: 'no-store' });
      if (r.ok) return Buffer.from(await r.arrayBuffer());
      err = new Error(url + ': HTTP ' + r.status);
      if (r.status === 404) break;
    } catch (e) { err = e; }
  }
  throw err;
}

const enc = (rel) => rel.split('/').map(encodeURIComponent).join('/');

export async function fetchBook(out, site = 'https://milonhareaya.web.app') {
  site = site.replace(/\/$/, '');
  fs.rmSync(out, { recursive: true, force: true });
  fs.mkdirSync(out, { recursive: true });
  const tocBytes = await get(site + '/data/toc.json');
  const toc = JSON.parse(tocBytes.toString('utf8'));
  if (toc.ids !== 'registered') {
    throw new Error('the live site\'s toc.json says ids: ' + JSON.stringify(toc.ids) + ', not "registered": not for the app');
  }
  console.log('the book of', toc.built);
  fs.writeFileSync(path.join(out, 'toc.json'), tocBytes);
  const list = JSON.parse((await get(site + '/data/offline.json')).toString('utf8'));
  let next = 0;
  let bytes = 0;
  const one = async () => {
    while (next < list.files.length) {
      const [rel, size] = list.files[next++];
      if (rel.includes('..') || path.isAbsolute(rel)) throw new Error('a strange path in offline.json: ' + rel);
      const b = await get(site + '/data/' + enc(rel));
      if (b.length !== size) throw new Error(rel + ': ' + b.length + ' bytes, offline.json says ' + size);
      fs.mkdirSync(path.dirname(path.join(out, rel)), { recursive: true });
      fs.writeFileSync(path.join(out, rel), b);
      bytes += b.length;
    }
  };
  await Promise.all(Array.from({ length: AT_ONCE }, one));
  console.log(list.files.length + 1, 'files,', (bytes / 1e6).toFixed(1), 'MB');
  try {
    fs.writeFileSync(path.join(out, '..', 'live-assets-list.json'), await get(site + '/assets-list.json'));
  } catch (e) { console.warn('no live assets-list.json:', String(e)); }
  return toc.built;
}

if (process.argv[1] && process.argv[1].endsWith('fetch_book.mjs')) {
  const [out, site] = process.argv.slice(2);
  if (!out) { console.error('usage: node fetch_book.mjs <folder> [site]'); process.exit(2); }
  fetchBook(path.resolve(out), site).catch((e) => { console.error(String(e)); process.exit(1); });
}
