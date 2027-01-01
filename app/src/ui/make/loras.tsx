import { Image } from 'expo-image';
import { StyleSheet, View, useWindowDimensions } from 'react-native';

import { tick } from '@/lib/feel';
import { go } from '@/lib/go';
import { useShelf } from '@/lib/library';
import { useCore } from '@/lib/make';
import { previewOf } from '@/lib/pc';
import { loras as lorasIn, setLora } from '@/lib/prompt';
import type { Card, Tab } from '@/lib/types';
import { num, plain } from '@/lib/words';
import { Mark } from '@/ui/glow';
import { Icon, Press, T } from '@/ui/parts';
import { GUTTER, useC } from '@/ui/theme';

/** A model's own picture, small, or its first letters while there's none. */
export function Face({ kind, card, name, side, round = 10 }: { kind: 'loras' | 'checkpoints'; card?: Card; name: string; side: number; round?: number }) {
  const c = useC();
  return (
    <View style={{ width: side, height: side, borderRadius: round, overflow: 'hidden', backgroundColor: c.low, alignItems: 'center', justifyContent: 'center' }}>
      <Mark name={name} size={side * 0.42} />
      {card?.preview ? <Image source={previewOf(kind, card.name, 160)} recyclingKey={card.name} style={{ position: 'absolute', inset: 0 }} contentFit="cover" contentPosition="top" transition={120} /> : null}
    </View>
  );
}

/** The LoRAs a prompt uses, each with its picture and weight, under the words. Touch one for more about it. */
export function Used({ tab }: { tab: Tab }) {
  const c = useC();
  const { value, set } = useCore(tab, 'prompt'), all = useShelf('loras');
  const text = String(value ?? ''), same = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();
  const mine = lorasIn(text).filter((l, n, a) => a.findIndex((x) => same(x.name, l.name)) === n);
  const { width } = useWindowDimensions(), side = mine.length > 1 && width >= 384 ? (width - GUTTER * 2 - 10) / 2 : width - GUTTER * 2;
  if (!mine.length) return null;
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginHorizontal: GUTTER, marginTop: 6, marginBottom: 4 }}>
      {mine.map((l) => {
        const card = all?.find((k) => same(k.name, l.name) || same(k.alias ?? k.name, l.name)), name = plain(l.name), gone = !!all?.length && !card;
        const by = (d: number) => () => { tick(); set(setLora(text, l.name, Math.max(-4, Math.min(4, Math.round((l.weight + d) * 100) / 100)))); };
        return (
          <View key={l.name} style={{ width: side, height: 80, borderRadius: 14, overflow: 'hidden', backgroundColor: c.up }}>
            <Press disabled={!card} still onPress={() => go({ pathname: '/card', params: { kind: 'loras', name: card!.name } })} accessibilityLabel={`${name}, weight ${num(l.weight)}`} accessibilityHint="Opens more about it" style={{ position: 'absolute', inset: 0, paddingLeft: 64, paddingRight: 10, paddingTop: 11 }}>
              <View style={{ position: 'absolute', left: 0, top: 0, bottom: 0, width: 54 }}>{card?.preview ? <Image source={previewOf('loras', card.name, 160)} recyclingKey={card.name} style={{ flex: 1 }} contentFit="cover" contentPosition="top" transition={120} /> : <Mark name={name} size={22} />}</View>
              <T v="label" numberOfLines={1} color={gone ? c.bad : c.ink} style={{ fontFamily: 'Archivo-Semi' }}>{name}</T>
              {gone ? <T v="small" color={c.bad} style={{ marginTop: 6 }}>Not on your PC</T> : null}
            </Press>
            {gone ? null : (
              <View pointerEvents="box-none" style={{ position: 'absolute', left: 54, right: 0, bottom: 0, flexDirection: 'row', alignItems: 'center' }}>
                <Press onPress={by(-0.05)} disabled={l.weight <= -4} accessibilityLabel={`${name}, less`} hitSlop={{ bottom: 6, top: 4 }} style={s.by}><Icon name="minus" size={17} /></Press>
                <T v="strong" color={c.act} maxFontSizeMultiplier={1.15} style={{ width: 40, textAlign: 'center' }}>{num(l.weight)}</T>
                <Press onPress={by(0.05)} disabled={l.weight >= 4} accessibilityLabel={`${name}, more`} hitSlop={{ bottom: 6, top: 4 }} style={s.by}><Icon name="plus" size={17} /></Press>
              </View>
            )}
          </View>
        );
      })}
    </View>
  );
}
const s = StyleSheet.create({ by: { width: 42, height: 44, alignItems: 'center', justifyContent: 'center' } });
