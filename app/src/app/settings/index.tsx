import { useEffect, useState } from 'react';
import { FlatList, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { go } from '@/lib/go';
import { readSettings, settings, titleOf } from '@/lib/settings';
import { many, say } from '@/lib/words';
import { Empty, Page, Row, Search, Top, Wait } from '@/ui/parts';
import { SettingList } from '@/ui/settingList';

export default function Settings() {
  const insets = useSafeAreaInsets();
  const { list, problem } = settings.useValue((s) => s);
  const [q, setQ] = useState('');
  useEffect(() => void readSettings(), []);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const n = list?.reduce((a, s) => a + s.fields.length, 0) ?? 0;
  const found = words.length ? (list ?? []).flatMap((s) => s.fields.filter((f) => { const t = `${s.title} ${f.label} ${f.info ?? ''}`.toLowerCase(); return words.every((w) => t.includes(w)); }).map((f) => ({ ...f, section: s.title }))) : [];
  return (
    <Page>
      <Top title="Settings" />
      <View style={{ paddingBottom: 8 }}><Search value={q} onChange={setQ} placeholder={n ? `Search ${n} settings` : 'Search the settings'} /></View>
      {!list ? (problem ? <Empty title="The settings didn’t load" text={say(problem)} action="Try again" onAction={() => void readSettings()} /> : <Wait />)
        : words.length ? (found.length ? <SettingList items={found} /> : <Empty title="No setting with those words" text="Try one word, such as preview or folder." />)
        : <FlatList data={list} keyExtractor={(s) => s.title} contentContainerStyle={{ paddingBottom: insets.bottom + 28 }} renderItem={({ item, index }) => <Row first={!index} title={titleOf(item.title)} sub={many(item.fields.length, 'setting')} onPress={() => go({ pathname: '/settings/[section]', params: { section: item.title } })} />} />}
    </Page>
  );
}
