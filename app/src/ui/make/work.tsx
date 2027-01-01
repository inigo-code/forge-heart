import { Image } from 'expo-image';
import { useIsFocused } from 'expo-router';
import { useEffect, useState } from 'react';
import { BackHandler, PixelRatio, ScrollView, View, useWindowDimensions } from 'react-native';

import { go } from '@/lib/go';
import { forgetJob, jobs, takenOut } from '@/lib/jobs';
import { readInfo } from '@/lib/infotext';
import { make } from '@/lib/make';
import { pictureOf, sharpOf } from '@/lib/pc';
import { isFav, removed, stars, viewing } from '@/lib/pictures';
import { pictureHeight } from '@/lib/room';
import { changeJob, pageOf } from '@/lib/sync';
import type { Job } from '@/lib/types';
import { JOB, took } from '@/lib/words';
import { Actions, keep, send, star, toImage, toUpscale } from '@/ui/actions';
import { sourceOf } from '@/ui/canvas';
import { Button, Foot, Icon, Press, Scroll, Strike, T } from '@/ui/parts';
import { useLight } from '@/ui/glow';
import { tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

import { Compare } from './compare';
import { Heat } from './heat';
import { Prompt } from './prompt';

/** The picture taking shape, and then the picture. The prompt it came from stays underneath. */
export function Work({ job, onAgain }: { job: Job; onAgain: () => Promise<void> }) {
  const c = useC();
  const { width, height, fontScale } = useWindowDimensions();
  const preview = jobs.useValue((j) => (j.now?.id === job.id ? j.now.preview : null));
  // The last look at it waits under the finished picture, so it sharpens instead of going dark first.
  const [last, setLast] = useState({ id: '', src: '' });
  if (preview && (last.src !== preview || last.id !== job.id)) setLast({ id: job.id, src: preview });
  const starred = stars.useValue((s) => s.of);
  const out = removed.useValue((r) => r.keys);
  const [at, setAt] = useState(0), [asking, setAsking] = useState(false);
  const images = job.images.filter((i) => !out.has(i.key));
  const shown = images[Math.min(at, images.length - 1)];
  const going = job.state === 'queued' || job.state === 'working';
  useLight('make', going ? preview : shown?.key);
  const w = shown?.width ?? job.width ?? 1024, h = shown?.height ?? job.height ?? 1024;
  const [room, setRoom] = useState(0); // how much of the page shows above the buttons
  const [words, setWords] = useState(0); // how tall its prompt is
  const ideal = Math.min((width * h) / w, height * (going ? 0.58 : 0.55)), upscale = job.kind === 'extras';
  const line = (upscale ? 18 : 24) * fontScale;
  const tall = going ? pictureHeight(ideal, room, { top: upscale ? 14 : 16, height: upscale ? line : words, line, rest: upscale ? 0 : 8 + 18 * fontScale }) : ideal;
  const [lost, setLost] = useState(''); // what it was made from isn't kept any more
  const source = !going && shown && job.source && lost !== job.id ? job.source : null, fit = Math.min(width, (tall * w) / h);
  const info = shown?.info ? readInfo(shown.info).values : null;

  useEffect(() => {
    const seed = Number(info?.Seed);
    if (Number.isInteger(seed) && seed >= 0 && make.get().lastSeed !== seed) make.set({ lastSeed: seed });
  }, [info?.Seed]);

  const back = () => jobs.set({ shown: null, follow: false });
  const again = () => {
    setAsking(true);
    void onAgain().finally(() => setAsking(false));
  };
  /** To the controls, set as they were for this one. */
  const change = async () => {
    try {
      if (job.asked) {
        const undo = await changeJob(job);
        make.set({ page: pageOf(job.kind) });
        if (undo) tell('Make is set as it was for this one', 'Undo', undo);
      }
      back();
      if (job.state === 'failed') await forgetJob(job.id).catch(() => {});
    } catch (e) {
      tellProblem(e);
    }
  };
  // Its last picture was deleted: nothing is left to look at here.
  const gone = !going && job.images.length > 0 && !images.length;
  useEffect(() => {
    if (gone) jobs.set({ shown: null, follow: false });
  }, [gone]);
  // The phone's own back button goes to the controls as well, not out of the app.
  const front = useIsFocused();
  useEffect(() => {
    if (going || !front) return;
    const b = BackHandler.addEventListener('hardwareBackPress', () => (jobs.set({ shown: null, follow: false }), true));
    return () => b.remove();
  }, [going, front]);
  const view = () => {
    go('/picture', () => viewing.set({ items: images.map((i) => ({ ...i, at: job.ended })), at: Math.max(0, images.indexOf(shown!)), title: 'Just made', more: null, from: undefined }));
  };
  const problem = job.state === 'failed' ? JOB[job.problem ?? 'unknown'] : null;
  const facts = [`${w} × ${h}`, info?.Steps ? `${info.Steps} steps` : null, info?.Sampler, info?.Seed ? `seed ${info.Seed}` : null, shown?.took ? took(shown.took) : job.started && job.ended ? took(job.ended - job.started) : null].filter(Boolean).join(', ');
  return (
    <>
      <Scroll foot={20} onLayout={(e) => setRoom(Math.round(e.nativeEvent.layout.height))}>
        {problem || job.state === 'stopped' ? (
          images.length ? null : (
            <View style={{ marginHorizontal: GUTTER, marginTop: 8, borderRadius: 14, backgroundColor: c.up, padding: 20, gap: 6 }}>
              <T v="head">{problem ? problem[0] : takenOut(job) ? 'Taken out of the queue' : 'Stopped'}</T>
              <T v="body" color={c.mute}>{problem ? problem[1] : takenOut(job) ? 'It hadn’t begun yet.' : 'Nothing was kept from this one.'}</T>
            </View>
          )
        ) : null}
        {going || shown ? (
          <Press disabled={going} still dim={0.9} onPress={view} accessibilityLabel={going ? 'The picture so far' : 'Open the picture'} style={{ height: tall, alignItems: 'center', justifyContent: 'center' }}>
            {source ? (
              <Compare key={job.id} before={sourceOf({ ref: source })} after={sharpOf(shown!.key, fit * PixelRatio.get())} width={fit} height={(fit * h) / w} onGone={() => setLost(job.id)} />
            ) : shown && !going ? (
              <Image source={sharpOf(shown.key, fit * PixelRatio.get())} placeholder={last.id === job.id && job.images.length === 1 ? { uri: last.src } : undefined} placeholderContentFit="contain" style={{ width: '100%', height: '100%' }} contentFit="contain" transition={220} />
            ) : preview ? (
              <Image source={{ uri: preview }} style={{ width: '100%', height: '100%' }} contentFit="contain" transition={260} cachePolicy="none" />
            ) : (
              <View style={{ alignItems: 'center', gap: 10 }}>
                <Icon name="hammer" size={44} color={c.line} filled />
              </View>
            )}
          </Press>
        ) : null}
        {images.length > 1 && !going ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingHorizontal: GUTTER, paddingTop: 10 }}>
            {images.map((i, k) => (
              <Press key={i.key} onPress={() => setAt(k)} accessibilityLabel={`Picture ${k + 1} of ${images.length}`} accessibilityState={{ selected: i === shown }} style={{ borderRadius: 9, borderWidth: 2.5, borderColor: i === shown ? c.act : 'transparent', padding: 2 }}>
                <Image source={pictureOf(i.key, 240)} style={{ width: 62, height: 62, borderRadius: 5 }} contentFit="cover" />
              </Press>
            ))}
          </ScrollView>
        ) : null}
        {shown && !going ? (
          <Actions items={[
            { icon: 'paint-brush', label: 'To Image', onPress: () => toImage(shown) },
            { icon: 'frame-corners', label: 'Upscale', onPress: () => toUpscale(shown) },
            { icon: 'star', filled: isFav(shown, { of: starred }), label: 'Favourite', onPress: () => star(shown) },
            { icon: 'download-simple', label: 'Save', onPress: () => keep(shown) },
            { icon: 'share-network', label: 'Share', onPress: () => send(shown) },
          ]} />
        ) : null}
        {job.kind !== 'extras' ? (
          <View style={{ paddingHorizontal: GUTTER, paddingTop: shown && !going ? 6 : 16, gap: 8 }}>
            <View onLayout={(e) => setWords(e.nativeEvent.layout.height)}><Prompt text={(shown?.info ? readInfo(shown.info).prompt : '') || job.prompt} empty="No prompt" /></View>
            <T v="small">{facts}</T>
          </View>
        ) : (
          <View style={{ paddingHorizontal: GUTTER, paddingTop: shown && !going ? 6 : 14, gap: 4 }}>
            {source ? <T v="strong">Before and after</T> : null}
            <T v="small">{facts}</T>
          </View>
        )}
      </Scroll>
      <Foot tabs plain>
        <View style={{ gap: 10 }}>
          {going ? <Heat job={job} /> : null}
          {going ? (
            <Button quiet label="Change the prompt meanwhile" icon="note-pencil" onPress={back} style={{ minHeight: 48 }} />
          ) : (
            <View style={{ flexDirection: 'row', gap: 12 }}>
              <Button quiet label="Change it" onPress={() => void change()} style={{ flex: 1, minHeight: 60, borderRadius: 16 }} />
              {job.asked ? <Strike label={!images.length ? (takenOut(job) ? 'Make it after all' : 'Try again') : 'Make another'} busy={asking} onPress={again} style={{ flex: 1.35 }} /> : null}
            </View>
          )}
        </View>
      </Foot>
    </>
  );
}
