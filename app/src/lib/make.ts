import { ADDONS } from '@/addons/list';

import { disk } from './disk';
import { ask, link } from './pc';
import { readInfo } from './infotext';
import { settle } from './shallow';
import { store } from './store';
import type { Choice, Field, Job, JobKind, Schema, Script, Source, Stroke, Tab, Value } from './types';
import { many, plain } from './words';

// What will be made: the same controls as the desktop page, with this phone's own values. A value is kept only once it
// differs from Forge's own, so a control you never touched always follows the PC.

// ---- Forge's controls

type Schemas = { txt2img: Schema | null; img2img: Schema | null; loading: boolean; problem: unknown };
export const schemas = store<Schemas>({ txt2img: disk.read<Schema>('schema-txt2img'), img2img: disk.read<Schema>('schema-img2img'), loading: false, problem: null });

/** Reads both pages' controls again when Forge has come back since they were last read: an extension may have been added. */
let readFor = -1;
export async function readSchemas(force = false) {
  const boot = link.get().status?.boot ?? 0;
  if (schemas.get().loading || (!force && readFor === boot)) return;
  schemas.set({ loading: true, problem: null });
  try {
    const [txt2img, img2img] = await Promise.all([ask<Schema>('/fh/schema/txt2img', { timeout: 60000 }), ask<Schema>('/fh/schema/img2img', { timeout: 60000 })]);
    readFor = boot;
    const old = schemas.get(), next = { txt2img: settle(old.txt2img, txt2img), img2img: settle(old.img2img, img2img) };
    if (next.txt2img !== old.txt2img) disk.write('schema-txt2img', txt2img);
    if (next.img2img !== old.img2img) disk.write('schema-img2img', img2img);
    schemas.set(next);
    await readPreset(true);
  } catch (problem) {
    schemas.set({ problem });
  } finally {
    schemas.set({ loading: false });
  }
}

export type Presets = { now: string; names: Choice[]; modules: string[]; dtype: string; dtypes: string[] };
type PresetValues = Record<string, { value?: Value; visible?: boolean; label?: string; minimum?: number; maximum?: number; step?: number }>;
export const presets = store<{ list: Presets | null }>({ list: null });

// ---- This phone's values

export type ScriptDraft = {
  /** The extension's controls when these values were set. If it has other controls now, the values would land on the wrong ones, so they're dropped. */
  sig: string;
  args: Record<number, Value>;
  /** Lists and controls the extension changed in answer to a choice (Subject reloads the characters). */
  live?: Record<number, { choices?: Choice[]; hidden?: boolean }>;
};
export type Unit = Record<string, Value>;
export type ControlUnit = {
  enabled: boolean; type: string; module: string; model: string; weight: number; start: number; end: number; mode: string; resize: string;
  pixel: boolean; res: number; a: number; b: number; hr: string; picture: Source | null; mask: Stroke[];
};
export const NEW_UNIT: ControlUnit = {
  enabled: false, type: 'All', module: 'None', model: 'None', weight: 1, start: 0, end: 1, mode: 'Balanced', resize: 'Crop and Resize', pixel: true, res: 512, a: -1, b: -1, hr: 'Both', picture: null, mask: [],
};
export type Draft = {
  core: Record<string, Value>;
  scripts: Record<string, ScriptDraft>;
  /** The one script chosen from the desktop's Script list. */
  script: string | null;
  ad: { on: boolean; skip: boolean; units: Unit[] };
  cn: ControlUnit[];
};
export type ImageMode = 'img2img' | 'sketch' | 'inpaint' | 'inpaint_sketch' | 'inpaint_upload';
export type Upscale = { pictures: Source[]; by: number; toSize: boolean; width: number; height: number; crop: boolean; first: string; second: string; visible: number };
export type Page = 'text' | 'image' | 'upscale';

