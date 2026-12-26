import { useEffect, useState } from 'react';
import { FlatList, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { goMake } from '@/lib/goMake';
import { make, setCore, undoable } from '@/lib/make';
import { forgetPrompts, readRecent, recent } from '@/lib/recent';
import type { Said } from '@/lib/recent';
import { ago, say } from '@/lib/words';
import { Prompt } from '@/ui/make/prompt';
import { Empty, IconButton, Page, Press, Search, T, Top, Wait } from '@/ui/parts';
import { confirm, tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

/** The prompts used last, on this phone and at the PC. */
export default function Recent() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const { list, problem } = recent.useValue((r) => r);
  const [q, setQ] = useState('');
  useEffect(() => void readRecent(), []);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = (list ?? []).filter((p) => { const t = `${p.prompt} ${p.negative}`.toLowerCase(); return words.every((w) => t.includes(w)); });
  const use = (p: Said) => {
    const page = make.get().page === 'image' ? 'image' : 'text', tab = page === 'image' ? 'img2img' : 'txt2img', back = undoable(tab);
    setCore(tab, { prompt: p.prompt, negative_prompt: p.negative });
    goMake(page);
    tell('That prompt is on Make', 'Undo', back);
  };
  const clear = () => confirm({ title: 'Clear these prompts?', text: 'Only this list is cleared. Your pictures keep theirs.', yes: 'Clear', danger: true, onYes: () => void forgetPrompts('all').catch(tellProblem) });
  return (
    <Page>
      <Top title="Recent prompts" right={list?.length ? <Press onPress={clear} style={{ minHeight: 48, justifyContent: 'center', paddingHorizontal: 12 }}><T v="strong">Clear</T></Press> : undefined} />
      {(list?.length ?? 0) > 6 ? <View style={{ paddingBottom: 8 }}><Search value={q} onChange={setQ} placeholder="Search these prompts" /></View> : null}
      {!list ? (problem ? <Empty title="The list didn’t load" text={say(problem)} action="Try again" onAction={() => void readRecent()} /> : <Wait />) : (
        <FlatList data={shown} keyExtractor={(p) => p.id} keyboardShouldPersistTaps="handled" keyboardDismissMode="on-drag" showsVerticalScrollIndicator={false} contentContainerStyle={{ paddingBottom: insets.bottom + 24, flexGrow: 1 }}
          ListEmptyComponent={words.length ? <Empty title="No prompts with those words" text="Try fewer letters, or another word." /> : <Empty title="No prompts yet" text="Each prompt you make a picture with is kept here, so you can use it again." />}
          renderItem={({ item: p, index }) => (
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginLeft: GUTTER, marginRight: GUTTER - 10, borderTopWidth: index ? 1 : 0, borderTopColor: c.line }}>
              <Press onPress={() => use(p)} accessibilityHint="Puts it on Make" style={{ flex: 1, gap: 4, paddingVertical: 14 }}>
                <Prompt text={p.prompt} lines={4} empty="No prompt" />
                {p.negative ? <T v="small" numberOfLines={1}>{`Negative: ${p.negative.replace(/\s+/g, ' ')}`}</T> : null}
                <T v="small">{ago(p.at)}</T>
              </Press>
              <IconButton icon="x" size={20} color={c.mute} label="Take out of this list" onPress={() => void forgetPrompts(p.id).catch(tellProblem)} />
            </View>
          )} />
      )}
    </Page>
  );
}
