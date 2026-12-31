import { Image } from 'expo-image';
import { memo, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { ReactElement } from 'react';
import { ActivityIndicator, FlatList, RefreshControl, View, useWindowDimensions } from 'react-native';

import { go } from '@/lib/go';
import { useFolder } from '@/lib/folder';
import { pictureOf } from '@/lib/pc';
import { isFav, removed, stars, viewing } from '@/lib/pictures';
import { store } from '@/lib/store';
import type { Shot } from '@/lib/types';
import { dayName, many, say } from '@/lib/words';

import { Empty, Icon, Press, T, Wait, useToTop } from './parts';
import { GUTTER, useC } from './theme';

/** How many more pictures stand side by side than the fewest, kept between visits. */
export const wall = store<{ more: number }>({ more: 0 }, { name: 'wall' });

type Line = { key: string; day: string; shots: Shot[] } | { key: string; row: Shot[] };

/** Days, and under each its pictures in rows. */
function linesOf(items: Shot[], across: number): Line[] {
  const out: Line[] = [];
  let day = '', all: Shot[] = [], row: Shot[] = [];
  for (const i of items) {
    const d = dayName(i.at);
    if (d !== day) {
      day = d;
      all = [];
      row = [];
      out.push({ key: `d${d}`, day: d, shots: all });
    }
    all.push(i);
    if (!row.length || row.length === across) out.push({ key: i.key, row: (row = []) });
    row.push(i);
  }
  return out;
}

type Props = {
  folder: string; search: string; top?: ReactElement; empty: string;
  /** Chooses one instead of opening it. */
  onPick?: (p: Shot) => void;
  /** Held down: the start of choosing several. */
  onHold?: (p: Shot) => void;
  /** Chooses all that is shown of a day. */
  onDay?: (p: Shot[]) => void;
  chosen?: string[];
  videos?: boolean;
};
/** Pictures by day. */
export function Gallery({ folder, search, top, onPick, onHold, onDay, chosen, empty, videos = true }: Props) {
  const c = useC();
  const { width } = useWindowDimensions();
  const { name, got, again, more } = useFolder({ folder, search });
  const out = removed.useValue((r) => r.keys), starred = stars.useValue((s) => s.of);
  const { list, button } = useToTop<Line>();
  const [pulled, setPulled] = useState(false);
  const across = Math.max(2, Math.floor(width / 200)) + wall.useValue((x) => x.more), side = (width - (across - 1) * 3) / across;
  const all = got?.items, busy = !!got?.busy, on = !!onPick;
  const items = useMemo(() => (all ?? []).filter((i) => !out.has(i.key) && (videos || !i.video)), [all, out, videos]);
  const lines = useMemo(() => linesOf(items, across), [items, across]);
  const last = useMemo(() => lines.findLast((l) => 'day' in l), [lines]);
  const picked = useMemo(() => new Set(chosen), [chosen]);

  // The rows keep one pair of hands for good, so none is drawn again because this page was.
  const hands = useRef({ press: (_: Shot) => {}, hold: (_: Shot) => {} });
  useEffect(() => {
    hands.current = {
      hold: (i) => onHold?.(i),
      press: (i) => {
        if (onPick) return onPick(i);
        go('/picture', () => viewing.set({ items, at: items.indexOf(i), title: '', more: got?.next ? more : null, from: name }));
      },
    };
  });
  const press = useCallback((i: Shot) => hands.current.press(i), []), hold = useCallback((i: Shot) => hands.current.hold(i), []);
  return (
    <View style={{ flex: 1 }}>
    <FlatList {...list} data={lines} keyExtractor={(l) => l.key} ListHeaderComponent={top} showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled" keyboardDismissMode="on-drag" onEndReached={more} onEndReachedThreshold={1.2} initialNumToRender={6} windowSize={9}
      contentContainerStyle={{ paddingBottom: 24, flexGrow: 1 }}
      refreshControl={<RefreshControl refreshing={pulled} onRefresh={() => { setPulled(true); void again().finally(() => setPulled(false)); }} colors={[c.act]} progressBackgroundColor={c.up} tintColor={c.act} />}
      ListEmptyComponent={
        got?.problem ? <Empty title="Your pictures didn’t load" text={say(got.problem)} action="Try again" onAction={() => void again()} /> : !got || busy ? <Wait />
          : search ? <Empty title="No prompts with those words" text="Search looks inside the prompt saved in each picture of this folder." /> : <Empty title="Nothing here yet" text={empty} />
      }
      ListFooterComponent={busy && items.length && !pulled ? <ActivityIndicator color={c.act} style={{ margin: 20 }} /> : undefined}
      renderItem={({ item }) =>
        'day' in item ? (
          <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: GUTTER, minHeight: 48, paddingTop: 7 }}>
            <T v="strong" accessibilityRole="header">{item.day}</T>
            {on && onDay ? <Press onPress={() => onDay(item.shots)} hitSlop={12} accessibilityLabel={`Choose all from ${item.day}`}><T v="strong" color={c.act}>{item.shots.every((i) => picked.has(i.key)) ? 'Choose none' : 'Choose all'}</T></Press>
              : got?.next && item === last ? null : <T v="small">{many(item.shots.length, 'picture')}</T>}
          </View>
        ) : (
          <Tiles row={item.row} side={side} press={press} hold={onHold ? hold : undefined} on={on} picked={item.row.map((i) => (picked.has(i.key) ? 1 : 0)).join('')} fav={item.row.map((i) => (isFav(i, { of: starred }) ? 1 : 0)).join('')} />
        )
      } />
    {button}
    </View>
  );
}

