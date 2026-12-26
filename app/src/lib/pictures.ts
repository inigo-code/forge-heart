import { store } from './store';

/** What the one-picture page is showing: any list of pictures on the PC, and where in it you are. */
export type Seen = { key: string; name?: string; at?: number; info?: string; width?: number; height?: number; video?: boolean; fav?: boolean };
type Viewing = {
  items: Seen[];
  at: number;
  title: string;
  /** More of the same list, when the end comes near. */
  more: (() => void) | null;
  /** The folder it reads on in (lib/folder.ts). */
  from?: string;
};
export const viewing = store<Viewing>({ items: [], at: 0, title: '', more: null });

/** Pictures removed since a list was read, so every page drops them at once. */
export const removed = store<{ keys: Set<string> }>({ keys: new Set() });
export const goneAll = (keys: string[]) => removed.set((r) => ({ keys: new Set([...r.keys, ...keys]) }));
export const gone = (key: string) => goneAll([key]);

/** Favourites chosen or dropped here since a list was read. The PC keeps them. */
export const stars = store<{ of: Record<string, boolean> }>({ of: {} });
export const isFav = (p: { key: string; fav?: boolean }, s = stars.get()) => s.of[p.key] ?? !!p.fav;
