import { useEffect } from 'react';
import { StyleSheet, View } from 'react-native';

import { go } from '@/lib/go';
import { readInfo } from '@/lib/infotext';
import { jobs } from '@/lib/jobs';
import { added, coreValue } from '@/lib/make';
import type { Tab } from '@/lib/types';
import { Prompt } from '@/ui/make/prompt';
import { Icon, IconButton, Press, Switch, T, Tile } from '@/ui/parts';
import { tell } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

import { WriteButtons, open } from './parts';
import { SCRIPT, USE, keep, sceneIn, scenes, setScene, usePrompter } from './state';
import { pretty } from './words';

const page = (tab: Tab) => () => go({ pathname: '/ext/[name]', params: { name: SCRIPT, tab } });

/** The scene, under your own words. The lock keeps it for the next pictures. */
export function InPrompt({ tab }: { tab: Tab }) {
  const c = useC();
  const p = usePrompter(tab), scene = scenes.useValue((s) => s[tab]);
  const goes = p?.on && p.kept && scene ? scene.text : '';
  useEffect(() => added.set(tab === 'txt2img' ? { txt2img: goes } : { img2img: goes }), [tab, goes]);
  if (!p?.on || !scene) return null;
  return (
    <View style={{ flexDirection: 'row', alignItems: 'flex-start', marginHorizontal: GUTTER, borderTopWidth: 1, borderTopColor: c.line, paddingTop: 4 }}>
      <Press onPress={page(tab)} dim={0.75} accessibilityLabel={`${p.kept ? 'Kept scene' : 'Last scene'}: ${scene.text}`} style={{ flex: 1, paddingVertical: 8, opacity: p.kept ? 1 : 0.72 }}><Prompt text={scene.text} lines={4} empty="" /></Press>
      <View style={{ marginRight: -12 }}><IconButton icon={p.kept ? 'lock' : 'lock-open'} filled={p.kept} size={22} label={p.kept ? 'Let this scene go' : 'Keep this scene'} on={p.kept} color={p.kept ? c.act : c.mute}
        onPress={() => { keep(tab, !p.kept); tell(p.kept ? 'Every picture gets a new scene again' : 'This scene stays until you let it go'); }} /></View>
    </View>
  );
}

export function OnMake({ tab, under }: { tab: Tab; under: 'prompt' | 'list' }) {
  const p = usePrompter(tab);
  if (!p) return null;
  if (under === 'list') return p.on ? null : <Tile title="Inigo Prompt" sub="Off, your prompt is used as it is" on={false} onChange={() => p.set({ [USE]: true })} onPress={page(tab)} />;
  return p.on ? <Card tab={tab} /> : null;
}

/** Who and where, a touch away from the prompt. */
function Card({ tab }: { tab: Tab }) {
  const c = useC();
  const p = usePrompter(tab)!;
  // Forge wrote the last picture its own scene. It shows here, so one you like can be kept.
  const last = jobs.useValue((j) => j.list.find((x) => x.kind === tab && x.state === 'done' && x.images.some((i) => i.info)) ?? null);
  const info = last?.images.find((i) => i.info)?.info, id = last?.id, sent = last?.prompt, { kept } = p;
  useEffect(() => {
    if (!info || !id || kept || scenes.get().from[tab] === id) return;
    scenes.set((s) => ({ from: { ...s.from, [tab]: id } }));
    const { prompt, negative } = readInfo(info), text = sceneIn(prompt, String(coreValue(tab, 'prompt') ?? ''), sent);
    if (text) setScene(tab, { text, negative });
  }, [info, id, sent, kept, tab]);
  return (
    <View style={{ marginHorizontal: GUTTER, paddingBottom: 2, borderTopWidth: 1, borderTopColor: c.line }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', minHeight: 54 }}>
        <Press onPress={page(tab)} accessibilityLabel="Inigo Prompt, all its controls" style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: 6, minHeight: 48 }}><T v="strong">Inigo Prompt</T><Icon name="caret-right" size={16} color={c.mute} /></Press>
        <Switch on label="Inigo Prompt" onChange={() => p.set({ [USE]: false })} />
      </View>
      <View style={{ flexDirection: 'row', borderTopWidth: 1, borderTopColor: c.line, marginBottom: 14 }}>
        {['Character', 'Place', p.value('Costume role') === '(none)' ? 'Clothes' : 'Costume role'].map((l, n) => (
          <Press key={l} onPress={() => open(p, l)} accessibilityLabel={`${l}: ${pretty(p.value(l))}. Change it`} style={[s.cell, n > 0 && { borderLeftWidth: 1, borderLeftColor: c.line, paddingLeft: 14 }]}>
            <T v="small" numberOfLines={1}>{l}</T><T v="strong" numberOfLines={1} style={{ fontSize: 15 }}>{pretty(p.value(l))}</T>
          </Press>
        ))}
      </View>
      <WriteButtons tab={tab} />
    </View>
  );
}
const s = StyleSheet.create({ cell: { flex: 1, minWidth: 0, minHeight: 60, paddingTop: 11, paddingBottom: 6, paddingRight: 8 } });
