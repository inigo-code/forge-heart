import { Image } from 'expo-image';
import { useState } from 'react';
import { ScrollView, StyleSheet, View, useWindowDimensions } from 'react-native';

import { tick } from '@/lib/feel';
import { go } from '@/lib/go';
import { choose } from '@/lib/choose';
import { getPicture, painting } from '@/lib/getPicture';
import { useGone, useLatest } from '@/lib/latest';
import { make, setPictures, useCore } from '@/lib/make';
import type { ImageMode } from '@/lib/make';
import type { Source, Value } from '@/lib/types';
import { many } from '@/lib/words';
import { Canvas, sourceOf } from '@/ui/canvas';
import type { Tool } from '@/ui/canvas';
import { Control } from '@/ui/fields';
import { PaintBar } from '@/ui/paintBar';
import { Button, Icon, IconButton, Press, T } from '@/ui/parts';
import { tell } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

import { Bench } from './bench';
import { PromptBox } from './prompt';
import { Extensions } from './rows';
import { Tray } from './tray';

export const MODES: [string, ImageMode][] = [['Redraw', 'img2img'], ['Sketch', 'sketch'], ['Inpaint', 'inpaint'], ['Inpaint sketch', 'inpaint_sketch'], ['Inpaint with a mask picture', 'inpaint_upload']];

/** One of Forge's own controls, by its API name. */
export function Core({ name, first, show, label }: { name: string; first?: boolean; show?: boolean; label?: string }) {
  const { field, value, set } = useCore('img2img', name);
  if (!field || (field.hidden && !show)) return null;
  return <Control field={{ ...field, label: label ?? field.label }} value={value} onChange={(v: Value) => set(v)} first={first} />;
}

export const sayGone = () => tell('The picture that was here is no longer on your PC');

export function ImagePage() {
  const c = useC();
  const { width, height } = useWindowDimensions();
  const pictures = make.useValue((m) => m.pictures), strokes = make.useValue((m) => m.strokes), mode = make.useValue((m) => m.mode), mask = make.useValue((m) => m.mask);
  const invert = useCore('img2img', 'inpainting_mask_invert');
  const [tool, setTool] = useState<Tool>('brush');
  const [brush, setBrush] = useState(0.1);
  const [color, setColor] = useState('#ffffff');
  const one = pictures[0];
  useGone(sayGone);
  const change = () => getPicture({ many: mode === 'img2img', onPick: setPictures });
  if (!one) return <><Choose onPress={change} onPick={(p) => setPictures([p])} text="Redraw it, repaint a part of it, or sketch over it." /><PromptBox tab="img2img" /><Bench><Tray tab="img2img" /><Extensions tab="img2img" /></Bench></>;

  const batch = pictures.length > 1;
  const paints = !batch && (mode === 'sketch' || mode === 'inpaint' || mode === 'inpaint_sketch');
  const inpaints = mode.startsWith('inpaint'), sketch = mode === 'sketch' || mode === 'inpaint_sketch';
  const tall = Math.round(Math.min((width * one.height) / one.width, height * (paints ? 0.41 : 0.46)));
  const setStrokes = (s: typeof strokes) => make.set({ strokes: s });
  const inverse = invert.value !== invert.field?.choices?.[0]?.[1];
  const pickMode = () =>
    choose({
      title: 'What to do with it', choices: MODES, value: mode,
      onPick: (v) => {
        const next = v as ImageMode;
        // Paint in colours means nothing as a mask, and the other way round.
        const kind = (m: ImageMode) => (m === 'sketch' || m === 'inpaint_sketch' ? 'colour' : 'mark');
        make.set({ mode: next, ...(kind(next) !== kind(mode) ? { strokes: [] } : {}) });
      },
    });
  const modeRow = batch ? null : (
    <Press onPress={pickMode} accessibilityLabel={`What to do with it: ${MODES.find((m) => m[1] === mode)![0]}`} style={[s.mode, paints && { borderTopWidth: 1, borderTopColor: c.line }]}>
      <T v="strong">What to do with it</T>
      <T v="label" numberOfLines={1} style={{ flex: 1, textAlign: 'right' }}>{mode === 'inpaint_upload' ? 'Mask picture' : MODES.find((m) => m[1] === mode)![0]}</T>
      <Icon name="caret-down" size={16} color={c.mute} />
    </Press>
  );
  return (
    <>
      <View style={{ marginTop: 14 }}>
        {batch ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 3 }}>
            {pictures.map((p, k) => (
              <View key={k}>
                <Image source={sourceOf(p, 480)} style={{ width: (tall * 0.8 * p.width) / p.height, height: tall * 0.8 }} contentFit="cover" />
                <Remove onPress={() => make.set({ pictures: pictures.filter((x) => x !== p) })} />
              </View>
            ))}
          </ScrollView>
        ) : (
          <Canvas source={one} strokes={paints ? strokes : []} onStrokes={paints ? setStrokes : undefined} tool={tool} brush={brush} color={sketch ? color : null} width={width} height={tall} />
        )}
      </View>
      {paints ? (
        <PaintBar tool={tool} setTool={setTool} brush={brush} setBrush={setBrush} strokes={strokes} onStrokes={setStrokes} color={sketch ? color : null} setColor={setColor}>
          {mode === 'inpaint' ? <IconButton icon="selection-inverse" label={inverse ? 'Repaint only what’s marked' : 'Repaint everything but what’s marked'} on={inverse} filled={false} color={inverse ? c.act : c.ink} onPress={() => invert.set(invert.field?.choices?.[inverse ? 0 : 1]?.[1] ?? null)} /> : null}
          <IconButton icon="arrows-out" label="Paint on the whole screen" onPress={() => { go('/paint', () => painting.set({ now: { source: one, strokes, sketch, brush: brush / 2, onDone: setStrokes } })); }} />
          <IconButton icon="image" label="Change the picture" onPress={change} />
        </PaintBar>
      ) : (
        <View style={[s.bar, { borderBottomColor: c.line }]}>
          <IconButton icon="image" label="Change the picture" onPress={change} />
          <IconButton icon="trash" label={batch ? 'Remove the pictures' : 'Remove the picture'} onPress={() => setPictures([])} />
          <T v="small" style={{ paddingLeft: 6 }}>{batch ? `${many(pictures.length, 'picture')}, each redrawn` : `${one.width} × ${one.height}`}</T>
        </View>
      )}
      {inverse && mode === 'inpaint' ? <T v="small" color={c.act} style={{ marginHorizontal: GUTTER, paddingBottom: 12 }}>Everything but the marked part is repainted</T> : null}
      {modeRow}
      {mode === 'inpaint_upload' && !batch ? <MaskRow mask={mask} /> : null}
      <Core name="denoising_strength" label="Denoising strength" first={batch} />
      <PromptBox tab="img2img" />
      
      <Tray tab="img2img" />
      {inpaints ? (
        <>
          <Core name="inpainting_fill" show label="Start the marked part from" />
          <Core name="inpaint_full_res" show label="Work on" />
          <Core name="inpaint_full_res_padding" show label="Room around the marked part" />
          <Core name="mask_blur" show />
          {mode !== 'inpaint' ? <Core name="inpainting_mask_invert" show /> : null}
        </>
      ) : null}
      <Core name="resize_mode" label="If the shape differs" />
      <Extensions tab="img2img" />
    </>
  );
}

