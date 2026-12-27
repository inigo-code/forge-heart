import { useEffect } from 'react';

import { ADDONS } from '@/addons/list';

import { disk } from './disk';
import { inFront } from './loop';
import { make, presets, readPreset } from './make';
import type { Draft, Make } from './make';
import { Problem, ask, link } from './pc';
import type { Job, Tab } from './types';

// Make is set the same on this phone and on the PC. The PC holds one set; each side sends what was changed on it and
// takes what was changed elsewhere, one control at a time, so a slider moved here never undoes a word typed there.

/** Every setting by a name of its own: "txt2img/core/steps". One that was never touched has none, and follows Forge. */
export type Flat = Record<string, unknown>;
const TABS: Tab[] = ['txt2img', 'img2img'];
const WHOLE = ['mode', 'pictures', 'strokes', 'mask', 'upscale', 'lastSeed'] as const;

// A setting is never changed in place, so what was worked out for one stands for as long as it does. Without this, every
// letter typed would write out every painted stroke again.
const once = <V>(make: (v: object) => V) => {
  const had = new WeakMap<object, V>();
  return (v: object): V => {
    let out = had.get(v);
    if (out === undefined) had.set(v, (out = make(v)));
    return out;
  };
};
/** A picture's place on this device means nothing on another. */
const stripped = once((v): unknown => (Array.isArray(v) ? v.map(bare) : Object.fromEntries(Object.entries(v).flatMap(([k, x]) => (k === 'uri' || x === undefined ? [] : [[k, bare(x)]])))));
const bare = (v: unknown): unknown => (v && typeof v === 'object' ? stripped(v) : v);

export function flat(m = make.get()): Flat {
  const out: Flat = {};
  for (const t of TABS) {
    const { core, scripts, ...rest } = m[t];
    for (const [k, v] of Object.entries(core)) if (v !== undefined) out[`${t}/core/${k}`] = v;
    for (const [k, v] of Object.entries(scripts)) out[`${t}/scripts/${k}`] = v;
    for (const [k, v] of Object.entries(rest)) out[`${t}/${k}`] = v;
  }
  for (const k of WHOLE) out[k] = m[k];
  for (const a of ADDONS) if (a.shared) for (const [k, v] of Object.entries(a.shared.get())) out[`addon/${a.script}/${k}`] = v;
  for (const k of Object.keys(out)) out[k] = bare(out[k]);
  return out;
}

/** The pictures already on this device keep their place on it. */
const placed = (next: unknown, now: unknown): unknown => {
  if (!next || typeof next !== 'object' || !now || typeof now !== 'object') return next;
  if (Array.isArray(next)) return next.map((x, k) => placed(x, (now as unknown[])[k]));
  const a = next as Record<string, unknown>, b = now as Record<string, unknown>;
  if ('uri' in b && 'ref' in a && JSON.stringify(a.ref) === JSON.stringify(b.ref)) return { ...a, uri: b.uri };
  return Object.fromEntries(Object.entries(a).map(([k, v]) => [k, placed(v, b[k])]));
};

/** Puts settings from elsewhere in place. `undefined` is one that was put back to Forge's own. */
export function put(changes: [string, unknown][]) {
  if (!changes.length) return;
  const own = new Map<string, Record<string, unknown>>();
  make.set((m) => {
    const next: Record<string, unknown> = {};
    const tab = (t: Tab) => (next[t] ??= { ...m[t], core: { ...m[t].core }, scripts: { ...m[t].scripts } }) as Draft & Record<string, unknown>;
    for (const [name, v] of changes) {
      const [first, part, ...more] = name.split('/'), last = more.join('/');
      if (first === 'addon') {
        own.set(part!, { ...own.get(part!), [last]: v ?? null });
      } else if (first === 'txt2img' || first === 'img2img') {
        const d = tab(first);
        if (part !== 'core' && part !== 'scripts') { if (v !== undefined) d[part!] = placed(v, d[part!]); }
        else if (v === undefined) delete d[part][last];
        else (d[part] as Record<string, unknown>)[last] = placed(v, d[part][last]);
      } else if (v !== undefined && (WHOLE as readonly string[]).includes(first!)) next[first!] = placed(v, m[first as keyof Make]);
    }
    return next as Partial<Make>;
  });
  for (const a of ADDONS) if (own.has(a.script)) a.shared?.set(own.get(a.script)!);
}

/** The settings one kind of job is made from. */
const about = (kind: Job['kind']) => (k: string) => (kind === 'extras' ? k === 'upscale' : k.startsWith('addon/') || k.startsWith(`${kind}/`) || (kind === 'img2img' && ['mode', 'pictures', 'strokes', 'mask'].includes(k)));
export const settingsFor = (kind: Job['kind']): Flat => Object.fromEntries(Object.entries(flat()).filter(([k]) => about(kind)(k)));

/** Sets Make back to what a job was made from. Says how to undo it, or nothing when it was set that way already. */
export async function changeJob(job: Job): Promise<(() => void) | null> {
  const { make: was } = await ask<{ make: Flat }>(`/fh/jobs/${job.id}/asked`), now = settingsFor(job.kind);
  if (!Object.keys(was).length) return null;
  const all = [...new Set([...Object.keys(was), ...Object.keys(now)])].filter(about(job.kind)).filter((k) => JSON.stringify(was[k]) !== JSON.stringify(now[k]));
  put(all.map((k) => [k, was[k]]));
  return all.length ? () => put(all.map((k) => [k, now[k]])) : null;
}
export const pageOf = (kind: Job['kind']): Make['page'] => (kind === 'txt2img' ? 'text' : kind === 'img2img' ? 'image' : 'upscale');

// ---- What both sides last agreed on

