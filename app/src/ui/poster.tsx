import { Image } from 'expo-image';
import type { ImageSource } from 'expo-image';
import { View } from 'react-native';

import { Mark, Shade } from './glow';
import { T } from './parts';
import { useC } from './theme';

/** A model as a poster: its picture, and its name across the foot of it. */
export function Poster({ name, under, source, id, side, lit, tinted }: { name: string; under?: string; source: ImageSource | null; id: string; side: number; /** In use: an edge of gold. */ lit?: boolean; tinted?: boolean }) {
  const c = useC();
  return (
    <View style={{ height: side * 1.42, borderRadius: 16, overflow: 'hidden', backgroundColor: c.low }}>
      {source ? <Image source={source} recyclingKey={id} style={{ position: 'absolute', inset: 0 }} contentFit="cover" contentPosition="top" transition={120} /> : <Mark name={name} size={side * 0.36} />}
      <View style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: '52%' }}><Shade colour="#070b0e" stops={[[0, 0], [0.5, 0.66], [1, 0.95]]} /></View>
      <View style={{ position: 'absolute', left: 13, right: 11, bottom: 12 }}>
        <T v="model" color="#fff" numberOfLines={2} maxFontSizeMultiplier={1.3} style={{ fontSize: 17, lineHeight: 21 }}>{name}</T>
        {under ? <T v="small" numberOfLines={1} color={lit || tinted ? '#f4cf7c' : '#d3dde4'} style={{ marginTop: 2 }}>{under}</T> : null}
      </View>
      {lit ? <View style={{ position: 'absolute', inset: 0, borderRadius: 16, borderWidth: 3, borderColor: '#f4cf7c' }} /> : null}
    </View>
  );
}
