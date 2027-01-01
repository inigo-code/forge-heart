import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';

import { ADDONS } from '@/addons/list';
import { readShelf, useShelf } from '@/lib/library';
import {
  OWN_SCREEN, adSummary, argsOf, choosePreset, cnSummary, coreValue, fieldsOf, hiresSummary, make, presets, readPreset, resetScript, schemas, scriptOf, setAd, setArgs, setControl, setCore, setDraft, setUnit, startFresh, summary, switchOf, undoable, unitValue, useCore,
} from '@/lib/make';
import type { ControlUnit } from '@/lib/make';
import { ask, check, forgeOn, link } from '@/lib/pc';
import type { Choice, Field, Script, Tab, Value } from '@/lib/types';
import { plain, size } from '@/lib/words';

import { useModel } from '~/acts';
import { back, open, ui } from '~/state';
import { Canvas } from '~/ui/canvas';
import { Block, Control, DropDown, Numbered, inShort } from '~/ui/fields';
import { Img, addPictures, cardUrl } from '~/ui/files';
import { B, Chips, I, IB, Line, Miss, Seg, Spin, Sw, Wait } from '~/ui/parts';
import { confirm, tell, tellProblem } from '~/ui/say';

/** What stands over the settings: its name, a way back, and its switch. */
export function Panel({ title, right, children }: { title: string; right?: ReactNode; children: ReactNode }) {
  return <><div className="bk"><IB icon="arrow-left" label="Back" onClick={back} /><span className="cut">{title}</span>{right}</div><div className="scroll grow">{children}</div></>;
}

// ---- The list

