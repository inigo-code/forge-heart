import { useEffect } from 'react';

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
  now: { id: string; progress: Progress; preview: string | null } | null;
  /** The job Make is showing, while it's made and until you go back to your prompt. */
  shown: string | null;
};
export const jobs = store<Jobs>({ list: [], read: false, now: null, shown: null });

export const busy = (j: Job) => j.state === 'queued' || j.state === 'working';
const seen = new Map<string, Job['state']>();
/** Which list this is. The PC gives it a new name each time something in it changes, so an unchanged one isn't sent again. */
let edition = '';

export async function readJobs() {
  const got = await ask<Job[] | { rev: string; list?: Job[] }>(`/fh/jobs?rev=${encodeURIComponent(edition)}`);
  const list = Array.isArray(got) ? got : got.list; // a PC with an older version sends the list alone
  if (!Array.isArray(got)) edition = got.rev;
  if (!list) return;
  for (const j of list) {
    const before = seen.get(j.id);
    if (before && (before === 'queued' || before === 'working') && (j.state === 'done' || j.state === 'failed')) done(j.state === 'done');
  }
  seen.clear();
  for (const j of list) seen.set(j.id, j.state);
  const old = new Map(jobs.get().list.map((j) => [j.id, j]));
  const next = list.map((j) => settle(old.get(j.id), j));
  jobs.set((s) => ({ list: next.length === s.list.length && next.every((j, k) => j === s.list[k]) ? s.list : next, read: true }));
}

/** How far the one being made is. Says whether it still is, and whether something else in the queue has changed. */
async function readNow(id: string): Promise<{ on: boolean; stale: boolean }> {
  const old = jobs.get().now, same = old?.id === id;
  const wanted = prefs.get().preview ? (same ? (old.progress.id_live_preview ?? -1) : -1) : -2;
  const j = await ask<Job & { progress: Progress; rev?: string }>(`/fh/jobs/${id}?preview=${wanted}`);
  if (j.state !== 'working') return { on: false, stale: true };
  const p = j.progress;
  jobs.set({ now: { id, progress: { ...(same ? old.progress : {}), ...p }, preview: p.live_preview ?? (same ? old.preview : null) } });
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
      return jobs.get().list.some(busy) ? 700 : 5000;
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

export function added(list: Job[]) {
  if (!list.length) return;
  jobs.set((s) => ({ list: [...[...list].reverse(), ...s.list.filter((j) => !list.some((n) => n.id === j.id))], shown: list[0]!.id }));
  list.forEach((j) => seen.set(j.id, j.state));
  edition = '';
  kick();
}
export async function stopJob(id: string, action: 'stop' | 'skip' = 'stop') {
  await ask(`/fh/jobs/${id}/${action}`, { method: 'POST' });
  await readJobs();
}
export async function forgetJobs(ids: string[]) {
  await Promise.all(ids.map((id) => ask(`/fh/jobs/${id}`, { method: 'DELETE' })));
  jobs.set((s) => ({ list: s.list.filter((j) => !ids.includes(j.id)), shown: s.shown && ids.includes(s.shown) ? null : s.shown }));
}
export const forgetJob = (id: string) => forgetJobs([id]);
