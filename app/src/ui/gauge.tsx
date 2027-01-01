import { View } from 'react-native';

import type { Drive } from '@/lib/types';
import { driveName, spaceNote } from '@/lib/words';

import { Temper } from './glow';
import { T } from './parts';
import { GUTTER, useC } from './theme';

const gb = (b: number) => (b / 1073741824).toFixed(1);

export function Gauge({ name, used, total, says }: { name: string; used: number; total: number; says?: string }) {
  const c = useC();
  return (
    <View accessible accessibilityLabel={`${name}: ${says ?? `${gb(used)} of ${gb(total)} gigabytes used`}`} style={{ paddingHorizontal: GUTTER, paddingTop: 18 }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginBottom: 8 }}><T v="label">{name}</T><T v="label">{says ?? `${gb(used)} of ${gb(total)} GB`}</T></View>
      <View style={{ height: 10, borderRadius: 5, backgroundColor: c.up2, overflow: 'hidden' }}><Temper /><View style={{ position: 'absolute', top: 0, bottom: 0, right: 0, width: `${100 - Math.min(100, (used / total) * 100)}%`, backgroundColor: c.trough }} /></View>
    </View>
  );
}

/** The drive the pictures go to: what's left matters here, not what's used. */
export function Room({ d }: { d: Drive }) {
  const c = useC(), note = spaceNote(d);
  return (
    <>
      <Gauge name={`Space on ${driveName(d)}`} used={d.total - d.free} total={d.total} says={`${gb(d.free)} GB free`} />
      {note ? <T v="small" color={d.full ? c.bad : c.mute} style={{ paddingHorizontal: GUTTER, paddingTop: 8 }}>{note}</T> : null}
    </>
  );
}
