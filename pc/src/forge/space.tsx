import { link } from '@/lib/pc';
import type { Drive } from '@/lib/types';
import { driveName, size, spaceNote } from '@/lib/words';

import { show } from '../acts';
import { Block } from '../ui/fields';
import { IB, Miss, Sw, Wait } from '../ui/parts';
import { Gauge, useAsk } from './forge';
import type { Mine } from './forge';

type Part = { id: 'pictures' | 'models' | 'forge' | 'own' | 'bin'; size: number; on?: { drive: string; size: number }[] };
const PARTS: Record<Part['id'], { label: string; info?: string; open?: Record<string, string>; says?: string }> = {
  pictures: { label: 'Pictures', info: 'Everything Forge has made and kept', open: { what: 'pictures' }, says: 'Open the pictures folder' },
  models: { label: 'Models', info: 'Checkpoints, LoRAs and the rest', open: { what: 'models' }, says: 'Open the models folder' },
  forge: { label: 'Forge', info: 'The program and what it needs to run' },
  own: { label: 'Forge Heart', info: 'It keeps itself small, and smaller when room is low' },
  bin: { label: 'Recycle Bin', info: 'Deleted pictures stay here until it’s emptied', open: { what: 'bin' }, says: 'Open the Recycle Bin' },
};

/** What's left on the drive, what takes the room, and when the model leaves the memory. */
export function SpacePage({ m, change }: { m: Mine | null; change: (v: Partial<Mine>) => void }) {
  const { got, problem } = useAsk<{ drives: Drive[]; parts: Part[] }>('/fh/space'), now = link.useValue((l) => l.status?.drive), full = now?.full;
  const drives = got?.drives.map((d) => (now && d.drive === now.drive ? now : d));
  return (
    <div className="pane"><div className="hdr"><h2>Space and memory</h2></div><div className="sheet scroll"><div className="w1">
      {!got || !drives ? problem ? <Miss icon="hard-drives" title="That didn’t load" text={problem} /> : <Wait /> : <>
        <div style={{ marginTop: -16 }}>{drives.map((d) => <Gauge key={d.drive} name={`Space on ${driveName(d)}`} used={d.total - d.free} total={d.total} says={`${size(d.free)} free of ${size(d.total)}`} />)}</div>
        {now && spaceNote(now, true) ? <p className={full ? 'bad' : 'mute'} style={{ marginTop: 10 }}>{spaceNote(now, true)}</p> : null}
        <h3>What takes the room</h3>
        {got.parts.map(({ id, size: n, on }, k) => { const p = PARTS[id], parted = (on?.length ?? 0) > 1 ? on!.map((o) => `${size(o.size)} on ${driveName(o)}`).join(', ') : ''; return <Block key={id} wide end first={!k} label={p.label} info={parted || p.info}><div className="row"><span>{size(n)}</span>{p.open ? <IB icon="folder-open" label={p.says!} onClick={() => show(p.open!)} /> : <span style={{ width: 42 }} />}</div></Block>; })}
      </>}
      {m ? <><h3>Memory</h3>
        <Block wide end first label="Free it when nothing’s being made" info="After 15 minutes, for games and other programs. The next picture starts a little slower"><Sw label="Free it when nothing’s being made" on={m.ease} set={(v) => change({ ease: v })} /></Block></> : null}
    </div></div></div>
  );
}
