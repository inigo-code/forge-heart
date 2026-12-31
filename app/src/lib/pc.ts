import * as Network from 'expo-network';
import { useEffect } from 'react';

import { loop } from './loop';
import { secret } from './secret';
import { settle } from './shallow';
import { store } from './store';
import type { Address, Status } from './types';

// The one door to the PC. The phone knows the PC by a few addresses (the home network's, Tailscale's) and uses whichever
// answers, so leaving home or coming back needs nothing from the person holding it.

/** Why something didn't work. Words for each are in words.ts; nothing else reaches the screen. */
export class Problem extends Error {
  code: string;
  constructor(code: string) {
    super(code);
    this.code = code;
  }
}

type Pc = { name: string; addresses: Address[]; at: string | null };
export const pc = store<Pc>({ name: '', addresses: [], at: null }, { name: 'pc' });

type Link = {
  /** This phone has a key. */
  paired: boolean;
  /** Its key was taken away on the PC. */
  removed: boolean;
  state: 'looking' | 'on' | 'off';
  status: Status | null;
};
let key = secret.read();
export const link = store<Link>({ paired: !!key, removed: false, state: 'looking', status: null });

export const forgeOn = (s: Link) => s.state === 'on' && s.status?.forge.state === 'on';
export const away = () => pc.get().addresses.find((a) => a.url === pc.get().at)?.kind === 'away';

/** Questions still waiting for an answer. */
const waiting = new Set<AbortController>();
async function reach(url: string, init: RequestInit & { timeout?: number }): Promise<Response> {
  const stop = new AbortController();
  if (init.method === 'GET') waiting.add(stop);
  const t = setTimeout(() => stop.abort(), init.timeout ?? 20000);
  try {
    return await fetch(url, { ...init, signal: stop.signal });
  } catch {
    throw new Problem('offline');
  } finally {
    clearTimeout(t);
    waiting.delete(stop);
  }
}

/** The first address where a Forge Heart helper answers. The ones at home get a head start: with Tailscale on both roads are
 * open, and the one through the house is quicker and works without it. */
export async function findPc(addresses: Address[], first?: string | null, name?: string): Promise<string | null> {
  const order = [...addresses].sort((a, b) => Number(b.kind === 'home') - Number(a.kind === 'home') || Number(b.url === first) - Number(a.url === first));
  return new Promise((found) => {
    let left = order.length;
    if (!left) return found(null);
    order.forEach(({ url }, k) =>
      setTimeout(async () => {
        try {
          const r = await reach(`${url}/fh/hello`, { timeout: 5000 });
          const is = r.ok ? ((await r.json()) as { app?: string; name?: string }) : null;
          if (is?.app === 'forge-heart-helper' && (!name || is.name === name)) found(url);
        } catch {
          // Not at this address.
        }
        if (--left === 0) found(null);
      }, k * 250),
    );
  });
}

let finding: Promise<string | null> | null = null;
const look = () =>
  (finding ??= findPc(pc.get().addresses, pc.get().at).then((at) => {
    finding = null;
    if (at) pc.set({ at });
    return at;
  }));

type Ask = { method?: string; json?: unknown; body?: BodyInit; timeout?: number };

export async function ask<R = unknown>(path: string, { method, json, body, timeout }: Ask = {}): Promise<R> {
  if (!key) throw new Problem('unpaired');
  const init = {
    method: method ?? (json !== undefined || body !== undefined ? 'POST' : 'GET'),
    headers: { Authorization: `Bearer ${key}`, ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    body: json !== undefined ? JSON.stringify(json) : body,
    timeout,
  };
  const at = pc.get().at ?? (await look());
  if (!at) throw new Problem('offline');
  let r: Response;
  try {
    r = await reach(at + path, init);
  } catch (e) {
    // The network may have changed under us. Only a question can safely be asked twice.
    const next = await look();
    if (!next || init.method !== 'GET') throw e;
    r = await reach(next + path, init);
  }
  if (r.ok) return (await r.json()) as R;
  let code = 'unknown';
  try {
    code = ((await r.json()) as { problem?: string }).problem ?? code;
  } catch {
    // No reason given.
  }
  if (r.status === 401 && code === 'unpaired') {
    link.set({ removed: true, paired: false, status: null });
    key = null;
    void secret.write(null);
  }
  throw new Problem(code);
}

/** Where a picture on the PC is, for expo-image. The same picture keeps one place in the phone's cache, whichever address it came from. */
type Remote = { uri: string; headers: { Authorization: string }; cacheKey: string };
const remotes = new Map<string, Remote>();
/** The same object every time for the same picture, so one already on screen isn't read again. */
export function onPc(path: string): Remote {
  const uri = (pc.get().at ?? '') + path, pass = `Bearer ${key ?? ''}`, had = remotes.get(path);
  if (had && had.uri === uri && had.headers.Authorization === pass) return had;
  if (remotes.size > 4000) remotes.clear();
  const now = { uri, headers: { Authorization: pass }, cacheKey: path };
  remotes.set(path, now);
  return now;
}
export const pictureOf = (id: string, w?: number) => onPc(`/fh/file/${id}${w ? `?w=${w}` : ''}`);
/** One shown large, as wide as it stands on this screen in its own dots, so it isn't shrunk twice. A PC on an older version sends its nearest size. */
export const sharpOf = (id: string, dots: number) => onPc(`/fh/file/${id}?w=${Math.round(dots)}&exact=1`);
/** A picture that was sent to the PC, from here or elsewhere. */
export const uploadOf = (name: string, w?: number) => onPc(`/fh/upload/${name}${w ? `?w=${w}` : ''}`);
export const previewOf = (kind: 'loras' | 'checkpoints' | 'embeddings', name: string, w = 480) => onPc(`/fh/models/${kind}/preview?name=${encodeURIComponent(name)}&w=${w}`);
/** For the part that waits while the app is closed: every way to the PC, the one in use first. */
export const roadsAndKey = () => {
  const { at, addresses } = pc.get();
  return key ? { key, urls: [...new Set([...(at ? [at] : []), ...addresses.map((a) => a.url)])] } : null;
};
export const headers = () => ({ Authorization: `Bearer ${key ?? ''}` });

export async function pair(code: string, addresses: Address[], phone: string) {
  const at = await findPc(addresses);
  if (!at) throw new Problem('no-pc');
  const r = await reach(`${at}/fh/pair`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code, name: phone }), timeout: 12000 });
  if (!r.ok) throw new Problem('wrong-code');
  const got = (await r.json()) as { token: string; name: string; addresses: Address[] };
  await secret.write(got.token);
  key = got.token;
  const known = got.addresses.some((a) => a.url === at) ? got.addresses : [{ url: at, kind: 'home' as const }, ...got.addresses];
  pc.set({ name: got.name, addresses: known, at });
  link.set({ paired: true, removed: false, state: 'looking', status: null });
  void check();
}