function MaskRow({ mask }: { mask: Source | null }) {
  const c = useC();
  const pick = () => getPicture({ title: 'Choose the mask', onPick: ([p]) => p && make.set({ mask: p }) });
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 14, marginHorizontal: GUTTER, paddingVertical: 12 }}>
      {mask ? <Image source={sourceOf(mask, 240)} style={{ width: 62, height: 62, borderRadius: 8, backgroundColor: c.low }} contentFit="contain" /> : null}
      <T v="small" style={{ flex: 1 }}>{mask ? 'White is repainted, black stays.' : 'A black and white picture of the same shape. White is repainted.'}</T>
      <Button quiet label={mask ? 'Change' : 'Choose'} onPress={pick} style={{ minHeight: 48, paddingHorizontal: 18 }} />
    </View>
  );
}

export function Remove({ onPress }: { onPress: () => void }) {
  return <View style={{ position: 'absolute', right: 6, top: 6, borderRadius: 23, backgroundColor: '#0b1117b8' }}><IconButton icon="x" size={18} label="Remove this picture" color="#fff" onPress={onPress} /></View>;
}

/** Nothing chosen yet: choose one, or go on from one made lately. */
export function Choose({ onPress, onPick, text }: { onPress: () => void; onPick: (s: Source) => void; text: string }) {
  const c = useC(), lately = useLatest(4);
  return (
    <View style={[s.choose, { backgroundColor: c.low }]}>
      <T v="body" color={c.mute} style={{ textAlign: 'center' }}>{text}</T>
      <Button quiet icon="image" label="Choose a picture" onPress={onPress} style={{ paddingHorizontal: 24 }} />
      {lately.length ? (
        <View style={{ alignSelf: 'stretch', gap: 10, marginTop: 6 }}>
          <T v="small" style={{ textAlign: 'center' }}>Or one you made lately</T>
          <View style={{ flexDirection: 'row', justifyContent: 'center', gap: 8 }}>
            {lately.map((p, n) => (
              <Press key={JSON.stringify(p.ref)} dim={0.75} onPress={() => { tick(); onPick(p); }} accessibilityLabel={`Use picture ${n + 1}, ${p.width} by ${p.height}`} style={{ flex: 1, maxWidth: 92, aspectRatio: 1, borderRadius: 10, overflow: 'hidden', backgroundColor: c.up }}>
                <Image source={sourceOf(p, 240)} style={{ flex: 1 }} contentFit="cover" transition={160} />
              </Press>
            ))}
          </View>
        </View>
      ) : null}
    </View>
  );
}
const s = StyleSheet.create({
  mode: { flexDirection: 'row', alignItems: 'center', gap: 10, minHeight: 54, marginHorizontal: GUTTER },
  bar: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: 10, paddingVertical: 3, borderBottomWidth: 1 },
  choose: { marginTop: 14, minHeight: 230, alignItems: 'center', justifyContent: 'center', gap: 18, paddingHorizontal: GUTTER, paddingVertical: 28 },
});
