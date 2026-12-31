import { useState } from 'react';
import { View } from 'react-native';

import { choose } from '@/lib/choose';
import { forgeOn, link } from '@/lib/pc';
import type { Tab } from '@/lib/types';
import { Button, Pick, T } from '@/ui/parts';
import { tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

import type { Prompter } from './state';
import { write } from './state';
import { NOUNS, list, pretty } from './words';

/** Opens a control's list, with the ones used last on top. */
export function open(p: Prompter, label: string) {
  const f = p.fields[label];
  if (!f) return;
  const base = { title: label.replace(/^NSFW (.)/, (_, x: string) => x.toUpperCase()), noun: NOUNS[label] ?? 'these', remember: `inigo:${label}`, custom: f.custom, choices: list(f) };
  if (f.multi) {
    const value = p.value(label);
    choose({ ...base, multi: true, value: Array.isArray(value) ? (value as (string | number)[]) : [], onPick: (v) => p.set({ [label]: v }) });
    return;
  }
  choose({ ...base, value: p.value(label) as string, onPick: (v) => p.set({ [label]: v }) });
}

/** Two lists side by side, as the desktop has them. */
export function Pair({ p, labels, locks, first }: { p: Prompter; labels: string[]; locks?: boolean; first?: boolean }) {
  const c = useC();
  const shown = labels.filter((l) => p.fields[l] && !p.fields[l].hidden);
  if (!shown.length) return null;
  return (
    <View style={{ flexDirection: 'row', gap: 12, marginHorizontal: GUTTER, paddingTop: first ? 4 : 13, paddingBottom: 15, borderTopWidth: first ? 0 : 1, borderTopColor: c.line }}>
      {shown.map((l) => {
        const v = p.value(l), lit = !!locks && v !== p.fields[l]!.value;
        return (
          <View key={l} style={{ flex: 1, minWidth: 0 }}>
            <T v="label" style={{ marginBottom: 9 }}>{l.replace(/^NSFW (.)/, (_, x: string) => x.toUpperCase())}</T>
            <Pick label={l} value={pretty(v)} quiet={/^\(?(random|none|any)\)?$/i.test(String(v))} lit={lit} icon={lit ? 'lock' : 'caret-down'} onPress={() => open(p, l)} />
          </View>
        );
      })}
    </View>
  );
}

/** New pose and Write scene. Neither starts a picture. */
export function WriteButtons({ tab, loud }: { tab: Tab; loud?: boolean }) {
  const on = link.useValue(forgeOn);
  const [busy, setBusy] = useState<'pose' | 'scene' | null>(null);
  const go = (what: 'pose' | 'scene') => {
    setBusy(what);
    void write(tab, what === 'pose').then(() => loud && tell('The scene is on Make')).catch(tellProblem).finally(() => setBusy(null));
  };
  return (
    <View style={{ flexDirection: 'row', gap: 12 }}>
      <Button quiet label="New pose" busy={busy === 'pose'} disabled={!on || !!busy} onPress={() => go('pose')} style={{ flex: 1 }} />
      <Button quiet={!loud} label="Write scene" busy={busy === 'scene'} disabled={!on || !!busy} onPress={() => go('scene')} style={[{ flex: 1 }, loud && { minHeight: 52 }]} />
    </View>
  );
}