export async function unpair() {
  key = null;
  await secret.write(null);
  pc.set({ name: '', addresses: [], at: null });
  link.set({ paired: false, removed: false, status: null, state: 'looking' });
}

let misses = 0;
export async function check(): Promise<void> {
  if (!key) return;
  try {
    const status = await ask<Status>('/fh/status', { timeout: 9000 });
    misses = 0;
    link.set((l) => ({ state: 'on', status: settle(l.status, status) }));
    // New addresses are learnt while connected: Tailscale turned on later, or a new number from the router.
    const { at, addresses } = pc.get();
    const all = status.addresses.some((a) => a.url === at) || !at ? status.addresses : [...addresses.filter((a) => a.url === at), ...status.addresses];
    if (JSON.stringify(all) !== JSON.stringify(addresses) || status.name !== pc.get().name) pc.set({ addresses: all, name: status.name });
  } catch {
    // One lost answer is not a lost PC.
    if (++misses >= 2 || link.get().state === 'looking') link.set({ state: 'off' });
  }
}

/** What only a phone can do: every address on its own Wi-Fi where a PC of that name answers. */
type Seek = (name: string) => Promise<Address[]>;

/** The network changed: every road is tried again, and whatever still waits on the old one is asked anew. */
async function moved() {
  const { at, addresses } = pc.get();
  if (finding || addresses.length < 2) return;
  const next = await findPc(addresses, at);
  if (!next || next === at || pc.get().at !== at) return;
  pc.set({ at: next });
  [...waiting].forEach((w) => w.abort());
}

/** Coming by Tailscale, the way through the house is tried again now and then, so being at home is noticed by itself. */
let tried = 0;
async function homeward() {
  const { at, addresses, name } = pc.get();
  if (!away() || Date.now() - tried < 20000) return;
  tried = Date.now();
  const home = await findPc(addresses.filter((a) => a.kind === 'home'), null, name || undefined);
  if (home && pc.get().at === at) pc.set({ at: home });
}

/** The router may have given the PC another number since. Asked once each time the PC is lost, not over and over. */
let sought = false;
async function lookThrough(seek: Seek) {
  if (sought || !pc.get().name) return;
  sought = true;
  const { name, addresses } = pc.get(), found = (await seek(name).catch(() => []))[0];
  if (found && link.get().state !== 'on') pc.set({ at: found.url, addresses: [found, ...addresses.filter((a) => a.url !== found.url)] });
}

/** Keeps the status fresh while the app is open: often while something is changing, seldom while nothing is. */
export function useWatch(seek?: Seek) {
  const paired = link.useValue((l) => l.paired);
  useEffect(() => {
    if (!paired) return;
    const watch = loop(async () => {
      await check();
      const { state, status } = link.get(), f = status?.forge.state;
      if (state === 'on') {
        sought = false;
        void homeward();
      } else if (state === 'off' && seek) await lookThrough(seek);
      return state !== 'on' ? 4000 : f === 'starting' || f === 'stopping' ? 1500 : 5000;
    });
    const n = Network.addNetworkStateListener(() => {
      tried = 0;
      sought = false;
      void moved().finally(watch.now);
    });
    return () => {
      watch.stop();
      n.remove();
    };
  }, [paired, seek]);
}
/** One look at the roads home, for the tests. */
export const roads = { moved, homeward, again: () => (tried = 0) };
