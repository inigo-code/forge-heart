import { router } from 'expo-router';
import { useMemo, useState } from 'react';
import { FlatList, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { choosing, remember, used } from '@/lib/choose';
import type { Choice } from '@/lib/types';
import { tidyName } from '@/ui/fields';
import { Empty, Foot, Button, Icon, Page, Press, Search, T, Top } from '@/ui/parts';
import { GUTTER, useC } from '@/ui/theme';

type Line = { key: string; head: string } | { key: string; choice: Choice; line: boolean };
const FIRST = /^(\(.+\)|none|any|automatic|use same .+)$/i;

/** Any list, on a page of its own: search it, and find the ones used last on top. */
export default function Choose() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const now = choosing.useValue((s) => s.now);
  const last = used.useValue((u) => (now?.remember ? u.last[now.remember] : undefined));
  const [start] = useState(last);
  const [q, setQ] = useState('');
  const [many, setMany] = useState<Choice[1][]>(Array.isArray(now?.value) ? now.value : []);
  const lines = useMemo<Line[]>(() => {
    if (!now) return [];
    const words = q.toLowerCase().split(/[\s_]+/).filter(Boolean);
    const all = now.choices.map((x): Choice => [tidyName(x[0]), x[1]]);
    const put = (list: Choice[], tag: string, firstLine = false): Line[] => list.map((choice, k) => ({ key: tag + String(choice[1]), choice, line: k > 0 || firstLine }));
    if (words.length) return put(all.filter(([n]) => { const t = n.toLowerCase().replace(/_/g, ' '); return words.every((w) => t.includes(w)); }).sort((a, b) => Number(b[0].toLowerCase().startsWith(q.toLowerCase())) - Number(a[0].toLowerCase().startsWith(q.toLowerCase()))), 'q');
    const recent = (start ?? []).flatMap((v) => all.filter((x) => x[1] === v && !FIRST.test(String(x[1]))));
    if (!recent.length || all.length < 12) return put(all, 'a');
    const top = all.filter((x) => FIRST.test(String(x[1]))), rest = all.filter((x) => !FIRST.test(String(x[1])));
    return [...put(top, 't'), { key: 'h1', head: 'Used last' }, ...put(recent, 'r'), { key: 'h2', head: 'All' }, ...put(rest, 'a')];
  }, [now, q, start]);
  if (!now) return <Page><Top title="" close /></Page>;

  const chosen = new Set(many);
  const pick = (v: Choice[1]) => {
    if (now.multi) return setMany((m) => (m.includes(v) ? m.filter((x) => x !== v) : [...m, v]));
    if (now.remember) remember(now.remember, v);
    now.onPick(v as never);
    router.back();
  };
  const isOn = (v: Choice[1]) => (now.multi ? chosen.has(v) : v === now.value);
  const typed = q.trim();
  const own = now.custom && typed && !now.choices.some((x) => x[0].toLowerCase() === typed.toLowerCase());
  return (
    <Page>
      <Top title={now.title} close />
      {now.choices.length > 8 || now.custom ? <View style={{ paddingBottom: 10 }}><Search value={q} onChange={setQ} placeholder={`Search ${now.choices.filter((x) => !FIRST.test(String(x[1]))).length} ${now.noun ?? 'choices'}`} /></View> : null}
      <FlatList data={lines} keyExtractor={(l) => l.key} keyboardShouldPersistTaps="handled" initialNumToRender={18} windowSize={7} showsVerticalScrollIndicator={false}
        contentContainerStyle={{ paddingBottom: insets.bottom + 24 }}
        ListHeaderComponent={own ? <Press onPress={() => pick(typed)} style={{ marginHorizontal: GUTTER, minHeight: 56, justifyContent: 'center' }}><T v="strong" color={c.act}>{`Use “${typed}”`}</T></Press> : undefined}
        ListEmptyComponent={own ? undefined : <Empty title="Nothing by that name" text="Try fewer letters, or another word." />}
        renderItem={({ item }) =>
          'head' in item ? (
            <View style={{ marginHorizontal: GUTTER, borderTopWidth: 1, borderTopColor: c.line, paddingTop: 18, paddingBottom: 6 }}><T v="label" color={c.mute} accessibilityRole="header">{item.head}</T></View>
          ) : (
            <Press onPress={() => pick(item.choice[1])} accessibilityRole={now.multi ? 'checkbox' : 'radio'} accessibilityState={now.multi ? { checked: isOn(item.choice[1]) } : { selected: isOn(item.choice[1]) }} accessibilityLabel={item.choice[0]}
              style={{ marginHorizontal: GUTTER, minHeight: 53, flexDirection: 'row', alignItems: 'center', gap: 12, borderTopWidth: item.line ? 1 : 0, borderTopColor: c.line, paddingVertical: 8 }}>
              <T v={isOn(item.choice[1]) ? 'strong' : 'body'} color={isOn(item.choice[1]) ? c.act : c.ink} style={{ flex: 1 }}>{item.choice[0]}</T>
              {isOn(item.choice[1]) ? <Icon name="check" size={21} color={c.act} /> : null}
            </Press>
          )
        } />
      {now.multi ? <Foot><Button label={many.length ? `Use ${many.length}` : 'Use none'} onPress={() => { now.onPick(many as never); router.back(); }} /></Foot> : null}
    </Page>
  );
}
