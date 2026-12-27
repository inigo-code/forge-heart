import { link } from '@/lib/pc';
import type { Drive } from '@/lib/types';
import { PARTS, driveName, partNote, size, spaceNote } from '@/lib/words';
import type { Part } from '@/lib/words';

import { show } from '../acts';
import { Block } from '../ui/fields';
import { IB, Miss, Sw, Wait } from '../ui/parts';
import { Gauge, useAsk } from './forge';
import type { Mine } from './forge';

/** The ones that can be opened, and what the button says. */
const OPEN: Partial<Record<Part['id'], string>> = { pictures: 'Open the pictures folder', models: 'Open the models folder', bin: 'Open the Recycle Bin' };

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
        {got.parts.map((p, k) => <Block key={p.id} wide end first={!k} label={PARTS[p.id][0]} info={partNote(p)}><div className="row"><span>{size(p.size)}</span>{OPEN[p.id] ? <IB icon="folder-open" label={OPEN[p.id]!} onClick={() => show({ what: p.id })} /> : <span style={{ width: 42 }} />}</div></Block>)}
      </>}
      {m ? <><h3>Memory</h3>
        <Block wide end first label="Free it when nothing’s being made" info="After 15 minutes, for games and other programs. The next picture starts a little slower"><Sw label="Free it when nothing’s being made" on={m.ease} set={(v) => change({ ease: v })} /></Block></> : null}
    </div></div></div>
  );
}