type Shape = typeof Line;
/** Each one as a plate on the bench. In More they are lines. */
export function Extensions({ tab, as: L = Line }: { tab: Tab; as?: Shape }) {
  const schema = schemas.useValue((s) => s[tab]);
  // A line of words each, so typing a prompt or moving a slider draws none of this again.
  const hires = make.useValue((m) => (tab === 'txt2img' ? hiresSummary(m) : '')), hiresOn = make.useValue((m) => !!coreValue(tab, 'enable_hr', m)), ad = make.useValue((m) => adSummary(m[tab], schema)), adOn = make.useValue((m) => m[tab].ad.on), cn = make.useValue((m) => cnSummary(m[tab]));
  const refines = make.useValue((m) => !!coreValue(tab, 'refiner_on', m)), script = make.useValue((m) => m[tab].script), used = make.useValue((m) => (schema ? othersOf(schema.scripts).filter((s) => summary(m[tab], s).used).map((s) => s.name).join('|') : ''));
  if (!schema) return null;
  const has = (name: string) => schema.scripts.some((s) => s.name === name), names = new Set(used.split('|')), rest = othersOf(schema.scripts), others = rest.filter((s) => names.has(s.name));
  const hidden = [refines ? null : has('refiner') ? 'Refiner' : null, ...rest.filter((s) => !names.has(s.name)).map((s) => s.title), 'Script'].filter(Boolean).join(', ');
  return (
    <>
      {tab === 'txt2img' ? <L title="Hires. fix" sub={hires} on={hiresOn} set={(v) => setCore(tab, { enable_hr: v })} go={() => open('hires')} /> : null}
      {tab === 'img2img' ? <L title="Mask and fit" sub="How the marked part is filled, and what happens when the shape differs" go={() => open('redraw')} /> : null}
      {has('adetailer') ? <L title="ADetailer" sub={ad} on={adOn} set={(v) => setAd(tab, v)} go={() => open('adetailer')} /> : null}
      {ADDONS.map((a) => (has(a.script) ? <Added key={a.script} a={a} tab={tab} as={L} /> : null))}
      {has('controlnet') ? <L title="ControlNet" sub={cn} go={() => open('controlnet')} /> : null}
      {refines ? <RefinerLine tab={tab} as={L} /> : null}
      {others.map((s) => <ScriptLine key={s.name} tab={tab} s={s} as={L} />)}
      {script ? <L title="Script" sub={scriptOf(tab, script)?.title} go={() => open(script)} /> : null}
      <L title="More" sub={hidden} go={() => open('more')} />
      {L === Line ? <L title="Start fresh" sub="Usual settings again, same words" icon="arrow-counter-clockwise" go={() => fresh(tab)} /> : <IB icon="arrow-counter-clockwise" label="Start fresh: usual settings again, same words" onClick={() => fresh(tab)} />}
    </>
  );
}
function fresh(tab: Tab) {
  confirm({
    title: 'Start fresh?', text: 'Size, steps, extensions and the rest go back to their usual settings, here and on your phone. Your prompts stay.', yes: 'Start fresh',
    onYes: () => { const back = undoable(tab); startFresh(tab).then(() => tell('Everything is back to its usual setting', 'Undo', back)).catch(tellProblem); },
  });
}
const othersOf = (all: Script[]) => all.filter((s) => s.always && !OWN_SCREEN.has(s.name) && !ADDONS.some((a) => a.script === s.name));
function Added({ a, tab, as: L = Line }: { a: (typeof ADDONS)[number]; tab: Tab; as?: Shape }) {
  const l = a.useLine(tab);
  return l ? <L title={a.title} sub={l.text} on={l.on} set={l.set} go={() => open(a.script)} /> : null;
}
function ScriptLine({ tab, s, as: L = Line }: { tab: Tab; s: Script; as?: Shape }) {
  const mine = make.useValue((m) => m[tab].scripts[s.name]), d = { scripts: mine ? { [s.name]: mine } : {} }, at = switchOf(s), is = summary(d, s);
  return <L title={s.title} sub={is.text} go={() => open(s.name)} {...(at === null ? {} : { on: !!argsOf(d, s)[at], set: (v: boolean) => setArgs(tab, s, { [at]: v }) })} />;
}
function RefinerLine({ tab, as: L = Line }: { tab: Tab; as?: Shape }) {
  const on = make.useValue((m) => !!coreValue(tab, 'refiner_on', m)), of = make.useValue((m) => coreValue(tab, 'refiner_checkpoint', m)), from = make.useValue((m) => coreValue(tab, 'refiner_switch_at', m));
  return <L title="Refiner" sub={!on ? 'Off' : of && of !== 'None' ? `${plain(String(of))}, from ${from}` : 'On, with no checkpoint chosen'} on={on} set={(v) => setCore(tab, { refiner_on: v })} go={() => open('refiner')} />;
}
function More({ tab }: { tab: Tab }) {
  const schema = schemas.useValue((s) => s[tab])!, script = make.useValue((m) => m[tab].script), all = schema.scripts.filter((s) => !s.always);
  return (
    <Panel title="More">
      {schema.scripts.some((s) => s.name === 'refiner') ? <RefinerLine tab={tab} /> : null}
      {othersOf(schema.scripts).map((s) => <ScriptLine key={s.name} tab={tab} s={s} />)}
      <Block label="Script" info="One at a time, run over the whole job"><DropDown label="Script" field={{ choices: [['None', ''], ...all.map((s): Choice => [s.title, s.name])] }} value={script ?? ''} set={(v) => { setDraft(tab, () => ({ script: v ? String(v) : null })); if (v) open(String(v), undefined); }} /></Block>
    </Panel>
  );
}

// ---- Whatever is open

export function OpenPanel({ tab }: { tab: Tab }) {
  const at = ui.useValue((u) => u.panel.at(-1)), schema = schemas.useValue((s) => s[tab]);
  const s = at && schema ? scriptOf(tab, at.name, { ...schemas.get(), [tab]: schema }) : null, own = ADDONS.find((a) => a.script === at?.name);
  if (!at) return null;
  if (at.name === 'model') return <Model />;
  if (at.name === 'more' && schema) return <More tab={tab} />;
  if (at.name === 'hires') return <Hires />;
  if (at.name === 'redraw') return <Redraw />;
  if (at.name === 'refiner') return <Refiner tab={tab} />;
  if (at.name === 'adetailer') return <ADetailer tab={tab} page={at.page} />;
  if (at.name === 'controlnet') return <ControlNet tab={tab} />;
  if (own && s) return <own.Panel tab={tab} page={at.page} />;
  return s ? <Generic key={s.name + (at.page ?? '')} tab={tab} s={s} page={at.page} /> : <Panel title={at.name}><Miss title="It isn’t here now" text="Forge doesn’t list it for this page." /></Panel>;
}