const EMPTY: Draft = { core: {}, scripts: {}, script: null, ad: { on: false, skip: false, units: [{}, {}, {}, {}] }, cn: [NEW_UNIT, NEW_UNIT, NEW_UNIT] };
export type Make = {
  page: Page;
  txt2img: Draft;
  img2img: Draft;
  mode: ImageMode;
  pictures: Source[];
  strokes: Stroke[];
  mask: Source | null;
  upscale: Upscale;
  /** Controls the UI Preset shows, hides or relabels, by API name. */
  shape: Record<Tab, Record<string, Partial<Field>>>;
  /** The preset's values were taken once; after that this phone's own stay. */
  started: boolean;
  lastSeed: number | null;
};

export const make = store<Make>(
  {
    page: 'text', txt2img: EMPTY, img2img: EMPTY, mode: 'img2img', pictures: [], strokes: [], mask: null,
    upscale: { pictures: [], by: 2, toSize: false, width: 1024, height: 1024, crop: true, first: '', second: 'None', visible: 0 },
    shape: { txt2img: {}, img2img: {} }, started: false, lastSeed: null,
  },
  { name: 'make' },
);

/** What an add-on will send after your own words, for the token count. */
export const added = store<Record<Tab, string>>({ txt2img: '', img2img: '' });

export const setDraft = (tab: Tab, next: (d: Draft) => Partial<Draft>) => make.set((m) => ({ [tab]: { ...m[tab], ...next(m[tab]) } }) as Partial<Make>);

// ---- One control at a time

/** The API keeps these beside the prompt, but the page draws them as small scripts of their own. */
const FROM_SCRIPT: Record<string, [script: string, arg: number]> = {
  steps: ['sampler', 0], sampler_name: ['sampler', 1], scheduler: ['sampler', 2],
  seed: ['seed', 0], subseed: ['seed', 2], subseed_strength: ['seed', 3], seed_resize_from_w: ['seed', 4], seed_resize_from_h: ['seed', 5],
  refiner_on: ['refiner', 0], refiner_checkpoint: ['refiner', 1], refiner_switch_at: ['refiner', 2], refiner_cfg: ['refiner', 3],
};
export const OWN_SCREEN = new Set(['sampler', 'seed', 'refiner', 'controlnet', 'adetailer']);

export function fieldOf(schema: Schema | null, name: string, shape?: Partial<Field>): Field | null {
  const at = FROM_SCRIPT[name];
  const f = at ? schema?.scripts.find((s) => s.name === at[0])?.args[at[1]] : schema?.core[name];
  return f ? (shape ? { ...f, ...shape } : f) : null;
}

export function useCore(tab: Tab, name: string) {
  const field = schemas.useValue((s) => s[tab] && fieldOf(s[tab], name));
  const shape = make.useValue((m) => m.shape[tab][name]);
  const mine = make.useValue((m) => m[tab].core[name]);
  return { field: field && shape ? { ...field, ...shape } : field, value: mine !== undefined ? mine : (field?.value ?? null), set: (v: Value) => setCore(tab, { [name]: v }) };
}
export const setCore = (tab: Tab, values: Record<string, Value>) => setDraft(tab, (d) => ({ core: { ...d.core, ...values } }));
export const coreValue = (tab: Tab, name: string, m = make.get()): Value => m[tab].core[name] ?? fieldOf(schemas.get()[tab], name)?.value ?? null;

export const signature = (s: Script) => s.args.map((a) => a.label).join('|');
export const scriptOf = (tab: Tab, name: string, s = schemas.get()) => s[tab]?.scripts.find((x) => x.name === name) ?? null;
const draftOf = (d: Pick<Draft, 'scripts'>, s: Script) => (d.scripts[s.name]?.sig === signature(s) ? d.scripts[s.name]! : { sig: signature(s), args: {} });

export function argsOf(d: Pick<Draft, 'scripts'>, s: Script): Value[] {
  const mine = draftOf(d, s).args;
  return s.args.map((a, k) => (k in mine ? mine[k]! : a.value));
}
/** An extension's controls as they stand, with lists it has since changed. */
export function fieldsOf(d: Pick<Draft, 'scripts'>, s: Script): Field[] {
  const live = draftOf(d, s).live ?? {};
  return s.args.map((a, k) => (live[k] ? { ...a, ...live[k] } : a));
}

