import * as Clipboard from 'expo-clipboard';
import { useEffect, useState } from 'react';
import { FlatList, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { go } from '@/lib/go';
import { goMake } from '@/lib/goMake';
import { ask } from '@/lib/pc';
import type { Tab, Value } from '@/lib/types';
import { ago, say } from '@/lib/words';
import { Control } from '@/ui/fields';
import { Button, Chip, Empty, Foot, Page, Press, Row, Scroll, Switch, SwitchRow, T, Top, Wait } from '@/ui/parts';
import { confirm, tell } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

import { Pair, WriteButtons } from './parts';
import { KEEP, SCRIPT, USE, reuse, scenes, takeOver, usePrompter } from './state';
import type { Prompter as P } from './state';
import { LOCKS, NSFW, list, pretty, hasCompany } from './words';

const RULES = ['Story scenes', 'Story genre', 'Place details', 'Polish the shot', 'Body proportions', "Character's own clothes", 'NSFW tone', 'Model'];
const BOX = ['Keep my prompt, add the scene', 'Write the negative box', 'Parts to write', 'Always include', 'Always exclude'];
const ALL_LOCKS = [...LOCKS, ...NSFW].flat();
const to = (tab: Tab, page: string) => () => go({ pathname: '/ext/[name]', params: { name: SCRIPT, tab, page } });

/** The prompt generator, in the groups the desktop has it in. */
export function Prompter({ tab, page }: { tab: Tab; page?: string }) {
  const p = usePrompter(tab);
  if (!p) return <Page><Top title="Inigo Prompt" /><Wait /></Page>;
  if (page === 'Lock a detail') return <Locks tab={tab} p={p} />;
  if (page === 'Scene rules') return <Page><Top title={page} /><Scroll><Fields p={p} labels={RULES.filter((l) => l !== 'NSFW tone' || p.value('Mode') === 'nsfw')} /></Scroll></Page>;
  if (page === 'Your prompt box') return <Page><Top title={page} /><Scroll><Fields p={p} labels={BOX} /></Scroll></Page>;
  if (page === 'Recent scenes') return <Recent tab={tab} />;
  return <Main tab={tab} p={p} />;
}

function Fields({ p, labels }: { p: P; labels: string[] }) {
  return labels.filter((l) => p.fields[l]).map((l, n) => {
    const f = p.fields[l]!;
    return <Control key={l} first={!n} field={{ ...f, hidden: false, choices: f.choices && list(f).map(([name, v]) => [l === 'Model' ? pretty(v) : name, v]) }} value={p.value(l)} onChange={(v: Value) => p.set({ [l]: v })} remember={f.type === 'dropdown' && (f.choices?.length ?? 0) > 12 ? `inigo:${l}` : undefined} />;
  });
}

function Main({ tab, p }: { tab: Tab; p: P }) {
  const c = useC();
  const locked = ALL_LOCKS.filter((l) => p.fields[l] && !p.fields[l].hidden && p.value(l) !== p.fields[l].value).length;
  const scene = scenes.useValue((s) => s[tab]);
  const rules = [p.value('Story scenes') ? 'Story scenes' : null, p.value('Place details') ? 'place details' : null, p.value('Polish the shot') ? 'polish' : null].filter(Boolean).join(', ');
  const box = [p.value('Keep my prompt, add the scene') ? 'Keeps your prompt' : 'Replaces your prompt', p.value('Write the negative box') ? 'writes the negative' : null].filter(Boolean).join(', ');
  return (
    <Page>
      <Top title="Inigo Prompt" right={<View style={{ paddingHorizontal: 12 }}><Switch on={p.on} label="Inigo Prompt" onChange={(v) => p.set({ [USE]: v })} /></View>} />
      <Scroll foot={16}>
        <Pair p={p} labels={['Character', 'Place']} first />
        <Pair p={p} labels={['Second character', 'Also in the scene']} />
        {hasCompany(p.value) ? <Pair p={p} labels={['Together']} /> : null}
        <View style={{ flexDirection: 'row', gap: 12, marginHorizontal: GUTTER, paddingTop: 13, paddingBottom: 15, borderTopWidth: 1, borderTopColor: c.line }}>
          {['Subject', 'Mode'].map((l) => (
            <View key={l} style={{ flex: 1 }}>
              <T v="label" style={{ marginBottom: 9 }}>{l}</T>
              <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{(p.fields[l]?.choices ?? []).map(([, v]) => <Chip key={String(v)} label={pretty(v)} on={p.value(l) === v} onPress={() => p.set({ [l]: v })} />)}</View>
            </View>
          ))}
        </View>
        <Pair p={p} labels={['Clothes', 'Costume role']} />
        <SwitchRow title="Keep this scene" sub={!scene ? 'Write a scene first, then it can be kept' : p.kept ? 'Pictures use the scene already written' : 'Off, every picture gets a new scene'} on={p.kept && !!scene} onChange={(v) => (v && !scene ? tell('Write a scene first.') : p.set({ [KEEP]: v }))} />
        <Row title="Lock a detail" sub={locked ? `${locked} locked, the rest is random` : 'Nothing locked, all of it is random'} onPress={to(tab, 'Lock a detail')} />
        <Row title="Scene rules" sub={rules ? rules.replace(/^./, (x) => x.toUpperCase()) : 'All off'} onPress={to(tab, 'Scene rules')} />
        <Row title="Your prompt box" sub={box} onPress={to(tab, 'Your prompt box')} />
        <Row title="Recent scenes" sub="The last twenty" onPress={to(tab, 'Recent scenes')} />
        {scene ? (
          <>
            <Row title="Put the scene in your prompt" sub="To change its words by hand" onPress={() => { const undo = takeOver(tab); goMake(); tell('The scene is in your prompt, and Inigo Prompt is off', 'Undo', undo); }} />
            <T v="text" color={c.mute} style={{ marginHorizontal: GUTTER, paddingTop: 14, borderTopWidth: 1, borderTopColor: c.line }}>{scene.text}</T>
          </>
        ) : null}
      </Scroll>
      <Foot><WriteButtons tab={tab} loud /></Foot>
    </Page>
  );
}

function Locks({ tab, p }: { tab: Tab; p: P }) {
  const any = ALL_LOCKS.some((l) => p.fields[l] && p.value(l) !== p.fields[l].value);
  const unlock = () => confirm({ title: 'Unlock everything?', text: 'Every detail is picked at random again.', yes: 'Unlock all', onYes: () => p.set(Object.fromEntries(ALL_LOCKS.flatMap((l) => (p.fields[l] ? [[l, p.fields[l].value]] : [])))) });
  return (
    <Page>
      <Top title="Lock a detail" right={any ? <Press onPress={unlock} style={{ minHeight: 48, justifyContent: 'center', paddingHorizontal: 12 }}><T v="strong">Unlock all</T></Press> : null} />
      <Scroll foot={16}>
        {[...LOCKS, ...NSFW].map((row, n) => <Pair key={row[0]} p={p} labels={row} locks first={!n} />)}
      </Scroll>
      <Foot><WriteButtons tab={tab} loud /></Foot>
    </Page>
  );
}

type Old = { ts: number; mode: string; character: string; prompt: string; negative: string };
function Recent({ tab }: { tab: Tab }) {
  const c = useC();
  const insets = useSafeAreaInsets();
  const [got, setGot] = useState<Old[] | null>(null);
  const [problem, setProblem] = useState('');
  const [again, setAgain] = useState(0);
  useEffect(() => {
    let live = true;
    ask<{ scenes: Old[] }>('/fh/addon/inigo/scenes').then((r) => live && (setGot(r.scenes), setProblem(''))).catch((e) => live && setProblem(say(e)));
    return () => void (live = false);
  }, [again]);
  return (
    <Page>
      <Top title="Recent scenes" />
      <FlatList data={got ?? []} keyExtractor={(s, n) => `${s.ts}-${n}`} contentContainerStyle={{ paddingBottom: insets.bottom + 24, flexGrow: 1 }}
        ListEmptyComponent={problem ? <Empty title="The scenes didn’t load" text={problem} action="Try again" onAction={() => setAgain((n) => n + 1)} /> : got ? <Empty title="No scenes yet" text="Every scene it writes is listed here, from this phone or your PC." /> : <Wait />}
        renderItem={({ item: s, index: n }) => (
          <View style={{ marginHorizontal: GUTTER, paddingTop: n ? 14 : 4, paddingBottom: 6, borderTopWidth: n ? 1 : 0, borderTopColor: c.line }}>
            <View style={{ flexDirection: 'row', alignItems: 'baseline', gap: 12 }}>
              <T v="strong" numberOfLines={1} style={{ flex: 1 }}>{!s.character || s.character === '(random)' ? 'Random character' : pretty(s.character, true)}</T>
              <T v="small">{ago(s.ts > 1e11 ? s.ts / 1000 : s.ts)}</T>
            </View>
            <T v="body" color={c.mute} numberOfLines={4} style={{ marginTop: 6 }}>{s.prompt.replace(/_/g, ' ')}</T>
            <View style={{ flexDirection: 'row', marginLeft: -14 }}>
              <Button quiet icon="arrow-counter-clockwise" label="Use again" style={{ backgroundColor: 'transparent', minHeight: 48 }} onPress={() => { reuse(tab, s); goMake(); tell('This scene stays until you let it go'); }} />
              <Button quiet icon="copy" label="Copy" style={{ backgroundColor: 'transparent', minHeight: 48 }} onPress={() => void Clipboard.setStringAsync(s.prompt).then(() => tell('Scene copied'))} />
            </View>
          </View>
        )} />
    </Page>
  );
}
