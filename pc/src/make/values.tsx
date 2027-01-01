import { useState } from 'react';

import { make, presets, setCore, useCore } from '@/lib/make';
import { SHAPES, drawn } from '@/lib/shapes';
import type { Shape } from '@/lib/shapes';
import type { Tab, Value } from '@/lib/types';
import { Block, Control, Numbered, Typed } from '~/ui/fields';
import { B, Chips, Line } from '~/ui/parts';
import { RuleBox } from '~/ui/rule';

export function One({ tab, name }: { tab: Tab; name: string }) {
  const { field: f, value, set } = useCore(tab, name);
  return f ? <RuleBox label={f.label} value={Number(value)} min={f.min ?? 0} max={f.max ?? 100} step={f.step} set={set} /> : null;
}
export function Guidance({ tab }: { tab: Tab }) {
  const d = useCore(tab, 'distilled_cfg_scale');
  return <><One tab={tab} name="cfg_scale" />{d.field && !d.field.hidden ? <Numbered first label={d.field.label} value={Number(d.value)} min={d.field.min ?? 1} max={d.field.max ?? 24} step={d.field.step} set={d.set} /> : null}</>;
}

/** The usual shapes, drawn as they are, from the tallest to the widest. */
function Shapes({ list, width, height, set }: { list: Shape[]; width: number; height: number; set: (s: Shape) => void }) {
  return <div className="shp" role="radiogroup" aria-label="Shape">{list.map((s) => <button type="button" key={s.name} role="radio" aria-checked={s.width === width && s.height === height} aria-label={`${s.width} × ${s.height}`} title={`${s.width} × ${s.height}`} onClick={() => set(s)}><span><i style={drawn(s, 21)} /></span>{s.name}</button>)}</div>;
}
export function Size({ tab }: { tab: Tab }) {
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
export function Seed({ tab }: { tab: Tab }) {
  const seed = useCore(tab, 'seed'), sub = useCore(tab, 'subseed'), strength = useCore(tab, 'subseed_strength'), w = useCore(tab, 'seed_resize_from_w'), h = useCore(tab, 'seed_resize_from_h');
  const last = make.useValue((m) => m.lastSeed), n = Number(seed.value), extra = Number(strength.value) > 0, [wide, setWide] = useState(false);
  const ctl = (x: ReturnType<typeof useCore>) => x.field && <Control field={{ ...x.field, hidden: false }} value={x.value} set={(v: Value) => x.set(v)} />;
  return (
    <>
      <div className="sd">
        <Chips label="Seed" items={[['Random', 'r'], ...(last === null ? [] : [['Last one', 'l'] as [string, string]])]} on={(v) => (v === 'r' ? n < 0 : n === last)} set={(v) => seed.set(v === 'r' ? -1 : last)} />
        <Typed label="Seed" value={n < 0 ? '' : String(n)} placeholder="Type one" set={(t) => { const x = Number(t); seed.set(t.trim() && Number.isInteger(x) && x >= 0 && x < 2 ** 32 ? x : -1); }} />
      </div>
      <Line first title="Variation" sub="A small change to the same picture" on={extra || wide} set={(on) => { setWide(on); if (on) strength.set(0.1); else setCore(tab, { subseed_strength: 0, seed_resize_from_w: 0, seed_resize_from_h: 0 }); }} />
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
