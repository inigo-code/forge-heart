import { jobs } from '@/lib/jobs';
import { make } from '@/lib/make';
import type { Page } from '@/lib/make';
import { store } from '@/lib/store';
import type { Source } from '@/lib/types';

export type View = 'make' | 'pictures' | 'models' | 'forge';
export type ForgePane = 'settings' | 'extensions' | 'updates' | 'phones' | 'tune' | 'launch' | 'space' | 'app' | 'about';
type Ui = {
  view: View;
  pane: ForgePane;
  /** One of Forge's own pages, open inside the window. */
  own: string | null;
  /** What stands in the second column of Make: an extension, a part of it, or the model. */
  panel: { name: string; page?: string }[];
  /** The picture on Make's stage. Nothing chosen means the one being made, or the last. */
  picked: string | null;
  /** Image: painting on the picture, or looking at what came of it. */
  paint: boolean;
  /** Start as soon as Forge is ready. */
  pending: boolean;
  /** The picture fills the window. */
  full: boolean;
  /** A picture dropped on the window, to read what made it. */
  reading: Source | true | null;
  /** The box that finds anything is open. */
  finding: boolean;
  /** What to look for on the settings page, once. */
  seek: string;
  /** The list of keys is open. */
  keys: boolean;
};
export const ui = store<Ui>({ view: 'make', pane: 'settings', own: null, panel: [], picked: null, paint: true, pending: false, full: false, reading: null, finding: false, seek: '', keys: false });
export const open = (name: string, page?: string) => ui.set((u) => ({ panel: page ? [...u.panel, { name, page }] : [{ name }] }));
/** Where the full view was opened from, told which picture it was left on. */
export const left = { on: null as ((key: string) => void) | null };
export const back = () => ui.set((u) => ({ panel: u.panel.slice(0, -1) }));

/** How this window is arranged, kept between visits. */
export const mine = store<{ value: string | null }>({ value: 'steps' }, { name: 'arranged' });

export function toMake(page?: Page) {
  if (page) make.set({ page });
  jobs.set({ shown: null });
  ui.set({ view: 'make', panel: [] });
}
