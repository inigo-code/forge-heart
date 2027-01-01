import { useEffect, useState } from 'react';

import { done } from './feel';
import { loop } from './loop';
import { ask, link } from './pc';
import { prefs } from './prefs';
import { settle } from './shallow';
import { store } from './store';
import type { Job, Progress } from './types';

/** The PC's list of jobs, newest first, and the one being made now. The PC keeps working while this phone sleeps. */
type Jobs = {
  list: Job[];
  read: boolean;
  now: { id: string; progress: Progress; preview: string | null; /** Its steps have started, so silence after them is the finish. */ begun: boolean } | null;
  /** The job Make is showing, while it's made and until you go back to your prompt. */
  shown: string | null;
  /** True when the shown job was started here or opened from its live progress bar. Manual History/Queue picks do not move when another job starts. */
  follow: boolean;
};
export const jobs = store<Jobs>({ list: [], read: false, now: null, shown: null, follow: false });

export const busy = (j: Job) => j.state === 'queued' || j.state === 'working';
const STATES = new Set<Job['state']>(['queued', 'working', 'done', 'failed', 'stopped']);
const PROBLEMS = new Set<NonNullable<Job['problem']>>(['memory', 'space', 'missing', 'lost', 'interrupted', 'picture', 'adults-only', 'unknown']);
const positive = (value: unknown, fallback = 0) => Number.isFinite(Number(value)) && Number(value) >= 0 ? Number(value) : fallback;

/** Older helpers and interrupted saves can leave partial job objects. Normalize at the boundary so list, image and queue screens never crash. */
export function normaliseJob(raw: unknown): Job | null {
  if (!raw || typeof raw !== 'object') return null;
  const value = raw as Partial<Job> & Record<string, unknown>;
  if (!value.id || typeof value.id !== 'string') return null;
  const kind: Job['kind'] = value.kind === 'img2img' || value.kind === 'extras' ? value.kind : 'txt2img';
  const state = STATES.has(value.state as Job['state']) ? value.state as Job['state'] : 'done';
  const images = Array.isArray(value.images) ? value.images.flatMap((image) => {
    if (!image || typeof image !== 'object') return [];
    const item = image as Record<string, unknown>;
    if (typeof item.key !== 'string' || !item.key) return [];
    return [{
      key: item.key,
      ...(typeof item.name === 'string' ? { name: item.name } : {}),
      width: positive(item.width),
      height: positive(item.height),
      info: typeof item.info === 'string' ? item.info : '',
      ...(item.took != null ? { took: positive(item.took) } : {}),
      ...(typeof item.fav === 'boolean' ? { fav: item.fav } : {}),
    }];
  }) : [];
  const problem = PROBLEMS.has(value.problem as NonNullable<Job['problem']>) ? value.problem as Job['problem'] : undefined;
  const from = value.source as Record<string, unknown> | null | undefined;
  const source: Job['source'] = !from || typeof from !== 'object' ? undefined : typeof from.key === 'string' ? { key: from.key } : typeof from.upload === 'string' ? { upload: from.upload } : undefined;
  const by = value.by && typeof value.by === 'object' && typeof (value.by as Record<string, unknown>).id === 'string'
    ? { id: String((value.by as Record<string, unknown>).id), name: String((value.by as Record<string, unknown>).name ?? 'Another device') }
    : null;
  return {
    id: value.id,
    kind,
    state,
    made: positive(value.made),
    ...(value.started != null ? { started: positive(value.started) } : {}),
    ...(value.ended != null ? { ended: positive(value.ended) } : {}),
    images,
    prompt: typeof value.prompt === 'string' ? value.prompt : String(value.prompt ?? ''),
    width: value.width == null ? null : positive(value.width),
    height: value.height == null ? null : positive(value.height),
    count: Math.max(1, positive(value.count, 1)),
    ...(typeof value.hires === 'boolean' ? { hires: value.hires } : {}),
    by,
    ...(value.asked === true ? { asked: true } : {}),
    ...(source ? { source } : {}),
    ...(problem ? { problem } : {}),
  };
}

const seen = new Map<string, Job['state']>();

/** Once the job on screen is finished, the next to start takes its place, whichever device it was started on: the phone is also how you
 * watch what the PC makes. One opened from History/Queue is left alone. */
export function followStartedJob(shown: string | null, follow: boolean, next: Job[]): string | null {
  const now = follow ? next.find((job) => job.id === shown) : undefined;
  if (!now || busy(now)) return shown;
  return next.find((job) => job.state === 'working')?.id ?? shown;
}
/** Another picture was finished within ten minutes before this one, so the model is most likely still loaded. */
export const warm = (list: Job[], job: Job) => list.some((j) => j.id !== job.id && j.state === 'done' && j.kind !== 'extras' && !!j.ended && !!job.started && job.started >= j.ended - 1 && job.started - j.ended < 600);
/** What to say before the first step. Another model may still have to load, so after a while it says that. */
export function useBefore(job: Job | null) {
  const near = jobs.useValue((s) => !!job && warm(s.list, job)), id = job?.id, [late, setLate] = useState('');
  useEffect(() => {
    if (!id || !near) return;
    const t = setTimeout(() => setLate(id), 15000);
    return () => clearTimeout(t);
  }, [id, near]);
  return near && late !== id ? 'It starts in a moment' : 'Loading the model can take a minute';
}
/** Taken out of the queue before it began. */
export const takenOut = (j: Job) => j.state === 'stopped' && !j.started;

