import assert from 'node:assert/strict';
import { test } from 'node:test';

import { more, pageOf, paidNote, posterOf, shelfOf } from '@/lib/civitai';
import type { Item, Version } from '@/lib/civitai';

const version = (id: number, v: Partial<Version> = {}): Version => ({ id, name: 'v', base: null, words: '', file: 'a.safetensors', size: 1, have: false, early: false, pictures: [], ...v });
const item = (id: number, ...versions: Version[]): Item => ({ id, name: 'n', kind: 'LORA', by: null, downloads: 0, likes: 0, about: '', versions });
const pic = (url: string) => ({ url, width: 1, height: 1 });

test('a model without a picture on its newest version borrows one from an older', () => {
  assert.equal(posterOf(item(1, version(1), version(2, { pictures: [pic('b')] }))), 'b');
  assert.equal(posterOf(item(1, version(1, { pictures: [pic('a')] }), version(2, { pictures: [pic('b')] }))), 'a');
  assert.equal(posterOf(item(1, version(1))), undefined);
});
test('what is said beside one that has to be paid for', () => {
  assert.equal(paidNote(version(1)), null);
  assert.match(paidNote(version(1, { early: true, until: '2999-01-11T12:10:00.000Z' }))!, /^Free to all from 11 January\. /);
  assert.match(paidNote(version(1, { early: true, until: null }))!, /^Its maker charges for this one\. /);
});
test('each kind goes to its own shelf', () => {
  assert.deepEqual(['DoRA', 'Checkpoint', 'TextualInversion', 'VAE'].map((k) => shelfOf(k)?.[0]), ['loras', 'checkpoints', 'embeddings', undefined]);
  assert.equal(pageOf(item(7), version(9)), 'https://civitai.com/models/7?modelVersionId=9');
});
test('a model listed twice is shown once', () => {
  assert.deepEqual(more({ items: [item(1)], next: 'a' }, { items: [item(1), item(2)], next: null }), { items: [item(1), item(2)], next: null });
});
