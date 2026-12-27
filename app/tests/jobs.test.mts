import assert from 'node:assert/strict';
import { test } from 'node:test';

import { followStartedJob, normaliseJob, takenOut } from '../src/lib/jobs.ts';
import type { Job } from '../src/lib/types.ts';

test('partial and old job records stay renderable', () => {
  assert.equal(normaliseJob(null), null);
  assert.equal(normaliseJob({ state: 'done' }), null);
  const job = normaliseJob({
    id: 'job-1',
    kind: 'future-kind',
    state: 'new-state',
    made: 'bad',
    images: [null, {}, { key: 'picture-1', info: null, width: 'bad', height: 1024 }, { key: '' }],
    prompt: null,
    count: 0,
    problem: 'future-problem',
    by: { id: 'phone-1' },
  });
  assert.ok(job);
  assert.equal(job.kind, 'txt2img');
  assert.equal(job.state, 'done');
  assert.equal(job.prompt, '');
  assert.equal(job.count, 1);
  assert.equal(job.problem, undefined);
  assert.deepEqual(job.images, [{ key: 'picture-1', width: 0, height: 1024, info: '' }]);
  assert.deepEqual(job.by, { id: 'phone-1', name: 'Another device' });
});

const phone = { id: 'phone', name: 'Phone' }, pc = { id: 'pc', name: 'This PC' };
const at = (id: string, state: Job['state'], by = phone) => ({ id, state, by }) as Job;
test('a job that finishes hands the screen to the next one from the same device', () => {
  const next = (shown: string | null, follow: boolean, list: Job[]) => followStartedJob(shown, follow, list);
  assert.deepEqual(next('one', true, [at('two', 'working'), at('one', 'done')]), { shown: 'two', follow: true });
  assert.deepEqual(next('one', true, [at('two', 'working'), at('one', 'failed')]), { shown: 'two', follow: true });
  assert.deepEqual(next('one', true, [at('two', 'queued'), at('one', 'working')]), { shown: 'one', follow: true });
  assert.deepEqual(next('one', true, [at('two', 'queued'), at('one', 'done')]), { shown: 'one', follow: true });
  assert.deepEqual(next('one', false, [at('two', 'working'), at('one', 'done')]), { shown: 'one', follow: false });
  assert.deepEqual(next(null, true, [at('two', 'working')]), { shown: null, follow: true });
});
test('your finished picture stays when the PC starts its own', () => {
  let s = followStartedJob('one', true, [at('one', 'done')]);
  assert.deepEqual(s, { shown: 'one', follow: false });
  s = followStartedJob(s.shown, s.follow, [at('mine', 'working', pc), at('one', 'done')]);
  assert.equal(s.shown, 'one');
  // The PC's goes first, and yours still waits behind it.
  s = followStartedJob('one', true, [at('two', 'queued'), at('mine', 'working', pc), at('one', 'done')]);
  assert.deepEqual(s, { shown: 'one', follow: true });
  assert.equal(followStartedJob('one', true, [at('two', 'working'), at('mine', 'done', pc), at('one', 'done')]).shown, 'two');
});
test('an adults-only reason and what was asked are kept', () => {
  const j = normaliseJob({ id: 'a', state: 'failed', problem: 'adults-only', asked: true });
  assert.equal(j?.problem, 'adults-only');
  assert.equal(j?.asked, true);
  assert.equal(takenOut(normaliseJob({ id: 'b', state: 'stopped' })!), true);
  assert.equal(takenOut(normaliseJob({ id: 'b', state: 'stopped', started: 5 })!), false);
});

test('valid job records keep their identity and metadata', () => {
  const job = normaliseJob({
    id: 'job-2', kind: 'img2img', state: 'working', made: 42, started: 43,
    images: [{ key: 'picture-2', name: 'One.png', width: 640, height: 832, info: 'seed: 1', took: 12, fav: true }],
    prompt: 'lighthouse', width: 640, height: 832, count: 4, hires: true,
    problem: 'picture', by: { id: 'pc', name: 'Desk' },
  });
  assert.ok(job);
  assert.equal(job.images[0]?.key, 'picture-2');
  assert.equal(job.state, 'working');
  assert.equal(job.problem, 'picture');
  assert.equal(job.count, 4);
});
test('a full drive keeps its own reason', () => {
  assert.equal(normaliseJob({ id: 'a', state: 'failed', problem: 'space' })?.problem, 'space');
});