/** Any extension, from Forge's own list of its controls, folded the way Forge's page folds them. */
function Generic({ tab, s, page }: { tab: Tab; s: Script; page?: string }) {
  const d = make.useValue((m) => m[tab]), args = argsOf(d, s), fields = fieldsOf(d, s), at = switchOf(s);
  const groupOf = (f: Field) => (s.always ? (f.group ?? []).slice(1) : (f.group ?? []).filter((g) => g !== s.title)).join(', ');
  const all = fields.map((f, k) => ({ f, k, g: groupOf(f) })).filter(({ f, k }) => k !== at && !f.hidden && f.type !== 'unknown' && f.type !== 'state');
  const groups = [...new Set(all.map((x) => x.g).filter(Boolean))], here = all.filter((x) => (page ? x.g === page : !x.g)), changed = JSON.stringify(args) !== JSON.stringify(s.args.map((a) => a.value));
  const reset = () => confirm({ title: `Put ${s.title} back as it was?`, text: 'Every value here goes back to the one Forge starts with.', yes: 'Put back', onYes: () => { resetScript(tab, s.name); tell(`${s.title} is back as it was`); } });
  return (
    <Panel title={page?.split(', ').pop() ?? s.title} right={page ? null : <>{changed ? <IB icon="arrow-counter-clockwise" label="Put back Forge’s own values" onClick={reset} /> : null}{at !== null ? <Sw on={!!args[at]} set={(v) => setArgs(tab, s, { [at]: v })} label={s.title} /> : null}</>}>
      {here.map(({ f, k }, n) => <Control key={k} first={!n} field={f} value={args[k]!} set={(v) => setArgs(tab, s, { [k]: v })} remember={`${s.name}:${f.label}`} />)}
      {page ? null : groups.map((g) => { const list = all.filter((x) => x.g === g); return <Line key={g} title={g.split(', ').pop()!} sub={inShort(list.map((x) => x.f), list.map((x) => args[x.k]!))} go={() => open(s.name, g)} />; })}
      {all.length ? null : <p className="mute">There’s nothing to set here. Its switch does it all.</p>}
      {!s.always && !page ? <B q className="wide" style={{ marginTop: 14 }} onClick={() => { setDraft(tab, () => ({ script: null })); back(); }}>Don’t use a script</B> : null}
    </Panel>
  );
}

function Core({ tab, name, label, first, info }: { tab: Tab; name: string; label?: string; first?: boolean; info?: string }) {
  const { field, value, set } = useCore(tab, name);
  return field ? <Control field={{ ...field, hidden: false, label: label ?? field.label, info: info ?? field.info }} value={value} set={set} first={first} remember={name} /> : null;
}
const Turn = ({ tab, name, label }: { tab: Tab; name: string; label: string }) => { const { value, set } = useCore(tab, name); return <Sw on={!!value} set={set} label={label} />; };

