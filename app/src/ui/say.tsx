import { useEffect } from 'react';
import { Modal, Pressable, StyleSheet, View } from 'react-native';
import Animated, { FadeIn, FadeInDown, FadeOut, ReduceMotion } from 'react-native-reanimated';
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

export function Sheet({ open, onClose, children }: { open: boolean; onClose: () => void; children: React.ReactNode }) {
  const c = useC();
  const insets = useSafeAreaInsets();
  return (
    <Modal visible={open} transparent animationType="none" onRequestClose={onClose} statusBarTranslucent navigationBarTranslucent>
      <Animated.View entering={FadeIn.duration(140)} style={{ flex: 1, justifyContent: 'flex-end' }}>
        <Pressable style={[StyleSheet.absoluteFill, { backgroundColor: c.veil }]} onPress={onClose} accessibilityLabel="Close" />
        <Animated.View entering={FadeInDown.duration(200).reduceMotion(ReduceMotion.System)} accessibilityViewIsModal
          style={{ backgroundColor: c.bg, borderTopLeftRadius: 20, borderTopRightRadius: 20, paddingHorizontal: GUTTER, paddingTop: 22, paddingBottom: insets.bottom + 20 }}>
          {children}
        </Animated.View>
      </Animated.View>
    </Modal>
  );
}

const s = StyleSheet.create({
  note: { position: 'absolute', left: GUTTER, right: GUTTER, borderRadius: 12, paddingHorizontal: 16, flexDirection: 'row', alignItems: 'center', elevation: 6, shadowColor: '#000', shadowOpacity: 0.3, shadowRadius: 10, shadowOffset: { width: 0, height: 4 } },
});