export function setArgs(tab: Tab, s: Script, values: Record<number, Value>) {
  setDraft(tab, (d) => {
    const old = draftOf(d, s);
    return { scripts: { ...d.scripts, [s.name]: { ...old, args: { ...old.args, ...values } } } };
  });
  const asks = Object.keys(values).map(Number).filter((k) => s.args[k]?.refresh);
  if (asks.length) void refresh(tab, s, asks);
}
export const resetScript = (tab: Tab, name: string) =>
  setDraft(tab, (d) => {
    const { [name]: _gone, ...scripts } = d.scripts;
    return { scripts };
  });

/** Asks Forge for the lists that follow a choice, as the desktop page does by itself. */
async function refresh(tab: Tab, s: Script, changed: number[]) {
  for (const k of changed) {
    const got = await ask<{ changed: Record<number, { choices?: Choice[]; hidden?: boolean; value?: Value }> }>(`/fh/refresh/${tab}`, {
      json: { script: s.name, changed: k, values: argsOf(make.get()[tab], s) },
    }).catch(() => null);
    if (!got) continue;
    setDraft(tab, (d) => {
      const old = draftOf(d, s), live = { ...old.live }, args = { ...old.args };
      for (const [n, u] of Object.entries(got.changed)) {
        const at = Number(n), { value, ...rest } = u;
        if (Object.keys(rest).length) live[at] = { ...live[at], ...rest };
        if (value !== undefined) args[at] = value;
      }
      return { scripts: { ...d.scripts, [s.name]: { ...old, args, live } } };
    });
  }
}

const NOT_SWITCH = /^enabled for/i;
/** The control that turns an extension on, when it has one. */
export function switchOf(s: Script): number | null {
  const a = s.args[0];
  if (a?.type !== 'checkbox') return null;
  const own = a.label.replace(/ integrated$/i, '').toLowerCase();
  return (a.hidden && !a.group?.length) || own === s.title.toLowerCase() || (/\benabled?\b|^use /i.test(a.label) && !NOT_SWITCH.test(a.label)) ? 0 : null;
}

const label = (f: Field, v: Value): string => {
  if (v === null) return f.label;
  if (typeof v === 'boolean') return f.label;
  if (f.type === 'gallery') return many((v as Source[]).length, 'picture');
  if (Array.isArray(v)) return `${f.label} ${v.join(', ')}`;
  const named = f.choices?.find((c) => c[1] === v)?.[0] ?? v;
  return `${f.label} ${typeof named === 'number' ? Number(named.toFixed(3)) : named}`;
};

/** What an extension is set to, short enough for one line: whatever differs from Forge's own values. */
export function summary(d: Pick<Draft, 'scripts'>, s: Script): { on: boolean; text: string; used: boolean } {
  const at = switchOf(s), args = argsOf(d, s), fields = fieldsOf(d, s);
  const on = at === null || !!args[at];
  const own = fields.flatMap((f, k) => (k !== at && !f.hidden && f.type !== 'unknown' && JSON.stringify(args[k]) !== JSON.stringify(s.args[k]!.value) ? [label(f, args[k]!)] : []));
  if (at !== null && !on) return { on, text: 'Off', used: false };
  return { on, text: own.length ? own.slice(0, 3).join(', ') : at === null ? 'Nothing changed' : 'On, with its usual settings', used: own.length > 0 || (at !== null && on !== !!s.args[at]!.value) };
}

// ---- ADetailer and ControlNet, which have pages of their own

export const unitValue = (schema: Schema | null, unit: Unit, n: number, name: string): Value =>
  name in unit ? unit[name]! : name === 'ad_tab_enable' ? n === 0 : (schema?.adetailer.find((f) => f.key === name)?.value ?? null);
