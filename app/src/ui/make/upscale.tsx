import { Image } from 'expo-image';
import { ScrollView, View, useWindowDimensions } from 'react-native';

import { getPicture } from '@/lib/getPicture';
import { useGone } from '@/lib/latest';
import { make, schemas } from '@/lib/make';
import type { Upscale } from '@/lib/make';
import type { Choice } from '@/lib/types';
import { many } from '@/lib/words';
import { sourceOf } from '@/ui/canvas';
import { Block, DropDown, Numbered } from '@/ui/fields';
import { Button, Row, Seg, SwitchRow, T } from '@/ui/parts';
import { GUTTER, useC } from '@/ui/theme';
import { openDesktop } from '@/lib/desktop';

import { Choose, Remove, sayGone } from './image';

/** The desktop's Extras: enlarge one picture or many. */
export function UpscalePage() {
  const c = useC();
  const { width, height } = useWindowDimensions();
  const u = make.useValue((m) => m.upscale);
  const names = schemas.useValue((s) => s.txt2img?.lists.upscalers) ?? [];
  const set = (next: Partial<Upscale>) => make.set((m) => ({ upscale: { ...m.upscale, ...next } }));
  const choices = names.map((n): Choice => [n, n]);
  const one = u.pictures[0];
  useGone(sayGone);
  const pick = () => getPicture({ many: true, onPick: (pictures) => set({ pictures }) });
  const w = one ? (u.toSize ? u.width : Math.round(one.width * u.by)) : 0, h = one ? (u.toSize ? u.height : Math.round(one.height * u.by)) : 0;
  const first = u.first || names.find((n) => /ultrasharp|esrgan/i.test(n)) || names.find((n) => n !== 'None') || 'None';
  // The one shown is the one used: nothing was chosen yet, so the best there is stands in.
  if (!u.first && first !== 'None') queueMicrotask(() => set({ first }));
  return (
    <>
      {!one ? <Choose onPress={pick} onPick={(p) => set({ pictures: [p] })} text="Make a picture larger and sharper." /> : (
        <>
          {u.pictures.length > 1 ? (
            <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{ marginTop: 14 }} contentContainerStyle={{ gap: 3 }}>
              {u.pictures.map((p, k) => (
                <View key={k}>
                  <Image source={sourceOf(p, 480)} style={{ width: (260 * p.width) / p.height, height: 260 }} contentFit="cover" />
                  <Remove onPress={() => set({ pictures: u.pictures.filter((x) => x !== p) })} />
                </View>
              ))}
            </ScrollView>
          ) : <Image source={sourceOf(one)} style={{ marginTop: 14, width, height: Math.min((width * one.height) / one.width, height * 0.42), backgroundColor: c.low }} contentFit="contain" />}
          <View style={{ flexDirection: 'row', alignItems: 'center', marginHorizontal: GUTTER, minHeight: 66, gap: 12 }}>
            <T v="label" style={{ flex: 1 }}>{u.pictures.length > 1 ? many(u.pictures.length, 'picture') : `${one.width} × ${one.height}, to ${w} × ${h}`}</T>
            <Button quiet label="Change" onPress={pick} style={{ minHeight: 46, paddingHorizontal: 18 }} />
          </View>
        </>
      )}
      <Seg style={{ marginTop: one ? 0 : 16, marginBottom: 6 }} items={[{ value: 'by', label: 'By times' }, { value: 'to', label: 'To a size' }]} value={u.toSize ? 'to' : 'by'} onChange={(v) => set({ toSize: v === 'to' })} />
      {u.toSize ? (
        <>
          <Numbered first label="Width" value={u.width} min={64} max={8192} step={64} onChange={(n) => set({ width: n })} />
          <Numbered label="Height" value={u.height} min={64} max={8192} step={64} onChange={(n) => set({ height: n })} />
          <SwitchRow title="Crop to fit" sub="Off, the picture keeps its shape inside that size" on={u.crop} onChange={(v) => set({ crop: v })} />
        </>
      ) : <Numbered first label="Times" value={u.by} min={1} max={8} step={0.05} onChange={(n) => set({ by: n })} />}
      <Block label="Upscaler"><DropDown label="Upscaler" field={{ choices }} value={first} onChange={(v) => set({ first: String(v) })} remember="upscaler" /></Block>
      <Block label="Second upscaler" info="Blended over the first"><DropDown label="Second upscaler" field={{ choices }} value={u.second} onChange={(v) => set({ second: String(v), visible: v === 'None' ? 0 : u.visible || 0.5 })} remember="upscaler" /></Block>
      {u.second !== 'None' ? <Numbered label="How much of the second" value={u.visible} min={0} max={1} step={0.05} onChange={(n) => set({ visible: n })} /> : null}
      <Row title="More on the desktop page" sub="Folders and videos, and what your extensions add to Extras" onPress={() => openDesktop('Extras')} />
    </>
  );
}
