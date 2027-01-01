import { useFocusEffect, useRouter } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import type { ComponentRef, ReactNode, Ref } from 'react';
import { ActivityIndicator, Dimensions, FlatList, PixelRatio, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View, useWindowDimensions } from 'react-native';
import type { NativeScrollEvent, NativeSyntheticEvent, PressableProps, ScrollViewProps, StyleProp, TextInputProps, TextProps, TextStyle, ViewStyle } from 'react-native';
import Animated, { Easing, FadeIn, FadeOut, ReduceMotion, interpolateColor, useAnimatedStyle, useDerivedValue, useSharedValue, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';

import { tick } from '@/lib/feel';
import { store } from '@/lib/store';

import { Glow, Sparks, Temper, useName } from './glow';
import type { Lit } from './glow';
import { GLYPHS } from './glyphs';
import { GUTTER, TYPE, useC } from './theme';
import type { Role } from './theme';

export type IconName = keyof typeof GLYPHS;

/** One icon, drawn as a letter of the app's icon font. It keeps its size whatever the phone's text size. */
export function Icon({ name, size = 24, color, filled }: { name: IconName; size?: number; color?: string; filled?: boolean }) {
  const c = useC();
  const [line, solid] = GLYPHS[name];
  return (
    <Text accessible={false} importantForAccessibility="no-hide-descendants" allowFontScaling={false} selectable={false}
      style={{ fontFamily: 'ForgeIcons', fontSize: size, lineHeight: size * 1.05, width: size, textAlign: 'center', color: color ?? c.ink, includeFontPadding: false }}>
      {String.fromCharCode(filled && solid ? solid : line)}
    </Text>
  );
}

/** Android makes room for the "…" of a shortened line in its own narrower font and without the phone's text size, so our
 * last dot fell off the edge. It takes that size from the outer text: a line that may be shortened wears a larger one
 * outside and its true one inside. */
const DOTS = 1.6;

export function T({ v = 'text', color, style, children, ...rest }: TextProps & { v?: Role; color?: string; style?: StyleProp<TextStyle> }) {
  const c = useC();
  const cut = Platform.OS === 'android' && !!rest.numberOfLines && !rest.adjustsFontSizeToFit;
  const size = cut ? StyleSheet.flatten(style)?.fontSize ?? TYPE[v].fontSize : 0;
  return (
    <Text {...rest} style={[TYPE[v], { color: color ?? (v === 'small' ? c.mute : c.ink), fontVariant: ['tabular-nums'] }, style, cut && { fontSize: size * DOTS * PixelRatio.getFontScale() }]}>
      {cut ? <Text style={{ fontSize: size }}>{children}</Text> : children}
    </Text>
  );
}

/** Everything that can be pressed answers at once. */
export function Press({ style, children, dim = 0.55, still, ...rest }: Omit<PressableProps, 'style' | 'children'> & { style?: StyleProp<ViewStyle>; children?: ReactNode; dim?: number; /** Looks the same when it can't be pressed. */ still?: boolean }) {
  return (
    <Pressable accessibilityRole="button" {...rest} style={({ pressed }) => [style, pressed && { opacity: dim }, rest.disabled && !still && { opacity: 0.4 }]}>
      {children}
    </Pressable>
  );
}

export function IconButton({ icon, label, onPress, color, filled, size = 24, disabled, on }: {
  icon: IconName; label: string; onPress: () => void; color?: string; filled?: boolean; size?: number; disabled?: boolean; on?: boolean;
}) {
  return (
    <Press onPress={onPress} accessibilityLabel={label} accessibilityState={{ disabled, selected: on }} disabled={disabled} hitSlop={2} style={s.icon}>
      <Icon name={icon} color={color} filled={filled} size={size} />
    </Press>
  );
}

const GLIDE = Easing.out(Easing.cubic);
const Giving = Animated.createAnimatedComponent(Pressable);
export function Button({ label, icon, onPress, quiet, busy, disabled, danger, style }: {
  label: string; icon?: IconName; onPress: () => void; quiet?: boolean; busy?: boolean; disabled?: boolean; danger?: boolean; style?: StyleProp<ViewStyle>;
}) {
  const c = useC();
  const off = disabled || busy;
  const ink = danger ? c.bad : quiet ? c.ink : off ? c.mute : c.on;
  const [pressed, setPressed] = useState(false), press = useSharedValue(0), give = useAnimatedStyle(() => ({ transform: [{ scale: 1 - press.get() * 0.03 }] }));
  const to = (n: 0 | 1) => { setPressed(n === 1); press.set(withTiming(n, { duration: n ? 90 : 180, easing: GLIDE, reduceMotion: ReduceMotion.System })); };
  return (
    <Giving onPress={onPress} onPressIn={() => to(1)} onPressOut={() => to(0)} disabled={off} accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: !!off, busy: !!busy }}
      style={[s.button, quiet && { minHeight: 52 }, { backgroundColor: quiet || off ? (pressed ? c.up2 : c.up) : pressed ? c.actPress : c.act }, style, give]}>
      {busy ? <ActivityIndicator size="small" color={ink} /> : icon ? <Icon name={icon} size={22} color={ink} /> : null}
      <T v={quiet ? 'strong' : 'button'} color={ink} style={{ flexShrink: 1, textAlign: 'center' }} maxFontSizeMultiplier={1.4}>{label}</T>
    </Giving>
  );
}

