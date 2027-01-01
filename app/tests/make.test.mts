import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';

// make.ts first, as in the app: it's what loads the add-ons.
import { imagePayloads, make, payload, schemas, scriptOf, setArgs, setCore, setDraft } from '../src/lib/make.ts';
import { SCRIPT, joinScene, keep, reuse, sceneIn, scenes, takeOver } from '../src/addons/inigo/state.ts';
import type { Field, Schema, Script } from '../src/lib/types.ts';

const f = (label: string, value: unknown, more = {}) => ({ label, type: 'checkbox', value, ...more }) as unknown as Field;
const script = (name: string, args: Field[], always = true) => ({ name, title: name, always, args }) as unknown as Script;
const core = (o: Record<string, unknown>) => Object.fromEntries(Object.entries(o).map(([k, v]) => [k, f(k, v)]));
const schema = (more: Record<string, unknown> = {}) => ({
  core: core({ prompt: '', negative_prompt: '', styles: [], cfg_scale: 6, distilled_cfg_scale: 3, width: 1024, height: 1024, n_iter: 1, batch_size: 1, enable_hr: false, hr_scale: 2, denoising_strength: 0.75, ...more }),
  scripts: [
    script('sampler', [f('Steps', 20), f('Sampler', 'Euler'), f('Schedule', 'Automatic')]), script('seed', [f('Seed', -1), f('Extra', false), f('Variation', -1), f('Strength', 0), f('W', 0), f('H', 0)]),
    script('freeu', [f('Enabled', false), f('B1', 1.1)]),
    script(SCRIPT, [f('Use Inigo', true), f('Keep this scene', false), f('Keep my prompt, add the scene', true), f('Write the negative box', true)]),
    script('x/y/z plot', [f('X type', 'Seed', { type: 'dropdown', index: true, choices: [['Nothing', 'Nothing'], ['Seed', 'Seed']] })], false),
  ],
  adetailer: [], lists: { styles: [] },
}) as unknown as Schema;
const fresh = JSON.stringify(make.get());
beforeEach(() => {
  make.set(JSON.parse(fresh));
  scenes.set({ txt2img: null, img2img: null, from: {} });
  schemas.set({ txt2img: schema(), img2img: schema({ resize_mode: 0, mask_blur: 4, inpainting_fill: 1, inpaint_full_res: 0, inpaint_full_res_padding: 32, inpainting_mask_invert: 0 }) });
});
const always = (p: Record<string, unknown>) => (p.alwayson_scripts ?? {}) as Record<string, { args: unknown[] }>;

test('an untouched control follows the PC, a touched one is this phone’s', () => {
  setCore('txt2img', { prompt: 'a fox', cfg_scale: 4 });
  const p = payload('txt2img');
  assert.deepEqual([p.prompt, p.cfg_scale, p.steps, p.sampler_name, p.seed], ['a fox', 4, 20, 'Euler', -1]);
  assert.ok(!('enable_hr' in p) && !('hr_scale' in p) && !('subseed' in p));
  assert.equal(always(p).freeu, undefined);
});
test('Hires. fix brings its own controls only when it’s on', () => {
  setCore('txt2img', { enable_hr: true });
  const p = payload('txt2img');
  assert.deepEqual([p.enable_hr, p.hr_scale, p.denoising_strength], [true, 2, 0.75]);
});
test('an extension is sent whole once it’s touched, and dropped if its controls changed', () => {
  setArgs('txt2img', scriptOf('txt2img', 'freeu')!, { 0: true });
  assert.deepEqual(always(payload('txt2img')).freeu, { args: [true, 1.1] });
  const next = schema();
  next.scripts.find((s) => s.name === 'freeu')!.args.unshift(f('New', 'x'));
  schemas.set({ txt2img: next });
  assert.deepEqual(always(payload('txt2img')).freeu, { args: ['x', false, 1.1] });
});
test('the chosen script goes by position where Forge wants one', () => {
  setDraft('txt2img', () => ({ script: 'x/y/z plot' }));
  const p = payload('txt2img');
  assert.deepEqual([p.script_name, p.script_args], ['x/y/z plot', [1]]);
});
test('paint is a mask for inpaint and colour for sketch', () => {
  const picture = { ref: { key: 'k' }, width: 1000, height: 500 };
  make.set({ mode: 'inpaint', pictures: [picture], strokes: [{ w: 0.1, points: [0, 0] }] } as never);
  let [one] = imagePayloads();
  assert.deepEqual((one!.mask as { of: unknown }).of, picture.ref);
  assert.ok(!('paint' in (one!.init_images as object[])[0]!));
  make.set({ mode: 'sketch' });
  setCore('img2img', { scale_by: 1.5 });
  [one] = imagePayloads();
  assert.ok(!('mask' in one!) && 'paint' in (one!.init_images as object[])[0]!);
  assert.deepEqual([one!.width, one!.height], [1504, 752]);
});

