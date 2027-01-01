import { useState } from 'react';
import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { tick } from '@/lib/feel';
import { make, presets, schemas, setCore, useCore } from '@/lib/make';
import { SHAPES, drawn } from '@/lib/shapes';
import type { Shape } from '@/lib/shapes';
import type { Tab, Value } from '@/lib/types';
import { useTyping } from '@/lib/typing';
import { num } from '@/lib/words';
import { Block, Control, DropDown, Numbered } from '@/ui/fields';
import { Chip, Icon, Input, Press, SwitchRow, T } from '@/ui/parts';
import { Temper } from '@/ui/glow';
import { RuleBox } from '@/ui/rule';
import { GUTTER, useC } from '@/ui/theme';

type Cell = { id: string; name: string; value: string; editor: ReactNode };

/** The values, three to a row. Touch one and what sets it opens under its row. */
export function Tray({ tab }: { tab: Tab }) {
  const c = useC();
  const [open, setOpen] = useState<string | null>(null);
  const width = useCoreText(tab, 'width'), height = useCoreText(tab, 'height'), steps = useCoreText(tab, 'steps'), cfg = useCoreText(tab, 'cfg_scale'), sampler = useCoreText(tab, 'sampler_name'), seed = useCoreText(tab, 'seed'), count = useCoreText(tab, 'n_iter'), size = useCoreText(tab, 'batch_size');
  const by = Number(make.useValue((m) => m.img2img.core.scale_by ?? 0));
  const cells: Cell[] = [
    { id: 'size', name: 'Size', value: tab === 'img2img' && by ? `${num(by)} times` : `${width} × ${height}`, editor: <Size tab={tab} /> },
    { id: 'steps', name: 'Steps', value: steps, editor: <One tab={tab} name="steps" /> },
    { id: 'cfg', name: 'CFG', value: cfg, editor: <Guidance tab={tab} /> },
    { id: 'sampler', name: 'Sampler', value: sampler, editor: <Sampler tab={tab} /> },
    { id: 'seed', name: 'Seed', value: Number(seed) < 0 ? 'Random' : seed, editor: <Seed tab={tab} /> },
    { id: 'count', name: 'Pictures', value: String(Number(count) * Number(size)), editor: <Count tab={tab} /> },
  ];
  return (
    <View style={{ marginHorizontal: GUTTER, marginTop: 8 }}>
      {[0, 3].map((from) => {
        const row = cells.slice(from, from + 3), on = row.find((x) => x.id === open);
        return (
          <View key={from} style={from ? { borderTopWidth: 1, borderTopColor: c.line } : undefined}>
            <View style={{ flexDirection: 'row' }}>
              {row.map((x, k) => (
                <Press key={x.id} onPress={() => { tick(); setOpen(open === x.id ? null : x.id); }} accessibilityLabel={`${x.name}: ${x.value}`} accessibilityState={{ expanded: open === x.id }}
                  style={[s.cell, k === 0 && { flex: 1.25 }, k > 0 && { borderLeftWidth: 1, borderLeftColor: c.line, paddingLeft: 14 }]}>
                  <T v="small" color={open === x.id ? c.act : c.mute} numberOfLines={1}>{x.name}</T>
                  <T v="value" color={open === x.id ? c.act : c.ink} numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.75}>{x.value}</T>
                  {open === x.id ? <View style={[s.under, { left: k ? 14 : 0, overflow: 'hidden' }]}><Temper /></View> : null}
                </Press>
              ))}
            </View>
            {on ? <View style={{ paddingTop: 8, paddingBottom: 10, marginHorizontal: -GUTTER }}>{on.editor}</View> : null}
          </View>
        );
      })}
    </View>
  );
}

const useCoreText = (tab: Tab, name: string) => num(useCore(tab, name).value ?? 0);

function One({ tab, name }: { tab: Tab; name: string }) {
  const { field: f, value, set } = useCore(tab, name);
  if (!f) return null;
  return <View style={{ marginHorizontal: GUTTER }}><RuleBox label={f.label} value={Number(value)} min={f.min ?? 0} max={f.max ?? 100} step={f.step} onChange={set} /></View>;
}

