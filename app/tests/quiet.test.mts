import assert from 'node:assert/strict';
import { test } from 'node:test';

import { lay } from '../src/lib/folder.ts';
import { useHints } from '../src/lib/hints.ts';
import { loop } from '../src/lib/loop.ts';
import { applyInfo, make, setCore, undoable } from '../src/lib/make.ts';
import { settle } from '../src/lib/shallow.ts';
import type { Shot } from '../src/lib/types.ts';

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));

test('the same news is the same object, and only what changed is new', () => {
  const old = { a: { x: 1 }, list: [{ id: 1 }, { id: 2 }] };
  assert.equal(settle(old, structuredClone(old)), old);
  const next = settle(old, { a: { x: 1 }, list: [{ id: 1 }, { id: 3 }] });
  assert.equal(next.a, old.a);
  assert.equal(next.list[0], old.list[0]);
  assert.deepEqual(next.list[1], { id: 3 });
  assert.deepEqual(settle({ a: 1, b: 2 } as object, { a: 1 }), { a: 1 });
  assert.deepEqual(settle([1, 2, 3], [1, 2]), [1, 2]);
});
test('rounds never overlap, however often it is nudged', async () => {
  let going = 0, most = 0, n = 0;
  const l = loop(async () => { most = Math.max(most, ++going); n++; await wait(15); going--; return 10000; });
  for (let k = 0; k < 20; k++) l.now();
  await wait(80);
  assert.equal(most, 1);
  assert.equal(n, 2); // the one that was going, and one more for all the nudges
  l.stop();
  l.now();
  await wait(30);
  assert.equal(n, 2);
});
test('a round that fails is tried again', async () => {
  let n = 0;
  const l = loop(async () => { n++; throw new Error('x'); });
  await wait(10);
  l.now();
  await wait(10);
  assert.equal(n, 2);
  l.stop();
});
const shot = (at: number): Shot => ({ key: `k${at}`, name: '', at, day: '', video: false });
test('a new picture goes on top and the rest of the folder stays', () => {
  const had = { items: [5, 4, 3, 2, 1].map(shot), next: 1, busy: false, problem: null };
  assert.deepEqual(lay({ items: [6, 5, 4].map(shot), next: 4, total: 9 }, had), { items: [6, 5, 4, 3, 2, 1].map(shot), next: 1 });
  // 4 was deleted elsewhere
  assert.deepEqual(lay({ items: [6, 5, 3].map(shot), next: 3, total: 9 }, had).items.map((i) => i.at), [6, 5, 3, 2, 1]);
  // too much is new: there would be a gap
  assert.deepEqual(lay({ items: [20, 19].map(shot), next: 19, total: 9 }, had).items.map((i) => i.at), [20, 19]);
  assert.deepEqual(lay({ items: [2, 1].map(shot), next: null, total: 2 }, had).items.map((i) => i.at), [2, 1]);
});
test('pasted words change the prompt and nothing else', () => {
  setCore('txt2img', { prompt: 'old', negative_prompt: 'blur', styles: ['a'], steps: 31 });
  const back = undoable('txt2img');
  assert.ok(applyInfo('a red fox, snow').ok);
  assert.deepEqual(make.get().txt2img.core, { prompt: 'a red fox, snow', negative_prompt: 'blur', styles: ['a'], steps: 31 });
  back();
  assert.equal(make.get().txt2img.core.prompt, 'old');
});
test('nothing is suggested inside a LoRA that is already there', () => {
  const loras = [{ name: 'ink_wash', weight: 0.7 }, { name: 'inkblot' }], hints = (t: string, at = t.length) => useHints(t, at, loras, null, null);
  assert.deepEqual(hints('a, <lora:ink_wash:0.8').hints, []);
  assert.deepEqual(hints('a, <lora:ink_wash:0.8>', 19).hints, []);
  assert.deepEqual(hints('a, <lora:ink_wash:0.8>', 12).hints, []);
  const typed = hints('a, <lora:ink');
  assert.deepEqual(typed.hints.map((h) => h.show), ['ink_wash', 'inkblot']);
  assert.deepEqual(typed.span, { start: 3, end: 12 });
});
