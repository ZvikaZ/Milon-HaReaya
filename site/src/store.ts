import { useEffect, useState } from 'preact/hooks';
import { backupSoon } from './native';

// A tiny observable value, and a hook that re-renders on its changes.
export type Store<T> = { get(): T; set(v: T): void; sub(f: (v: T) => void): () => void };

export function store<T>(initial: T): Store<T> {
  let v = initial;
  const subs = new Set<(v: T) => void>();
  return {
    get: () => v,
    set(nv: T) { v = nv; subs.forEach((f) => f(v)); },
    sub(f) { subs.add(f); return () => { subs.delete(f); }; },
  };
}

export function useStore<T>(s: Store<T>): T {
  const [v, setV] = useState(s.get());
  // subscribe, and take a change made between the render and now (until Nov 2026 it was lost: a sheet opened
  // right as the screen appeared never showed)
  useEffect(() => { setV(s.get()); return s.sub(setV); }, [s]);
  return v;
}

// localStorage that never throws (private windows, blocked storage): a per-device convenience only.
// A stored value of another shape than the default (an older version's, or someone else's) is not taken: a list
// for a list, an object for an object (its fields of the default's types, the missing ones from the default), a
// string for a string; a null default takes an object.
const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
function fit<T>(v: unknown, dflt: T): T {
  if (Array.isArray(dflt)) return (Array.isArray(v) ? v : dflt) as T;
  if (dflt === null) return (v === null || isObj(v) ? v : dflt) as T;
  if (isObj(dflt)) {
    if (!isObj(v)) return dflt;
    const out: Record<string, unknown> = { ...dflt };
    for (const k of Object.keys(dflt)) if (typeof v[k] === typeof dflt[k]) out[k] = v[k];
    return out as T;
  }
  return (typeof v === typeof dflt ? v : dflt) as T;
}
export function load<T>(key: string, dflt: T): T {
  try {
    const raw = localStorage.getItem('milon.' + key);
    return raw ? fit(JSON.parse(raw), dflt) : dflt;
  } catch { return dflt; }
}

export function save(key: string, v: unknown) {
  try { localStorage.setItem('milon.' + key, JSON.stringify(v)); } catch { /* storage unavailable */ }
  backupSoon();   // the iPhone app's copy (native.ts); nothing in a browser
}

// A store kept in localStorage.
export function persisted<T>(key: string, dflt: T): Store<T> {
  const s = store<T>(load(key, dflt));
  s.sub((v) => save(key, v));
  return s;
}
