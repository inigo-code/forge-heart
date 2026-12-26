import { memo, useEffect, useState } from 'react';
import { StyleSheet, TextInput, View } from 'react-native';
import { GestureDetector, usePanGesture, useSimultaneousGestures, useTapGesture } from 'react-native-gesture-handler';
import Animated, { ReduceMotion, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import Svg, { Defs, LinearGradient, Path, Rect, Stop } from 'react-native-svg';
import { scheduleOnRN } from 'react-native-worklets';

import { tick } from '@/lib/feel';
import { marks, snap, stepOf } from '@/lib/scale';
import { useTyping } from '@/lib/typing';
import { num } from '@/lib/words';

import { IconButton, T } from './parts';
import { TYPE, useC } from './theme';

const H = 58, SIDE = 14;

/** The engraving: a mark for each small part, longer at the halves, longest at the numbers. */
const Engraved = memo(function Engraved({ w, min, max, big, up, up2, rule }: { w: number; min: number; max: number; big: number; up: string; up2: string; rule: string }) {
  const X = (v: number) => SIDE + ((w - SIDE * 2) * (v - min)) / (max - min || 1);
  const px = X(min + big) - X(min);
  const parts = px >= 50 ? 10 : px >= 24 ? 5 : 2;
  let fine = '', half = '', long = '';
  const first = Math.ceil((min / big) * parts - 1e-6), last = Math.floor((max / big) * parts + 1e-6);
  for (let k = first; k <= last; k++) {
    const x = X((k * big) / parts).toFixed(2);
    if (k % parts === 0) long += `M${x} 0V21`;
    else if (parts === 10 && k % 5 === 0) half += `M${x} 0V15`;
    else fine += `M${x} 0V10`;
  }
  return (
    <Svg width={w} height={H} style={StyleSheet.absoluteFill}>
      <Defs>
        <LinearGradient id="steel" x1="0" y1="0" x2="0" y2="1">
          <Stop offset="0" stopColor={up2} />
          <Stop offset="1" stopColor={up} />
        </LinearGradient>
      </Defs>
      <Rect width={w} height={H} fill="url(#steel)" />
      <Path d={fine + half} stroke={rule} strokeWidth={1} opacity={0.6} />
      <Path d={long} stroke={rule} strokeWidth={1.6} />
    </Svg>
  );
});

type RuleProps = { value: number; min: number; max: number; step?: number; onChange: (v: number) => void; label: string; unit?: string };

/** A steel rule with a pointer on it. Drag along it, or touch where it should be. */
export function Rule({ value, min, max, step: given, onChange, label, unit = '' }: RuleProps) {
  const c = useC();
  const step = stepOf(min, max, given);
  const [w, setW] = useState(0);
  const inner = Math.max(1, w - SIDE * 2);
  const { big, at } = marks(min, max, w > 300 ? 5 : 4);
  const held = Math.min(max, Math.max(min, value));
  const place = SIDE + (inner * (held - min)) / (max - min || 1);
  const x = useSharedValue(-20);
  const last = useSharedValue(held);
  const dragging = useSharedValue(false);

  useEffect(() => {
    if (!w || dragging.get()) return;
    last.set(held);
    x.set(x.get() < 0 ? place : withTiming(place, { duration: 130, reduceMotion: ReduceMotion.System }));
  }, [w, place, held, x, last, dragging]);

  const pick = (v: number) => {
    tick();
    onChange(v);
  };
  const move = (to: number) => {
    'worklet';
    const at = Math.min(SIDE + inner, Math.max(SIDE, to));
    const v = snap(min + ((at - SIDE) / inner) * (max - min), min, max, step);
    if (v !== last.get()) {
      last.set(v);
      scheduleOnRN(pick, v);
    }
    return at;
  };
  const settle = () => {
    'worklet';
    dragging.set(false);
    x.set(withTiming(SIDE + (inner * (last.get() - min)) / (max - min || 1), { duration: 110, reduceMotion: ReduceMotion.System }));
  };
  const pan = usePanGesture({
    activeOffsetX: [-6, 6],
    failOffsetY: [-12, 12],
    onActivate: (e) => { 'worklet'; dragging.set(true); x.set(move(e.x)); },
    onUpdate: (e) => { 'worklet'; x.set(move(e.x)); },
    onFinalize: () => { 'worklet'; if (dragging.get()) settle(); },
  });
  const tap = useTapGesture({ onDeactivate: (e) => { 'worklet'; if (!e.canceled) { move(e.x); settle(); } } });
  const both = useSimultaneousGestures(pan, tap);
  const pointer = useAnimatedStyle(() => ({ transform: [{ translateX: x.get() - 8 }] }));

  return (
    <GestureDetector gesture={both}>
      <View onLayout={(e) => setW(e.nativeEvent.layout.width)} accessible accessibilityRole="adjustable" accessibilityLabel={label} accessibilityValue={{ min, max, now: held, text: num(value) + unit }}
        accessibilityActions={[{ name: 'increment' }, { name: 'decrement' }]}
        onAccessibilityAction={(e) => onChange(snap(held + (e.nativeEvent.actionName === 'increment' ? step : -step), min, max, step))}
        style={[s.rule, { backgroundColor: c.up, borderTopColor: c.shine }]}>
        {w ? <Engraved w={w} min={min} max={max} big={big} up={c.up} up2={c.up2} rule={c.rule} /> : null}
        {w ? at.map((m) => {
          const at2 = SIDE + (inner * (m - min)) / (max - min || 1);
          const edge = at2 < 24 ? 'left' : at2 > w - 24 ? 'right' : 'center';
          return (
            <T key={m} v="small" allowFontScaling={false} pointerEvents="none"
              style={[s.number, { opacity: Math.abs(at2 - place) < 24 ? 0 : 1, textAlign: edge, left: edge === 'left' ? 8 : edge === 'right' ? undefined : at2 - 30, right: edge === 'right' ? 8 : undefined }]}>
              {num(m)}
            </T>
          );
        }) : null}
        <Animated.View pointerEvents="none" style={[s.pointer, pointer]}>
          <Svg width={16} height={H}><Path d="M6.5 0h3v47l6 11h-15l6-11z" fill={c.act} /></Svg>
        </Animated.View>
      </View>
    </GestureDetector>
  );
}

/** A rule with a button at each end for one notch at a time: the one that opens under Make's tray. */
export function RuleBox(p: RuleProps) {
  const c = useC();
  const step = stepOf(p.min, p.max, p.step);
  const by = (d: number) => () => { tick(); p.onChange(snap(p.value + d * step, p.min, p.max, step)); };
  const end = (d: number) => (
    <View style={[s.end, { backgroundColor: c.up }]}>
      <IconButton icon={d < 0 ? 'minus' : 'plus'} label={`${p.label}, ${d < 0 ? 'less' : 'more'}`} onPress={by(d)} disabled={d < 0 ? p.value <= p.min : p.value >= p.max} size={20} />
    </View>
  );
  return <View style={s.box}>{end(-1)}<View style={{ flex: 1 }}><Rule {...p} /></View>{end(1)}</View>;
}

/** The number beside a control's name. Touch it to type an exact one. */
export function Exact({ value, min, max, onChange, label, whole }: { value: number; min?: number; max?: number; onChange: (v: number) => void; label: string; whole?: boolean }) {
  const c = useC();
  const [text, setText] = useState<string | null>(null);
  const end = () => {
    const n = Number(text?.replace(',', '.'));
    if (text?.trim() && Number.isFinite(n)) onChange(Math.min(max ?? Infinity, Math.max(min ?? -Infinity, whole ? Math.round(n) : n)));
    setText(null);
  };
  useTyping(text !== null, end);
  return (
    <TextInput value={text ?? num(value)} onFocus={() => setText(num(value))} onChangeText={setText} onBlur={end} onSubmitEditing={end} selectTextOnFocus keyboardType={(min ?? 0) < 0 ? 'numbers-and-punctuation' : 'decimal-pad'} returnKeyType="done"
      accessibilityLabel={`${label}, type a number`} selectionColor={c.sel} cursorColor={c.act} selectionHandleColor={c.act}
      style={[TYPE.value, { color: c.act, fontVariant: ['tabular-nums'], textAlign: 'right', width: 96, paddingVertical: 8, paddingHorizontal: 0, marginVertical: -8, lineHeight: undefined, borderBottomWidth: text === null ? 0 : 2, borderBottomColor: c.act }]} />
  );
}

const s = StyleSheet.create({
  rule: { height: H, borderRadius: 8, overflow: 'hidden', borderTopWidth: 1 },
  number: { position: 'absolute', top: 27, width: 60 },
  pointer: { position: 'absolute', top: 0, left: 0 },
  box: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  end: { width: 46, height: H, borderRadius: 8, alignItems: 'center', justifyContent: 'center' },
});