function Guidance({ tab }: { tab: Tab }) {
  const d = useCore(tab, 'distilled_cfg_scale');
  return (
    <>
      <One tab={tab} name="cfg_scale" />
      {d.field && !d.field.hidden ? <Numbered label={d.field.label} value={Number(d.value)} min={d.field.min ?? 1} max={d.field.max ?? 24} step={d.field.step} onChange={d.set} /> : null}
    </>
  );
}

/** The usual shapes, drawn as they are, from the tallest to the widest. */
function Shapes({ list, width, height, onChange }: { list: Shape[]; width: number; height: number; onChange: (s: Shape) => void }) {
  const c = useC();
  return (
    <View accessibilityRole="radiogroup" style={{ flexDirection: 'row', marginHorizontal: GUTTER - 6, gap: 2 }}>
      {list.map((x) => {
        const on = x.width === width && x.height === height;
        return (
          <Press key={x.name} onPress={() => { tick(); onChange(x); }} accessibilityRole="radio" accessibilityState={{ checked: on }} accessibilityLabel={`${x.width} by ${x.height}`} style={{ flex: 1, height: 72, borderRadius: 10, alignItems: 'center', justifyContent: 'space-between', paddingTop: 10, paddingBottom: 8, backgroundColor: on ? c.up2 : 'transparent' }}>
            <View style={{ flex: 1, justifyContent: 'center' }}><View style={[drawn(x, 25), { borderRadius: 3.5, borderWidth: on ? 0 : 1.75, borderColor: c.rule, backgroundColor: on ? c.act : 'transparent' }]} /></View>
            <T v="small" color={on ? c.ink : c.mute} numberOfLines={1} maxFontSizeMultiplier={1.15} style={{ fontFamily: 'Archivo-Semi' }}>{x.name}</T>
          </Press>
        );
      })}
    </View>
  );
}

function Size({ tab }: { tab: Tab }) {
  const w = useCore(tab, 'width'), h = useCore(tab, 'height');
  const by = useCore('img2img', 'scale_by');
  const picture = make.useValue((m) => m.pictures[0]);
  const old = presets.useValue((p) => /^sd1?$/i.test(p.list?.now ?? ''));
  const W = Number(w.value), H = Number(h.value), times = Number(make.useValue((m) => m.img2img.core.scale_by ?? 0));
  const image = tab === 'img2img';
  return (
    <>
      {image ? (
        <View style={[s.chips, { marginBottom: 4 }]}>
          <Chip label="Exact size" on={!times} onPress={() => by.set(0)} />
          <Chip label="Times the picture" on={!!times} onPress={() => by.set(times || 1)} />
        </View>
      ) : null}
      {image && times ? (
        <Numbered first label="Times" info={picture ? `${Math.round((picture.width * times) / 8) * 8} × ${Math.round((picture.height * times) / 8) * 8}` : undefined} value={times} min={0.5} max={4} step={0.05} onChange={by.set} />
      ) : (
        <>
          <Shapes list={old ? SHAPES.small : SHAPES.large} width={W} height={H} onChange={(x) => setCore(tab, { width: x.width, height: x.height })} />
          <Numbered first label="Width" value={W} min={w.field?.min ?? 64} max={w.field?.max ?? 2048} step={w.field?.step} onChange={w.set} />
          <View style={{ position: 'relative' }}>
            <Numbered label="Height" value={H} min={h.field?.min ?? 64} max={h.field?.max ?? 2048} step={h.field?.step} onChange={h.set} />
          </View>
          <View style={[s.chips, { marginTop: 2 }]}><IconText onPress={() => setCore(tab, { width: H, height: W })} /></View>
        </>
      )}
    </>
  );
}
function IconText({ onPress }: { onPress: () => void }) {
  return <Press onPress={onPress} style={{ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 48 }}><Icon name="arrows-left-right" /><T v="strong">Swap width and height</T></Press>;
}

