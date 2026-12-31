import { useEffect, useState } from 'react';
import { Modal, Pressable, StyleSheet, View } from 'react-native';
import Animated, { Easing, FadeInDown, FadeOut, ReduceMotion, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { store } from '@/lib/store';
import { say } from '@/lib/words';

import { Button, Press, T, foot } from './parts';
import { GUTTER, useC } from './theme';

type Note = { text: string; action?: string; onAction?: () => void; id: number };
const notes = store<{ now: Note | null }>({ now: null });
let n = 0;
/** One line at the foot of the screen, gone by itself. */
export const tell = (text: string, action?: string, onAction?: () => void) => notes.set({ now: { text, action, onAction, id: ++n } });
export const tellProblem = (e: unknown) => tell(say(e));

export function Notes() {
  const c = useC();
  const now = notes.useValue((s) => s.now);
  const insets = useSafeAreaInsets();
  const over = foot.useValue((f) => f.height);
  useEffect(() => {
    if (!now) return;
    const t = setTimeout(() => notes.set({ now: null }), now.action ? 7000 : Math.max(3200, now.text.length * 70));
    return () => clearTimeout(t);
  }, [now]);
  if (!now) return null;
  return (
    <Animated.View key={now.id} entering={FadeInDown.duration(180).reduceMotion(ReduceMotion.System)} exiting={FadeOut.duration(120)} accessibilityLiveRegion="polite"
      style={[s.note, { bottom: over ? over + 12 : insets.bottom + 92, backgroundColor: c.ink }]}>
      <T v="label" color={c.bg} style={{ flex: 1, paddingVertical: 13 }}>{now.text}</T>
      {now.action ? (
        <Press onPress={() => { notes.set({ now: null }); now.onAction?.(); }} style={{ minHeight: 48, justifyContent: 'center', paddingLeft: 16 }}>
          <T v="label" color={c.bg} style={{ fontFamily: 'Archivo-Semi', textDecorationLine: 'underline' }}>{now.action}</T>
        </Press>
      ) : null}
    </Animated.View>
  );
}

type Question = { title: string; text?: string; yes: string; danger?: boolean; onYes: () => void; no?: string; onNo?: () => void };
const questions = store<{ now: Question | null }>({ now: null });
/** Asked before anything is removed or stopped. */
export const confirm = (q: Question) => questions.set({ now: q });

export function Questions() {
  const now = questions.useValue((s) => s.now);
  const close = () => questions.set({ now: null });
  return (
    <Sheet open={!!now} onClose={close}>
      {now ? (
        <>
          <T v="head" accessibilityRole="header">{now.title}</T>
          {now.text ? <T v="body" style={{ marginTop: 6 }}>{now.text}</T> : null}
          <View style={{ flexDirection: 'row', gap: 12, marginTop: 20 }}>
            <Button quiet label={now.no ?? 'Cancel'} onPress={() => { close(); now.onNo?.(); }} style={{ flex: 1 }} />
            <Button quiet={now.danger} danger={now.danger} label={now.yes} onPress={() => { close(); now.onYes(); }} style={{ flex: 1, minHeight: 52 }} />
          </View>
        </>
      ) : null}
    </Sheet>
  );
}

const COME = { duration: 280, easing: Easing.out(Easing.poly(4)), reduceMotion: ReduceMotion.System }, LEAVE = { duration: 190, easing: Easing.out(Easing.quad), reduceMotion: ReduceMotion.System };
/** Comes up from the foot of the screen, and goes back down there with what it said still on it. */
export function Sheet({ open, onClose, children }: { open: boolean; onClose: () => void; children: React.ReactNode }) {
  const c = useC();
  const insets = useSafeAreaInsets();
  const [here, setHere] = useState(open), [kept, setKept] = useState(children);
  if (open && !here) setHere(true);
  if (open && kept !== children) setKept(children);
  // 1 is just under the screen, 0 is up. How far that is, is known once it has been laid out, so it starts then.
  const away = useSharedValue(1), tall = useSharedValue(0);
  useEffect(() => {
    if (open) { if (tall.get()) away.set(withTiming(0, COME)); return; }
    away.set(withTiming(1, LEAVE));
    // By the clock and not by the movement's end, which never comes if the app is put away meanwhile.
    const t = setTimeout(() => { setHere(false); tall.set(0); }, LEAVE.duration);
    return () => clearTimeout(t);
  }, [open, away, tall]);
  const measured = (h: number) => { const first = !tall.get(); tall.set(h); if (first && open) away.set(withTiming(0, COME)); };
  const down = useAnimatedStyle(() => ({ opacity: tall.get() ? 1 : 0, transform: [{ translateY: away.get() * tall.get() }] })), veil = useAnimatedStyle(() => ({ opacity: 1 - away.get() }));
  if (!here) return null;
  return (
    <Modal visible transparent animationType="none" onRequestClose={onClose} statusBarTranslucent navigationBarTranslucent>
      <View style={{ flex: 1, justifyContent: 'flex-end' }} pointerEvents={open ? 'auto' : 'none'}>
        <Animated.View style={[StyleSheet.absoluteFill, veil]}><Pressable style={{ flex: 1, backgroundColor: c.veil }} onPress={onClose} accessibilityLabel="Close" /></Animated.View>
        <Animated.View accessibilityViewIsModal onLayout={(e) => measured(e.nativeEvent.layout.height)}
          style={[{ backgroundColor: c.bg, borderTopLeftRadius: 20, borderTopRightRadius: 20, paddingHorizontal: GUTTER, paddingTop: 22, paddingBottom: insets.bottom + 20 }, down]}>
          {open ? children : kept}
        </Animated.View>
      </View>
    </Modal>
  );
}

const s = StyleSheet.create({
  note: { position: 'absolute', left: GUTTER, right: GUTTER, borderRadius: 12, paddingHorizontal: 16, flexDirection: 'row', alignItems: 'center', elevation: 6, shadowColor: '#000', shadowOpacity: 0.3, shadowRadius: 10, shadowOffset: { width: 0, height: 4 } },
});
