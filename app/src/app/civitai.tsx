import { Image } from 'expo-image';
import { memo, useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, FlatList, RefreshControl, ScrollView, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { choose } from '@/lib/choose';
import { BASES, KINDS, SORTS, again, downs, drop, going, looking, more, posterOf, search, seek, short, useArrived } from '@/lib/civitai';
import type { Down, Found, Item } from '@/lib/civitai';
import { go } from '@/lib/go';
import { Problem } from '@/lib/pc';
import { say, size, took } from '@/lib/words';
import { Button, Chip, Empty, Icon, IconButton, Page, Pick, Press, Search, T, Top, Wait, useToTop } from '@/ui/parts';
import { tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

/** Models from Civitai, brought straight into Forge's folders on the PC. */
export default function Civitai() {
  const c = useC();
  const insets = useSafeAreaInsets(), { width } = useWindowDimensions();
  const s = seek.useValue((x) => x);
  const [got, setGot] = useState<Found | null>(null), [problem, setProblem] = useState<unknown>(null), [busy, setBusy] = useState(false), [stuck, setStuck] = useState<unknown>(null), [n, setN] = useState(0), [anew, setAnew] = useState<'' | 'pulled' | 'pressed'>('');
  const asked = useRef(0), here = useArrived(), { list, up, button } = useToTop<Item>(insets.bottom + 16);
  // Another search empties the list. The same one asked again leaves it standing until the answer is here.
  useEffect(() => {
    const mine = ++asked.current;
    const t = setTimeout(() => {
      setGot(null);
      setProblem(null);
      setStuck(null);
      setBusy(false);
      setAnew('');
      up(false);
      search(s).then((r) => mine === asked.current && setGot(r)).catch((e) => mine === asked.current && setProblem(e));
    }, 450);
    return () => clearTimeout(t);
  }, [s, n, up]);
  const again = (how: 'pulled' | 'pressed') => {
    if (!got) return setN(n + 1);
    const mine = ++asked.current;
    setAnew(how);
    setBusy(false);
    setStuck(null);
    search(s).then((r) => { if (mine !== asked.current) return; setGot(r); up(false); tell('The list is up to date'); }).catch((e) => { if (mine === asked.current) tellProblem(e); }).finally(() => { if (mine === asked.current) setAnew(''); });
  };
  const further = () => {
    if (!got?.next || busy || anew) return;
    const mine = asked.current;
    setBusy(true);
    setStuck(null);
    search(s, got.next).then((r) => mine === asked.current && setGot((g) => g && more(g, r))).catch((e) => mine === asked.current && setStuck(e)).finally(() => { if (mine === asked.current) setBusy(false); });
  };
  const across = Math.max(2, Math.floor(width / 200)), side = (width - GUTTER * 2 - 12 * (across - 1)) / across;
  const open = useCallback((i: Item) => go({ pathname: '/civitai-model', params: { id: String(i.id) } }, () => looking.now = i), []);
  const keyless = problem instanceof Problem && (problem.code === 'no-key' || problem.code === 'bad-key');
  return (
    <Page>
      <Top title="Civitai" right={keyless ? undefined : <><IconButton icon="arrows-clockwise" label="Look for new ones" disabled={!!anew || (!got && !problem)} color={anew || (!got && !problem) ? c.mute : undefined} onPress={() => again('pressed')} /><IconButton icon={s.mature ? 'eye' : 'eye-slash'} label={s.mature ? 'Hide mature models' : 'Show mature models'} on={s.mature} color={s.mature ? c.act : c.mute} onPress={() => seek.set({ mature: !s.mature })} /></>} />
      {keyless ? <Empty title={problem.code === 'no-key' ? 'Civitai needs a key' : 'Civitai doesn’t accept your key'} text="Open Forge Heart on your PC, then Models and Civitai, and give it your key there. It stays on the PC, and this page works from then on." action="Look again" onAction={() => { setProblem(null); setN(n + 1); }} /> : (
        <>
          <Search value={s.q} onChange={(q) => seek.set({ q })} placeholder="Search Civitai" />
          <View>
            <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 8, paddingHorizontal: GUTTER, paddingTop: 14 }}>
              {KINDS.map(([label, kind]) => <Chip key={kind} label={label} on={kind === s.kind} onPress={() => seek.set({ kind: String(kind) })} />)}
            </ScrollView>
          </View>
          <View style={{ flexDirection: 'row', gap: 10, paddingHorizontal: GUTTER, paddingTop: 10, paddingBottom: 14 }}>
            <View style={{ flex: 1 }}><Pick label="Made for" value={s.base || 'Any base'} onPress={() => choose({ title: 'Made for', choices: BASES, value: s.base, custom: true, noun: 'base models', onPick: (b) => seek.set({ base: String(b) }) })} /></View>
            <View style={{ flex: 1 }}><Pick label="Sorted" value={SORTS.find((x) => x[1] === s.sort)?.[0] ?? ''} onPress={() => choose({ title: 'Sorted', choices: SORTS, value: s.sort, onPick: (v) => seek.set({ sort: String(v) }) })} /></View>
          </View>
          <View style={{ flex: 1 }}>
          <FlatList {...list} key={across} data={got?.items ?? []} numColumns={across} keyExtractor={(i) => String(i.id)} columnWrapperStyle={{ gap: 12, paddingHorizontal: GUTTER }} contentContainerStyle={{ gap: 18, paddingBottom: insets.bottom + 24, flexGrow: 1 }} showsVerticalScrollIndicator={false}
            keyboardShouldPersistTaps="handled" keyboardDismissMode="on-drag" initialNumToRender={6} windowSize={7} onEndReached={further} onEndReachedThreshold={1} extraData={here}
            refreshControl={<RefreshControl refreshing={anew === 'pulled'} onRefresh={() => again('pulled')} colors={[c.act]} progressBackgroundColor={c.up} tintColor={c.act} />}
            ListHeaderComponent={Coming} ListHeaderComponentStyle={{ marginBottom: -18 }}
            ListEmptyComponent={problem ? <Empty title="Civitai didn’t answer" text={say(problem)} action="Try again" onAction={() => setN(n + 1)} /> : got && (!got.next || stuck) ? <Empty title="Nothing by that name" text="Try fewer words, or another base model." /> : <Wait />}
            ListFooterComponent={busy ? <ActivityIndicator color={c.act} style={{ padding: 16 }} /> : stuck ? <View style={{ paddingHorizontal: GUTTER, paddingTop: 8, gap: 12 }}><T v="text" color={c.mute} style={{ textAlign: 'center' }}>{say(stuck)}</T><Button quiet label="Try again" onPress={further} /></View> : undefined}
            renderItem={({ item }) => <Tile i={item} side={side} open={open} here={item.versions.some((x) => x.have || here.has(x.id))} />} />
          {button}
          </View>
        </>
      )}
    </Page>
  );
}