function Hires() {
  const distilled = make.useValue((m) => m.shape.txt2img.hr_distilled_cfg?.hidden === false || m.shape.txt2img.distilled_cfg_scale?.hidden === false);
  const toSize = make.useValue((m) => Number(coreValue('txt2img', 'hr_resize_x', m)) > 0 || Number(coreValue('txt2img', 'hr_resize_y', m)) > 0);
  const c = (name: string, label?: string, info?: string, first?: boolean) => <Core tab="txt2img" name={name} label={label} info={info} first={first} />;
  return (
    <Panel title="Hires. fix" right={<Turn tab="txt2img" name="enable_hr" label="Hires. fix" />}>
      <Seg label="How much larger" items={[['By times', 'by'], ['To a size', 'to']]} value={toSize ? 'to' : 'by'} style={{ margin: '6px 0 4px' }}
        set={(v) => setCore('txt2img', v === 'by' ? { hr_resize_x: 0, hr_resize_y: 0 } : { hr_resize_x: Number(coreValue('txt2img', 'width')) * 2, hr_resize_y: Number(coreValue('txt2img', 'height')) * 2 })} />
      {toSize ? <>{c('hr_resize_x', 'Width', '0 follows the height', true)}{c('hr_resize_y', 'Height', '0 follows the width')}</> : c('hr_scale', 'Times', undefined, true)}
      {c('hr_upscaler', 'Upscaler')}{c('hr_second_pass_steps', 'Steps', '0 uses as many as the first pass')}{c('denoising_strength', 'Denoising strength')}{c('hr_cfg', 'CFG')}{distilled ? c('hr_distilled_cfg', 'Distilled CFG') : null}
      <h3 style={{ padding: '20px 0 4px' }}>For the second pass only</h3>
      {c('hr_checkpoint_name', 'Checkpoint', undefined, true)}{c('hr_additional_modules', 'VAE and text encoder')}{c('hr_sampler_name', 'Sampler')}{c('hr_scheduler', 'Schedule')}{c('hr_prompt', 'Prompt', 'Left empty, it uses the main one')}{c('hr_negative_prompt', 'Negative prompt', 'Left empty, it uses the main one')}
    </Panel>
  );
}
/** What goes with working from a picture. */
function Redraw() {
  const mode = make.useValue((m) => (m.pictures.length > 1 ? 'img2img' : m.mode)), c = (name: string, label?: string, first?: boolean) => <Core tab="img2img" name={name} label={label} first={first} />;
  return (
    <Panel title="Mask and fit">
      {mode.startsWith('inpaint') ? <>{c('inpainting_fill', 'Start the marked part from', true)}{c('inpaint_full_res', 'Work on')}{c('inpaint_full_res_padding', 'Room around the marked part')}{c('mask_blur', 'Mask blur')}{mode === 'inpaint' ? null : c('inpainting_mask_invert')}</> : null}
      {c('resize_mode', 'If the shape differs', !mode.startsWith('inpaint'))}
    </Panel>
  );
}
const Refiner = ({ tab }: { tab: Tab }) => (
  <Panel title="Refiner" right={<Turn tab={tab} name="refiner_on" label="Refiner" />}>
    <Core first tab={tab} name="refiner_checkpoint" label="Checkpoint" /><Core tab={tab} name="refiner_switch_at" label="Takes over at" info="0.8 leaves it the last fifth of the steps" /><Core tab={tab} name="refiner_cfg" label="CFG" info="Below 1, the main one is used" />
  </Panel>
);

const NAMES: Record<string, string> = { ad_model: 'Detector', ad_prompt: 'Prompt', ad_denoising_strength: 'Inpaint denoising strength', ad_mask_merge_invert: 'Masks merge mode' };
const FRONT = ['ad_model', 'ad_model_classes', 'ad_prompt', 'ad_negative_prompt', 'ad_confidence', 'ad_denoising_strength', 'ad_mask_merge_invert'], NTH = ['1st', '2nd', '3rd', '4th'];
let lastUnit = 0;
function ADetailer({ tab, page }: { tab: Tab; page?: string }) {
  const d = make.useValue((m) => m[tab]), schema = schemas.useValue((s) => s[tab]), [n, setN] = useState(lastUnit);
  if (!schema) return null;
  const val = (key: string) => unitValue(schema, d.ad.units[n]!, n, key), all = schema.adetailer.filter((f) => f.key && !/^ad_main|^ad_skip|^ad_tab_enable$/.test(f.key));
  // What is hidden waits for the switch before it: "Use a different sampler" shows the sampler.
  const shown = (f: Field) => {
    if (!f.hidden) return true;
    if (f.key === 'ad_model_classes') return /world/i.test(String(val('ad_model')));
    const lead = all.slice(0, all.indexOf(f)).findLast((x) => x.key!.startsWith('ad_use_'));
    return !f.key!.startsWith('ad_use_') && !!lead && !lead.hidden && !!val(lead.key!);
  };
  const draw = (list: Field[], first?: boolean) => list.filter(shown).map((f, k) => <Control key={f.key} first={first && !k} field={{ ...f, hidden: false, label: NAMES[f.key!] ?? f.label, placeholder: /prompt/.test(f.key!) ? 'Same as the main prompt' : f.placeholder }} value={val(f.key!)} set={(v) => setUnit(tab, n, { [f.key!]: v })} remember={f.key} />);
  const groups = [...new Set(all.map((f) => f.group?.[0]).filter((g): g is string => !!g))], inGroup = (g: string) => all.filter((f) => f.group?.[0] === g && !FRONT.includes(f.key!));
  if (page) return <Panel title={page}>{draw(inGroup(page), true)}</Panel>;
  return (
    <Panel title="ADetailer" right={<Sw on={d.ad.on} set={(v) => setAd(tab, v)} label="ADetailer" />}>
      <Seg label="Which detector" items={NTH.map((t, k) => [t, k])} value={n} set={(k) => { lastUnit = k; setN(k); }} style={{ margin: '6px 0 4px' }} />
      <Line first title={`Use the ${NTH[n]} detector`} on={!!val('ad_tab_enable')} set={(v) => setUnit(tab, n, { ad_tab_enable: v })} />
      {draw(all.filter((f) => FRONT.includes(f.key!)).sort((a, b) => FRONT.indexOf(a.key!) - FRONT.indexOf(b.key!)))}
      {groups.map((g) => { const list = inGroup(g).filter(shown); return <Line key={g} title={g.replace(/ (\w)/g, (_, x: string) => ` ${x.toLowerCase()}`)} sub={inShort(list.map((f) => ({ ...f, hidden: false })), list.map((f) => val(f.key!)))} go={() => open('adetailer', g)} />; })}
      {tab === 'img2img' ? <Line title="Only ADetailer" sub="Skips redrawing the picture itself" on={d.ad.skip} set={(skip) => setDraft(tab, (x) => ({ ad: { ...x.ad, skip } }))} /> : null}
    </Panel>
  );
}

