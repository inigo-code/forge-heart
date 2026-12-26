import { go } from './go';
import { store } from './store';
import type { Choice } from './types';

/** A list to choose from, opened as its own page. */
export type Choosing = {
  title: string;
  choices: Choice[];
  value: Choice[1] | Choice[1][] | null;
  multi?: boolean;
  /** Something not in the list can be typed in. */
  custom?: boolean;
  /** Keeps the ones used last on top, under this name. */
  remember?: string;
  /** What the things are, for the search box: "characters". */
  noun?: string;
  onPick: (v: never) => void;
};
export const choosing = store<{ now: Choosing | null }>({ now: null });
export const used = store<{ last: Record<string, Choice[1][]> }>({ last: {} }, { name: 'used-last' });

export function choose(c: Omit<Choosing, 'onPick'> & { onPick: (v: Choice[1]) => void }): void;
export function choose(c: Omit<Choosing, 'onPick'> & { multi: true; onPick: (v: Choice[1][]) => void }): void;
export function choose(c: Choosing) {
  go('/choose', () => choosing.set({ now: c }));
}
export function remember(name: string, v: Choice[1]) {
  used.set((u) => ({ last: { ...u.last, [name]: [v, ...(u.last[name] ?? []).filter((x) => x !== v)].slice(0, 5) } }));
}
