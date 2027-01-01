import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';

import { useName } from '@/ui/glow';
import { useC } from '@/ui/theme';

/** The steel the settings lie on, under the words. */
export function Bench({ children }: { children: ReactNode }) {
  const c = useC(), id = useName();
  return (
    <View style={{ marginTop: 18, borderTopLeftRadius: 24, borderTopRightRadius: 24, overflow: 'hidden', paddingBottom: 26, marginBottom: -24 }}>
      <Svg width="100%" height="100%" style={StyleSheet.absoluteFill}>
        <Defs><LinearGradient id={id} x1="0" x2="0" y1="0" y2="1"><Stop offset="0" stopColor={c.steel[0]} /><Stop offset="0.55" stopColor={c.steel[1]} /><Stop offset="1" stopColor={c.bg} /></LinearGradient></Defs>
        <Rect width="100%" height="100%" fill={`url(#${id})`} />
      </Svg>
      <View style={{ position: 'absolute', left: 22, right: 22, top: 0, height: 1, backgroundColor: c.shine }} />
      {children}
    </View>
  );
}
