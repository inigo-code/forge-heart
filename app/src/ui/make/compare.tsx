import { Image } from 'expo-image';
import type { ImageSource } from 'expo-image';
import { StyleSheet, View } from 'react-native';
import { Gesture, GestureDetector } from 'react-native-gesture-handler';
import Animated, { useAnimatedStyle, useSharedValue } from 'react-native-reanimated';

import { Icon } from '@/ui/parts';

/** The same picture before and after, with a line to drag between them. Up and down still scrolls the page, and a tap still opens the picture. */
export function Compare({ before, after, width, height, onGone }: { before: ImageSource; after: ImageSource; width: number; height: number; onGone: () => void }) {
  const at = useSharedValue(0.5), from = useSharedValue(0.5);
  const drag = Gesture.Pan().activeOffsetX([-6, 6]).failOffsetY([-14, 14])
    .onStart(() => from.set(at.get()))
    .onUpdate((e) => at.set(Math.min(1, Math.max(0, from.get() + e.translationX / width))));
  const cut = useAnimatedStyle(() => ({ width: at.get() * width }));
  const line = useAnimatedStyle(() => ({ transform: [{ translateX: at.get() * width - KNOB / 2 }] }));
  const move = (by: number) => at.set(Math.min(1, Math.max(0, at.get() + by)));
  return (
    <GestureDetector gesture={drag}>
      <View accessible accessibilityRole="adjustable" accessibilityLabel="Before and after" accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]} onAccessibilityAction={(e) => move(e.nativeEvent.actionName === 'increment' ? 0.1 : -0.1)} style={{ width, height, overflow: 'hidden' }}>
        <Image source={after} style={StyleSheet.absoluteFill} contentFit="fill" transition={120} />
        <Animated.View style={[{ position: 'absolute', left: 0, top: 0, bottom: 0, overflow: 'hidden' }, cut]}>
          <Image source={before} style={{ width, height }} contentFit="fill" transition={120} onError={onGone} />
        </Animated.View>
        <Animated.View style={[s.line, line]}>
          <View style={s.bar} />
          {/* The icon font draws this one 3 to the left. */}
          <View style={s.knob}><View style={{ marginLeft: 6 }}><Icon name="arrows-left-right" size={20} color="#1b2530" /></View></View>
        </Animated.View>
      </View>
    </GestureDetector>
  );
}
const KNOB = 44;
const s = StyleSheet.create({
  line: { position: 'absolute', left: 0, top: 0, bottom: 0, width: KNOB, alignItems: 'center', justifyContent: 'center' },
  bar: { position: 'absolute', top: 0, bottom: 0, width: 3, backgroundColor: '#fff' },
  knob: { width: KNOB, height: KNOB, borderRadius: KNOB / 2, backgroundColor: '#fff', alignItems: 'center', justifyContent: 'center' },
});