type Agreed = { id: string; rev: number; /** Each setting as it was then, written out. */ was: Record<string, string> };
let agreed: Agreed = disk.read<Agreed>('agreed') ?? { id: '', rev: 0, was: {} };
let saving: ReturnType<typeof setTimeout> | undefined;
/** Kept a little after Make itself is. The other way round, an app closed in between would send its old settings as new ones. */
const save = () => {
  clearTimeout(saving);
  saving = setTimeout(() => disk.write('agreed', agreed), 1200);
};
const written = once((v) => JSON.stringify(v));
const text = (v: unknown) => (v && typeof v === 'object' ? written(v) : JSON.stringify(v));

/** Something this app has a place for. An add-on it lacks, or a setting from a newer version, is left alone. */
const known = (k: string) => {
  const [first, part] = k.split('/');
  return first === 'addon' ? ADDONS.some((a) => a.shared && a.script === part) : (TABS as string[]).includes(first!) || (WHOLE as readonly string[]).includes(first!);
};
/** What was changed here since. */
export function changed(now = flat()): { set: Flat; drop: string[] } {
  const set: Flat = {};
  for (const [k, v] of Object.entries(now)) if (text(v) !== agreed.was[k]) set[k] = v;
  return { set, drop: Object.keys(agreed.was).filter((k) => !(k in now)) };
}

export type News = { id: string; rev: number; set: Flat; drop: string[]; at: Record<string, number> };
const wrote: Record<string, number> = {};
const sending = new Set<string>();

/** Takes news from the PC. False when something stands in its way: it was changed here too, and that has yet to be sent. */
export function take(got: News, lead = false): boolean {
  if (got.id !== agreed.id) {
    // The first meeting. The settings held on the PC stand, unless there are none yet, or this is its own window with settings from before.
    for (const k of Object.keys(wrote)) delete wrote[k];
    const held = Object.fromEntries(Object.entries(got.set).flatMap(([k, v]) => (known(k) ? [[k, text(v)]] : [])));
    if (!got.rev || (lead && !agreed.id && make.get().started)) {
      agreed = { id: got.id, rev: got.rev, was: held };
      save();
      return true;
    }
    const gone = Object.keys(flat()).filter((k) => !(k in got.set));
    put([...Object.entries(got.set), ...gone.map((k): [string, unknown] => [k, undefined])]);
    make.set({ started: true }); // Forge's preset has nothing to add any more
    const now = flat();
    agreed = { id: got.id, rev: got.rev, was: held };
    // What Make always has, and the PC has no word on yet, isn't a change.
    for (const k of gone) if (k in now) agreed.was[k] = text(now[k]);
    save();
    return true;
  }
  const now = flat(), mine = changed(now), changes: [string, unknown][] = [];
  let clear = true;
  for (const k of [...Object.keys(got.set), ...got.drop]) {
    if (!known(k) || (got.at[k] ?? 0) <= (wrote[k] ?? 0)) continue; // nothing here, or older than what was sent from here
    const v = got.set[k], to = k in got.set ? text(v) : undefined;
    const have = k in now ? text(now[k]) : undefined;
    if (have !== to && (k in mine.set || mine.drop.includes(k) || sending.has(k))) {
      clear = false;
      continue;
    }
    if (have !== to) changes.push([k, v]);
    if (to === undefined) delete agreed.was[k];
    else agreed.was[k] = to;
  }
  put(changes);
  if (clear) agreed.rev = got.rev;
  save();
  return clear;
}

/** Sends what was changed here. */
export async function give(): Promise<void> {
  if (!agreed.id || sending.size) return;
  const { set, drop } = changed(), names = [...Object.keys(set), ...drop];
  if (!names.length) return;
  names.forEach((k) => sending.add(k));
  try {
    const got = await ask<{ id: string; rev: number }>('/fh/make', { json: { of: agreed.id, set, drop }, timeout: 20000 });
    for (const k of Object.keys(set)) agreed.was[k] = text(set[k]);
    for (const k of drop) delete agreed.was[k];
    for (const k of names) wrote[k] = got.rev;
    save();
  } finally {
    sending.clear();
  }
}

const rest = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

/** Keeps Make in step with the PC for as long as the app is in front. `lead` is for the PC's own window. */
export function useSync(lead = false) {
  const on = link.useValue((l) => l.state === 'on');
  const model = link.useValue((l) => l.status?.model);
  // Another preset or VAE was chosen elsewhere: that, and which controls the preset shows, is read again.
  useEffect(() => {
    if (model && presets.get().list) void readPreset(true);
  }, [model]);
  useEffect(() => {
    if (!on) return;
    let live = true;
    let later: ReturnType<typeof setTimeout> | undefined;
    const send = () => {
      clearTimeout(later);
      later = setTimeout(() => {
        if (!live) return;
        if (sending.size) return send();
        give().catch(() => live && (later = setTimeout(send, 3000)));
      }, 300);
    };
    const heard = [make.on(send), ...ADDONS.flatMap((a) => (a.shared ? [a.shared.on(send)] : []))];
    const listen = async () => {
      while (live) {
        await inFront();
        if (!live) return;
        try {
          const got = await ask<News>(`/fh/make?of=${agreed.id}&since=${agreed.rev}&wait=20`, { timeout: 30000 });
          if (!live) return;
          if (!got.id || !got.set) throw new Problem('unknown');
          const first = got.id !== agreed.id;
          if (!take(got, lead)) await rest(400);
          if (first) send();
        } catch (e) {
          // A PC with an older version has nothing to share.
          await rest(e instanceof Problem && e.code === 'offline' ? 2500 : 20000);
        }
      }
    };
    void listen();
    send();
    return () => {
      live = false;
      clearTimeout(later);
      heard.forEach((stop) => stop());
    };
  }, [on, lead]);
}
