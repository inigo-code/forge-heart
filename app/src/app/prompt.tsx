import { router, useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { BackHandler, Keyboard, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { choose } from '@/lib/choose';
import { tick } from '@/lib/feel';
import { useCount, useHints } from '@/lib/hints';
import type { Hint } from '@/lib/hints';
import { useShelf } from '@/lib/library';
import { coreValue, setCore } from '@/lib/make';
import { complete, editedTo, join, pieces, setLora, weigh, weightAt } from '@/lib/prompt';
import type { Tab } from '@/lib/types';
import { chooseStyles } from '@/ui/make/prompt';
import { IconButton, Page, T, Top } from '@/ui/parts';
import { confirm, tell } from '@/ui/say';
import { GUTTER, TYPE, useC } from '@/ui/theme';

// The preview in a browser can't colour part of a text box.
const WEB = Platform.OS === 'web';
const TITLES: Record<string, string> = { prompt: 'Prompt', negative_prompt: 'Negative prompt' };

/** The keyboard is up, so the bar at the foot no longer needs room for the phone's own. */
function useKeyboard() {
  const [up, setUp] = useState(false);
  useEffect(() => {
    const on = [Keyboard.addListener('keyboardDidShow', () => setUp(true)), Keyboard.addListener('keyboardDidHide', () => setUp(false))];
    return () => on.forEach((x) => x.remove());
  }, []);
  return up;
}

export default function PromptEditor() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const typed = useKeyboard();
  const { tab = 'txt2img', which = 'prompt' } = useLocalSearchParams<{ tab?: Tab; which?: string }>();
  const input = useRef<React.ComponentRef<typeof TextInput>>(null);
  const [first] = useState(() => String(coreValue(tab, which) ?? ''));
  const [text, setText] = useState(first);
  const [sel, setSel] = useState({ start: first.length, end: first.length });
  const [past, setPast] = useState<string[]>([]);
  const [next, setNext] = useState<string[]>([]);
  const typingOn = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const loras = useShelf('loras'), embeddings = useShelf('embeddings'), wildcards = useShelf('wildcards');
  const { hints, span } = useHints(text, sel.start === sel.end ? sel.start : 0, loras, embeddings, wildcards);
  const n = useCount(tab, text, which === 'negative_prompt');

  /** Changes the words. Quick typing is one step for Undo, everything else is a step of its own. */
  const change = (to: string, cursor?: { start: number; end: number }) => {
    if (cursor || !typingOn.current) setPast((p) => [...p.slice(-60), text]);
    // A pause ends the step.
    clearTimeout(typingOn.current);
    typingOn.current = cursor ? undefined : setTimeout(() => (typingOn.current = undefined), 900);
    setNext([]);
    setText(to);
    if (cursor) return moveTo(cursor);
    // The cursor sits after what was typed; the text can arrive before word of the cursor does.
    const at = editedTo(text, to);
    setSel({ start: at, end: at });
  };
  const moveTo = (s: { start: number; end: number }) => {
    setSel(s);
    requestAnimationFrame(() => {
      input.current?.focus();
      if (WEB) (input.current as unknown as HTMLTextAreaElement | null)?.setSelectionRange(s.start, s.end);
      else input.current?.setSelection(s.start, s.end);
    });
  };
  const back = (from: string[], setFrom: (l: string[]) => void, setTo: (f: (l: string[]) => string[]) => void) => {
    const to = from.at(-1);
    if (to === undefined) return;
    setTo((l) => [...l, text]);
    setFrom(from.slice(0, -1));
    setText(to);
    clearTimeout(typingOn.current);
    typingOn.current = undefined;
    moveTo({ start: to.length, end: to.length });
  };
  const done = useCallback(() => {
    // Left as it was, nothing is said: it may have been changed on the PC in the meantime.
    if (text !== first) setCore(tab, { [which]: text });
    router.back();
  }, [tab, which, text, first]);
  const leave = useCallback(() => {
    if (text === first) return router.back();
    confirm({ title: 'Keep what you changed?', yes: 'Keep', no: 'Don’t keep', onYes: done, onNo: () => router.back() });
  }, [text, first, done]);
  useEffect(() => {
    const b = BackHandler.addEventListener('hardwareBackPress', () => (leave(), true));
    return () => b.remove();
  }, [leave]);

  const take = (h: Hint) => {
    tick();
    const r = complete(text, span, h.put);
    change(r.text, { start: r.at, end: r.at });
  };
  const weight = (by: number) => {
    const r = weigh(text, sel, by);
    if (!r) return tell('Put the cursor on a word first.');
    tick();
    change(r.text, { start: r.start, end: r.end });
  };
  const addLora = () =>
    choose({
      title: 'Add a LoRA', noun: 'LoRAs', remember: 'lora', value: null, choices: (loras ?? []).map((l) => [l.name, l.name]),
      onPick: (v) => {
        const l = loras?.find((x) => x.name === v);
        const to = setLora(text, String(v), l?.weight || 0.8, l?.words);
        change(to, { start: to.length, end: to.length });
      },
    });
  const addWildcard = () => {
    if (!wildcards?.length) return tell('There are no wildcards on your PC yet. Make some with Wildcards Manager on the Forge tab.');
    choose({ title: 'Add a wildcard', noun: 'wildcards', value: null, choices: wildcards.map((w) => [w, w]), onPick: (v) => { const to = join(text, `__${v}__`); change(to, { start: to.length, end: to.length }); } });
  };
  return (
    <Page>
      <Top title={TITLES[which] ?? 'Prompt'} close onBack={leave} right={
        <>
          <IconButton icon="arrow-u-up-left" label="Undo" disabled={!past.length} onPress={() => back(past, setPast, setNext)} />
          {next.length ? <IconButton icon="arrow-u-up-right" label="Redo" onPress={() => back(next, setNext, setPast)} /> : null}
          <IconButton icon="check" label="Done" color={c.act} onPress={done} />
        </>
      } />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <TextInput ref={input} value={WEB ? text : undefined} multiline autoFocus onChangeText={(t) => change(t)} onSelectionChange={(e) => setSel(e.nativeEvent.selection)} scrollEnabled autoCorrect={false} autoCapitalize="none" spellCheck={false}
          accessibilityLabel={TITLES[which] ?? 'Prompt'} placeholder={which === 'prompt' ? 'Say what to make' : 'Say what to keep out'} placeholderTextColor={c.mute} selectionColor={c.sel} cursorColor={c.act} selectionHandleColor={c.act}
          style={[TYPE.edit, { flex: 1, color: c.ink, paddingHorizontal: GUTTER, paddingTop: 6, paddingBottom: 12, textAlignVertical: 'top' }]}>
          {/* A LoRA has its own colour and no box behind it: Android paints such a box over the cursor, and over what's selected. */}
          {WEB ? undefined : pieces(text).map((p) => (p.lora ? <T key={p.at} v="edit" color={c.act} style={{ fontFamily: 'Archivo-Semi' }}>{p.text}</T> : <T key={p.at} v="edit">{p.text}</T>))}
        </TextInput>
        {hints.length ? (
          <ScrollView keyboardShouldPersistTaps="always" style={{ flexGrow: 0, maxHeight: 47 * 4.5 }} showsVerticalScrollIndicator={false}>
            {hints.map((h) => <HintRow key={h.show + h.side} h={h} word={text.slice(span.start, span.end)} onPress={() => take(h)} />)}
          </ScrollView>
        ) : null}
        <View style={[s.tools, { borderTopColor: c.line, paddingBottom: 3 + (typed ? 0 : insets.bottom) }]}>
          <IconButton icon="cube" label="Add a LoRA" onPress={addLora} />
          <IconButton icon="swatches" label="Styles" onPress={() => chooseStyles(tab)} />
          <IconButton icon="asterisk" label="Add a wildcard" onPress={addWildcard} />
          <View style={[s.weight, { borderLeftColor: c.line }]}>
            <IconButton icon="minus" label="Matters less" onPress={() => weight(-0.1)} />
            <T v="strong" accessibilityLabel={`Weight ${weightAt(text, sel.start)}`} style={{ minWidth: 30, textAlign: 'center' }}>{weightAt(text, sel.start)}</T>
            <IconButton icon="plus" label="Matters more" onPress={() => weight(0.1)} />
          </View>
          {n ? <T v="small" numberOfLines={1} color={n.count > n.of ? c.bad : c.mute} adjustsFontSizeToFit minimumFontScale={0.8} style={{ flex: 1, minWidth: 0, textAlign: 'right', paddingLeft: 4, paddingRight: 8 }}>{`${n.count} of ${n.of}`}</T> : null}
        </View>
      </KeyboardAvoidingView>
    </Page>
  );
}

function HintRow({ h, word, onPress }: { h: Hint; word: string; onPress: () => void }) {
  const c = useC();
  const at = h.show.toLowerCase().indexOf(word.trim().toLowerCase().replace(/ /g, '_')), end = at + word.trim().length;
  return (
    <Pressable onPress={onPress} accessibilityRole="button" accessibilityLabel={`${h.show}, ${h.side}`} style={({ pressed }) => [s.hint, { borderTopColor: c.line, backgroundColor: pressed ? c.up : c.bg }]}>
      <T v="body" numberOfLines={1} style={{ flex: 1 }}>
        {at < 0 || !word.trim() ? h.show : <>{h.show.slice(0, at)}<T v="body" color={c.act} style={{ fontFamily: 'Archivo-Semi' }}>{h.show.slice(at, end)}</T>{h.show.slice(end)}</>}
      </T>
      <T v="small">{h.side}</T>
    </Pressable>
  );
}
const s = StyleSheet.create({
  hint: { flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 47, paddingHorizontal: GUTTER, borderTopWidth: 1 },
  tools: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: 6, paddingTop: 3, borderTopWidth: 1 },
  weight: { flexDirection: 'row', alignItems: 'center', borderLeftWidth: 1, marginLeft: 2, paddingLeft: 2 },
});
