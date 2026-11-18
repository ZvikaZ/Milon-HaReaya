// The device's stored ids, brought up to this build of the book (F7, docs/plan-stable-ids.md, section 6).
//
// Saved entries, the history, the reading place and the tabs keep entry ids. A rebuild may retire an id
// (index/aliases.json leads it to its entry's id now, or to nothing), and renumbers the chunks, which the reading
// place keeps too (`n`). Once per build (toc.json's `built`, stored after), in the background:
// - saved and history rows get their id now; a row whose entry is gone is marked `gone` (and unmarked if it comes
//   back); two rows that become one are merged (the newer, with a note from either);
// - the place gets its id now and its chunk again from the index; a gone place is dropped (the reader opens at the
//   start);
// - a tab's #/e/ address gets its id now (a gone one is kept: the route says so, and works if it comes back).
// A failed fetch writes nothing and stores no stamp: it runs again at the next start. Only the reader's #/read
// waits for it (it opens the stored place); nothing else does.
import { built, entryIndex, entryRow, loadToc, resolveId, type Resolved } from './data';
import { entryHash, noteHash, parse } from './route';
import { persisted } from './store';
import { place, saved, tabs, visits } from './state';

const stamp = persisted<string>('built', '');   // '' = never migrated (a null default would take no string, store.ts)
let running: Promise<boolean> | null = null;

// true when the stored ids are this build's (after loadToc)
export const migrated = () => !!built && stamp.get() === built;

// resolves true when done (or nothing to do), false when it must wait for the next start
export function migrate(): Promise<boolean> {
  if (!running) {
    running = run().catch(() => false);
    running.then((ok) => { if (!ok) running = null; });
  }
  return running;
}

type Row = { id: string; t: number; gone?: boolean; note?: string };

function fix<T extends Row>(rows: T[], res: Map<string, Resolved>): T[] {
  const out: T[] = [];
  const at = new Map<string, number>();
  for (const row of rows) {
    const r = res.get(row.id);
    let x: T = row;
    if (r && 'id' in r) {
      x = { ...row, id: r.id };
      delete x.gone;
    } else if (r && 'gone' in r) x = { ...row, gone: true };
    // (a row added while this ran is not in `res`: kept as it is)
    const k = at.get(x.id);
    if (k === undefined) {
      at.set(x.id, out.length);
      out.push(x);
      continue;
    }
    const y = out[k];
    const [newer, older] = x.t > y.t ? [x, y] : [y, x];
    const merged = { ...newer };
    if (!merged.note && older.note) merged.note = older.note;
    out[k] = merged;
  }
  return out;
}

async function run(): Promise<boolean> {
  await loadToc();
  if (!built || stamp.get() === built) return true;
  const ids = new Set<string>();
  for (const s of saved.get()) ids.add(s.id);
  for (const v of visits.get()) ids.add(v.id);
  const p0 = place.get();
  if (p0) ids.add(p0.id);
  for (const t of tabs.get()) {
    const r = parse(t.hash);
    if (r.name === 'entry') ids.add(r.id);
  }
  const res = new Map<string, Resolved>();
  for (const id of ids) {
    const r = await resolveId(id);
    if ('failed' in r) return false;
    res.set(id, r);
  }
  // the place's chunk, from the index (its `n` shifts whenever chunks are renumbered)
  let p1: typeof p0 = null;
  if (p0) {
    const r = res.get(p0.id)!;
    if ('id' in r) {
      const i = await entryIndex(r.id);
      const row = i === undefined ? undefined : entryRow(i);
      if (row) p1 = { ...p0, id: r.id, n: row[2] };
    }
  }
  // applied to the stores as they are now, not to copies taken before the fetches; a store nothing changed in is
  // not written (each write re-renders what shows it)
  const put = <T>(s: { get(): T; set(v: T): void }, v: T) => { if (JSON.stringify(v) !== JSON.stringify(s.get())) s.set(v); };
  put(saved, fix(saved.get(), res));
  put(visits, fix(visits.get(), res));
  const cur = place.get();
  if (cur && p0 && cur.id === p0.id) put(place, p1);
  put(tabs, tabs.get().map((t) => {
    const r = parse(t.hash);
    if (r.name !== 'entry') return t;
    const x = res.get(r.id);
    if (!x || !('id' in x) || x.id === r.id) return t;
    return { ...t, hash: r.note ? noteHash(x.id, r.note) : entryHash(x.id) };
  }));
  stamp.set(built);
  return true;
}
