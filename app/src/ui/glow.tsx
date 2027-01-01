import { Image } from 'expo-image';
import { useEffect, useId, useState } from 'react';
import { StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import Animated, { Easing, ReduceMotion, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import type { SharedValue } from 'react-native-reanimated';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';

import { pictureOf } from '@/lib/pc';
import { store } from '@/lib/store';
import { TEMPER, hue, initials } from '@/lib/temper';

import { HEAT, useC } from './theme';

/** The picture each part of the app takes its light from: one of the PC's by its key, or a look at one still being made. */
export const light = store({ make: '', pictures: '' });
export type Lit = 'make' | 'pictures';
export const useLight = (at: Lit, from: string | null | undefined) => useEffect(() => { if (from) light.set({ [at]: from }); }, [at, from]);

/** The picture's own colours, falling on the page from above and gone by the time the words get small. */
export function Glow({ at = 'make' }: { at?: Lit }) {
  const c = useC(), { width, height } = useWindowDimensions();
  const from = light.useValue((l) => l[at] || l.make), tall = Math.round(height * 0.62);
  return (
    <View pointerEvents="none" style={{ position: 'absolute', left: 0, right: 0, top: 0, height: tall, overflow: 'hidden' }}>
      {from ? <Image source={from.startsWith('data:') ? { uri: from } : pictureOf(from, 240)} blurRadius={22} cachePolicy={from.startsWith('data:') ? 'none' : undefined} contentFit="cover" transition={500} style={{ position: 'absolute', left: -120, top: -120, width: width + 240, height: tall + 240 }} />
        : <Temper upright style={{ opacity: 0.4 }} />}
      <Shade colour={c.bg} stops={c.dark ? [[0, 0.52], [0.3, 0.72], [0.7, 0.92], [1, 1]] : [[0, 0.62], [0.3, 0.76], [0.7, 0.93], [1, 1]]} />
    </View>
  );
}

/** A name of its own for each gradient: two pages can be there at once, and one would borrow from the other. */
export const useName = () => `g${useId().replace(/\W/g, '')}`;

/** One colour, from clear to solid. */
export function Shade({ colour, stops }: { colour: string; stops: [number, number][] }) {
  const id = useName();
  return (
    <Svg width="100%" height="100%" style={StyleSheet.absoluteFill}>
      <Defs><LinearGradient id={id} x1="0" x2="0" y1="0" y2="1">{stops.map(([o, a]) => <Stop key={o} offset={o} stopColor={colour} stopOpacity={a} />)}</LinearGradient></Defs>
      <Rect width="100%" height="100%" fill={`url(#${id})`} />
    </Svg>
  );
}

/** The colours of heated steel, from pale straw to blue. */
export function Temper({ upright, style }: { upright?: boolean; style?: object }) {
  const id = useName();
  return (
    <Svg width="100%" height="100%" style={[StyleSheet.absoluteFill, style]}>
      <Defs><LinearGradient id={id} x1="0" x2={upright ? '0' : '1'} y1="0" y2={upright ? '1' : '0'}>{HEAT.map(([o, col]) => <Stop key={o} offset={o} stopColor={col} />)}</LinearGradient></Defs>
      <Rect width="100%" height="100%" fill={`url(#${id})`} />
    </Svg>
  );
}

const mix = (a: string, b: string, t: number) => '#' + [1, 3, 5].map((i) => Math.round(parseInt(a.slice(i, i + 2), 16) * (1 - t) + parseInt(b.slice(i, i + 2), 16) * t).toString(16).padStart(2, '0')).join('');
/** The colour at a point on that scale, dark enough for white letters. */
function steel(h: number) {
  const x = Math.min(0.999, Math.max(0, h)) * (TEMPER.length - 1), i = Math.floor(x);
  return mix(mix(TEMPER[i]!, TEMPER[i + 1]!, x - i), '#0b1116', 0.5);
}
/** Stands in for a picture that isn't there: the first letters, struck into tempered steel. */
export function Mark({ name, size }: { name: string; size: number }) {
  const h = hue(name);
  return (
    <View style={[StyleSheet.absoluteFill, { backgroundColor: steel(h), overflow: 'hidden', alignItems: 'center', justifyContent: 'center' }]}>
      <View style={[StyleSheet.absoluteFill, { left: '45%', backgroundColor: steel(h + 0.09), opacity: 0.55, transform: [{ skewX: '-18deg' }, { scaleX: 1.6 }] }]} />
      <Text allowFontScaling={false} accessible={false} importantForAccessibility="no-hide-descendants" style={{ fontFamily: 'Archivo-Title', fontSize: size, lineHeight: size * 1.15, letterSpacing: -size * 0.02, color: '#ffffffe6' }}>{initials(name)}</Text>
    </View>
  );
}

const SPARKS = Array.from({ length: 14 }, (_, k) => {
  const turn = -Math.PI * (0.08 + (0.84 * ((k * 0.618) % 1))), far = 46 + ((k * 37) % 60);
  return { x: Math.cos(turn) * far, y: Math.sin(turn) * far, s: 3 + (k % 3), c: TEMPER[k % 3]! };
});
function Spark({ of: p, t }: { of: (typeof SPARKS)[number]; t: SharedValue<number> }) {
  const go = useAnimatedStyle(() => { const v = t.get(); return { opacity: v === 0 || v === 1 ? 0 : 1 - v * v, transform: [{ translateX: p.x * v }, { translateY: p.y * v + 70 * v * v }, { scale: 1 - v * 0.7 }] }; });
  return <Animated.View style={[{ position: 'absolute', width: p.s, height: p.s, borderRadius: p.s, backgroundColor: p.c }, go]} />;
}
/** Sparks, as from a hammer: a few, and gone in under a second. Each new `strike` lets some fly from `at`. */
export function Sparks({ strike, at }: { strike: number; at: { x: number; y: number } }) {
  const t = useSharedValue(0), [seen] = useState(strike);
  useEffect(() => { if (strike === seen) return; t.set(0); t.set(withTiming(1, { duration: 620, easing: Easing.out(Easing.quad), reduceMotion: ReduceMotion.System })); }, [strike, seen, t]);
  return strike === seen ? null : <View pointerEvents="none" style={{ position: 'absolute', left: at.x, top: at.y, zIndex: 5 }}>{SPARKS.map((p, k) => <Spark key={k} of={p} t={t} />)}</View>;
}
