// One typo (#9, docs/plan-typos.md): how far a query is from a headword key or a term of the text, when one edit
// apart. Both sides are normalized already (search.normalize: final letters folded, points and quote marks gone).

// Letters that sound alike or are easily taken for each other: a substitution between them costs half. So does a
// ו or a י too many or too few (full and defective spelling, inside a phrase where the skeleton does not reach).
const PAIRS = ['כח', 'טת', 'סש', 'קכ', 'אע', 'בו', 'אה'];
const CHEAP = new Set<string>();
for (const p of PAIRS) { CHEAP.add(p); CHEAP.add(p[1] + p[0]); }
export const subCost = (a: string, b: string) => (CHEAP.has(a + b) ? 0.5 : 1);
export const indelCost = (c: string) => (c === 'ו' || c === 'י' ? 0.5 : 1);

// a[ai..] against b[bi..]: equal (whole), or a beginning of it (not whole)
function rest(a: string, ai: number, b: string, bi: number, whole: boolean): boolean {
  const n = a.length - ai, m = b.length - bi;
  if (whole ? n !== m : n > m) return false;
  for (let k = 0; k < n; k++) if (a.charCodeAt(ai + k) !== b.charCodeAt(bi + k)) return false;
  return true;
}

// The cost of making `q` into `key` (whole) or into a beginning of `key` (not whole) with one edit: one letter for
// another, a letter too many or too few (a space is a letter: "אהבההעליונה"), two neighbouring letters swapped.
// 0: no edit needed; -1: one edit is not enough. Linear: the edit is tried where the two first differ (where an
// edit makes them equal, one there does too, at the same cost).
export function edit1(q: string, key: string, whole: boolean): number {
  const n = q.length, m = key.length;
  let i = 0;
  while (i < n && i < m && q.charCodeAt(i) === key.charCodeAt(i)) i++;
  if (i === n && (!whole || i === m)) return 0;
  let best = -1;
  const take = (c: number) => { if (best < 0 || c < best) best = c; };
  if (i < n && i < m && rest(q, i + 1, key, i + 1, whole)) take(subCost(q[i], key[i]));
  if (i < n && rest(q, i + 1, key, i, whole)) take(indelCost(q[i]));
  if (i < m && rest(q, i, key, i + 1, whole)) take(indelCost(key[i]));
  if (i + 1 < n && i + 1 < m && q[i] === key[i + 1] && q[i + 1] === key[i] && rest(q, i + 2, key, i + 2, whole)) take(1);
  return best;
}

// the letters of a normalized query, spaces aside
export const letters = (s: string) => s.replace(/ /g, '').length;

// how a normalized word is shown: its last letter in its final form
const FINAL: { [k: string]: string } = { 'כ': 'ך', 'מ': 'ם', 'נ': 'ן', 'פ': 'ף', 'צ': 'ץ' };
export const shown = (s: string) => s.replace(/[כמנפצ](?= |$)/g, (c) => FINAL[c]);
