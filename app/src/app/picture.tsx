import * as Clipboard from 'expo-clipboard';
import { Image } from 'expo-image';
import { router } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { FlatList, PixelRatio, ScrollView, StyleSheet, View, useWindowDimensions } from 'react-native';
import { GestureDetector, usePanGesture, usePinchGesture, useSimultaneousGestures, useTapGesture } from 'react-native-gesture-handler';
import Animated, { ReduceMotion, useAnimatedStyle, useSharedValue, withSpring } from 'react-native-reanimated';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { scheduleOnRN } from 'react-native-worklets';

import { readInfo } from '@/lib/infotext';
import { jobs } from '@/lib/jobs';
import { removeAll } from '@/lib/folder';
import { ask, pictureOf, sharpOf } from '@/lib/pc';
import { isFav, stars, viewing } from '@/lib/pictures';
import type { Seen } from '@/lib/pictures';
import { ago, plain, say, size, took } from '@/lib/words';
import { Actions, again, keep, send, star, toImage, toUpscale } from '@/ui/actions';
import { Prompt } from '@/ui/make/prompt';
import { Button, Empty, IconButton, Page, T, Top } from '@/ui/parts';
import { confirm, tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

type About = { info: string; name: string; size: number; at: number; width: number; height: number; took?: number | null };
const about = new Map<string, About>();
const learn = (key: string, a: About) => {
  if (about.size > 200) about.delete(about.keys().next().value!);
  about.set(key, a);
};

export default function OnePicture() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const { width, height } = useWindowDimensions();
  const { items, at, title, more } = viewing.useValue((v) => v);
  const [start] = useState(at);
  const list = useRef<FlatList<Seen>>(null);
  const [full, setFull] = useState(false);
  const [paging, setPaging] = useState(true);
  const now = items[at], liked = stars.useValue((s) => !!now && isFav(now, s));
  const [facts, setFacts] = useState<{ key: string; got: About | null; problem: string }>({ key: '', got: null, problem: '' });
  const key = now?.key;
  useEffect(() => {
    if (!key) return;
    let live = true;
    const had = about.get(key);
    const get = had ? Promise.resolve(had) : ask<About>(`/fh/file/${key}?info`);
    get.then((got) => { if (!had) learn(key, got); if (live) setFacts({ key, got, problem: '' }); }).catch((e) => live && setFacts({ key, got: null, problem: say(e) }));
    return () => void (live = false);
  }, [key]);
  useEffect(() => {
    if (more && at > items.length - 8) more();
  }, [at, items.length, more]);
  if (!now) return <Page><Top title="" /><Empty title="That picture is gone" action="Back" onAction={() => router.back()} /></Page>;

  const a = facts.key === now.key ? facts.got : null;
  const info = a ? readInfo(a.info) : null, v = info?.values ?? {};
  const tall = full ? height : Math.round(Math.min(height * 0.56, a?.width ? Math.max(height * 0.3, (width * a.height) / a.width) : height * 0.56));
  const seen: Seen = { ...now, name: a?.name ?? now.name, info: a?.info };
  const drop = () =>
    confirm({
      title: 'Delete this picture?', text: 'It goes to the Recycle Bin on your PC, where you can still get it back.', yes: 'Delete', danger: true,
      onYes: () => void removeAll([now.key]).then(() => {
        jobs.set((j) => ({ list: j.list.map((x) => ({ ...x, images: x.images.filter((i) => i.key !== now.key) })) }));
        const left = items.filter((i) => i !== now);
        if (!left.length) return router.back();
        viewing.set({ items: left, at: Math.min(at, left.length - 1) });
        tell('It’s in the Recycle Bin on your PC');
      }).catch(tellProblem),
    });
  const rest = Object.entries(v).filter(([k]) => !['Size', 'Steps', 'CFG scale', 'Sampler', 'Seed', 'Model', 'Schedule type', 'Version', 'Model hash', 'Time taken'].includes(k));
  const cells: [string, string | undefined][] = [
    ['Size', a?.width ? `${a.width} × ${a.height}` : v.Size?.replace('x', ' × ')], ['Steps', v.Steps], ['CFG', v['CFG scale']],
    ['Sampler', v.Sampler], ['Seed', v.Seed], ['Schedule', v['Schedule type']],
  ];
  const copy = (what: string, text: string) => void Clipboard.setStringAsync(text).then(() => tell(`${what} copied`));
  return (
    <Page style={full && { backgroundColor: '#0b1117' }}>
      {full ? null : <Top title={title || (now.at ? ago(now.at) : 'Picture')} right={
        <>
          <T v="small" style={{ paddingRight: 4 }}>{`${at + 1} of ${items.length}${more ? '+' : ''}`}</T>
          <IconButton icon="star" filled={liked} color={liked ? c.act : c.ink} on={liked} label={liked ? 'Take out of Favourites' : 'Add to Favourites'} onPress={() => void star(now).catch(tellProblem)} />
        </>
      } />}
      <View style={{ height: tall }}>
        <FlatList ref={list} data={items} horizontal pagingEnabled scrollEnabled={paging} showsHorizontalScrollIndicator={false} keyExtractor={(i) => i.key} initialScrollIndex={start} getItemLayout={(_, k) => ({ length: width, offset: width * k, index: k })} windowSize={3} initialNumToRender={1} maxToRenderPerBatch={2}
          onMomentumScrollEnd={(e) => { const k = Math.round(e.nativeEvent.contentOffset.x / width); if (k !== viewing.get().at) viewing.set({ at: Math.min(items.length - 1, Math.max(0, k)) }); }}
          renderItem={({ item }) => <Zoomable item={item} width={width} height={tall} setPaging={setPaging} onTap={() => setFull((f) => !f)} />} />
        {full ? <View style={{ position: 'absolute', left: 8, top: insets.top + 6, borderRadius: 23, backgroundColor: '#0b1117aa' }}><IconButton icon="x" label="Close the full view" color="#fff" onPress={() => setFull(false)} /></View> : null}
      </View>
      {full ? null : (
        <ScrollView contentContainerStyle={{ paddingBottom: insets.bottom + 28 }} showsVerticalScrollIndicator={false}>
          {now.video ? <Actions items={[{ icon: 'share-network', label: 'Share', onPress: () => send(seen) }, { icon: 'trash', label: 'Delete', onPress: drop }]} /> : (
            <Actions items={[
              { icon: 'arrow-counter-clockwise', label: 'Use again', onPress: () => again(seen) }, { icon: 'paint-brush', label: 'To Image', onPress: () => toImage(seen) }, { icon: 'frame-corners', label: 'Upscale', onPress: () => toUpscale(seen) },
              { icon: 'download-simple', label: 'Save', onPress: () => keep(seen) }, { icon: 'share-network', label: 'Share', onPress: () => send(seen) }, { icon: 'trash', label: 'Delete', onPress: drop },
            ]} />
          )}
          <View style={{ height: 1, marginHorizontal: GUTTER, backgroundColor: c.line }} />
          {facts.problem && facts.key === now.key ? <T v="text" color={c.mute} style={{ margin: GUTTER }}>{facts.problem}</T> : null}
          {info && !info.prompt && !v.Steps ? <T v="body" color={c.mute} style={{ margin: GUTTER }}>{now.video ? 'Videos open in the app you share them to.' : 'There are no settings saved in this picture.'}</T> : null}
          {info?.prompt ? (
            <>
              <T v="label" style={{ paddingHorizontal: GUTTER, paddingTop: 16 }}>Prompt</T>
              <View style={{ paddingHorizontal: GUTTER, paddingTop: 8 }}><Prompt text={info.prompt} empty="" /></View>
              {info.negative ? <T v="text" color={c.mute} style={{ paddingHorizontal: GUTTER, paddingTop: 10 }}><T v="text" color={c.mute} style={{ fontFamily: 'Archivo-Semi' }}>Negative </T>{info.negative}</T> : null}
              <View style={{ flexDirection: 'row', paddingHorizontal: GUTTER - 14, paddingTop: 4 }}>
                <Button quiet icon="copy" label="Copy prompt" onPress={() => copy('Prompt', info.prompt)} style={s.copy} />
                <Button quiet icon="copy" label="Copy all" onPress={() => copy('Settings', a!.info)} style={s.copy} />
              </View>
            </>
          ) : null}
          {v.Steps ? (
            <View style={{ marginHorizontal: GUTTER, marginTop: 4 }}>
              {[0, 3].map((f) => (
                <View key={f} style={{ flexDirection: 'row', borderTopWidth: 1, borderTopColor: c.line }}>
                  {cells.slice(f, f + 3).map(([k, x], n) => (
                    <View key={k} accessible accessibilityLabel={`${k}: ${x ?? 'none'}`} style={[s.cell, n > 0 && { borderLeftWidth: 1, borderLeftColor: c.line, paddingLeft: 14 }]}><T v="small">{k}</T><T v="value" numberOfLines={1} adjustsFontSizeToFit minimumFontScale={0.7}>{x ?? 'None'}</T></View>
                  ))}
                </View>
              ))}
              <Fact k="Time taken" v={a?.took ? took(a.took) : undefined} />
              <Fact k="Model" v={v.Model ? plain(v.Model) : undefined} />
              {rest.map(([k, x]) => <Fact key={k} k={k} v={x} />)}
            </View>
          ) : null}
          {a ? <View style={{ marginHorizontal: GUTTER }}>{v.Steps || !a.took ? null : <Fact k="Time taken" v={took(a.took)} />}<Fact k="File" v={`${a.name}, ${size(a.size)}`} /></View> : null}
        </ScrollView>
      )}
    </Page>
  );
}

