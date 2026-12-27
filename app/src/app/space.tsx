import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { ask, link } from '@/lib/pc';
import type { Drive } from '@/lib/types';
import { PARTS, driveName, partNote, say, size, spaceNote } from '@/lib/words';
import type { Part } from '@/lib/words';
import { Gauge } from '@/ui/gauge';
import { Empty, Head, Page, Row, Scroll, T, Top, Wait } from '@/ui/parts';
import { GUTTER, useC } from '@/ui/theme';

/** What's left on the PC's drives, and what takes the room there. */
export default function Space() {
  const c = useC();
  const [got, setGot] = useState<{ drives: Drive[]; parts: Part[] } | null>(null), [problem, setProblem] = useState(''), [n, setN] = useState(0);
  const now = link.useValue((l) => l.status?.drive);
  useEffect(() => {
    let live = true;
    ask<{ drives: Drive[]; parts: Part[] }>('/fh/space', { timeout: 120000 }).then((r) => live && setGot(r)).catch((e) => live && setProblem(say(e)));
    return () => void (live = false);
  }, [n]);
  const note = now ? spaceNote(now) : '';
  return (
    <Page>
      <Top title="Space on your PC" />
      {!got ? problem ? <Empty title="That didn’t load" text={problem} action="Try again" onAction={() => { setProblem(''); setN(n + 1); }} /> : <Wait text="Adding up the folders" /> : (
        <Scroll>
          <View style={{ marginTop: -8, paddingBottom: 20 }}>
            {got.drives.map((d) => (now && d.drive === now.drive ? now : d)).map((d) => <Gauge key={d.drive} name={`Space on ${driveName(d)}`} used={d.total - d.free} total={d.total} says={`${size(d.free)} free of ${size(d.total)}`} />)}
            {note ? <T v="small" color={now?.full ? c.bad : c.mute} style={{ paddingHorizontal: GUTTER, paddingTop: 8 }}>{note}</T> : null}
          </View>
          <Head>What takes the room</Head>
          {got.parts.map((p, k) => <Row key={p.id} first={!k} title={PARTS[p.id][0]} sub={partNote(p)} right={<T v="label" color={c.mute}>{size(p.size)}</T>} />)}
        </Scroll>
      )}
    </Page>
  );
}
