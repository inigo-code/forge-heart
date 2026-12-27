import { Image } from 'expo-image';
import { router } from 'expo-router';
import type { ErrorBoundaryProps } from 'expo-router';
import { FlatList, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { busy, forgetJob, forgetJobs, jobs, moveJob, stopJob, takenOut } from '@/lib/jobs';
import { link, pictureOf } from '@/lib/pc';
import { removed } from '@/lib/pictures';
import type { Job } from '@/lib/types';
import { JOB, ago, held, many } from '@/lib/words';
import { Heat } from '@/ui/make/heat';
import { Prompt } from '@/ui/make/prompt';
import { Button, Empty, Icon, IconButton, Page, Press, T, Top, Wait } from '@/ui/parts';
import { confirm, tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

const show = (j: Job) => {
  jobs.set({ shown: j.id, follow: false });
  router.dismissTo('/');
};

export function ErrorBoundary({ retry }: ErrorBoundaryProps) {
  return (
    <Page>
      <Top title="Queue" />
      <View style={{ flex: 1, justifyContent: 'center', paddingHorizontal: GUTTER }}>
        <Empty title="The queue didn’t open" text="Your queued jobs are still on the PC. Try opening it again." />
        <Button label="Try again" onPress={() => void retry()} />
      </View>
    </Page>
  );
}

/** What's being made, what's waiting, and what's done. The PC keeps it all, so it's the same after the app was closed. */
export default function Queue() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const { list, read } = jobs.useValue((j) => j);
  const gone = removed.useValue((r) => r.keys);
  const now = list.find((j) => j.state === 'working');
  const waiting = list.filter((j) => j.state === 'queued').reverse();
  const past = list.filter((j) => !busy(j));
  const stuck = link.useValue((l) => !!held(l.status)), top = now ?? (stuck ? waiting[0] : undefined); // what keeps them all waiting is said on the bar
  const clear = () => confirm({ title: 'Clear the finished ones?', text: 'Only this list is cleared. The pictures stay on your PC.', yes: 'Clear', onYes: () => void forgetJobs(past.map((j) => j.id)).catch(tellProblem) });
  const stopAll = () => confirm({ title: `Remove ${many(waiting.length, 'waiting job')}?`, text: 'The one being made now carries on.', yes: 'Remove', danger: true, onYes: () => void Promise.all(waiting.map((j) => stopJob(j.id))).catch(tellProblem) });
  const takeOut = (j: Job) => void stopJob(j.id).then(() => tell('Taken out of the queue', 'Undo', () => void moveJob(j.id, 'back').catch(tellProblem))).catch(tellProblem);
  const line = (j: Job, first: boolean) => {
    const images = j.images.filter((i) => !gone.has(i.key));
    const text = j.state === 'failed' ? JOB[j.problem ?? 'unknown'][0] : j.state === 'stopped' ? (images.length ? `Stopped, ${many(images.length, 'picture')} kept` : takenOut(j) ? 'Taken out' : 'Stopped') : j.state === 'queued' ? many(j.count, 'picture') : images.length ? many(images.length, 'picture') : 'No picture left';
    return (
      <View style={{ flexDirection: 'row', alignItems: 'center', marginHorizontal: GUTTER, borderTopWidth: first ? 0 : 1, borderTopColor: c.line, gap: 6 }}>
        <Press onPress={() => show(j)} style={{ flex: 1, flexDirection: 'row', alignItems: 'center', gap: 14, paddingVertical: 12, minHeight: 88 }}>
          <View style={{ width: 64, height: 64, borderRadius: 9, overflow: 'hidden', backgroundColor: c.low }}>{images[0] ? <Image source={pictureOf(images[0].key, 240)} style={{ flex: 1 }} contentFit="cover" /> : <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Icon name={j.state === 'failed' ? 'warning-circle' : j.state === 'stopped' ? 'stop' : j.state === 'done' ? 'image' : 'clock'} filled={j.state === 'failed' || j.state === 'stopped'} size={24} color={j.state === 'failed' ? c.bad : c.mute} /></View>}</View>
          <View style={{ flex: 1, gap: 3 }}>
            {j.kind === 'extras' ? <T v="body">Upscaled</T> : <Prompt text={j.prompt} lines={2} empty="No prompt" />}
            <T v="small" color={j.state === 'failed' ? c.bad : c.mute}>{[text, j.ended ? ago(j.ended).replace('Just', 'just') : null].filter(Boolean).join(', ')}</T>
          </View>
        </Press>
        {j.state === 'queued' && !first ? <IconButton icon="skip-forward" size={20} color={c.mute} label="Make this one next" onPress={() => void moveJob(j.id, 'first').catch(tellProblem)} /> : null}
        <IconButton icon="x" size={20} color={c.mute} label={j.state === 'queued' ? 'Take out of the queue' : 'Clear from this list'} onPress={() => (j.state === 'queued' ? takeOut(j) : void forgetJob(j.id).catch(tellProblem))} />
      </View>
    );
  };
  const items: ({ key: string; head: string; clear?: () => void; what?: string } | { key: string; job: Job; first: boolean })[] = [
    ...(waiting.length ? [{ key: 'w', head: 'Waiting', clear: waiting.length > 1 ? stopAll : undefined, what: 'Remove all' }] : []), ...waiting.map((job, k) => ({ key: job.id, job, first: !k })),
    ...(past.length ? [{ key: 'p', head: 'Done', clear, what: 'Clear' }] : []), ...past.map((job, k) => ({ key: job.id, job, first: !k })),
  ];
  return (
    <Page>
      <Top title="Queue" />
      {top ? <View style={{ marginHorizontal: GUTTER, marginBottom: 6 }}><Heat job={top} small /></View> : null}
      {!read ? <Wait /> : (
        <FlatList data={items} keyExtractor={(i) => i.key} contentContainerStyle={{ paddingBottom: insets.bottom + 24, flexGrow: 1 }} showsVerticalScrollIndicator={false}
          ListEmptyComponent={now ? undefined : <Empty title="Nothing in the queue" text="Send as many pictures as you like. Your PC makes them one after another, even while this phone is asleep." />}
          renderItem={({ item }) => 'job' in item ? line(item.job, item.first) : (
            <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginHorizontal: GUTTER, minHeight: 52, marginTop: 6 }}>
              <T v="label" color={c.mute} accessibilityRole="header">{item.head}</T>
              {item.clear ? <Press onPress={item.clear} style={{ minHeight: 48, justifyContent: 'center', paddingLeft: 16 }}><T v="strong">{item.what}</T></Press> : null}
            </View>
          )} />
      )}
    </Page>
  );
}