const Tile = memo(function Tile({ i, side, open, here }: { i: Item; side: number; open: (i: Item) => void; here: boolean }) {
  const c = useC();
  const v = i.versions[0]!, poster = posterOf(i), under = here ? 'You have it' : (v.base ?? `${short(i.downloads)} downloads`);
  return (
    <Press onPress={() => open(i)} accessibilityLabel={`${i.name}. ${under}`} dim={0.75} style={{ width: side }}>
      <View style={{ height: side * 1.14, borderRadius: 12, overflow: 'hidden', backgroundColor: c.low, alignItems: 'center', justifyContent: 'center' }}>
        <Icon name="cube" size={34} color={c.rule} />
        {poster ? <Image source={{ uri: poster }} recyclingKey={String(i.id)} style={{ position: 'absolute', inset: 0 }} contentFit="cover" contentPosition="top" transition={120} /> : null}
      </View>
      <T v="strong" numberOfLines={2} style={{ marginTop: 8 }}>{i.name}</T>
      <T v="small" numberOfLines={1} color={here ? c.act : c.mute}>{under}</T>
    </Press>
  );
});

/** What's on its way, on top of the list. */
function Coming() {
  const list = downs.useValue((d) => d.list);
  return list.length ? <View style={{ marginBottom: 8 }}>{list.slice(0, 5).map((d) => <One key={d.id} d={d} />)}</View> : null;
}
function One({ d }: { d: Down }) {
  const c = useC();
  const note = d.state === 'working' ? (d.total ? `${size(d.done)} of ${size(d.total)}${d.rate > 1e5 ? `, ${took((d.total - d.done) / d.rate)} left` : ''}` : 'Starting') : d.state === 'waiting' ? 'Waiting its turn' : d.state === 'done' ? 'Ready to use' : d.state === 'failed' ? say(new Problem(d.problem ?? '')) : 'Stopped. What came is kept.';
  return (
    <View style={{ marginHorizontal: GUTTER, marginBottom: 10, borderRadius: 12, backgroundColor: c.up, overflow: 'hidden' }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', minHeight: 62, paddingLeft: 16, paddingRight: 4 }}>
        <View style={{ flex: 1, paddingVertical: 10 }}>
          <T v="strong" numberOfLines={1}>{d.name}</T>
          <T v="small" color={d.state === 'failed' ? c.bad : c.mute}>{note}</T>
        </View>
        {d.state === 'failed' || d.state === 'stopped' ? <Press onPress={() => void again(d).catch(tellProblem)} style={{ minHeight: 48, paddingHorizontal: 12, justifyContent: 'center' }}><T v="strong">{d.state === 'failed' ? 'Try again' : 'Go on'}</T></Press> : null}
        <IconButton icon="x" size={20} label={going(d) ? 'Stop it' : 'Clear it from the list'} onPress={() => void drop(d).catch(tellProblem)} />
      </View>
      {going(d) ? <View style={{ height: 4, backgroundColor: c.low }}><View style={{ height: 4, width: `${d.total ? (d.done / d.total) * 100 : 0}%`, backgroundColor: c.act }} /></View> : null}
    </View>
  );
}