test('a scene joins your words without saying anything twice', () => {
  assert.equal(joinScene('Fox, blue_sky,', 'solo, blue sky, (from side:1.2), fox, snow'), 'Fox, blue_sky, solo, (from side:1.2), snow');
  assert.equal(joinScene('', 'solo, snow'), 'solo, snow');
  assert.equal(joinScene('a, b', '(a, b:1.2), c'), 'a, b, (a, b:1.2), c');
});
test('only a kept scene is sent; otherwise your words go alone and Forge writes a new one', () => {
  setCore('txt2img', { prompt: 'a fox', negative_prompt: 'blur' });
  scenes.set({ txt2img: { text: 'solo, snow', negative: 'lowres' } });
  assert.equal(payload('txt2img').prompt, 'a fox');
  assert.deepEqual(always(payload('txt2img'))[SCRIPT], { args: [true, false, true, true] });
  keep('txt2img', true);
  assert.deepEqual([payload('txt2img').prompt, payload('txt2img').negative_prompt], ['a fox, solo, snow', 'blur, lowres']);
  assert.equal(payload('img2img').prompt, '');
});
test('an earlier scene is kept, and can be moved into the prompt and back', () => {
  setCore('txt2img', { prompt: 'a fox' });
  reuse('txt2img', { prompt: 'solo, snow', negative: 'lowres' });
  assert.equal(payload('txt2img').prompt, 'a fox, solo, snow');
  const undo = takeOver('txt2img')!;
  assert.deepEqual([payload('txt2img').prompt, always(payload('txt2img'))[SCRIPT]!.args[0]], ['a fox, solo, snow', false]);
  undo();
  assert.deepEqual([make.get().txt2img.core.prompt, payload('txt2img').prompt], ['a fox', 'a fox, solo, snow']);
});

test('going to Make puts its controls in view, not the last picture', async () => {
  const { goMake } = await import('../src/lib/goMake.ts');
  const { jobs } = await import('../src/lib/jobs.ts');
  jobs.set({ shown: 'a-finished-job' });
  goMake('image');
  assert.equal(jobs.get().shown, null);
  assert.equal(make.get().page, 'image');
  jobs.set({ shown: 'a-finished-job' });
  goMake();
  assert.equal(jobs.get().shown, null);
  assert.equal(make.get().page, 'image');
});

test('two pictures with one name are still two pictures', async () => {
  const { idOf } = await import('../src/lib/words.ts');
  const key = (day: string) => Buffer.from(`C:\\out\\txt2img-images\\${day}\\00001-77.png`).toString('base64url');
  const days = Array.from({ length: 400 }, (_, n) => idOf(key(`2026-${String((n % 12) + 1).padStart(2, '0')}-${n}`)));
  assert.equal(new Set(days).size, 400);
  assert.match(days[0]!, /^[a-z0-9]+$/);
});

test('with two people in the prompt, ADetailer goes over both faces', () => {
  const next = schema();
  next.adetailer = [{ ...f('Model', 'face.pt'), key: 'ad_model' }, { ...f('Top', 0), key: 'ad_mask_k' }] as never;
  schemas.set({ txt2img: next });
  const top = (prompt: string, k: number) => {
    setCore('txt2img', { prompt });
    setDraft('txt2img', () => ({ ad: { on: true, skip: false, units: [{ ad_mask_k: k }] } }) as never);
    return (always(payload('txt2img')).adetailer!.args[2] as { ad_mask_k: number }).ad_mask_k;
  };
  assert.deepEqual([top('1girl, a fox', 1), top('1girl, 1boy, a fox', 1), top('3girls', 1), top('6+girls', 1), top('2girls', 0)], [1, 2, 3, 6, 0]);
});

test('the scene is what Forge added around your words', () => {
  assert.equal(sceneIn('a lighthouse, 1girl, park', 'a lighthouse, '), '1girl, park');
  assert.equal(sceneIn('2girls, talking, a lighthouse, red_hair, park', 'a lighthouse'), '2girls, talking, red_hair, park'); // two people come first
  assert.equal(sceneIn('1girl, park', ''), '1girl, park');
  assert.equal(sceneIn('a lighthouse, sea', '', 'a lighthouse, sea'), ''); // made with the switch off: nothing was written
  assert.equal(sceneIn('1girl, park', 'a lighthouse'), '');
});
