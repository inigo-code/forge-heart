import { useEffect } from 'react';

import { disk } from './disk';
import { ask, forgeOn, link } from './pc';
import { settle } from './shallow';
import { store } from './store';
import type { Card } from './types';

export type Kind = 'loras' | 'checkpoints' | 'embeddings';
type Shelf = Record<Kind, Card[] | null> & { wildcards: string[] | null; modules: { name: string; path: string }[] | null; problem: unknown; reading: boolean };
/** What's in Forge's model folders. Kept on the phone, so nine hundred LoRAs are there at once and checked behind. */
export const library = store<Shelf>({ loras: disk.read('loras'), checkpoints: disk.read('checkpoints'), embeddings: disk.read('embeddings'), wildcards: null, modules: null, problem: null, reading: false });
/** How each shelf is sorted and narrowed on the phone, kept between visits. */
export const shelfView = store<{ kind: Kind; sort: 'name' | 'new' | 'size'; base: string; folder: string }>({ kind: 'loras', sort: 'name', base: '', folder: '' }, { name: 'shelf' });

const readFor: Partial<Record<keyof Shelf, number>> = {};
export async function readShelf(kind: Kind | 'modules' | 'wildcards', refresh = false) {
  const boot = link.get().status?.boot ?? 0;
  if (!refresh && readFor[kind] === boot) return;
  readFor[kind] = boot;
  library.set({ problem: null, reading: true });
  try {
    const got = await ask<never[]>(kind === 'wildcards' ? '/fh/wildcards' : `/fh/models/${kind}${refresh ? '?refresh' : ''}`, { timeout: 180000 });
    const old = library.get()[kind] as never[] | null, next = settle(old, got);
    if (next === old) return; // nothing has changed since it was kept
    library.set({ [kind]: next } as Partial<Shelf>);
    if (kind === 'loras' || kind === 'checkpoints' || kind === 'embeddings') disk.write(kind, got);
  } catch (problem) {
    delete readFor[kind];
    library.set({ problem });
    if (refresh) throw problem;
  } finally {
    library.set({ reading: false });
  }
}
export function useShelf<K extends Kind | 'modules' | 'wildcards'>(kind: K): Shelf[K] {
  const on = link.useValue(forgeOn), boot = link.useValue((l) => l.status?.boot ?? -1);
  useEffect(() => {
    if (on) void readShelf(kind);
  }, [on, boot, kind]);
  return library.useValue((s) => s[kind]);
}