export function Switch({ on, onChange, label, disabled }: { on: boolean; onChange: (on: boolean) => void; label: string; disabled?: boolean }) {
  const c = useC();
  const at = useDerivedValue(() => withTiming(on ? 1 : 0, { duration: 180, easing: GLIDE }));
  const knob = useAnimatedStyle(() => ({ transform: [{ translateX: at.get() * 20 }], backgroundColor: interpolateColor(at.get(), [0, 1], [c.rule, c.on]) }));
  const body = useAnimatedStyle(() => ({ backgroundColor: interpolateColor(at.get(), [0, 1], [c.low, c.act]), borderColor: interpolateColor(at.get(), [0, 1], [c.rule, c.act]) }));
  return (
    <Pressable accessibilityRole="switch" accessibilityLabel={label} accessibilityState={{ checked: on, disabled }} disabled={disabled} hitSlop={{ top: 12, bottom: 12, left: 12, right: 10 }}
      onPress={() => { tick(); onChange(!on); }}
      style={disabled && { opacity: 0.4 }}>
      <Animated.View style={[s.switch, body]}><Animated.View style={[s.knob, knob]} /></Animated.View>
    </Pressable>
  );
}

const HOT = [[0, '#fff8e2'], [0.3, '#f8e8b0'], [0.58, '#f2c86f'], [0.79, '#e29c5b'], [0.91, '#b3637a'], [0.975, '#6667bb'], [1, '#4b8fc6']] as const;
/** The one thing each page is for: a bar of heated steel. It goes white-hot under a finger, and sparks when struck. */
export function Strike({ label, icon, onPress, busy, disabled, style }: { label: string; icon?: IconName; onPress: () => void; busy?: boolean; disabled?: boolean; style?: StyleProp<ViewStyle> }) {
  const c = useC(), id = useName(), off = !!(disabled || busy), ink = off ? c.mute : '#1d1206';
  const [w, setW] = useState(0), [hit, setHit] = useState({ n: 0, x: 0, y: 0 }), press = useSharedValue(0);
  const give = useAnimatedStyle(() => ({ transform: [{ scale: 1 - press.get() * 0.025 }] })), heat = useAnimatedStyle(() => ({ transform: [{ translateX: w * 0.6 * (press.get() - 1) }] }));
  const to = (n: 0 | 1) => press.set(withTiming(n, { duration: n ? 110 : 420, easing: GLIDE, reduceMotion: ReduceMotion.System }));
  return (
    <View style={style}>
      <Giving onPress={(e) => { const { locationX: x, locationY: y } = e.nativeEvent; setHit((h) => ({ n: h.n + 1, x: Number.isFinite(x) ? x : w / 2, y: Number.isFinite(y) ? y : 30 })); tick(); onPress(); }} onPressIn={() => to(1)} onPressOut={() => to(0)} disabled={off} onLayout={(e) => setW(e.nativeEvent.layout.width)}
        accessibilityRole="button" accessibilityLabel={label} accessibilityState={{ disabled: off, busy: !!busy }} style={[s.button, { minHeight: 60, borderRadius: 16, overflow: 'hidden', backgroundColor: off ? c.up : '#f2c86f' }, give]}>
        {off || !w ? null : (
          <Animated.View pointerEvents="none" style={[{ position: 'absolute', left: 0, top: 0, bottom: 0, width: w * 1.6 }, heat]}>
            <Svg width="100%" height="100%"><Defs><LinearGradient id={id} x1="0" x2="1" y1="0" y2="0">{HOT.map(([o, col]) => <Stop key={o} offset={o} stopColor={col} />)}</LinearGradient></Defs><Rect width="100%" height="100%" fill={`url(#${id})`} /></Svg>
          </Animated.View>
        )}
        {off ? null : <View pointerEvents="none" style={[StyleSheet.absoluteFill, { borderRadius: 16, boxShadow: 'inset 0 1.5px 0 #ffffff99, inset 0 -2px 0 #0000002e' }]} />}
        {busy ? <ActivityIndicator size="small" color={ink} /> : icon ? <Icon name={icon} size={22} color={ink} /> : null}
        <T v="button" color={ink} style={{ flexShrink: 1, textAlign: 'center' }} maxFontSizeMultiplier={1.4}>{label}</T>
      </Giving>
      <Sparks strike={hit.n} at={hit} />
    </View>
  );
}