type Slide = { min?: number; max?: number; step?: number; label?: string; value?: number; visible?: boolean };
const list = (names: string[]) => names.map((n): Choice => [n, n]);
function ControlNet({ tab }: { tab: Tab }) {
  const cn = schemas.useValue((s) => s[tab]?.controlnet), units = make.useValue((m) => m[tab].cn), on = link.useValue(forgeOn);
  const [n, setN] = useState(() => Math.max(0, units.findIndex((u) => u.enabled))), [found, setFound] = useState<{ of: string; s: { res?: Slide; a?: Slide; b?: Slide } } | null>(null);
  const [preview, setPreview] = useState<string | null>(null), [busy, setBusy] = useState(false), [marking, setMarking] = useState(false);
  const u = units[n]!, of = `${u.module}${u.pixel}`, set = (v: Partial<ControlUnit>) => setControl(tab, n, v);
  useEffect(() => {
    if (!on || u.module === 'None') return;
    let live = true;
    ask<{ res?: Slide }>('/fh/control', { json: { module: u.module, pixel: u.pixel } }).then((s) => live && setFound({ of, s })).catch(() => {});
    return () => void (live = false);
  }, [on, of, u.module, u.pixel]);
  if (!cn) return <Panel title="ControlNet"><p className="mute">Forge didn’t say what ControlNet can do. Restart Forge, then look again.</p></Panel>;
  const s = found?.of === of ? found.s : {}, type = cn.types[u.type] ?? cn.types.All!;
  const slide = (f: Slide | undefined, value: number, go: (v: number) => void) => (f?.visible ? <Numbered label={f.label ?? 'Detail'} value={value < 0 ? (f.value ?? f.min ?? 0) : value} min={f.min ?? 0} max={f.max ?? 1} step={f.step} set={go} /> : null);
  const pick = () => addPictures(([p]) => { setPreview(null); set({ picture: p!, mask: [], enabled: true }); }, false);
  const detect = async () => {
    setBusy(true);
    try {
      const r = await ask<{ images: string[] }>('/fh/ask/detect', { json: { controlnet_module: u.module, controlnet_input_images: [{ $picture: u.picture!.ref }], controlnet_processor_res: u.pixel ? 512 : u.res, controlnet_threshold_a: u.a, controlnet_threshold_b: u.b }, timeout: 180000 });
      if (r.images[0]) setPreview(`data:image/png;base64,${r.images[0].replace(/^data:[^,]+,/, '')}`);
    } catch (e) { tellProblem(e); } finally { setBusy(false); }
  };
  return (
    <Panel title="ControlNet" right={<Sw on={u.enabled} set={(enabled) => set({ enabled })} label={`Unit ${n + 1}`} />}>
      <Seg label="Which unit" items={[['Unit 1', 0], ['Unit 2', 1], ['Unit 3', 2]]} value={n} set={(k) => { setN(k); setPreview(null); setMarking(false); }} style={{ margin: '6px 0 10px' }} />
      {u.picture ? (
        <div style={{ background: 'var(--low)', borderRadius: 10, overflow: 'hidden' }}>
          <div style={{ position: 'relative', height: 230 }}>{preview ? <img src={preview} alt="What it found" style={{ width: '100%', height: '100%', objectFit: 'contain' }} /> : <Canvas source={u.picture} strokes={u.mask} brush={0.08} onStrokes={marking ? (mask) => set({ mask }) : undefined} />}</div>
          <div className="row up" style={{ background: 'var(--up)', gap: 0, padding: '1px 4px' }}>
            <IB icon="image" label="Change the picture" onClick={pick} /><IB icon="paint-brush" label="Mark the part it guides" on={marking} onClick={() => { setPreview(null); setMarking(!marking); }} />
            {u.mask.length ? <IB icon="eraser" label="Clear the marks" onClick={() => set({ mask: [] })} /> : null}<IB icon="trash" label="Remove the picture" onClick={() => { setPreview(null); set({ picture: null, mask: [] }); }} /><span className="grow" />
            {preview ? <B onClick={() => setPreview(null)}>Show the picture</B> : u.module !== 'None' ? <B icon="eye" busy={busy} disabled={!on} onClick={() => void detect()}>Preview</B> : null}
          </div>
        </div>
      ) : <div style={{ background: 'var(--low)', borderRadius: 10, padding: 20, display: 'grid', gap: 14, justifyItems: 'center', textAlign: 'center' }}><p className="mute">{tab === 'img2img' ? 'Without a picture of its own, it follows the one on Image.' : 'It needs a picture to follow.'}</p><B q icon="image" onClick={pick}>Choose a picture</B></div>}
      <Block first label="What it follows"><DropDown label="What it follows" field={{ choices: list(Object.keys(cn.types)) }} value={u.type} set={(v) => { const t = cn.types[String(v)]!; setPreview(null); set({ type: String(v), module: t.module_list.find((x) => x.toLowerCase() === t.default_option.toLowerCase()) ?? 'None', model: t.default_model, a: -1, b: -1 }); }} /></Block>
      <Block label="Preprocessor"><DropDown label="Preprocessor" field={{ choices: list(type.module_list) }} value={u.module} set={(v) => { setPreview(null); set({ module: String(v), a: -1, b: -1 }); }} remember="cn-module" /></Block>
      <Block label="Model" info={cn.models.some((m) => m !== 'None') ? undefined : 'There are no ControlNet models on this PC yet'}><DropDown label="Model" field={{ choices: list(type.model_list) }} value={u.model} set={(v) => set({ model: String(v) })} remember="cn-model" /></Block>
      {u.module !== 'None' ? <><Line title="Pixel Perfect" sub="Works at the picture’s own size" on={u.pixel} set={(pixel) => set({ pixel })} />{u.pixel ? null : slide(s.res, u.res, (res) => set({ res }))}{slide(s.a, u.a, (a) => set({ a }))}{slide(s.b, u.b, (b) => set({ b }))}</> : null}
      <Numbered label="Weight" value={u.weight} min={0} max={2} step={0.05} set={(weight) => set({ weight })} />
      <Control field={{ type: 'rangeslider', label: 'Steps it guides', value: [0, 1], min: 0, max: 1, step: 0.01 }} value={[u.start, u.end]} set={(v) => { const [start, end] = v as number[]; set({ start, end }); }} />
      <Block label="Which matters more"><Chips label="Which matters more" items={[['Balanced', 'Balanced'], ['My prompt', 'My prompt is more important'], ['ControlNet', 'ControlNet is more important']]} on={(v) => v === u.mode} set={(mode) => set({ mode })} /></Block>
      <Block label="If the shape differs"><Chips label="If the shape differs" items={[['Just resize', 'Just Resize'], ['Crop and resize', 'Crop and Resize'], ['Resize and fill', 'Resize and Fill']]} on={(v) => v === u.resize} set={(resize) => set({ resize })} /></Block>
      {tab === 'txt2img' ? <Block label="With Hires. fix"><Chips label="With Hires. fix" items={[['Both passes', 'Both'], ['First only', 'Low res only'], ['Second only', 'High res only']]} on={(v) => v === u.hr} set={(hr) => set({ hr })} /></Block> : null}
    </Panel>
  );
}

