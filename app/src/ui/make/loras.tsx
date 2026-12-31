import { Image } from 'expo-image';
import { View } from 'react-native';

import { tick } from '@/lib/feel';
import { go } from '@/lib/go';
import { useShelf } from '@/lib/library';
import { useCore } from '@/lib/make';
import { previewOf } from '@/lib/pc';
import { loras as lorasIn, setLora } from '@/lib/prompt';
import type { Card, Tab } from '@/lib/types';
import { num, plain } from '@/lib/words';
import { Icon, IconButton, Press, T } from '@/ui/parts';
import { useC } from '@/ui/theme';

/** A model's own picture, small, with the sign for a model under it while there's none. */
export function Face({ kind, card, side, round = 9 }: { kind: 'loras' | 'checkpoints'; card?: Card; side: number; round?: number }) {
  const c = useC();
  return (
    <View style={{ width: side, height: side, borderRadius: round, overflow: 'hidden', backgroundColor: c.low, alignItems: 'center', justifyContent: 'center' }}>
      <Icon name="cube" size={side * 0.48} color={c.rule} />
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
  return mine.map((l, n) => {
    const card = all?.find((k) => same(k.name, l.name) || same(k.alias ?? k.name, l.name)), name = plain(l.name), gone = !!all?.length && !card;
    const by = (d: number) => () => { tick(); set(setLora(text, l.name, Math.max(-4, Math.min(4, Math.round((l.weight + d) * 100) / 100)))); };
    return (
      <View key={l.name} style={{ flexDirection: 'row', alignItems: 'center', marginHorizontal: 16, borderTopWidth: 1, borderTopColor: c.line, marginTop: n ? 0 : 6 }}>
        <Press disabled={!card} still onPress={() => go({ pathname: '/card', params: { kind: 'loras', name: card!.name } })} accessibilityLabel={`${name}, weight ${num(l.weight)}`} accessibilityHint="Opens more about it" style={{ flex: 1, minHeight: 60, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <Face kind="loras" card={card} side={44} />
          <View style={{ flex: 1 }}>
            <T v="strong" numberOfLines={1}>{name}</T>
            {gone || card?.base ? <T v="small" numberOfLines={1} color={gone ? c.bad : c.mute}>{gone ? 'Not on your PC' : card!.base}</T> : null}
          </View>
        </Press>
        <IconButton icon="minus" size={18} label={`${name}, less`} disabled={l.weight <= -4} onPress={by(-0.05)} />
        <T v="strong" color={c.act} style={{ minWidth: 38, textAlign: 'center' }}>{num(l.weight)}</T>
        <View style={{ marginRight: -14 }}><IconButton icon="plus" size={18} label={`${name}, more`} disabled={l.weight >= 4} onPress={by(0.05)} /></View>
      </View>
    );
  });
}