function Sampler({ tab }: { tab: Tab }) {
  const lists = schemas.useValue((x) => x[tab]?.lists);
  const a = useCore(tab, 'sampler_name'), b = useCore(tab, 'scheduler');
  const list = (names?: string[]) => ({ choices: (names ?? []).map((n): [string, string] => [n, n]) });
  return (
    <View style={s.two}>
      <View style={{ flex: 1 }}><T v="label" style={s.name}>Sampler</T><DropDown label="Sampler" field={list(lists?.samplers)} value={a.value} onChange={a.set} remember="sampler" /></View>
      <View style={{ flex: 1 }}><T v="label" style={s.name}>Schedule</T><DropDown label="Schedule" field={list(lists?.schedulers)} value={b.value} onChange={b.set} /></View>
    </View>
  );
}

function Seed({ tab }: { tab: Tab }) {
  const c = useC();
  const seed = useCore(tab, 'seed'), sub = useCore(tab, 'subseed'), strength = useCore(tab, 'subseed_strength'), w = useCore(tab, 'seed_resize_from_w'), h = useCore(tab, 'seed_resize_from_h');
  const last = make.useValue((m) => m.lastSeed);
  const [text, setText] = useState<string | null>(null);
  const [extra, setExtra] = useState(Number(strength.value) > 0);
  const n = Number(seed.value);
  const end = () => {
    const x = Number(text);
    if (text !== null) seed.set(text.trim() && Number.isInteger(x) && x >= 0 && x < 2 ** 32 ? x : -1);
    setText(null);
  };
  useTyping(text !== null, end);
  const ctl = (x: ReturnType<typeof useCore>) => x.field && <Control field={{ ...x.field, hidden: false }} value={x.value} onChange={(v: Value) => x.set(v)} />;
  return (
    <>
      <View style={[s.chips, { alignItems: 'center' }]}>
        <Chip label="Random" on={n < 0} onPress={() => { setText(null); seed.set(-1); }} />
        {last !== null ? <Chip label="Last one" on={n === last} onPress={() => seed.set(last)} /> : null}
        <Input value={text ?? (n < 0 ? '' : String(n))} onFocus={() => setText(n < 0 ? '' : String(n))} onChangeText={(t) => setText(t.replace(/\D/g, ''))} onBlur={end} onSubmitEditing={end} placeholder="Type one" placeholderTextColor={c.mute} keyboardType="number-pad" accessibilityLabel="Seed" box={{ flex: 1, minWidth: 120, minHeight: 44 }} />
      </View>
      <SwitchRow first title="Variation" sub="The same picture, nudged toward another seed" on={extra} onChange={(on) => { setExtra(on); if (!on) setCore(tab, { subseed_strength: 0, seed_resize_from_w: 0, seed_resize_from_h: 0 }); else strength.set(0.1); }} />
      {extra ? <>{ctl(strength)}{ctl(sub)}{ctl(w)}{ctl(h)}</> : null}
    </>
  );
}

function Count({ tab }: { tab: Tab }) {
  const n = useCore(tab, 'n_iter'), size = useCore(tab, 'batch_size');
  const nMax = 20;
  return (
    <>
      <Block first label="One after another" right={null}>
        <RuleBox label="One after another" value={Number(n.value)} min={1} max={Math.max(nMax, Number(n.value))} step={1} onChange={n.set} />
      </Block>
      {size.field ? (
        <Block label={size.field.label === 'Batch Size' ? 'At the same time' : size.field.label} info={size.field.label === 'Batch Size' ? 'Quicker, but needs more graphics memory' : undefined}>
          <RuleBox label="At the same time" value={Number(size.value)} min={size.field.min ?? 1} max={size.field.max ?? 8} step={size.field.step} onChange={size.set} />
        </Block>
      ) : null}
    </>
  );
}

const s = StyleSheet.create({
  cell: { flex: 1, minHeight: 62, paddingTop: 11, paddingBottom: 10, paddingRight: 8, minWidth: 0 },
  under: { position: 'absolute', right: 14, bottom: 0, height: 3, borderRadius: 2 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8, marginHorizontal: GUTTER },
  two: { flexDirection: 'row', gap: 12, marginHorizontal: GUTTER },
  name: { marginBottom: 9 },
});
