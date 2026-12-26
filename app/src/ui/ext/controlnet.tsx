import { Image } from 'expo-image';
import { useEffect, useState } from 'react';
import { View, useWindowDimensions } from 'react-native';

import { go } from '@/lib/go';
import { getPicture, painting } from '@/lib/getPicture';
import { make, schemas, setControl } from '@/lib/make';
import type { ControlUnit } from '@/lib/make';
import { ask, forgeOn, link } from '@/lib/pc';
import type { Choice, Tab } from '@/lib/types';
import { Canvas } from '@/ui/canvas';
import { Block, Control, DropDown, Numbered } from '@/ui/fields';
import { Button, IconButton, Page, Scroll, Seg, Switch, SwitchRow, T, Top } from '@/ui/parts';
import { tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

type Slider = { min?: number; max?: number; step?: number; label?: string; value?: number; visible?: boolean };
type Sliders = { res?: Slider; a?: Slider; b?: Slider };
const list = (names: string[]) => names.map((n): Choice => [n, n]);
const NTH = ['Unit 1', 'Unit 2', 'Unit 3'];

/** ControlNet: a picture that guides the pose, the edges or the depth. */
export function ControlNet({ tab }: { tab: Tab }) {
  const c = useC();
  const { width, height } = useWindowDimensions();
  const cn = schemas.useValue((s) => s[tab]?.controlnet), units = make.useValue((m) => m[tab].cn);
  const [n, setN] = useState(() => Math.max(0, units.findIndex((u) => u.enabled)));
  const on = link.useValue(forgeOn);
  const u = units[n]!;
  const set = (v: Partial<ControlUnit>) => setControl(tab, n, v);
  const [found, setFound] = useState<{ of: string; sliders: Sliders } | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!on || u.module === 'None') return;
    let live = true;
    ask<Sliders>('/fh/control', { json: { module: u.module, pixel: u.pixel } }).then((sliders) => live && setFound({ of: `${u.module}${u.pixel}`, sliders })).catch(() => {});
    return () => void (live = false);
  }, [on, u.module, u.pixel]);
  const sliders = found?.of === `${u.module}${u.pixel}` ? found.sliders : {};

  if (!cn) return <Page><Top title="ControlNet" /><T v="body" color={c.mute} style={{ margin: GUTTER }}>Forge didn’t say what ControlNet can do. Restart Forge, then look again.</T></Page>;
  const type = cn.types[u.type] ?? cn.types.All!;
  const detect = async () => {
    setBusy(true);
    try {
      const body = { controlnet_module: u.module, controlnet_input_images: [{ $picture: u.picture!.ref }], controlnet_processor_res: u.pixel ? 512 : u.res, controlnet_threshold_a: u.a, controlnet_threshold_b: u.b };
      const r = await ask<{ images: string[] }>('/fh/ask/detect', { json: body, timeout: 180000 });
      if (r.images[0]) setPreview(`data:image/png;base64,${r.images[0].replace(/^data:[^,]+,/, '')}`);
    } catch (e) {
      tellProblem(e);
    } finally {
      setBusy(false);
    }
  };
  const tall = u.picture ? Math.min(((width - GUTTER * 2) * u.picture.height) / u.picture.width, height * 0.36) : 0;
  const num = (s: Slider | undefined, value: number, onChange: (v: number) => void) =>
    s?.visible ? <Numbered label={s.label ?? 'Detail'} value={value < 0 ? (s.value ?? s.min ?? 0) : value} min={s.min ?? 0} max={s.max ?? 1} step={s.step} onChange={onChange} /> : null;
  return (
    <Page>
      <Top title="ControlNet" right={<View style={{ paddingHorizontal: 12 }}><Switch on={u.enabled} onChange={(enabled) => set({ enabled })} label={NTH[n]!} /></View>} />
      <Seg style={{ marginBottom: 10 }} items={NTH.map((label, value) => ({ label, value }))} value={n} onChange={(k) => { setN(k); setPreview(null); }} />
      <Scroll key={n}>
        {u.picture ? (
          <View style={{ marginHorizontal: GUTTER, borderRadius: 12, overflow: 'hidden', backgroundColor: c.low }}>
            {preview ? <Image source={{ uri: preview }} style={{ width: '100%', height: tall }} contentFit="contain" /> : <Canvas source={u.picture} strokes={u.mask} width={width - GUTTER * 2} height={tall} />}
            <View style={{ flexDirection: 'row', backgroundColor: c.up }}>
              <IconButton icon="image" label="Change the picture" onPress={() => { setPreview(null); getPicture({ onPick: ([p]) => p && set({ picture: p, mask: [] }) }); }} />
              <IconButton icon="paint-brush" label="Mark the part it guides" onPress={() => { go('/paint', () => painting.set({ now: { source: u.picture!, strokes: u.mask, sketch: false, brush: 0.08, onDone: (mask) => setControl(tab, n, { mask }) } })); }} />
              <IconButton icon="trash" label="Remove the picture" onPress={() => { setPreview(null); set({ picture: null, mask: [] }); }} />
              <View style={{ flex: 1 }} />
              {preview ? <Button quiet label="Show the picture" onPress={() => setPreview(null)} style={{ minHeight: 46 }} /> : u.module !== 'None' ? <Button quiet label="Preview" icon="eye" busy={busy} disabled={!on} onPress={() => void detect()} style={{ minHeight: 46 }} /> : null}
            </View>
          </View>
        ) : (
          <View style={{ marginHorizontal: GUTTER, borderRadius: 12, backgroundColor: c.low, padding: 22, alignItems: 'center', gap: 14 }}>
            <T v="body" color={c.mute} style={{ textAlign: 'center' }}>{tab === 'img2img' ? 'Without a picture of its own, it follows the one on Image.' : 'It needs a picture to follow.'}</T>
            <Button quiet icon="image" label="Choose a picture" onPress={() => getPicture({ onPick: ([p]) => p && set({ picture: p, enabled: true }) })} style={{ paddingHorizontal: 22 }} />
          </View>
        )}
        <Block first label="What it follows">
          <DropDown label="What it follows" field={{ choices: list(Object.keys(cn.types)) }} value={u.type}
            onChange={(v) => {
              const t = cn.types[String(v)]!;
              // Picking a kind picks its usual preprocessor and model, as on the desktop.
              const module = t.module_list.find((x) => x.toLowerCase() === t.default_option.toLowerCase()) ?? 'None';
              setPreview(null);
              set({ type: String(v), module, model: t.default_model, a: -1, b: -1 });
            }} />
        </Block>
        <Block label="Preprocessor"><DropDown label="Preprocessor" field={{ choices: list(type.module_list) }} value={u.module} onChange={(v) => { setPreview(null); set({ module: String(v), a: -1, b: -1 }); }} remember="cn-module" /></Block>
        <Block label="Model" info={cn.models.filter((m) => m !== 'None').length ? undefined : 'There are no ControlNet models on your PC yet'}><DropDown label="Model" field={{ choices: list(type.model_list) }} value={u.model} onChange={(v) => set({ model: String(v) })} remember="cn-model" /></Block>
        {u.module !== 'None' ? (
          <>
            <SwitchRow title="Pixel Perfect" sub="Works at the picture’s own size" on={u.pixel} onChange={(pixel) => set({ pixel })} />
            {u.pixel ? null : num(sliders.res, u.res, (res) => set({ res }))}
            {num(sliders.a, u.a, (a) => set({ a }))}
            {num(sliders.b, u.b, (b) => set({ b }))}
          </>
        ) : null}
        <Numbered label="Weight" value={u.weight} min={0} max={2} step={0.05} onChange={(weight) => set({ weight })} />
        <Control field={{ type: 'rangeslider', label: 'Steps it guides', value: [0, 1], min: 0, max: 1, step: 0.01 }} value={[u.start, u.end]} onChange={(v) => { const [start, end] = v as number[]; set({ start, end }); }} />
        <Control field={{ type: 'radio', label: 'Which matters more', value: 'Balanced', choices: [['Balanced', 'Balanced'], ['My prompt', 'My prompt is more important'], ['ControlNet', 'ControlNet is more important']] }} value={u.mode} onChange={(v) => set({ mode: String(v) })} />
        <Control field={{ type: 'radio', label: 'If the shape differs', value: 'Crop and Resize', choices: list(['Just Resize', 'Crop and Resize', 'Resize and Fill']) }} value={u.resize} onChange={(v) => set({ resize: String(v) })} />
        {tab === 'txt2img' ? <Control field={{ type: 'radio', label: 'With Hires. fix', value: 'Both', choices: [['Both passes', 'Both'], ['First only', 'Low res only'], ['Second only', 'High res only']] }} value={u.hr} onChange={(v) => set({ hr: String(v) })} /> : null}
      </Scroll>
    </Page>
  );
}
