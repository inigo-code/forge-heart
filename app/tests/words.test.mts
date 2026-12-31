import assert from 'node:assert/strict';
import { test } from 'node:test';

import { readInfo } from '../src/lib/infotext.ts';
import { complete, dropLora, editedTo, escape, join, loras, pieces, setLora, typing, weigh } from '../src/lib/prompt.ts';
import { marks, snap } from '../src/lib/scale.ts';
import { dayName } from '../src/lib/words.ts';

test('a LoRA goes in once, with its words, and comes out clean', () => {
  const a = setLora('a lighthouse,', 'ink_wash', 0.7, 'ink wash, a lighthouse');
  assert.equal(a, 'a lighthouse, <lora:ink_wash:0.7>, ink wash');
  assert.equal(setLora(a, 'INK_wash', 1), 'a lighthouse, <lora:INK_wash:1>, ink wash');
  assert.equal(dropLora(a, 'ink_wash', 'ink wash'), 'a lighthouse');
  assert.deepEqual(loras('x <lora:a:0.5> <lora:b>'), [{ name: 'a', weight: 0.5 }, { name: 'b', weight: 1 }]);
  assert.equal(pieces(a).map((p) => p.text).join(''), a);
});
test('weights go up, down and away again', () => {
  const up = weigh('red fox, snow', { start: 2, end: 2 }, 0.1)!;
  assert.equal(up.text, '(red fox:1.1), snow');
  assert.equal(weigh(up.text, { start: 4, end: 4 }, -0.1)!.text, 'red fox, snow');
  assert.equal(weigh('<lora:a:1>', { start: 3, end: 3 }, 0.1)!.text, '<lora:a:1.05>');
  assert.equal(weigh(' , ', { start: 1, end: 1 }, 0.1), null);
});
test('suggestions take the word at the cursor', () => {
  const t = 'snow, blu, night', span = typing(t, 9);
  assert.equal(span.word, 'blu');
  assert.deepEqual(complete(t, span, 'blue sky'), { text: 'snow, blue sky, night', at: 14 });
  assert.equal(escape('fox_(animal)', true), 'fox \\(animal\\)');
  assert.equal(editedTo('a cat', 'a black cat'), 7);
  assert.equal(join('A, b', 'a, c'), 'A, b, c');
});
test('a picture’s settings are read back', () => {
  const i = readInfo('a fox\nin snow\nNegative prompt: blur\nlow\nSteps: 20, Sampler: DPM++ 2M, Schedule type: Karras, Seed: 5, Size: 832x1216, Note: "a, \\"b\\": c"');
  assert.equal(i.prompt, 'a fox\nin snow');
  assert.equal(i.negative, 'blur\nlow');
  assert.equal(i.values.Sampler, 'DPM++ 2M');
  assert.equal(i.values.Note, 'a, "b": c');
  assert.equal(readInfo('only words, no settings: here').prompt, 'only words, no settings: here');
});
test('a rule reaches both ends and lands on round numbers', () => {
  assert.equal(snap(7.4, 1, 150, 5), 5);
  assert.equal(snap(0, 1, 150, 5), 1);
  assert.equal(snap(151, 1, 150, 5), 150);
  assert.equal(snap(0.333, 0, 1, 0.05), 0.35);
  for (const [a, b] of [[0, 1], [1, 150], [64, 2048], [-1, 1], [5, 5]] as const) assert.ok(marks(a, b, 8).at.length <= 9, `${a} to ${b}`);
});
test('a drive is called by its letter, and speaks up only when there is little left', async () => {
  const { driveName, spaceNote } = await import('../src/lib/words.ts');
  const d = { drive: 'C:', free: 4e9, total: 5e11, low: true, full: false };
  assert.equal(driveName(d), 'drive C');
  assert.equal(driveName({ ...d, drive: '\\\\NAS\\PICTURES' }), 'the drive with your pictures');
  assert.match(spaceNote(d), /^Room is running low\./);
  assert.match(spaceNote({ ...d, full: true }), /^Drive C is full\./);
  assert.equal(spaceNote({ ...d, low: false }), '');
});

test('a day of the last months has no year, even in January', () => {
  const ago = (days: number) => dayName(Date.now() / 1000 - days * 86400);
  assert.equal(ago(0), 'Today');
  assert.equal(ago(1), 'Yesterday');
  assert.match(ago(20), /^\d{1,2} \p{L}+$/u);
  assert.match(ago(290), /^\d{1,2} \p{L}+$/u);
  assert.match(ago(400), /^\d{1,2} \p{L}+ \d{4}$/u);
});