/** Each app's way of saying that one went wrong while something else is on screen. */
export const wentWrong = { say: (_: Job) => {} };

/** Which list this is. The PC gives it a new name each time something in it changes, so an unchanged one isn't sent again. */
let edition = '';

export async function readJobs() {
  const got = await ask<Job[] | { rev: string; list?: Job[] }>(`/fh/jobs?rev=${encodeURIComponent(edition)}`);
  const raw = Array.isArray(got) ? got : got.list; // a PC with an older version sends the list alone
  if (!Array.isArray(got)) edition = got.rev;
  if (!Array.isArray(raw)) return;
  const list = raw.map(normaliseJob).filter((job): job is Job => !!job);
  const wrong: Job[] = [];
  for (const j of list) {
    const before = seen.get(j.id);
    if (before && before !== 'failed' && j.state === 'failed') wrong.push(j);
    if (before && (before === 'queued' || before === 'working') && (j.state === 'done' || j.state === 'failed')) done(j.state === 'done');
  }
  seen.clear();
  for (const j of list) seen.set(j.id, j.state);
  const previous = jobs.get().list;
  const old = new Map(previous.map((j) => [j.id, j]));
  const next = list.map((j) => settle(old.get(j.id), j));
  const from = jobs.get().shown;
  jobs.set((s) => ({
    list: next.length === s.list.length && next.every((j, k) => j === s.list[k]) ? s.list : next,
    shown: followStartedJob(s.shown, s.follow, next),
    read: true,
  }));
  // One that failed a moment ago may only now make way for the next.
  const left = jobs.get().shown === from ? undefined : next.find((j) => j.id === from && j.state === 'failed');
  const bad = wrong[0] ?? left;
  if (bad) wentWrong.say(bad);
}

/** How far the one being made is. Says whether it still is, and whether something else in the queue has changed. */
async function readNow(id: string): Promise<{ on: boolean; stale: boolean }> {
  const old = jobs.get().now, same = old?.id === id;
  const wanted = prefs.get().preview ? (same ? (old.progress.id_live_preview ?? -1) : -1) : -2;
  const j = await ask<Job & { progress: Progress; rev?: string }>(`/fh/jobs/${id}?preview=${wanted}`);
  if (j.state !== 'working') return { on: false, stale: true };
  const p = j.progress;
  jobs.set({ now: { id, progress: { ...(same ? old.progress : {}), ...p }, preview: p.live_preview ?? (same ? old.preview : null), begun: (same && old.begun) || ((p.progress ?? 0) > 0 && (p.steps ?? 0) > 0) } });
  return { on: true, stale: j.rev !== undefined && j.rev !== edition };
}

export function useJobs() {
  const on = link.useValue((l) => l.state === 'on');
  useEffect(() => {
    if (!on) return;
    edition = ''; // it may be another PC, or one that has started again
    const watch = loop(async () => {
      try {
        const now = jobs.get().list.find((j) => j.state === 'working');
        const is = now ? await readNow(now.id) : { on: false, stale: true };
        if (is.stale) await readJobs();
        if (!is.on && !jobs.get().list.some((j) => j.state === 'working')) jobs.set({ now: null });
      } catch {
        edition = '';
        return 3000;
      }
      return jobs.get().list.some(busy) ? 700 : 2000; // soon enough to show here what the other side has just started
    });
    kick = watch.now;
    return () => {
      kick = () => {};
      watch.stop();
    };
  }, [on]);
}
/** Looks again now: something was just sent, stopped or cleared. */
let kick = () => {};
export const lookNow = () => kick();

export function added(list: unknown[]) {
  const clean = list.map(normaliseJob).filter((job): job is Job => !!job);
  if (!clean.length) return;
  jobs.set((s) => ({ list: [...[...clean].reverse(), ...s.list.filter((j) => !clean.some((n) => n.id === j.id))], shown: clean[0]!.id, follow: true }));
  clean.forEach((j) => seen.set(j.id, j.state));
  edition = '';
  kick();
}
/** The same once more, exactly as it was asked for then. */
export async function againJob(id: string) {
  added([await ask<Job>(`/fh/jobs/${id}/again`, { method: 'POST' })]);
}
/** Makes a waiting one the next, or puts back one that was taken out. */
export async function moveJob(id: string, action: 'first' | 'back') {
  await ask(`/fh/jobs/${id}/${action}`, { method: 'POST' });
  await readJobs();
}
export async function stopJob(id: string, action: 'stop' | 'skip' = 'stop') {
  await ask(`/fh/jobs/${id}/${action}`, { method: 'POST' });
  await readJobs();
}
export async function forgetJobs(ids: string[]) {
  await Promise.all(ids.map((id) => ask(`/fh/jobs/${id}`, { method: 'DELETE' })));
  jobs.set((s) => ({ list: s.list.filter((j) => !ids.includes(j.id)), shown: s.shown && ids.includes(s.shown) ? null : s.shown, follow: s.shown && ids.includes(s.shown) ? false : s.follow }));
}
export const forgetJob = (id: string) => forgetJobs([id]);
