import * as Clipboard from 'expo-clipboard';
import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';

import { go } from '@/lib/go';
import { ADDONS } from '@/addons/list';
import { choose } from '@/lib/choose';
import { useCount } from '@/lib/hints';
import { added, applyInfo, coreValue, make, schemas, setCore, undoable, useCore } from '@/lib/make';
import { pieces } from '@/lib/prompt';
import type { Tab } from '@/lib/types';
import { num, plain } from '@/lib/words';
import { IconButton, Press, T } from '@/ui/parts';
import { tell } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

import { Used } from './loras';

/** A prompt with its LoRAs as names and weights in place of <lora:…:…>. */
export function Prompt({ text, lines, empty }: { text: string; lines?: number; empty: string }) {
  const c = useC();
  if (!text.trim()) return <T v="body" color={c.mute}>{empty}</T>;
  return (
    <T v="body" numberOfLines={lines}>
      {pieces(text).map((p) => (p.lora ? <T key={p.at} v="body" color={c.act} style={{ fontFamily: 'Archivo-Medium', backgroundColor: c.mark }}>{` ${plain(p.lora.name)} ${num(p.lora.weight)} `}</T> : p.text))}
    </T>
  );
}

export function chooseStyles(tab: Tab) {
  const styles = schemas.get()[tab]?.lists.styles ?? [];
  if (!styles.length) return tell('There are no saved styles on your PC yet. Make one on the desktop page.');
  choose({ title: 'Styles', multi: true, noun: 'styles', choices: styles.map((s) => [s.name, s.name]), value: (coreValue(tab, 'styles') as string[] | null) ?? [], onPick: (v) => setCore(tab, { styles: v }) });
}

export async function pasteSettings(tab: Tab) {
  const text = await Clipboard.getStringAsync().catch(() => '');
  if (!text.trim()) return tell('There’s nothing copied yet. Copy a prompt or a picture’s settings first.');
  const back = undoable(tab);
  applyInfo(text, tab);
  tell('Pasted from the clipboard', 'Undo', back);
}

export function PromptBox({ tab }: { tab: Tab }) {
  const c = useC();
  const { value } = useCore(tab, 'prompt');
  const styles = (make.useValue((m) => m[tab].core.styles) as string[] | undefined) ?? [];
  const text = String(value ?? '');
  const more = added.useValue((a) => a[tab]);
  const n = useCount(tab, [text, more].filter(Boolean).join(', '));
  const open = () => go({ pathname: '/prompt', params: { tab, which: 'prompt' } });
  return (
    <>
      <View style={[s.box, { backgroundColor: c.up }]}>
        <Press onPress={open} dim={0.75} accessibilityLabel={text ? `Prompt: ${text}` : 'Write a prompt'} style={{ paddingHorizontal: 16, paddingTop: 14, minHeight: 88 }}>
          <Prompt text={text} lines={9} empty="Say what to make" />
          {styles.length ? <T v="small" color={c.act} style={{ marginTop: 6 }}>{styles.join(', ')}</T> : null}
        </Press>
        {ADDONS.map((a) => (a.InPrompt ? <a.InPrompt key={a.script} tab={tab} /> : null))}
        <Used tab={tab} />
        <View style={s.tools}>
          <IconButton icon="cube" label="LoRAs" color={c.mute} onPress={() => router.navigate('/models')} />
          <IconButton icon="swatches" label="Styles" color={styles.length ? c.act : c.mute} onPress={() => chooseStyles(tab)} />
          <IconButton icon="clipboard-text" label="Paste a prompt or a picture’s settings" color={c.mute} onPress={() => void pasteSettings(tab)} />
          <IconButton icon="clock" label="Recent prompts" color={c.mute} onPress={() => go('/recent')} />
          {n ? <T v="small" color={n.count > n.of ? c.bad : c.mute} style={{ marginLeft: 'auto', paddingRight: 10 }}>{`${n.count} of ${n.of} tokens`}</T> : null}
        </View>
      </View>
      <Negative tab={tab} />
      {ADDONS.map((a) => <a.OnMake key={a.script} tab={tab} under="prompt" />)}
    </>
  );
}

/** What to keep out, in a box of its own right under the prompt. */
function Negative({ tab }: { tab: Tab }) {
  const c = useC();
  const text = String(useCore(tab, 'negative_prompt').value ?? '');
  return (
    <Press onPress={() => go({ pathname: '/prompt', params: { tab, which: 'negative_prompt' } })} dim={0.75} accessibilityLabel={text.trim() ? `Negative prompt: ${text}` : 'Write a negative prompt'} style={[s.neg, { backgroundColor: c.up }]}>
      <T v="label">Negative</T>
      <Prompt text={text.trim().replace(/\s+/g, ' ')} lines={3} empty="Say what to keep out" />
    </Press>
  );
}

const s = StyleSheet.create({
  box: { marginHorizontal: GUTTER, marginTop: 14, borderRadius: 14 },
  tools: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: 6, paddingBottom: 3 },
  neg: { marginHorizontal: GUTTER, marginTop: 10, borderRadius: 14, paddingHorizontal: 16, paddingTop: 11, paddingBottom: 14, gap: 4, minHeight: 76 },
});
