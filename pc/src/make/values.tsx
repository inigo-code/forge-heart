import { useState } from 'react';
import type { ReactNode } from 'react';

import { make, presets, schemas, setCore, useCore } from '@/lib/make';
import { SHAPES, drawn } from '@/lib/shapes';
import type { Shape } from '@/lib/shapes';
import type { Choice, Tab, Value } from '@/lib/types';
import { num } from '@/lib/words';

import { mine } from '~/state';
import { Block, Control, DropDown, Numbered, Typed } from '~/ui/fields';
import { B, Chips, Line } from '~/ui/parts';
import { RuleBox } from '~/ui/rule';

const useText = (tab: Tab, name: string) => num(useCore(tab, name).value ?? 0);

/** The values, two to a row. Click one and what sets it opens under its row. */
export function Values({ tab }: { tab: Tab }) {
  const open = mine.useValue((m) => m.value);
  const width = useText(tab, 'width'), height = useText(tab, 'height'), steps = useText(tab, 'steps'), cfg = useText(tab, 'cfg_scale'), sampler = useText(tab, 'sampler_name'), schedule = useText(tab, 'scheduler'), seed = useText(tab, 'seed');
  const by = Number(make.useValue((m) => m.img2img.core.scale_by ?? 0));
  const rows: { id: string; name: string; value: string; editor: ReactNode }[][] = [
    [{ id: 'size', name: 'Size', value: tab === 'img2img' && by ? `${num(by)} times` : `${width} × ${height}`, editor: <Size tab={tab} /> }, { id: 'steps', name: 'Steps', value: steps, editor: <One tab={tab} name="steps" /> }],
    [{ id: 'cfg', name: 'CFG', value: cfg, editor: <Guidance tab={tab} /> }, { id: 'seed', name: 'Seed', value: Number(seed) < 0 ? 'Random' : seed, editor: <Seed tab={tab} /> }],
    [{ id: 'sampler', name: 'Sampler', value: sampler, editor: null }, { id: 'schedule', name: 'Schedule', value: schedule, editor: null }],
  ];
  return rows.map((row, n) => {
    const on = row.find((x) => x.id === open);
    return n === 2 ? <Samplers key={n} tab={tab} /> : (
      <div key={n}>
        <div className={`v ${n ? 'up1' : ''}`}>{row.map((x) => <button type="button" key={x.id} aria-expanded={open === x.id} onClick={() => mine.set({ value: open === x.id ? null : x.id })}><small>{x.name}</small><b title={x.value}>{x.value}</b></button>)}</div>
        {on ? <div className="ed">{on.editor}</div> : null}
      </div>
    );
  });
}
/** A list each, so one click opens it. */
function Samplers({ tab }: { tab: Tab }) {
  const lists = schemas.useValue((x) => x[tab]?.lists), a = useCore(tab, 'sampler_name'), b = useCore(tab, 'scheduler');
  const of = (names?: string[]) => ({ choices: (names ?? []).map((n): Choice => [n, n]) });
  return <div className="v up1"><DropDown cell label="Sampler" field={of(lists?.samplers)} value={a.value} set={a.set} remember="sampler" /><DropDown cell label="Schedule" field={of(lists?.schedulers)} value={b.value} set={b.set} /></div>;
}
function One({ tab, name }: { tab: Tab; name: string }) {
  const { field: f, value, set } = useCore(tab, name);
  return f ? <RuleBox label={f.label} value={Number(value)} min={f.min ?? 0} max={f.max ?? 100} step={f.step} set={set} /> : null;
}
function Guidance({ tab }: { tab: Tab }) {
  const d = useCore(tab, 'distilled_cfg_scale');
  return <><One tab={tab} name="cfg_scale" />{d.field && !d.field.hidden ? <Numbered first label={d.field.label} value={Number(d.value)} min={d.field.min ?? 1} max={d.field.max ?? 24} step={d.field.step} set={d.set} /> : null}</>;
}