/** A page's own parts, as large words with a line of heated steel under the one that's on. */
export function Words<V extends string>({ items, value, onChange, small, style }: { items: { value: V; label: string }[]; value: V; onChange: (v: V) => void; /** For long names. */ small?: boolean; style?: StyleProp<ViewStyle> }) {
  const c = useC(), [at, setAt] = useState<Record<string, { x: number; width: number }>>({}), on = at[value];
  const x = useSharedValue(-1), w = useSharedValue(0);
  // The words keep to one line and are never cut short: on a narrow phone, or with larger text, they give way a little instead.
  const { width: wide, fontScale } = useWindowDimensions(), gap = small ? 18 : 24, most = small ? 1.05 : 1.2;
  const fits = (wide - GUTTER * 2 - gap * (items.length - 1)) / (items.reduce((n, i) => n + i.label.length, 0) * 0.69 * Math.min(Math.max(fontScale, 1), most)), type = Math.max(13, Math.min(small ? 18 : 23, Math.floor(fits * 2) / 2));
  useEffect(() => {
    if (!on) return;
    const first = x.get() < 0, go = { duration: 260, easing: GLIDE, reduceMotion: ReduceMotion.System };
    x.set(first ? on.x : withTiming(on.x, go)); w.set(first ? on.width : withTiming(on.width, go));
  }, [on, x, w]);
  const line = useAnimatedStyle(() => ({ width: w.get(), transform: [{ translateX: Math.max(0, x.get()) }] }));
  return (
    <View accessibilityRole="tablist" style={[{ flexDirection: 'row', marginHorizontal: GUTTER, gap }, style]}>
      {items.map((i) => (
        <Pressable key={i.value} accessibilityRole="tab" accessibilityLabel={i.label} accessibilityState={{ selected: i.value === value }} onLayout={(e) => { const { x: left, width } = e.nativeEvent.layout; setAt((a) => ({ ...a, [i.value]: { x: left, width } })); }}
          onPress={() => { if (i.value !== value) { tick(); onChange(i.value); } }} style={({ pressed }) => [{ minHeight: 50, justifyContent: 'center', flexShrink: 1 }, pressed && { opacity: 0.6 }]}>
          <T v="word" color={i.value === value ? c.ink : c.mute} numberOfLines={1} maxFontSizeMultiplier={most} style={{ fontSize: type }}>{i.label}</T>
        </Pressable>
      ))}
      <Animated.View pointerEvents="none" style={[{ position: 'absolute', left: 0, bottom: 3, height: 3, borderRadius: 2, overflow: 'hidden' }, line]}><Temper /></Animated.View>
    </View>
  );
}

