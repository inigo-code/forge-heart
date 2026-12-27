import { Image } from 'expo-image';
import { openURL } from 'expo-linking';
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { ScrollView, View, useWindowDimensions } from 'react-native';

import { choose } from '@/lib/choose';
import { bring, downs, factsOf, going, looking, pageOf, paidNote, places, placesFor, shelfOf, tight } from '@/lib/civitai';
import type { Place } from '@/lib/civitai';
import { shelfView } from '@/lib/library';
import { driveName, size } from '@/lib/words';
import { Block } from '@/ui/fields';
import { Button, Empty, Foot, Page, Pick, Row, Scroll, T, Top } from '@/ui/parts';
import { tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

/** One model on Civitai: what it is, which version, and where on the PC it goes. */
export default function CivitaiModel() {
  const c = useC();
  const { width, height } = useWindowDimensions();
  const [item] = useState(looking.now);
  const [vid, setVid] = useState(item?.versions[0]?.id), [at, setAt] = useState(0), [there, setThere] = useState<Place[] | null>(null), [busy, setBusy] = useState(false);
  const kind = item?.kind ?? '', last = places.useValue((p) => p.last[kind]);
  const down = downs.useValue((d) => d.list.find((x) => x.version === vid && going(x))), done = downs.useValue((d) => d.list.some((x) => x.version === vid && x.state === 'done'));
  useEffect(() => {
    if (!kind) return;
    let live = true;
    placesFor(kind).then((p) => live && setThere(p)).catch((e) => live && tellProblem(e));
    return () => void (live = false);
  }, [kind]);
  const v = item?.versions.find((x) => x.id === vid);
  if (!item || !v) return <Page><Top title="" /><Empty title="It isn’t there any more" action="Back" onAction={() => router.back()} /></Page>;
  const have = v.have || done, to = there?.find((p) => p.id === last) ?? there?.[0], full = tight(to, v), home = shelfOf(kind), paid = have ? null : paidNote(v), tall = Math.min(width * 1.2, height * 0.42);
  const get = () => {
    setBusy(true);
    bring(item, v, to?.id ?? '0').catch(tellProblem).finally(() => setBusy(false));
  };
  const facts: [string, string | null][] = [['Made for', v.base], ['Size', size(v.size)], ['Trigger words', v.words], ['About', item.about]];
  return (
    <Page>
      <Top title={item.name} />
      <Scroll foot={20}>
        {v.pictures.length ? (
          <View key={v.id}>
            <ScrollView horizontal pagingEnabled showsHorizontalScrollIndicator={false} style={{ backgroundColor: c.low }} onMomentumScrollEnd={(e) => setAt(Math.round(e.nativeEvent.contentOffset.x / width))}>
              {v.pictures.map((p) => <Image key={p.url} source={{ uri: p.url }} style={{ width, height: tall }} contentFit="contain" transition={120} />)}
            </ScrollView>
            {v.pictures.length > 1 ? <T v="small" style={{ textAlign: 'center', paddingTop: 8 }}>{`${Math.min(at, v.pictures.length - 1) + 1} of ${v.pictures.length}`}</T> : null}
          </View>
        ) : null}
        <T v="text" color={c.mute} style={{ paddingHorizontal: GUTTER, paddingTop: 12, paddingBottom: 14 }}>{factsOf(item)}</T>
        {item.versions.length > 1 ? <Block first label="Version"><Pick label="Version" value={v.name} onPress={() => choose({ title: 'Version', choices: item.versions.map((x) => [`${x.name}${x.base ? `, ${x.base}` : ''}`, x.id]), value: v.id, onPick: (x) => { setVid(Number(x)); setAt(0); } })} /></Block> : null}
        <Block first={item.versions.length < 2} label="Goes into" info={to ? `${size(to.free)} free on ${driveName(to)}` : undefined}>
          <Pick label="Goes into" value={to?.name ?? 'Looking'} quiet={!to} onPress={() => { if (there) choose({ title: 'Goes into', choices: there.map((p) => [p.top ? `${p.name} (${p.drive})` : p.name, p.id]), value: to?.id ?? null, noun: 'folders', onPick: (x) => places.set((p) => ({ last: { ...p.last, [kind]: String(x) } })) }); }} />
        </Block>
        <View style={{ height: 14 }} />
        {home && have ? <Row title={`See it among your ${home[1]}`} onPress={() => { shelfView.set({ kind: home[0], base: '', folder: '' }); router.dismissTo('/models'); }} /> : null}
        <Row title="Open its page on Civitai" onPress={() => void openURL(pageOf(item, v)).catch(() => tell('No app on this phone opens web pages.'))} />
        {facts.map(([a, b]) => b ? (
          <View key={a} style={{ marginHorizontal: GUTTER, paddingVertical: 12, borderTopWidth: 1, borderTopColor: c.line, flexDirection: 'row', gap: 16 }}><T v="text" color={c.mute} style={{ width: '34%' }}>{a}</T><T v="text" selectable style={{ flex: 1 }}>{b}</T></View>
        ) : null)}
      </Scroll>
      <Foot>
        {paid ? <T v="small" color={c.mute} style={{ textAlign: 'center', paddingBottom: 10 }}>{paid}</T> : null}
        {full && !have ? <T v="text" color={c.bad} style={{ textAlign: 'center', paddingVertical: 16 }}>There isn’t enough room there.</T>
          : <Button label={have ? 'You have it' : down ? 'On its way' : `Download to your PC, ${size(v.size)}`} busy={busy} disabled={have || !!down || !there} onPress={get} />}
      </Foot>
    </Page>
  );
}