type TilesProps = { row: Shot[]; side: number; press: (p: Shot) => void; hold?: (p: Shot) => void; on: boolean; /** One figure for each picture: chosen, and a favourite, or not. */ picked: string; fav: string };
const Tiles = memo(function Tiles({ row, side, press, hold, on, picked, fav }: TilesProps) {
  const c = useC();
  return (
    <View style={{ flexDirection: 'row', gap: 3, marginBottom: 3 }}>
      {row.map((i, k) => {
        const is = picked[k] === '1', star = fav[k] === '1';
        return (
          <Press key={i.key} dim={0.8} onPress={() => press(i)} onLongPress={hold && (() => hold(i))} accessibilityRole={on ? 'checkbox' : 'button'} accessibilityState={on ? { checked: is } : undefined} accessibilityLabel={`${i.video ? 'Video' : 'Picture'} made ${dayName(i.at)}${star ? ', a favourite' : ''}`} style={{ width: side, height: side * 1.3, backgroundColor: c.low }}>
            <Image source={pictureOf(i.key, 480)} recyclingKey={i.key} style={{ flex: 1 }} contentFit="cover" transition={120} />
            {i.video ? <View style={{ position: 'absolute', right: 8, bottom: 8, backgroundColor: '#0b1117b8', borderRadius: 6, paddingHorizontal: 8, paddingVertical: 3 }}><T v="small" color="#fff">Video</T></View> : null}
            {star ? <View style={{ position: 'absolute', left: 8, bottom: 8, backgroundColor: '#0b1117b8', borderRadius: 13, width: 26, height: 26, alignItems: 'center', justifyContent: 'center' }}><Icon name="star" filled size={15} color="#f3dd9d" /></View> : null}
            {is ? <View style={{ position: 'absolute', inset: 0, borderWidth: 4, borderColor: '#f3dd9d', alignItems: 'flex-end', padding: 6 }}><View style={{ backgroundColor: '#f3dd9d', borderRadius: 15, width: 30, height: 30, alignItems: 'center', justifyContent: 'center' }}><Icon name="check" size={20} color="#1b2530" /></View></View> : null}
          </Press>
        );
      })}
    </View>
  );
});