/** One thing that adds to a picture: its name, what it is set to and its switch. Two stand side by side. */
export function Tile({ title, sub, on, onChange, onPress }: { title: string; sub?: string | null; on?: boolean; onChange?: (on: boolean) => void; onPress: () => void }) {
  const c = useC();
  return (
    <View style={[s.tile, { backgroundColor: on ? c.up2 : c.up }]}>
      {on ? <View style={{ position: 'absolute', left: 0, right: 0, top: 0, height: 3 }}><Temper /></View> : null}
      <Press onPress={onPress} accessibilityLabel={sub ? `${title}. ${sub}` : title} style={{ flex: 1, paddingTop: 15, paddingBottom: 12, paddingHorizontal: 14, gap: 4 }}>
        <T v="strong" numberOfLines={2} style={{ paddingRight: onChange ? 54 : 22, minHeight: 28 }}>{title}</T>
        {sub && sub !== 'Off' ? <T v="small" numberOfLines={2}>{sub}</T> : null}
      </Press>
      <View pointerEvents="box-none" style={{ position: 'absolute', right: 12, top: 13 }}>{onChange ? <Switch on={!!on} onChange={onChange} label={title} /> : <View pointerEvents="none" style={{ paddingTop: 4 }}><Icon name="caret-right" size={18} color={c.mute} /></View>}</View>
    </View>
  );
}
export const Tiles = ({ children }: { children: ReactNode }) => <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10, marginHorizontal: GUTTER, marginTop: 16 }}>{children}</View>;

/** Two to four choices side by side, one always on. */
export function Seg<V extends string | number>({ items, value, onChange, style }: { items: { value: V; label: string }[]; value: V; onChange: (v: V) => void; style?: StyleProp<ViewStyle> }) {
  const c = useC();
  // The mark slides to the one you choose. Until the row's width is known, the chosen one is marked by itself.
  const [w, setW] = useState(0), k = items.findIndex((i) => i.value === value), each = (w - 8) / items.length;
  const at = useSharedValue(k);
  useEffect(() => { at.set(withTiming(k, { duration: 220, easing: GLIDE, reduceMotion: ReduceMotion.System })); }, [k, at]);
  const mark = useAnimatedStyle(() => ({ transform: [{ translateX: at.get() * each }] }));
  const slides = w > 0 && k >= 0;
  return (
    <View accessibilityRole="tablist" onLayout={(e) => setW(e.nativeEvent.layout.width)} style={[s.seg, { backgroundColor: c.low }, style]}>
      {slides ? <Animated.View pointerEvents="none" style={[{ position: 'absolute', left: 4, top: 4, bottom: 4, width: each, borderRadius: 9, backgroundColor: c.up2 }, mark]} /> : null}
      {items.map((i) => {
        const on = i.value === value;
        return (
          <Pressable key={i.value} accessibilityRole="tab" accessibilityLabel={i.label} accessibilityState={{ selected: on }} hitSlop={{ top: 4, bottom: 4 }}
            onPress={() => { if (!on) { tick(); onChange(i.value); } }} style={({ pressed }) => [s.segItem, on && !slides && { backgroundColor: c.up2 }, pressed && !on && { opacity: 0.6 }]}>
            <T v="label" color={on ? c.ink : c.mute} numberOfLines={1} maxFontSizeMultiplier={1.25} style={on && { fontFamily: 'Archivo-Semi' }}>{i.label}</T>
          </Pressable>
        );
      })}
    </View>
  );
}