// ---- The model: Forge's own top row

export function useModelName() {
  const live = link.useValue((l) => l.status?.checkpoint), p = presets.useValue((x) => x.list), cards = useShelf('checkpoints');
  const [old, setOld] = useState(() => localStorage.getItem('model-name') ?? '');
  useEffect(() => { if (live && live !== old) { localStorage.setItem('model-name', live); setOld(live); } }, [live, old]);
  const vae = p?.modules.length ? p.modules.map((m) => plain(m.split(/[\\/]/).pop()!)).join(', ') : 'automatic VAE', preset = p?.names.find((n) => n[1] === p.now)?.[0];
  const now = live ?? old, card = now ? cards?.find((k) => k.title === now || plain(k.name) === plain(now)) : undefined;
  return { pic: card?.preview ? card.name : null, name: live ?? old, text: preset ? `${preset} preset, ${vae}` : 'Forge’s model', none: cards !== null && !cards.length };
}
function Model() {
  const on = link.useValue(forgeOn), live = link.useValue((l) => l.status?.checkpoint), p = presets.useValue((s) => s.list), cards = useShelf('checkpoints'), modules = useShelf('modules');
  const [busy, setBusy] = useState<string | null>(null), [chosen, setChosen] = useState<string | null>(null), now = chosen ?? live;
  const act = (what: string, go: () => Promise<unknown>) => { if (busy) return; setBusy(what); go().then(check).catch((e) => { setChosen(null); tellProblem(e); }).finally(() => setBusy(null)); };
  const option = (json: Record<string, unknown>) => () => ask('/fh/settings', { json, timeout: 120000 }).then(() => readPreset());
  const look = () => act('refresh', () => Promise.all([readShelf('checkpoints', true), readShelf('modules', true)]).then(() => tell('Models are up to date')));
  return (
    <Panel title="Model" right={on ? <IB icon="arrows-clockwise" label="Look for new models" disabled={!!busy} onClick={look} /> : null}>
      {on && p ? (
        <>
          <Block first label="Preset"><Chips label="Preset" items={p.names} on={(v) => (busy?.startsWith('preset:') ? busy.slice(7) : p.now) === v} set={(v) => act(`preset:${v}`, () => choosePreset(String(v)))} /></Block>
          <Block label="VAE and text encoder"><DropDown label="VAE and text encoder" field={{ multi: true, choices: (modules ?? []).map((m): Choice => [plain(m.name), m.path]) }} value={p.modules.map((m) => modules?.find((x) => x.path === m || x.name === m)?.path ?? m) as Value} set={(v) => act('modules', option({ forge_additional_modules: v }))} /></Block>
          <Block label="Diffusion in low bits"><DropDown label="Diffusion in low bits" field={{ choices: p.dtypes.map((d): Choice => [d, d]) }} value={p.dtype} set={(v) => act('dtype', option({ forge_unet_storage_dtype: v }))} /></Block>
        </>
      ) : on ? <Wait /> : <p className="mute" style={{ paddingBottom: 14 }}>Start Forge to change the model.</p>}
      <h3 style={{ padding: '14px 0 4px' }}>Checkpoint</h3>
      {!cards ? on ? <Wait /> : null : cards.map((k) => {
        const is = now === k.title || (!!now && plain(now) === plain(k.name));
        return (
          <div className="e" key={k.name}><button type="button" className="go" role="radio" aria-checked={is} disabled={!on} onClick={() => { if (is) return; setChosen(k.title ?? k.name); act(k.name, () => useModel(k.title ?? k.name, k.name)); }}>
            <div style={{ width: 52, height: 52, borderRadius: 7, overflow: 'hidden', background: 'var(--low)', display: 'grid', placeItems: 'center', flex: 'none' }}>{k.preview ? <Img src={cardUrl('checkpoints', k.name, 160)} style={{ width: 52, height: 52 }} /> : <I n="cube" />}</div>
            <span><b className={`two-lines ${is ? 'lit' : ''}`}>{plain(k.name)}</b>{k.base || k.size ? <small>{[k.base, k.size ? size(k.size) : null].filter(Boolean).join(', ')}</small> : null}</span>
            {busy === k.name ? <Spin /> : is ? <span className="lit" style={{ flex: 'none' }}><I n="check" f="bold" /></span> : null}
          </button></div>
        );
      })}
    </Panel>
  );
}
