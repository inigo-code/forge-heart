import { useEffect, useMemo } from 'react';

import { disk } from './disk';
import { jobs } from './jobs';
import { ask, link } from './pc';
import { gone, goneAll, isFav, removed, stars, viewing } from './pictures';
import { store } from './store';
import type { Shot } from './types';

/** One of the PC's picture folders, all of it or only what a search or a day leaves. */
export type Where = { folder: string; search?: string; /** Only what was made before this moment. */ before?: number | null; /** With each picture's width and height. */ sizes?: boolean };
export type Album = { items: Shot[]; next: number | null; busy: boolean; problem: unknown; /** From the last time the app was open. */ old?: boolean };
type Page = { items: Shot[]; next: number | null; total: number };

// Folders stay as they were read while you look at something else, so going back to one is instant.
const albums = store<{ of: Record<string, Album> }>({ of: {} });
const KEEP = 6;
const nameOf = (w: Where) => [w.folder, w.search ?? '', w.before ?? '', w.sizes ? 's' : ''].join('|');
const plainly = (w: Where) => !w.search && !w.before && !w.sizes;

const setAlbum = (name: string, a: Partial<Album>) =>
  albums.set(({ of }) => {
    const { [name]: now, ...rest } = of, others = Object.entries(rest);
    return { of: { ...Object.fromEntries(others.slice(-(KEEP - 1))), [name]: { ...(now ?? { items: [], next: null, busy: false, problem: null }), ...a } } };
  });

/** The newest page laid over what was read before: new pictures go on top, and nothing below is lost. */
export function lay(top: Page, had: Album | undefined): { items: Shot[]; next: number | null } {
  const last = top.items.at(-1);
  if (!had || had.old || !top.next || !last) return { items: top.items, next: top.next };
  const keys = new Set(top.items.map((i) => i.key));
  // Nothing in common: more was made since than fits on a page, and there would be a gap.
  if (!had.items.some((i) => keys.has(i.key))) return { items: top.items, next: top.next };
  const below = had.items.filter((i) => i.at < last.at && !keys.has(i.key));
  return below.length ? { items: [...top.items, ...below], next: had.next } : { items: top.items, next: top.next };
}

const asked = new Map<string, number>();
let turn = 0;
async function read(w: Where, on: boolean): Promise<void> {
  const name = nameOf(w), mine = ++turn, had = albums.get().of[name], from = on ? had?.next : w.before;
  asked.set(name, mine);
  setAlbum(name, { busy: true });
  const taps = tapped;
  const latest = () => asked.get(name) === mine;
  try {
    const got = await ask<Page>(`/fh/gallery?folder=${encodeURIComponent(w.folder)}&search=${encodeURIComponent(w.search ?? '')}${from ? `&before=${from}` : ''}${w.sizes ? '&sizes' : ''}`, { timeout: 60000 });
    if (!latest()) return;
    if (taps === tapped) believe(got.items);
    const now = albums.get().of[name];
    let next: { items: Shot[]; next: number | null };
    if (on) {
      const have = new Set(now?.items.map((i) => i.key)), more = got.items.filter((i) => !have.has(i.key));
      next = { items: [...(now?.items ?? []), ...more], next: got.next };
      // The one-picture page reads on in the same list.
      viewing.set((v) => (v.from === name ? { items: [...v.items, ...more.filter((i) => !removed.get().keys.has(i.key))], more: got.next ? v.more : null } : {}));
    } else next = w.folder === 'favourites' ? got : lay(got, now); // an old picture can become a favourite, so nothing here is only on top
    setAlbum(name, { ...next, busy: false, problem: null, old: false });
    if (!on && plainly(w)) disk.write(`shots-${w.folder}`, { items: got.items, next: got.next });
  } catch (problem) {
    if (latest()) setAlbum(name, { busy: false, problem });
  }
}

/** A folder's pictures, newest first, a page at a time. */
export function useFolder(w: Where) {
  const name = nameOf(w), { folder, search, before, sizes } = w;
  const got = albums.useValue((a) => a.of[name]);
  const on = link.useValue((l) => l.state === 'on');
  const finished = jobs.useValue((j) => j.list.find((x) => x.ended && x.images.length)?.id);
  useEffect(() => {
    if (albums.get().of[name] || !plainly({ folder, search, before, sizes })) return;
    const kept = disk.read<{ items: Shot[]; next: number | null }>(`shots-${folder}`);
    if (kept?.items) setAlbum(name, { items: kept.items, next: kept.next, old: true });
  }, [name, folder, search, before, sizes]);
  useEffect(() => {
    if (!on) return;
    const t = setTimeout(() => void read({ folder, search, before, sizes }, false), search ? 350 : 0);
    return () => clearTimeout(t);
  }, [on, finished, folder, search, before, sizes]);
  const starred = stars.useValue((s) => (folder === 'favourites' ? s.of : null));
  const shown = useMemo(() => (got && starred ? { ...got, items: got.items.filter((i) => isFav(i, { of: starred })) } : (got ?? null)), [got, starred]);
  return { name, got: shown, again: () => read(w, false), more: () => { const a = albums.get().of[name]; if (a?.next && !a.busy && !a.old) void read(w, true); } };
}

// ---- What can be done with several at once

/** Moves pictures to the PC's Recycle Bin. */
export async function removeAll(keys: string[]): Promise<void> {
  if (keys.length === 1) {
    await ask(`/fh/file/${keys[0]}`, { method: 'DELETE' });
    return gone(keys[0]!);
  }
  const { gone: went } = await ask<{ gone: string[] }>('/fh/files/remove', { json: { keys }, timeout: 120000 });
  goneAll(went);
}
let tapped = 0;
/** Another device may have changed its mind about one since: what the PC says now counts. */
function believe(items: Shot[]) {
  const { of } = stars.get(), wrong = items.filter((i) => i.key in of && of[i.key] !== !!i.fav).map((i) => i.key);
  if (wrong.length) stars.set({ of: Object.fromEntries(Object.entries(of).filter(([k]) => !wrong.includes(k))) });
}
/** Puts pictures among the favourites, or takes them out. Shown at once, and put back if the PC didn't take it. */
export async function favour(list: { key: string; fav?: boolean }[], on: boolean): Promise<void> {
  const before = Object.fromEntries(list.map((p) => [p.key, isFav(p)])), keys = list.map((p) => p.key);
  tapped++;
  const put = (of: Record<string, boolean>) => stars.set((s) => ({ of: { ...s.of, ...of } }));
  put(Object.fromEntries(keys.map((k) => [k, on])));
  try {
    await ask('/fh/favourite', { json: { keys, on } });
    tapped++;
  } catch (e) {
    put(before);
    throw e;
  }
}