export function Chip({ label, on, onPress, role = 'radio' }: { label: string; on: boolean; onPress: () => void; role?: 'radio' | 'checkbox' | 'button' }) {
  const c = useC();
  return (
    <Pressable onPress={() => { tick(); onPress(); }} accessibilityRole={role} accessibilityLabel={label} accessibilityState={role === 'radio' ? { selected: on } : { checked: on }} hitSlop={{ top: 4, bottom: 4 }}
      style={({ pressed }) => [s.chip, { backgroundColor: on ? c.act : c.up }, pressed && { opacity: 0.7 }]}>
      <T v="label" color={on ? c.on : c.ink} style={on && { fontFamily: 'Archivo-Semi' }}>{label}</T>
    </Pressable>
  );
}

/** A page opened over a tab: its name, a way back, and room for a switch or an action. */
export function Top({ title, right, close, onBack }: { title: string; right?: ReactNode; close?: boolean; onBack?: () => void }) {
  const router = useRouter();
  const insets = useSafeAreaInsets();
  return (
    <View style={[s.top, { paddingTop: insets.top + 4 }]}>
      <IconButton icon={close ? 'x' : 'arrow-left'} label={close ? 'Close' : 'Back'} onPress={onBack ?? (() => (router.canGoBack() ? router.back() : router.replace('/')))} />
      <T v="head" numberOfLines={1} accessibilityRole="header" style={{ flex: 1, paddingLeft: 6 }}>{title}</T>
      {right}
    </View>
  );
}

export function Page({ children, style, lit }: { children: ReactNode; style?: StyleProp<ViewStyle>; /** What lights it: the picture on Make, unless it says another. */ lit?: Lit }) {
  const c = useC();
  return <View style={[{ flex: 1, backgroundColor: c.bg }, style]}><Glow at={lit} />{children}</View>;
}

export function Scroll({ children, contentContainerStyle, foot, ref, ...rest }: ScrollViewProps & { foot?: number; ref?: Ref<ComponentRef<typeof ScrollView>> }) {
  const insets = useSafeAreaInsets();
  return (
    <ScrollView ref={ref} keyboardShouldPersistTaps="handled" showsVerticalScrollIndicator={false} style={{ flex: 1 }} {...rest} contentContainerStyle={[{ paddingBottom: foot ?? insets.bottom + 28 }, contentContainerStyle]}>
      {children}
    </ScrollView>
  );
}

/** The way back up a long list. Give `list` to the list, and put `button` after it, inside the same box. It shows once you're a screen down. */
export function useToTop<Item>(bottom = 16) {
  const c = useC();
  const ref = useRef<FlatList<Item>>(null), [far, setFar] = useState(false);
  const onScroll = useCallback((e: NativeSyntheticEvent<NativeScrollEvent>) => {
    const { contentOffset, layoutMeasurement } = e.nativeEvent;
    setFar(contentOffset.y > layoutMeasurement.height);
  }, []);
  const up = useCallback((animated = true) => {
    ref.current?.scrollToOffset({ offset: 0, animated });
    if (!animated) setFar(false);
  }, []);
  const button = far ? (
    <Animated.View entering={FadeIn.duration(120)} exiting={FadeOut.duration(120)} style={{ position: 'absolute', right: GUTTER, bottom }}>
      <Press onPress={() => up()} accessibilityLabel="Back to the top" dim={0.75} style={[s.totop, { backgroundColor: c.plate, borderColor: c.rule }]}><Icon name="caret-up" size={24} /></Press>
    </Animated.View>
  ) : null;
  return { list: { ref, onScroll, scrollEventThrottle: 100 }, up, button };
}