export const setUnit = (tab: Tab, n: number, values: Unit) => setDraft(tab, (d) => ({ ad: { ...d.ad, units: d.ad.units.map((u, k) => (k === n ? { ...u, ...values } : u)) } }));
export function setAd(tab: Tab, on: boolean) {
  const schema = schemas.get()[tab], unit = make.get()[tab].ad.units[0]!;
  setDraft(tab, (d) => ({ ad: { ...d.ad, on } }));
  // On with no detector chosen does nothing at all, so the first one for faces is chosen.
  if (on && unitValue(schema, unit, 0, 'ad_model') === 'None') {
    const names = (schema?.adetailer.find((f) => f.key === 'ad_model')?.choices ?? []).map((c) => String(c[1]));
    const face = names.find((m) => /face/i.test(m) && /seg|yolo/i.test(m)) ?? names.find((m) => m !== 'None');
    if (face) setUnit(tab, 0, { ad_model: face });
  }
}
export function adSummary(d: Draft, schema: Schema | null): string {
  if (!d.ad.on) return 'Off';
  const used = d.ad.units.map((u, n) => ({ u, n })).filter(({ u, n }) => unitValue(schema, u, n, 'ad_tab_enable') && unitValue(schema, u, n, 'ad_model') !== 'None');
  if (!used.length) return 'On, with no detector chosen';
  return used.map(({ u, n }) => `${plain(String(unitValue(schema, u, n, 'ad_model')))}, strength ${unitValue(schema, u, n, 'ad_denoising_strength')}`).join('; ');
}
export const setControl = (tab: Tab, n: number, values: Partial<ControlUnit>) => setDraft(tab, (d) => ({ cn: d.cn.map((u, k) => (k === n ? { ...u, ...values } : u)) }));
export function cnSummary(d: Draft): string {
  const on = d.cn.filter((u) => u.enabled);
  return on.length ? on.map((u) => (u.type !== 'All' ? u.type : u.module !== 'None' ? u.module : plain(u.model))).join(', ') : 'Nothing in use';
}
export function hiresSummary(m: Make): string {
  if (!coreValue('txt2img', 'enable_hr', m)) return 'Off';
  const by = coreValue('txt2img', 'hr_scale', m), x = Number(coreValue('txt2img', 'hr_resize_x', m)), y = Number(coreValue('txt2img', 'hr_resize_y', m)), steps = Number(coreValue('txt2img', 'hr_second_pass_steps', m));
  return `${x || y ? `To ${x || 'any'} × ${y || 'any'}` : `${by} times`}, ${coreValue('txt2img', 'hr_upscaler', m)}${steps ? `, ${steps} steps` : ''}`;
}

// ---- The UI Preset

const BOTH: Tab[] = ['txt2img', 'img2img'];
const PRESET: Record<string, [Tab, string]> = {
  txt2img_steps: ['txt2img', 'steps'], txt2img_hires_steps: ['txt2img', 'hr_second_pass_steps'], img2img_steps: ['img2img', 'steps'],
  txt2img_sampling: ['txt2img', 'sampler_name'], hr_sampler: ['txt2img', 'hr_sampler_name'], img2img_sampling: ['img2img', 'sampler_name'],
  txt2img_scheduler: ['txt2img', 'scheduler'], hr_scheduler: ['txt2img', 'hr_scheduler'], img2img_scheduler: ['img2img', 'scheduler'],
  txt2img_width: ['txt2img', 'width'], txt2img_height: ['txt2img', 'height'], img2img_width: ['img2img', 'width'], img2img_height: ['img2img', 'height'],
  txt2img_hr_resize_x: ['txt2img', 'hr_resize_x'], txt2img_hr_resize_y: ['txt2img', 'hr_resize_y'],
  txt2img_cfg_scale: ['txt2img', 'cfg_scale'], txt2img_hr_cfg: ['txt2img', 'hr_cfg'], img2img_cfg_scale: ['img2img', 'cfg_scale'],
  txt2img_distilled_cfg_scale: ['txt2img', 'distilled_cfg_scale'], txt2img_hr_distilled_cfg: ['txt2img', 'hr_distilled_cfg'], img2img_distilled_cfg_scale: ['img2img', 'distilled_cfg_scale'],
  txt2img_batch_size: ['txt2img', 'batch_size'], img2img_batch_size: ['img2img', 'batch_size'],
};

