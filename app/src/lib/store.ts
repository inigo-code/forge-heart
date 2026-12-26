import { useSyncExternalStore } from 'react';

import { disk } from './disk';

/** A value every screen can read, redrawing only the ones that use the part that changed. With `keep`, it's saved on
 * the phone under that name and read back at start. */
export type Store<S> = {
  get: () => S;
  set: (next: Partial<S> | ((now: S) => Partial<S>)) => void;
  useValue: <R>(pick: (s: S) => R) => R;
  on: (f: () => void) => () => void;
};

export function store<S extends object>(first: S, keep?: { name: string; what?: (s: S) => Partial<S>; fix?: (s: S) => S }): Store<S> {
  let now = first;
  if (keep) {
    const saved = disk.read<Partial<S>>(keep.name);
    if (saved && typeof saved === 'object') now = { ...first, ...saved };
    if (keep.fix) now = keep.fix(now);
  }
  const heard = new Set<() => void>();
  let later: ReturnType<typeof setTimeout> | undefined;
  const on = (f: () => void) => {
    heard.add(f);
    return () => void heard.delete(f);
  };
  return {
    get: () => now,
    set(next) {
      const part = typeof next === 'function' ? next(now) : next;
      if (!Object.keys(part).some((k) => !Object.is(part[k as keyof S], now[k as keyof S]))) return;
      now = { ...now, ...part };
      heard.forEach((f) => f());
      if (keep) {
        // Typing and sliding change it many times a second; one save after they rest is enough.
        clearTimeout(later);
        later = setTimeout(() => disk.write(keep.name, keep.what ? keep.what(now) : now), 250);
      }
    },
    on,
    useValue: (pick) => useSyncExternalStore(on, () => pick(now), () => pick(now)),
  };
}
