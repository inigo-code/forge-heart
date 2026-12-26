import { Image } from 'expo-image';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { View, useWindowDimensions } from 'react-native';

import { library } from '@/lib/library';
import type { Kind } from '@/lib/library';
import { make, setCore, useCore } from '@/lib/make';
import { ask, check, link, previewOf } from '@/lib/pc';
import { dropLora, join, loras, setLora } from '@/lib/prompt';
import { dayName, plain, size } from '@/lib/words';
import { Numbered } from '@/ui/fields';
import { Button, Chip, Empty, Foot, Page, Scroll, T, Top } from '@/ui/parts';
import { tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

/** One model: what it's for, its trigger words, and its weight in the prompt. */
export default function ModelCard() {
  const c = useC();
  const { width, height } = useWindowDimensions();
  const { kind = 'loras', name } = useLocalSearchParams<{ kind: Kind; name: string }>();
  const k = library.useValue((l) => l[kind]?.find((x) => x.name === name)), now = link.useValue((l) => l.status?.checkpoint);
  const page = make.useValue((m) => m.page), tab = page === 'image' ? 'img2img' : 'txt2img';
  const [unseen, setUnseen] = useState(false); // its picture couldn't be drawn, so it leaves no gap
  const { value, set } = useCore(tab, 'prompt'), negative = useCore(tab, 'negative_prompt');
  if (!k) return <Page><Top title="" /><Empty title="That isn’t on your PC any more" action="Back" onAction={() => router.back()} /></Page>;
  const prompt = String(value ?? ''), here = kind === 'loras' ? loras(prompt).find((l) => l.name.toLowerCase() === k.name.toLowerCase()) : undefined;
  const words = (k.words ?? '').split(',').map((w) => w.trim()).filter(Boolean), has = prompt.split(',').map((w) => w.trim().toLowerCase());
  const inUse = kind === 'checkpoints' && !!now && plain(now) === plain(k.name);
  const facts: [string, string | null | undefined][] = [['Made for', k.base], ['Usual weight', k.weight ? String(k.weight) : null], ['Goes in the negative', k.negative], ['Your notes', k.notes], ['About', k.about], ['Folder', k.folder], ['Size', k.size ? size(k.size) : null], ['Added', k.added ? dayName(k.added) : null]];
  return (
    <Page>
      <Top title={plain(k.name)} />
      <Scroll foot={20}>
        {k.preview && !unseen ? <Image source={previewOf(kind, k.name, 960)} onError={() => setUnseen(true)} style={{ width, height: Math.min(width * 1.2, height * 0.42) }} contentFit="contain" /> : null}
        {here ? <Numbered first label="Weight" value={here.weight} min={Math.min(0, here.weight)} max={Math.max(2, here.weight)} step={0.05} onChange={(w) => set(setLora(prompt, k.name, w))} /> : null}
        {words.length ? (
          <View style={{ marginHorizontal: GUTTER, paddingTop: 14, paddingBottom: 16 }}>
            <T v="label" style={{ marginBottom: 9 }}>Trigger words</T>
            <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>
              {words.map((w, n) => { const on = has.includes(w.toLowerCase()); return <Chip key={w + n} role="checkbox" label={w} on={on} onPress={() => set(on ? prompt.split(',').map((x) => x.trim()).filter((x) => x.toLowerCase() !== w.toLowerCase()).join(', ') : join(prompt, w))} />; })}
            </View>
          </View>
        ) : null}
        {facts.map(([a, b]) => b ? (
          <View key={a} accessible style={{ marginHorizontal: GUTTER, paddingVertical: 12, borderTopWidth: 1, borderTopColor: c.line, flexDirection: 'row', gap: 16 }}><T v="text" color={c.mute} style={{ width: '34%' }}>{a}</T><T v="text" selectable style={{ flex: 1 }}>{b}</T></View>
        ) : null)}
      </Scroll>
      <Foot>
        {kind === 'loras' ? (
          here ? <Button quiet danger label="Take out of the prompt" onPress={() => { set(dropLora(prompt, k.name, k.words)); tell(`${plain(k.name)} is out of your prompt`, 'Undo', () => setCore(tab, { prompt })); }} />
            : <Button label="Add to the prompt" icon="plus" onPress={() => set(setLora(prompt, k.name, k.weight || 0.8, k.words))} />
        ) : kind === 'embeddings' ? (
          <View style={{ flexDirection: 'row', gap: 12 }}>
            <Button quiet label="To the prompt" onPress={() => { set(join(prompt, k.name)); tell('Added to your prompt'); }} style={{ flex: 1 }} />
            <Button quiet label="To the negative" onPress={() => { negative.set(join(String(negative.value ?? ''), k.name)); tell('Added to your negative prompt'); }} style={{ flex: 1 }} />
          </View>
        ) : <Button label={inUse ? 'In use' : 'Use this checkpoint'} disabled={inUse} onPress={() => void ask('/fh/settings', { json: { sd_model_checkpoint: k.title ?? k.name }, timeout: 120000 }).then(check).then(() => tell(`${plain(k.name)} is chosen`)).catch(tellProblem)} />}
      </Foot>
    </Page>
  );
}