function takePreset(values: PresetValues, tabs: Tab[]) {
  const shape: Make['shape'] = { txt2img: {}, img2img: {} }, core: Record<Tab, Record<string, Value>> = { txt2img: {}, img2img: {} };
  for (const [id, u] of Object.entries(values)) {
    const to = PRESET[id];
    if (!to) continue;
    const s: Partial<Field> = {};
    if (u.visible !== undefined) s.hidden = !u.visible;
    if (u.label) s.label = u.label;
    if (u.minimum !== undefined) s.min = u.minimum;
    if (u.maximum !== undefined) s.max = u.maximum;
    if (u.step !== undefined) s.step = u.step;
    if (Object.keys(s).length) shape[to[0]][to[1]] = s;
    if (u.value !== undefined && u.value !== null) core[to[0]][to[1]] = u.value;
  }
  make.set((m) => ({ shape: settle(m.shape, shape) }));
  tabs.forEach((t) => setCore(t, core[t]));
}

export async function readPreset(quietly = false) {
  try {
    const got = await ask<Presets & { values: PresetValues }>('/fh/preset', { timeout: 60000 });
    presets.set((p) => ({ list: settle(p.list, { now: got.now, names: got.names, modules: got.modules, dtype: got.dtype, dtypes: got.dtypes }) }));
    takePreset(got.values, make.get().started ? [] : BOTH);
    make.set({ started: true });
  } catch (e) {
    if (!quietly) throw e;
  }
}
export async function choosePreset(name: string) {
  const got = await ask<{ values: PresetValues }>('/fh/preset', { json: { name }, timeout: 120000 });
  takePreset(got.values, BOTH);
  await readPreset(true);
}
/** Back to Forge's own values and the preset's. The words stay, and so does the add-ons' own page. */
export async function startFresh(tab: Tab) {
  const got = await ask<{ values: PresetValues }>('/fh/preset', { timeout: 60000 });
  setDraft(tab, (d) => ({ ...EMPTY, scripts: Object.fromEntries(Object.entries(d.scripts).filter(([n]) => ADDONS.some((a) => a.script === n))), core: Object.fromEntries(['prompt', 'negative_prompt', 'styles'].flatMap((n) => (d.core[n] === undefined ? [] : [[n, d.core[n]]]))) }));
  takePreset(got.values, [tab]);
}
/** Remembers a page of Make as it is, and gives back a way to put it so again. */
export function undoable(tab: Tab): () => void {
  const was = make.get()[tab];
  return () => make.set({ [tab]: was } as Partial<Make>);
}

// ---- Sending it

const known = (s: Script) => s.args.every((a) => a.type !== 'unknown');
const wire = (f: Field, v: Value): unknown =>
  f.type === 'gallery' ? ((v as Source[] | null) ?? []).map((p) => ({ $picture: p.ref })) : f.index && f.choices ? Math.max(0, f.choices.findIndex((c) => c[1] === v)) : v;
const eight = (n: number) => Math.max(64, Math.round(n / 8) * 8);

function controlArgs(d: Draft) {
  return d.cn.map((u) => ({
    enabled: u.enabled, module: u.module, model: u.model, weight: u.weight, resize_mode: u.resize, processor_res: u.pixel ? -1 : u.res, threshold_a: u.a, threshold_b: u.b,
    guidance_start: u.start, guidance_end: u.end, pixel_perfect: u.pixel, control_mode: u.mode, hr_option: u.hr, type_filter: u.type,
    image: u.enabled && u.picture ? { $picture: u.picture.ref } : null,
    ...(u.enabled && u.picture && u.mask.length ? { mask_image: { $mask: u.mask, of: u.picture.ref } } : {}),
  }));
}

