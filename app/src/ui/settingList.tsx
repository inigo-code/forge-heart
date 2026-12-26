import { FlatList, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { changeSetting, titleOf } from '@/lib/settings';
import type { Setting } from '@/lib/settings';

import { Control } from './fields';
import { Head } from './parts';
import { tellProblem } from './say';

export type Item = Setting & { section?: string };

/** Settings as Forge describes them. They're kept on the PC the moment they change. */
export function SettingList({ items }: { items: Item[] }) {
  const insets = useSafeAreaInsets();
  return (
    <FlatList data={items} keyExtractor={(f) => f.key} keyboardShouldPersistTaps="handled" keyboardDismissMode="on-drag" initialNumToRender={10} windowSize={7} contentContainerStyle={{ paddingBottom: insets.bottom + 28 }}
      renderItem={({ item: f, index: n }) => {
        const head = f.section && f.section !== items[n - 1]?.section;
        return (
          <View>
            {head ? <Head first={!n}>{titleOf(f.section!)}</Head> : null}
            <Control first={!n || !!head} field={{ ...f, hidden: false }} value={f.value} onChange={(v) => void changeSetting(f.key, v).catch(tellProblem)} />
          </View>
        );
      }} />
  );
}