/** The usual shapes, drawn as they are, from the tallest to the widest. */
function Shapes({ list, width, height, set }: { list: Shape[]; width: number; height: number; set: (s: Shape) => void }) {
  return <div className="shp" role="radiogroup" aria-label="Shape">{list.map((s) => <button type="button" key={s.name} role="radio" aria-checked={s.width === width && s.height === height} aria-label={`${s.width} × ${s.height}`} title={`${s.width} × ${s.height}`} onClick={() => set(s)}><span><i style={drawn(s, 21)} /></span>{s.name}</button>)}</div>;
}
function Size({ tab }: { tab: Tab }) {
  const w = useCore(tab, 'width'), h = useCore(tab, 'height'), by = useCore('img2img', 'scale_by');
  const picture = make.useValue((m) => m.pictures[0]), old = presets.useValue((p) => /^sd1?$/i.test(p.list?.now ?? ''));
  const W = Number(w.value), H = Number(h.value), times = Number(make.useValue((m) => m.img2img.core.scale_by ?? 0)), image = tab === 'img2img';
  return (
    <>
      {image ? <div style={{ marginBottom: 6 }}><Chips label="How the size is given" items={[['Exact size', 0], ['Times the picture', 1]]} on={(v) => !!v === !!times} set={(v) => by.set(v ? times || 1 : 0)} /></div> : null}
      {image && times ? <Numbered first label="Times" info={picture ? `${Math.round((picture.width * times) / 8) * 8} × ${Math.round((picture.height * times) / 8) * 8}` : undefined} value={times} min={0.5} max={4} step={0.05} set={by.set} /> : (
        <>
          <Shapes list={old ? SHAPES.small : SHAPES.large} width={W} height={H} set={(s) => setCore(tab, { width: s.width, height: s.height })} />
          <Numbered first label="Width" value={W} min={w.field?.min ?? 64} max={w.field?.max ?? 2048} step={w.field?.step} set={w.set} />
          <Numbered first label="Height" value={H} min={h.field?.min ?? 64} max={h.field?.max ?? 2048} step={h.field?.step} set={h.set} />
          <B icon="arrows-left-right" style={{ marginLeft: -14 }} onClick={() => setCore(tab, { width: H, height: W })}>Swap width and height</B>
        </>
      )}
    </>
  );
}
function Seed({ tab }: { tab: Tab }) {
  const seed = useCore(tab, 'seed'), sub = useCore(tab, 'subseed'), strength = useCore(tab, 'subseed_strength'), w = useCore(tab, 'seed_resize_from_w'), h = useCore(tab, 'seed_resize_from_h');
  const last = make.useValue((m) => m.lastSeed), n = Number(seed.value), extra = Number(strength.value) > 0, [wide, setWide] = useState(false);
  const ctl = (x: ReturnType<typeof useCore>) => x.field && <Control field={{ ...x.field, hidden: false }} value={x.value} set={(v: Value) => x.set(v)} />;
  return (
    <>
      <div className="row" style={{ gap: 7, marginBottom: 6 }}>
        <Chips label="Seed" items={[['Random', 'r'], ...(last === null ? [] : [['Last one', 'l'] as [string, string]])]} on={(v) => (v === 'r' ? n < 0 : n === last)} set={(v) => seed.set(v === 'r' ? -1 : last)} />
        <Typed label="Seed" value={n < 0 ? '' : String(n)} placeholder="Type one" set={(t) => { const x = Number(t); seed.set(t.trim() && Number.isInteger(x) && x >= 0 && x < 2 ** 32 ? x : -1); }} />
      </div>
      <Line first title="Variation" sub="The same picture, nudged toward another seed" on={extra || wide} set={(on) => { setWide(on); if (on) strength.set(0.1); else setCore(tab, { subseed_strength: 0, seed_resize_from_w: 0, seed_resize_from_h: 0 }); }} />
      {extra || wide ? <>{ctl(strength)}{ctl(sub)}{ctl(w)}{ctl(h)}</> : null}
    </>
  );
}
/** How many: the count beside Generate, and both ways to have more than one. */
export function Counts({ tab }: { tab: Tab }) {
  const n = useCore(tab, 'n_iter'), size = useCore(tab, 'batch_size');
  return (
    <div style={{ padding: '4px 16px 10px' }}>
      <Block first label="One after another"><RuleBox label="One after another" value={Number(n.value)} min={1} max={Math.max(20, Number(n.value))} step={1} set={n.set} /></Block>
      {size.field ? <Block label="At the same time" info="Quicker, but needs more graphics memory"><RuleBox label="At the same time" value={Number(size.value)} min={size.field.min ?? 1} max={size.field.max ?? 8} step={size.field.step} set={size.set} /></Block> : null}
    </div>
  );
}