const SKIP = new Set(['prompt', 'negative_prompt', 'styles', 'override_settings', 'scale_by', 'refiner_on']);

/** Girl and boy counts in the prompt. Names are not faces. */
function facesIn(prompt: string): number {
  let n = 0;
  for (const raw of prompt.toLowerCase().split(/[,;\n]+/)) {
    const tag = raw.trim().replace(/\s+/g, '_');
    const counted = /^(\d+)(?:girls?|boys?)$/.exec(tag);
    if (counted) n += Number(counted[1]);
    else if (tag === '6+girls' || tag === '6+boys') n += 6;
  }
  return n;
}

export function payload(tab: Tab, m = make.get(), s = schemas.get()): Record<string, unknown> {
  const schema = s[tab], d = m[tab], out: Record<string, unknown> = {};
  const value = (n: string) => coreValue(tab, n, m);
  out.prompt = value('prompt') ?? '';
  out.negative_prompt = value('negative_prompt') ?? '';
  out.styles = value('styles') ?? [];
  const hires = tab === 'txt2img' && !!value('enable_hr');
  for (const n of ['steps', 'sampler_name', 'scheduler', 'cfg_scale', 'distilled_cfg_scale', 'width', 'height', 'n_iter', 'batch_size', 'seed']) out[n] = value(n);
  if (value('subseed_strength')) Object.assign(out, { subseed: value('subseed'), subseed_strength: value('subseed_strength') });
  if (Number(value('seed_resize_from_w')) > 0 && Number(value('seed_resize_from_h')) > 0) Object.assign(out, { seed_resize_from_w: value('seed_resize_from_w'), seed_resize_from_h: value('seed_resize_from_h') });
  if (value('refiner_on') && value('refiner_checkpoint') && value('refiner_checkpoint') !== 'None') {
    const cfg = Number(value('refiner_cfg'));
    Object.assign(out, { refiner_checkpoint: value('refiner_checkpoint'), refiner_switch_at: value('refiner_switch_at'), ...(cfg >= 1 ? { refiner_cfg: cfg } : {}) });
  }
  if (hires) for (const n of Object.keys(schema?.core ?? {})) if ((n.startsWith('hr_') || n === 'enable_hr' || n === 'denoising_strength') && !SKIP.has(n)) out[n] = value(n);
  if (tab === 'img2img') {
    for (const n of ['denoising_strength', 'resize_mode']) out[n] = value(n);
    out.resize_mode = wire(schema?.core.resize_mode ?? ({} as Field), value('resize_mode'));
    if (m.mode.startsWith('inpaint'))
      for (const n of ['mask_blur', 'inpainting_fill', 'inpaint_full_res', 'inpaint_full_res_padding', 'inpainting_mask_invert']) out[n] = wire(schema?.core[n] ?? ({} as Field), value(n));
  }

  const always: Record<string, { args: unknown[] }> = {};
  for (const x of schema?.scripts ?? []) {
    if (!x.always || OWN_SCREEN.has(x.name) || !known(x)) continue;
    // Untouched, Forge's own values stand. An add-on's extension is always told, because it keeps a memory of the desktop's switch.
    if (d.scripts[x.name] || ADDONS.some((a) => a.script === x.name)) always[x.name] = { args: argsOf(d, x).map((v, k) => wire(fieldsOf(d, x)[k]!, v)) };
  }
  if (d.ad.on && schema?.adetailer.length) {
    const keys = schema.adetailer.flatMap((f) => (f.key && !f.key.startsWith('ad_main') && f.key !== 'ad_skip_img2img' ? [f] : []));
    const faces = facesIn(String(out.prompt ?? ''));
    always.adetailer = {
      args: [true, d.ad.skip, ...d.ad.units.map((u, n) => {
        const unit = Object.fromEntries(keys.map((f) => [f.key!, wire(f, unitValue(schema, u, n, f.key!))]));
        // A saved top-1 mask refines only the largest face. Two people each get a pass.
        if (faces >= 2 && (unit.ad_mask_k === 1 || unit.ad_mask_k === '1')) unit.ad_mask_k = Math.min(faces, 6);
        return unit;
      })],
    };
  }
  if (d.cn.some((u) => u.enabled)) always.controlnet = { args: controlArgs(d) };
  if (Object.keys(always).length) out.alwayson_scripts = always;
  const picked = d.script ? schema?.scripts.find((x) => !x.always && x.name === d.script) : null;
  if (picked) Object.assign(out, { script_name: picked.name, script_args: argsOf(d, picked).map((v, k) => wire(fieldsOf(d, picked)[k]!, v)) });
  return ADDONS.reduce((body, a) => (a.sending && schema?.scripts.some((x) => x.name === a.script) ? a.sending(tab, body) : body), out);
}