/** One line of a list: a name, what it is set to, and an arrow, a switch or nothing. */
export function Row({ title, sub, onPress, right, first, inset = GUTTER, danger, icon, tint }: {
  title: string; sub?: string | null; onPress?: () => void; right?: ReactNode; first?: boolean; inset?: number; danger?: boolean; icon?: IconName; tint?: boolean;
}) {
  const c = useC();
  const words = (
    <View style={{ flex: 1, minWidth: 0, paddingVertical: 10 }}>
      <T v="strong" color={danger ? c.bad : c.ink}>{title}</T>
      {sub ? <T v="small" numberOfLines={2} color={tint ? c.act : c.mute}>{sub}</T> : null}
    </View>
  );
  const line = [s.row, { marginHorizontal: inset }, !first && { borderTopWidth: 1, borderTopColor: c.line }];
  if (!onPress) return <View style={line}>{words}{right}</View>;
  return (
    <View style={line}>
      <Press onPress={onPress} accessibilityLabel={sub ? `${title}. ${sub}` : title} style={s.rowPress}>
        {icon ? <Icon name={icon} color={danger ? c.bad : c.mute} /> : null}
        {words}
        {right === undefined && !danger ? <Icon name="caret-right" size={20} color={c.mute} /> : null}
      </Press>
      {right}
    </View>
  );
}

export function SwitchRow({ title, sub, on, onChange, first, onPress }: { title: string; sub?: string | null; on: boolean; onChange: (on: boolean) => void; first?: boolean; onPress?: () => void }) {
  return <Row title={title} sub={sub} first={first} onPress={onPress} right={<Switch on={on} onChange={onChange} label={title} />} />;
}

export function Head({ children, first }: { children: string; first?: boolean }) {
  const c = useC();
  return (
    <View style={[{ marginHorizontal: GUTTER, paddingTop: 18, paddingBottom: 8 }, !first && { borderTopWidth: 1, borderTopColor: c.line }]}>
      <T v="label" color={c.mute} accessibilityRole="header">{children}</T>
    </View>
  );
}

/** A box that opens a list. */
export function Pick({ value, quiet, onPress, icon = 'caret-down', label, lit }: { value: string; quiet?: boolean; onPress: () => void; icon?: IconName; label: string; lit?: boolean }) {
  const c = useC();
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={`${label}: ${value}`} style={({ pressed }) => [s.pick, { backgroundColor: pressed ? c.up2 : c.up }]}>
      <T v={lit ? 'strong' : 'body'} color={lit ? c.act : quiet ? c.mute : c.ink} numberOfLines={1} style={{ flex: 1 }}>{value}</T>
      <Icon name={icon} size={18} color={lit ? c.act : c.mute} filled={lit} />
    </Pressable>
  );
}

export function Input({ style, box, ref, ...rest }: TextInputProps & { box?: StyleProp<ViewStyle>; ref?: Ref<ComponentRef<typeof TextInput>> }) {
  const c = useC();
  return (
    <View style={[s.pick, { backgroundColor: c.up }, rest.multiline && { alignItems: 'flex-start' }, box]}>
      <TextInput ref={ref} placeholderTextColor={c.mute} selectionColor={c.sel} cursorColor={c.act} selectionHandleColor={c.act} {...rest}
        style={[TYPE.body, { flex: 1, color: c.ink, padding: 0, paddingVertical: 12, minHeight: 48, lineHeight: rest.multiline ? 24 : undefined }, rest.multiline && { textAlignVertical: 'top' }, style]} />
    </View>
  );
}

export function Search({ value, onChange, placeholder, right, autoFocus, onSubmit }: { value: string; onChange: (t: string) => void; placeholder: string; right?: ReactNode; autoFocus?: boolean; onSubmit?: () => void }) {
  const c = useC();
  return (
    <View style={[s.pick, { backgroundColor: c.up, marginHorizontal: GUTTER, paddingRight: right || value ? 4 : 14 }]}>
      <Icon name="magnifying-glass" size={20} color={c.mute} />
      <TextInput value={value} onChangeText={onChange} placeholder={placeholder} accessibilityLabel={placeholder} placeholderTextColor={c.mute} selectionColor={c.sel} cursorColor={c.act} selectionHandleColor={c.act} autoFocus={autoFocus}
        autoCapitalize="none" autoCorrect={false} returnKeyType="search" onSubmitEditing={onSubmit} style={[TYPE.body, { flex: 1, color: c.ink, paddingVertical: 0, minHeight: 48, marginLeft: 10, lineHeight: undefined }]} />
      {value ? <IconButton icon="x" size={18} label="Clear the search" color={c.mute} onPress={() => { onChange(''); }} /> : null}
      {right}
    </View>
  );
}

