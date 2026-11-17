import { useEffect, useState } from 'preact/hooks';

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
  useEffect(() => s.sub(setV), [s]);
  return v;
}

// localStorage that never throws (private windows, blocked storage): a per-device convenience only.
export function load<T>(key: string, dflt: T): T {
  try {
    const raw = localStorage.getItem('milon.' + key);
    return raw ? (JSON.parse(raw) as T) : dflt;
  } catch { return dflt; }
}

export function save(key: string, v: unknown) {
  try { localStorage.setItem('milon.' + key, JSON.stringify(v)); } catch { /* storage unavailable */ }
}

// A store kept in localStorage.
export function persisted<T>(key: string, dflt: T): Store<T> {
  const s = store<T>(load(key, dflt));
  s.sub((v) => save(key, v));
  return s;
}
