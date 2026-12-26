import { useRef } from 'react';

/** For picking several values out of a store at once: the same object comes back until one of them changes. */
export function useShallow<S, R extends object>(pick: (s: S) => R): (s: S) => R {
  const last = useRef<R | null>(null);
  return (s) => {
    const next = pick(s), old = last.current;
    if (old && (Object.keys(next) as (keyof R)[]).every((k) => Object.is(next[k], old[k]))) return old;
    return (last.current = next);
  };
}

/** The same news as before is the same object as before, part by part, so only what really changed is drawn again. */
export function settle<T>(old: T | null | undefined, next: T): T {
  if (Object.is(old, next) || !old || !next || typeof old !== 'object' || typeof next !== 'object' || Array.isArray(old) !== Array.isArray(next)) return Object.is(old, next) ? (old as T) : next;
  if (Array.isArray(next)) {
    const was = old as unknown[], out = next.map((x, k) => settle(was[k], x));
    return (out.length === was.length && out.every((x, k) => x === was[k]) ? old : out) as T;
  }
  const was = old as Record<string, unknown>, out = Object.fromEntries(Object.entries(next).map(([k, v]) => [k, settle(was[k], v)]));
  const names = Object.keys(out);
  return (names.length === Object.keys(was).length && names.every((k) => k in was && out[k] === was[k]) ? old : out) as T;
}
