import assert from 'node:assert/strict';
import { test } from 'node:test';

const { newer } = await import('../src/lib/update.ts');
const { normaliseJob } = await import('../src/lib/jobs.ts');
const { tight } = await import('../src/lib/civitai.ts');

test('a later version is noticed, and nothing else is', () => {
  assert.ok(newer('1.3.7', '1.3.6') && newer('1.10.0', '1.9.9') && newer('2.0', '1.9.9'));
  assert.ok(!newer('1.3.6', '1.3.6') && !newer('1.3.5', '1.3.6') && !newer('1.3', '1.3.0'));
  assert.ok(!newer(null, '1.3.6') && !newer('1.3.7', undefined) && !newer('soon', '1.3.6'));
});
test('an upscale keeps the picture it came from', () => {
  const of = (source: unknown) => normaliseJob({ id: 'a', kind: 'extras', state: 'done', source })?.source;
  assert.deepEqual(of({ key: 'k', more: 1 }), { key: 'k' });
  assert.deepEqual(of({ upload: 'u' }), { upload: 'u' });
  assert.equal(of({ key: 4 }), undefined);
  assert.equal(of('C:/'), undefined);
});
test('a model that would fill the drive is held back', () => {
  const v = { size: 6e9 } as never;
  assert.ok(tight({ free: 7e9 } as never, v) && !tight({ free: 8e9 } as never, v) && !tight(undefined, v));
});