function Fact({ k, v }: { k: string; v?: string }) {
  const c = useC();
  return v ? (
    <View accessible style={{ flexDirection: 'row', gap: 16, borderTopWidth: 1, borderTopColor: c.line, paddingVertical: 11 }}>
      <T v="text" color={c.mute} style={{ width: '38%' }}>{k}</T><T v="text" selectable style={{ flex: 1 }}>{v}</T>
    </View>
  ) : null;
}

/** Pinch or double-tap to look closer, tap to fill the screen. It follows the fingers, and a spring brings it back inside the edges. */
function Zoomable({ item, width: W, height: H, setPaging, onTap }: { item: Seen; width: number; height: number; setPaging: (on: boolean) => void; onTap: () => void }) {
  const [near, setNear] = useState(false);
  const hold = (on: boolean) => { setNear(on); setPaging(!on); };
  const scale = useSharedValue(1), tx = useSharedValue(0), ty = useSharedValue(0), from = useSharedValue({ s: 1, x: 0, y: 0, fx: 0, fy: 0 });
  const spring = { duration: 280, dampingRatio: 1, reduceMotion: ReduceMotion.System };
  const go = (k: number, x: number, y: number) => {
    'worklet';
    scale.set(withSpring(k, spring));
    tx.set(withSpring(x, spring));
    ty.set(withSpring(y, spring));
    scheduleOnRN(hold, k > 1);
  };
  const settle = () => {
    'worklet';
    const s = scale.get();
    const k = s < 1.02 ? 1 : Math.min(8, s);
    const mx = Math.max(0, ((k - 1) * W) / 2), my = Math.max(0, ((k - 1) * H) / 2);
    const x = k === 1 ? 0 : Math.min(mx, Math.max(-mx, tx.get()));
    const y = k === 1 ? 0 : Math.min(my, Math.max(-my, ty.get()));
    if (k !== s || x !== tx.get() || y !== ty.get()) go(k, x, y);
    else if (k <= 1) scheduleOnRN(hold, false);
  };
  const pinch = usePinchGesture({
    onActivate: (e) => {
      'worklet';
      from.set({ s: scale.get(), x: tx.get(), y: ty.get(), fx: e.focalX - W / 2, fy: e.focalY - H / 2 });
      scheduleOnRN(hold, true);
    },
    onUpdate: (e) => { 'worklet'; const f = from.get(), k = Math.max(0.8, Math.min(8, f.s * e.scale)); scale.set(k); tx.set(e.focalX - W / 2 - ((f.fx - f.x) * k) / f.s); ty.set(e.focalY - H / 2 - ((f.fy - f.y) * k) / f.s); },
    onDeactivate: () => { 'worklet'; settle(); },
  });
  const pan = usePanGesture({
    enabled: near, maxPointers: 1,
    onUpdate: (e) => { 'worklet'; tx.set(tx.get() + e.changeX); ty.set(ty.get() + e.changeY); },
    onDeactivate: () => { 'worklet'; settle(); },
  });
  const two = useTapGesture({ numberOfTaps: 2, onDeactivate: (e) => { 'worklet'; if (e.canceled) return; if (scale.get() > 1.02) go(1, 0, 0); else go(2.5, (W / 2 - e.x) * 1.5, (H / 2 - e.y) * 1.5); } });
  const one = useTapGesture({ requireToFail: two, onDeactivate: (e) => { 'worklet'; if (!e.canceled && scale.get() <= 1.02) scheduleOnRN(onTap); } });
  const both = useSimultaneousGestures(pinch, pan, two, one);
  const moved = useAnimatedStyle(() => ({ transform: [{ translateX: tx.get() }, { translateY: ty.get() }, { scale: scale.get() }] }));
  return (
    <GestureDetector gesture={both}>
      <View collapsable={false} style={{ width: W, height: H, overflow: 'hidden' }} accessible accessibilityRole="image" accessibilityLabel="The picture. Double-tap to fill the screen." onAccessibilityTap={onTap}>
        <Animated.View style={[{ width: W, height: H }, moved]}>
          <Image source={sharpOf(item.key, (item.width && item.height ? Math.min(W, (H * item.width) / item.height) : W) * PixelRatio.get())} placeholder={pictureOf(item.key, 480)} placeholderContentFit="contain" style={{ flex: 1 }} contentFit="contain" />
          {near ? <Image source={pictureOf(item.key)} style={StyleSheet.absoluteFill} contentFit="contain" /> : null}
        </Animated.View>
      </View>
    </GestureDetector>
  );
}
const s = StyleSheet.create({
  copy: { backgroundColor: 'transparent', minHeight: 48 },
  cell: { flex: 1, minHeight: 62, paddingTop: 11, paddingBottom: 10, paddingRight: 8 },
});
