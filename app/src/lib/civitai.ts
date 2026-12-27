import { useEffect, useMemo } from 'react';

import { readShelf } from './library';
import type { Kind } from './library';
import { ask, link } from './pc';
import { store } from './store';
import type { Choice } from './types';

// Finding models on Civitai. The PC does the asking, with a key that stays there.

export type Version = { id: number; name: string; base: string | null; words: string; file: string; size: number; have: boolean; early: boolean; /** When an early one becomes free to all. */ until?: string | null; pictures: { url: string; width: number; height: number }[] };
export type Item = { id: number; name: string; kind: string; by: string | null; downloads: number; likes: number; about: string; versions: Version[] };
export type Found = { items: Item[]; next: string | null };
export type Place = { id: string; name: string; drive: string; top: boolean; free: number };
export type Down = { id: string; version: number; kind: string; name: string; picture: string; state: 'waiting' | 'working' | 'done' | 'failed' | 'stopped'; done: number; total: number; rate: number; problem?: string; shelf?: string };

export const KINDS: Choice[] = [['LoRAs', 'LORA'], ['Checkpoints', 'Checkpoint'], ['Embeddings', 'TextualInversion'], ['LyCORIS', 'LoCon'], ['DoRA', 'DoRA'], ['VAE', 'VAE'], ['Upscalers', 'Upscaler'], ['ControlNet', 'Controlnet']];
export const BASES: Choice[] = [['Any base', ''], ...['Illustrious', 'NoobAI', 'Pony', 'SDXL 1.0', 'SD 1.5', 'Anima', 'Krea 2', 'ZImageTurbo', 'ZImageBase', 'Qwen', 'Flux.2 Klein 4B', 'Flux.2 Klein 9B', 'Flux.1 D', 'Flux.1 S', 'Chroma', 'Wan Video 2.2 T2V-A14B'].map((b): Choice => [b, b])];
export const SORTS: Choice[] = [['Popular', 'most'], ['Best liked', 'best'], ['Newest', 'new']];

export type Seek = { q: string; kind: string; base: string; sort: string; mature: boolean };
export const seek = store<Seek>({ q: '', kind: 'LORA', base: '', sort: 'most', mature: false }, { name: 'civitai' });
export const search = (s: Seek, cursor?: string | null) =>
  ask<Found>(`/fh/civitai/search?q=${encodeURIComponent(s.q)}&kind=${s.kind}&base=${encodeURIComponent(s.base)}&sort=${s.sort}${s.mature ? '&mature=1' : ''}${cursor ? `&cursor=${encodeURIComponent(cursor)}` : ''}`, { timeout: 60000 });
export const more = (a: Found, b: Found): Found => ({ next: b.next, items: [...a.items, ...b.items.filter((i) => !a.items.some((o) => o.id === i.id))] });
export const short = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}m` : n >= 1000 ? `${Math.round(n / 1000)}k` : String(n));
export const factsOf = (i: Item) => [i.by && `By ${i.by}`, `${short(i.downloads)} downloads`, i.likes ? `${short(i.likes)} likes` : null].filter(Boolean).join(', ');

/** Its first picture, or another version's when the newest has none. */
export const posterOf = (i: Item) => i.versions.find((v) => v.pictures[0])?.pictures[0]?.url;
export const pageOf = (i: Item, v: Version) => `https://civitai.com/models/${i.id}?modelVersionId=${v.id}`;
export const KEY_PAGE = 'https://civitai.com/user/account';
/** The shelf a kind stands on once it's here, and what that shelf is called. */
export const shelfOf = (kind: string): [Kind, string] | null => (['LORA', 'LoCon', 'DoRA'].includes(kind) ? ['loras', 'LoRAs'] : kind === 'Checkpoint' ? ['checkpoints', 'checkpoints'] : kind === 'TextualInversion' ? ['embeddings', 'embeddings'] : null);
/** Said beside one that isn't free to everyone yet. Someone who has paid there can still bring it in. */
export function paidNote(v: Version) {
  if (!v.early) return null;
  const d = v.until ? new Date(v.until) : null, day = d?.toLocaleDateString('en-GB', { day: 'numeric', month: 'long' });
  return `${d && +d > Date.now() ? `Free to all from ${day}.` : 'Its maker charges for this one.'} Until you’ve paid on Civitai, it won’t download.`;
}

/** The one being looked at, handed to its own page. */
export const looking: { now: Item | null } = { now: null };
/** The folder each kind went into last. */
export const places = store<{ last: Record<string, string> }>({ last: {} }, { name: 'civitai-places' });
export const placesFor = (kind: string) => ask<Place[]>(`/fh/civitai/places?kind=${kind}`);
/** Left free besides the model itself, so the drive isn't filled to the last. */
export const tight = (p: Place | undefined, v: Version) => !!p && p.free < v.size + 1.5e9;
export async function bring(i: Item, v: Version, place: string) {
  places.set((p) => ({ last: { ...p.last, [i.kind]: place } }));
  await ask('/fh/downloads', { json: { version: v.id, kind: i.kind, place, name: i.name, picture: v.pictures[0]?.url ?? '' } });
  await readDowns();
}

// ---- What's on its way
export const downs = store<{ list: Down[] }>({ list: [] });
export const going = (d: Down) => d.state === 'waiting' || d.state === 'working';
/** Each app's way of saying that one has arrived. */
export const arrived = { say: (_name: string) => {} };
let timer: ReturnType<typeof setTimeout> | undefined;
export async function readDowns() {
  clearTimeout(timer);
  const old = new Map(downs.get().list.map((d) => [d.id, d.state]));
  const list = await ask<Down[]>('/fh/downloads').catch(() => null);
  if (list) {
    for (const d of list)
      if (d.state === 'done' && old.get(d.id) && old.get(d.id) !== 'done') {
        arrived.say(d.name);
        if (d.shelf) void readShelf(d.shelf as 'loras', true).catch(() => {});
      }
    downs.set({ list });
  }
  if (downs.get().list.some(going)) timer = setTimeout(readDowns, 900);
}
export const again = (d: Down) => ask(`/fh/downloads/${d.id}`, { method: 'POST' }).then(readDowns);
/** Stops one that is coming in, or clears one that isn't. */
export const drop = (d: Down) => ask(`/fh/downloads/${d.id}`, { method: 'DELETE' }).then(readDowns);
/** The versions that have arrived since the list was read. */
export const useArrived = () => {
  const list = downs.useValue((d) => d.list);
  return useMemo(() => new Set(list.filter((d) => d.state === 'done').map((d) => d.version)), [list]);
};
/** How many are on their way. One started on the other device is noticed too. */
export function useBringing() {
  const on = link.useValue((l) => l.state === 'on'), there = link.useValue((l) => l.status?.bringing ?? 0);
  useEffect(() => {
    if (on) void readDowns();
  }, [on, there]);
  return downs.useValue((d) => d.list.filter(going).length);
}
