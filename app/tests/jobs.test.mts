import assert from 'node:assert/strict';
import { test } from 'node:test';

import { followStartedJob, normaliseJob } from '../src/lib/jobs.ts';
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

test('a job that finishes hands the screen to the next running job', () => {
  const before = [
    { id: 'one', state: 'working' },
    { id: 'two', state: 'queued' },
  ] as Job[];
  const after = [
    { id: 'one', state: 'done' },
    { id: 'two', state: 'working' },
  ] as Job[];
  assert.equal(followStartedJob('one', true, before, after), 'two');
  assert.equal(followStartedJob('two', true, before, after), 'two');
  assert.equal(followStartedJob('one', false, before, after), 'one');
  assert.equal(followStartedJob('older', true, [ { id: 'older', state: 'done' } ] as Job[], after), 'older');
  assert.equal(followStartedJob(null, true, before, after), null);
  const queued = [{ id: 'one', state: 'done' }, { id: 'two', state: 'queued' }] as Job[];
  const started = [{ id: 'one', state: 'done' }, { id: 'two', state: 'working' }] as Job[];
  assert.equal(followStartedJob('one', true, queued, started), 'two');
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
