import { Image } from 'expo-image';
import { useId, useState } from 'react';
import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import { GestureDetector, usePanGesture, usePinchGesture, useSimultaneousGestures } from 'react-native-gesture-handler';
import Animated, { ReduceMotion, useAnimatedProps, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import Svg, { Defs, G, Mask, Path, Rect } from 'react-native-svg';
import { scheduleOnRN } from 'react-native-worklets';

import { pictureOf, uploadOf } from '@/lib/pc';
import type { Source, Stroke } from '@/lib/types';

import { useC } from './theme';

const Live = Animated.createAnimatedComponent(Path);
export type Tool = 'brush' | 'eraser';

export const sourceOf = (s: Pick<Source, 'ref' | 'uri'>, w = 1440) => (s.uri ? { uri: s.uri } : 'key' in s.ref ? pictureOf(s.ref.key, w) : uploadOf(s.ref.upload, w));

const line = (s: Stroke, w: number, h: number) => {
  let d = '';
  for (let i = 0; i < s.points.length; i += 2) d += `${i ? 'L' : 'M'}${(s.points[i]! * w).toFixed(1)} ${(s.points[i + 1]! * h).toFixed(1)}`;
  // A single touch is a dot.
  return s.points.length === 2 ? `${d}l0.01 0` : d;
};

/** What was painted, with erasing taking away only the paint before it, as the PC draws it (helper/forge_heart/pictures.py). */
function Paint({ strokes, w, h, color, id }: { strokes: Stroke[]; w: number; h: number; color: string | null; id: string }): ReactNode {
  const last = strokes.findLastIndex((s) => s.erase);
  const draw = (list: Stroke[]) => list.map((s, k) => <Path key={k} d={line(s, w, h)} stroke={color ?? s.color ?? '#fff'} strokeWidth={s.w * w} strokeLinecap="round" strokeLinejoin="round" fill="none" />);
  if (last < 0) return draw(strokes);
  let first = last;
  while (first > 0 && strokes[first - 1]!.erase) first--;
  const under = strokes.slice(0, first);
  return (
    <>
      {under.length ? (
        <>
          <Defs>
            <Mask id={`${id}${last}`} maskUnits="userSpaceOnUse" x={0} y={0} width={w} height={h}>
              <Rect width={w} height={h} fill="#fff" />
              {strokes.slice(first, last + 1).map((s, k) => <Path key={k} d={line(s, w, h)} stroke="#000" strokeWidth={s.w * w} strokeLinecap="round" strokeLinejoin="round" fill="none" />)}
            </Mask>
          </Defs>
          <G mask={`url(#${id}${last})`}><Paint strokes={under} w={w} h={h} color={color} id={id} /></G>
        </>
      ) : null}
      {draw(strokes.slice(last + 1))}
    </>
  );
}

type Props = {
  source: Source;
  strokes: Stroke[];
  /** Left out, the picture can only be looked at. */
  onStrokes?: (s: Stroke[]) => void;
  tool?: Tool;
  /** The brush, as a part of the picture's width. */
  brush?: number;
  /** Sketching paints in this colour. Marking a mask has none: it shows in the app's own straw. */
  color?: string | null;
  height: number;
  width: number;
};

/** A picture to paint on: one finger paints, two move and enlarge it. */
export function Canvas({ source, strokes, onStrokes, tool = 'brush', brush = 0.08, color = null, width: W, height: H }: Props) {
  const c = useC();
  const id = useId().replace(/\W/g, '');
  const k = Math.min(W / source.width, H / source.height);
  const w = source.width * k, h = source.height * k, x0 = (W - w) / 2, y0 = (H - h) / 2;
  const scale = useSharedValue(1), tx = useSharedValue(0), ty = useSharedValue(0);
  const from = useSharedValue({ scale: 1, tx: 0, ty: 0, fx: 0, fy: 0 });
  const live = useSharedValue('');
  const points = useSharedValue<number[]>([]);
  const at = useSharedValue({ x: -99, y: -99, on: false });
  const [, redraw] = useState(0);

  const end = (p: number[]) => {
    onStrokes?.([...strokes, { w: brush, points: p, ...(tool === 'eraser' ? { erase: true } : color ? { color } : {}) }]);
    redraw((n) => n + 1);
    requestAnimationFrame(() => live.set(''));
  };
  const place = (x: number, y: number) => {
    'worklet';
    return [((x - W / 2 - tx.get()) / scale.get() + W / 2 - x0) / w, ((y - H / 2 - ty.get()) / scale.get() + H / 2 - y0) / h] as const;
  };
  const add = (x: number, y: number) => {
    'worklet';
    const [px, py] = place(x, y);
    const p = points.get(), n = p.length;
    if (n && Math.hypot((px - p[n - 2]!) * w, (py - p[n - 1]!) * h) * scale.get() < 1.5) return;
    points.set([...p, Math.round(px * 1e4) / 1e4, Math.round(py * 1e4) / 1e4]);
    live.set(`${live.get()}${n ? 'L' : 'M'}${(px * w).toFixed(1)} ${(py * h).toFixed(1)}${n ? '' : 'l0.01 0'}`);
    at.set({ x, y, on: true });
  };
  const pan = usePanGesture({
    enabled: !!onStrokes, minDistance: 0, maxPointers: 1,
    onActivate: (e) => { 'worklet'; points.set([]); live.set(''); add(e.x, e.y); },
    onUpdate: (e) => { 'worklet'; add(e.x, e.y); },
    onDeactivate: (e) => {
      'worklet';
      at.set({ x: -99, y: -99, on: false });
      // A second finger means looking closer, so what the first one drew is let go.
      if (e.canceled || !points.get().length) return live.set('');
      scheduleOnRN(end, points.get());
    },
  });
  const settle = () => {
    'worklet';
    const s = Math.min(8, Math.max(1, scale.get())), mx = Math.max(0, (w * s - W) / 2), my = Math.max(0, (h * s - H) / 2);
    const how = { duration: 160, reduceMotion: ReduceMotion.System };
    scale.set(withTiming(s, how));
    tx.set(withTiming(Math.min(mx, Math.max(-mx, tx.get())), how));
    ty.set(withTiming(Math.min(my, Math.max(-my, ty.get())), how));
  };
  const pinch = usePinchGesture({
    onActivate: (e) => { 'worklet'; from.set({ scale: scale.get(), tx: tx.get(), ty: ty.get(), fx: e.focalX, fy: e.focalY }); },
    onUpdate: (e) => {
      'worklet';
      const f = from.get(), s = Math.min(10, Math.max(0.7, f.scale * e.scale));
      scale.set(s);
      // The point between the fingers stays between them.
      tx.set(e.focalX - W / 2 - ((f.fx - W / 2 - f.tx) * s) / f.scale);
      ty.set(e.focalY - H / 2 - ((f.fy - H / 2 - f.ty) * s) / f.scale);
    },
    onDeactivate: () => { 'worklet'; settle(); },
  });
  const both = useSimultaneousGestures(pinch, pan);
  const moved = useAnimatedStyle(() => ({ transform: [{ translateX: tx.get() }, { translateY: ty.get() }, { scale: scale.get() }] }));
  const drawing = useAnimatedProps(() => ({ d: live.get() || 'M-9 -9' }));
  const ring = useAnimatedStyle(() => {
    const r = Math.max(4, (brush * w * scale.get()) / 2);
    return { opacity: at.get().on ? 1 : 0, width: r * 2, height: r * 2, borderRadius: r, transform: [{ translateX: at.get().x - r }, { translateY: at.get().y - r }] };
  });
  const straw = '#f3dd9d', veil = color ? 1 : 0.62;

  return (
    <GestureDetector gesture={both}>
      <View accessible accessibilityLabel={onStrokes ? 'The picture. Paint on it with one finger, enlarge it with two.' : 'The picture'} accessibilityRole="image" collapsable={false} style={{ width: W, height: H, overflow: 'hidden', backgroundColor: c.low }}>
        <Animated.View style={[{ position: 'absolute', left: x0, top: y0, width: w, height: h, transformOrigin: [W / 2 - x0, H / 2 - y0, 0] }, moved]}>
          <Image source={sourceOf(source)} style={StyleSheet.absoluteFill} contentFit="fill" transition={120} />
          <View pointerEvents="none" needsOffscreenAlphaCompositing style={[StyleSheet.absoluteFill, { opacity: veil }]}>
            <Svg width={w} height={h}><Paint strokes={strokes} w={w} h={h} color={color ? null : straw} id={id} /></Svg>
          </View>
          {onStrokes ? (
            <View pointerEvents="none" needsOffscreenAlphaCompositing style={[StyleSheet.absoluteFill, { opacity: tool === 'eraser' ? 0.45 : veil }]}>
              <Svg width={w} height={h}><Live animatedProps={drawing} stroke={tool === 'eraser' ? '#0b1117' : (color ?? straw)} strokeWidth={brush * w} strokeLinecap="round" strokeLinejoin="round" fill="none" /></Svg>
            </View>
          ) : null}
        </Animated.View>
        <Animated.View pointerEvents="none" style={[{ position: 'absolute', left: 0, top: 0, borderWidth: 2, borderColor: '#fff' }, ring]} />
      </View>
    </GestureDetector>
  );
}
