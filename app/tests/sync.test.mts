import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';

import { make, setCore, setDraft, setPictures } from '../src/lib/make.ts';
import { scenes, setScene } from '../src/addons/inigo/state.ts';
import { changed, flat, take } from '../src/lib/sync.ts';
import type { News } from '../src/lib/sync.ts';

const fresh = JSON.stringify(make.get());
let id = 0;
/** What the PC says. It has had everything up to now. */
const news = (rev: number, set: Record<string, unknown>, drop: string[] = []): News => ({ id: `pc${id}`, rev, set, drop, at: Object.fromEntries([...Object.keys(set), ...drop].map((k) => [k, rev])) });
beforeEach(() => {
  id++;
  make.set({ ...JSON.parse(fresh), started: true });
  scenes.set({ txt2img: null, img2img: null, from: {} });
});

test('the first time, the PC’s settings stand and nothing is sent back', () => {
  setCore('txt2img', { prompt: 'typed on the phone', width: 512 });
  assert.ok(take(news(4, { 'txt2img/core/prompt': 'a fox', 'txt2img/core/steps': 30 })));
  assert.deepEqual(make.get().txt2img.core, { prompt: 'a fox', steps: 30 });
  assert.deepEqual(changed(), { set: {}, drop: [] });
});
test('a PC with nothing yet is given all of it', () => {
  setCore('txt2img', { prompt: 'a fox' });
  take(news(0, {}));
  assert.equal(changed().set['txt2img/core/prompt'], 'a fox');
});
test('only what was changed is sent, and what was put back is named', () => {
  take(news(1, { ...flat(), 'txt2img/core/prompt': 'a fox', 'txt2img/scripts/freeu': { sig: 'a', args: { 0: true } } }));
  setCore('txt2img', { steps: 28 });
  setDraft('txt2img', () => ({ scripts: {} }));
  assert.deepEqual(changed(), { set: { 'txt2img/core/steps': 28 }, drop: ['txt2img/scripts/freeu'] });
});
test('a slider moved elsewhere doesn’t undo words being typed here', () => {
  take(news(1, { ...flat(), 'txt2img/core/prompt': 'a fox' }));
  setCore('txt2img', { prompt: 'a fox in the snow' });
  assert.equal(take(news(2, { 'txt2img/core/steps': 12, 'txt2img/core/prompt': 'a wolf' })), false);
  assert.deepEqual(make.get().txt2img.core, { prompt: 'a fox in the snow', steps: 12 });
  assert.deepEqual(changed().set, { 'txt2img/core/prompt': 'a fox in the snow' });
});
test('a setting put back elsewhere follows Forge here again', () => {
  take(news(1, { ...flat(), 'txt2img/core/steps': 12, 'txt2img/script': 'x/y/z plot', 'txt2img/scripts/x/y/z plot': { sig: '', args: {} } }));
  take(news(2, { 'txt2img/script': null }, ['txt2img/core/steps', 'txt2img/scripts/x/y/z plot']));
  assert.deepEqual([make.get().txt2img.core, make.get().txt2img.script, make.get().txt2img.scripts], [{}, null, {}]);
  assert.deepEqual(changed(), { set: {}, drop: [] });
});
test('a picture is shared by its place on the PC, and keeps its own place on this phone', () => {
  take(news(1, flat()));
  setPictures([{ ref: { upload: 'a1' }, width: 100, height: 100, uri: 'file:///x' }]);
  assert.deepEqual(changed().set.pictures, [{ ref: { upload: 'a1' }, width: 100, height: 100 }]);
  take(news(2, { pictures: [{ ref: { upload: 'a1' }, width: 100, height: 100 }], 'img2img/core/width': 104, 'img2img/core/height': 104, 'img2img/core/scale_by': 0 }));
  assert.equal(make.get().pictures[0]!.uri, 'file:///x');
});
test('the scene goes along, and an add-on this app lacks is left alone', () => {
  take(news(1, { ...flat(), 'addon/someone else/x': 1 }));
  assert.deepEqual(changed(), { set: {}, drop: [] });
  setScene('txt2img', { text: 'harbour, dawn', negative: '' });
  assert.deepEqual(changed().set, { 'addon/inigo prompt/txt2img': { text: 'harbour, dawn', negative: '' } });
});
test('a window that already knows this PC follows it as a phone does', () => {
  // A window's very first meeting, where its own settings lead, needs a page with nothing kept: it was tried in the real window.
  take(news(1, { ...flat(), 'txt2img/core/steps': 9 }), true);
  assert.equal(make.get().txt2img.core.steps, 9);
});