export function imagePayloads(m = make.get()): Record<string, unknown>[] {
  const base = payload('img2img', m);
  const by = Number(m.img2img.core.scale_by ?? 0);
  return m.pictures.map((p) => {
    const one: Record<string, unknown> = { ...base, include_init_images: false };
    if (by) Object.assign(one, { width: eight(p.width * by), height: eight(p.height * by) });
    // With several pictures there is one shared set of settings and nothing painted, as in the desktop's Batch.
    const paint = m.pictures.length === 1 ? m.strokes : [];
    const colour = m.mode === 'sketch' || m.mode === 'inpaint_sketch';
    one.init_images = [{ $picture: p.ref, ...(colour && paint.length ? { paint } : {}) }];
    if (m.mode === 'inpaint_upload' && m.mask) one.mask = { $picture: m.mask.ref };
    else if (m.mode.startsWith('inpaint') && paint.length) one.mask = { $mask: paint, of: p.ref };
    return one;
  });
}

export const upscalePayloads = (u: Upscale) =>
  u.pictures.map((p) => ({
    image: { $picture: p.ref }, resize_mode: u.toSize ? 1 : 0, upscaling_resize: u.by, upscaling_resize_w: u.width, upscaling_resize_h: u.height, upscaling_crop: u.crop,
    upscaler_1: u.first || 'None', upscaler_2: u.second, extras_upscaler_2_visibility: u.second === 'None' ? 0 : u.visible, width: u.toSize ? u.width : Math.round(p.width * u.by), height: u.toSize ? u.height : Math.round(p.height * u.by),
  }));

/** What Make is set to goes along, so the job can be changed later just as it was. */
export async function send(kind: JobKind, body: Record<string, unknown>, set: Record<string, unknown> = {}): Promise<Job> {
  return ask<Job>('/fh/jobs', { json: { kind, payload: body, make: set }, timeout: 60000 });
}

// ---- Using a picture's settings again

const from: Record<string, string> = {
  Steps: 'steps', Sampler: 'sampler_name', 'Schedule type': 'scheduler', 'CFG scale': 'cfg_scale', 'Distilled CFG Scale': 'distilled_cfg_scale', Shift: 'distilled_cfg_scale', Seed: 'seed',
  'Variation seed': 'subseed', 'Variation seed strength': 'subseed_strength', 'Denoising strength': 'denoising_strength', 'Hires upscale': 'hr_scale', 'Hires steps': 'hr_second_pass_steps',
  'Hires upscaler': 'hr_upscaler', 'Hires CFG Scale': 'hr_cfg', 'Hires prompt': 'hr_prompt', 'Hires negative prompt': 'hr_negative_prompt', 'Hires sampler': 'hr_sampler_name', 'Hires schedule type': 'hr_scheduler',
};