/** What a screen says when there is nothing in it yet, or something is in the way, and what to do about it. */
export function Empty({ title, text, action, onAction, busy }: { title: string; text?: string; action?: string; onAction?: () => void; busy?: boolean }) {
  const c = useC();
  return (
    <View style={s.empty}>
      <T v="head" style={{ textAlign: 'center' }} accessibilityRole="header">{title}</T>
      {text ? <T v="body" color={c.mute} style={{ textAlign: 'center' }}>{text}</T> : null}
      {action && onAction ? <Button quiet label={action} onPress={onAction} busy={busy} style={{ marginTop: 12, paddingHorizontal: 26 }} /> : null}
    </View>
  );
}

/** Where the page in front keeps its buttons, so a message can sit above them and never on them. */
export const foot = store({ height: 0 });
export function Foot({ children, tabs, plain }: { children: ReactNode; tabs?: boolean; /** No line above it. */ plain?: boolean }) {
  const c = useC();
  const insets = useSafeAreaInsets();
  const at = useRef<ComponentRef<typeof View>>(null);
  const front = useRef(false);
  const measure = useCallback(() => at.current?.measureInWindow((_x, y) => { if (front.current) foot.set({ height: Math.max(0, Dimensions.get('window').height - y) }); }), []);
  useFocusEffect(useCallback(() => {
    front.current = true;
    measure();
    return () => {
      front.current = false;
      foot.set({ height: 0 });
    };
  }, [measure]));
  return <View ref={at} onLayout={measure} style={{ paddingHorizontal: GUTTER, paddingTop: 10, paddingBottom: tabs ? 10 : insets.bottom + 12, backgroundColor: c.bg, borderTopWidth: plain ? 0 : 1, borderTopColor: c.line }}>{children}</View>;
}

export const Wait = ({ text }: { text?: string }) => {
  const c = useC();
  return <View style={{ flex: 1, minHeight: 160, alignItems: 'center', justifyContent: 'center' }}><ActivityIndicator color={c.act} size="large" />{text ? <T v="text" color={c.mute} style={{ textAlign: 'center', marginTop: 18, marginHorizontal: GUTTER * 2 }}>{text}</T> : null}</View>;
};

const s = StyleSheet.create({
  icon: { width: 46, height: 46, alignItems: 'center', justifyContent: 'center' },
  button: { minHeight: 56, borderRadius: 12, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 10, paddingHorizontal: 14, paddingVertical: 8 },
  switch: { width: 48, height: 28, borderRadius: 14, borderWidth: 1.5, justifyContent: 'center', paddingLeft: 3 },
  knob: { width: 18, height: 18, borderRadius: 9 },
  seg: { flexDirection: 'row', borderRadius: 12, padding: 4, marginHorizontal: GUTTER },
  segItem: { flex: 1, minHeight: 40, borderRadius: 9, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 4 },
  chip: { minHeight: 42, borderRadius: 10, paddingHorizontal: 15, alignItems: 'center', justifyContent: 'center' },
  tile: { flexGrow: 1, flexBasis: '46%', minHeight: 58, borderRadius: 14, overflow: 'hidden' },
  top: { flexDirection: 'row', alignItems: 'center', minHeight: 56, paddingHorizontal: 8, paddingBottom: 4, gap: 2 },
  row: { flexDirection: 'row', alignItems: 'center', minHeight: 62, gap: 14 },
  rowPress: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: 14, minHeight: 62 },
  pick: { minHeight: 50, borderRadius: 10, flexDirection: 'row', alignItems: 'center', paddingLeft: 14, paddingRight: 12, gap: 6 },
  totop: { width: 52, height: 52, borderRadius: 14, borderWidth: 1, alignItems: 'center', justifyContent: 'center', elevation: 4 },
  empty: { paddingHorizontal: 36, paddingVertical: 48, alignItems: 'center', gap: 8 },
});
