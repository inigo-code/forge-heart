import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';
import Animated, { ReduceMotion, useAnimatedStyle, useSharedValue, withTiming } from 'react-native-reanimated';
import Svg, { Defs, LinearGradient, Rect, Stop } from 'react-native-svg';

import { jobs, stopJob } from '@/lib/jobs';
import { link } from '@/lib/pc';
import type { Job } from '@/lib/types';
import { held, left } from '@/lib/words';
import { Icon, Press, T } from '@/ui/parts';
import { tellProblem } from '@/ui/say';
import { HEAT, useC } from '@/ui/theme';

/** The bar heats from straw to blue as the picture forms, the way steel colours as a smith tempers it. */
export function Heat({ job, small }: { job: Job; small?: boolean }) {
  const c = useC();
  const p = jobs.useValue((s) => (s.now?.id === job.id ? s.now.progress : null));
  const waiting = jobs.useValue((s) => s.list.filter((j) => j.state === 'queued').length);
  const [w, setW] = useState(0);
  const at = useSharedValue(0);
  const part = Math.min(1, Math.max(0, p?.progress ?? 0));
  useEffect(() => { at.set(0); }, [job.id, at]);
  useEffect(() => {
    // It never cools: a second pass (Hires. fix) recounts, and the bar would jump back.
    // Nor does it empty at the end, while Forge finishes the picture and says nothing.
    if (part > at.get() || (part > 0 && at.get() - part > 0.5)) at.set(withTiming(part, { duration: 600, reduceMotion: ReduceMotion.System }));
  }, [part, at]);
  const cover = useAnimatedStyle(() => ({ transform: [{ translateX: at.get() * w }] }));

  const status = link.useValue((l) => l.status), queued = job.state === 'queued', stuck = queued ? held(status) : null;
  const steps = p?.steps ?? 0, on = !queued && part > 0 && steps > 0, begun = jobs.useValue((s) => s.now?.id === job.id && s.now.begun);
  const title = stuck ? stuck.title : queued ? 'Waiting its turn' : job.kind === 'extras' ? 'Upscaling' : on ? `Step ${Math.min(steps, (p?.step ?? 0) + 1)} of ${steps}` : begun ? 'Finishing' : 'Getting ready';
  const rest = stuck ? stuck.text : queued ? null : on ? (p?.eta != null ? left(p.eta) : 'Working out how long it takes') : begun ? 'A few seconds left' : job.kind === 'extras' ? 'Large pictures take a minute or two' : 'Loading the model can take a minute';
  const sub = [rest, (p?.rounds ?? 0) > 1 ? `part ${(p?.round ?? 0) + 1} of ${p?.rounds}` : null, waiting && !queued ? `${waiting} waiting` : null].filter(Boolean).join(', ');
  const act = (what: 'stop' | 'skip') => () => void stopJob(job.id, what).catch(tellProblem);
  const words = <><T v="strong">{title}</T>{sub ? <T v="small" numberOfLines={2}>{sub}</T> : null}</>;
  return (
    <View style={{ borderRadius: 12, overflow: 'hidden', backgroundColor: c.up }}>
      <View onLayout={(e) => setW(e.nativeEvent.layout.width)} accessible accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: Math.round(part * 100) }} style={{ height: 12, backgroundColor: c.low, overflow: 'hidden' }}>
        <Svg width="100%" height={12}>
          <Defs><LinearGradient id="heat" x1="0" x2="1" y1="0" y2="0">{HEAT.map(([o, col]) => <Stop key={o} offset={o} stopColor={col} />)}</LinearGradient></Defs>
          <Rect width="100%" height={12} fill="url(#heat)" />
        </Svg>
        <Animated.View style={[{ position: 'absolute', top: 0, bottom: 0, left: 0, width: w, backgroundColor: c.low, borderLeftWidth: 3, borderLeftColor: part > 0 ? '#fff' : 'transparent' }, cover]} />
      </View>
      <View style={{ flexDirection: 'row', alignItems: 'center', minHeight: 56, paddingLeft: 16, paddingRight: stuck && small ? 16 : 6 }}>
        {small ? <Press onPress={() => { jobs.set({ shown: job.id, follow: true }); router.navigate('/'); }} style={{ flex: 1, paddingVertical: 8 }} accessibilityLabel="Show the picture being made">{words}</Press> : <View style={{ flex: 1, paddingVertical: 8 }}>{words}</View>}
        {!queued && job.count > 1 && !small ? <Press onPress={act('skip')} style={{ minHeight: 48, paddingHorizontal: 14, justifyContent: 'center' }}><T v="strong">Skip</T></Press> : null}
        {/* With all of them held, nothing is being made to stop. The queue takes one out, and can put it back. */}
        {stuck && small ? null : <Press onPress={act('stop')} style={{ minHeight: 48, paddingHorizontal: 12, flexDirection: 'row', alignItems: 'center', gap: 7 }}><Icon name="stop" filled size={20} /><T v="strong">Stop</T></Press>}
      </View>
    </View>
  );
}