/** Puts a picture's own settings on a page of Make. The model it was made with is returned, not switched. */
export function applyInfo(text: string, tab: Tab = 'txt2img', keepSeed = true): { model: string | null; ok: boolean } {
  const info = readInfo(text), v = info.values, core: Record<string, Value> = {};
  if (!info.prompt && !Object.keys(v).length) return { model: null, ok: false };
  // Only words: they're a prompt somebody copied, and nothing else here is theirs to change.
  if (!info.negative && !Object.keys(v).length) {
    setCore(tab, { prompt: info.prompt });
    return { model: null, ok: true };
  }
  core.prompt = info.prompt;
  core.negative_prompt = info.negative;
  core.styles = [];
  for (const [name, to] of Object.entries(from)) {
    if (!(name in v) || (tab === 'img2img' && to.startsWith('hr_')) || (to === 'seed' && !keepSeed)) continue;
    const n = Number(v[name]);
    core[to] = v[name] !== '' && Number.isFinite(n) ? n : v[name]!;
  }
  if (!('Variation seed' in v)) core.subseed_strength = 0;
  const [, w, h] = /^(\d+)x(\d+)$/.exec(v.Size ?? '') ?? [];
  if (w && h) Object.assign(core, { width: Number(w), height: Number(h) });
  if (tab === 'txt2img') {
    core.enable_hr = 'Hires upscale' in v || 'Hires resize' in v;
    const [, x, y] = /^(\d+)x(\d+)$/.exec(v['Hires resize'] ?? '') ?? [];
    Object.assign(core, { hr_resize_x: Number(x ?? 0), hr_resize_y: Number(y ?? 0) });
  }
  setCore(tab, core);

  const ad = AD.flatMap(([key, name]) => ['', ' 2nd', ' 3rd', ' 4th'].flatMap((nth, n) => (name + nth in v ? [{ key, n, value: v[name + nth]! }] : [])));
  const units: Unit[] = [{}, {}, {}, {}];
  for (const { key, n, value } of ad) {
    const f = schemas.get()[tab]?.adetailer.find((x) => x.key === key);
    units[n]![key] = f && typeof f.value === 'boolean' ? value === 'True' : f && typeof f.value === 'number' ? Number(value) : value;
    if (key === 'ad_model') units[n]!.ad_tab_enable = true;
  }
  setDraft(tab, (d) => ({ ad: { ...d.ad, on: ad.length > 0, units: ad.length ? units : d.ad.units } }));
  return { model: v.Model ?? null, ok: true };
}
const AD: [string, string][] = [
  ['ad_model', 'ADetailer model'], ['ad_prompt', 'ADetailer prompt'], ['ad_negative_prompt', 'ADetailer negative prompt'], ['ad_confidence', 'ADetailer confidence'],
  ['ad_mask_k', 'ADetailer mask only top k'], ['ad_mask_min_ratio', 'ADetailer mask min ratio'], ['ad_mask_max_ratio', 'ADetailer mask max ratio'], ['ad_x_offset', 'ADetailer x offset'],
  ['ad_y_offset', 'ADetailer y offset'], ['ad_dilate_erode', 'ADetailer dilate erode'], ['ad_mask_merge_invert', 'ADetailer mask merge invert'], ['ad_mask_blur', 'ADetailer mask blur'],
  ['ad_denoising_strength', 'ADetailer denoising strength'], ['ad_inpaint_only_masked', 'ADetailer inpaint only masked'], ['ad_inpaint_only_masked_padding', 'ADetailer inpaint padding'],
  ['ad_steps', 'ADetailer steps'], ['ad_cfg_scale', 'ADetailer CFG scale'], ['ad_sampler', 'ADetailer sampler'], ['ad_scheduler', 'ADetailer scheduler'],
];

/** A size Forge draws well at, in the picture's own shape. A phone's photo is far too large to redraw as it is. */
export function fit(w: number, h: number): { width: number; height: number } {
  const most = 1.6e6, k = w * h > most ? Math.sqrt(1.05e6 / (w * h)) : 1;
  const step = k === 1 ? 8 : 64;
  return { width: Math.max(64, Math.round((w * k) / step) * step), height: Math.max(64, Math.round((h * k) / step) * step) };
}
export function setPictures(pictures: Source[]) {
  make.set({ pictures, strokes: [], mask: null });
  if (pictures[0]) setCore('img2img', { ...fit(pictures[0].width, pictures[0].height), scale_by: 0 });
}
