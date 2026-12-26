import { useCallback, useEffect, useRef, useState } from 'react';

import { ask, check } from '@/lib/pc';
import { ago } from '@/lib/words';

import { B, Spin } from '../ui/parts';
import { Dialog, say, tell, tellProblem } from '../ui/say';

type One = { folder: string; used: number; now: boolean };
export type Found = { looking: boolean; whole: boolean; found: One[]; others: string[] };

export const pickFolder = (title: string, start = '') => ask<{ folder: string }>('/fh/choose-folder', { json: { title, start }, timeout: 3600000 }).then((r) => r.folder);
/** Makes one Forge the one in use. Says so only when it wasn't chosen on the first page. */
export async function takeForge(folder: string, quiet = false) {
  try {
    await ask('/fh/folder', { json: { folder } });
    if (!quiet) tell('That Forge is used from now on');
    void check();
    return true;
  } catch (e) { tellProblem(e); return false; }
}
export async function chooseForge(quiet = false) {
  const folder = await pickFolder('Choose the folder Forge is in').catch((e) => { tellProblem(e); return ''; });
  return !!folder && takeForge(folder, quiet);
}

/** Every Forge Neo on this PC, as they are found. The PC looks once; asking again looks afresh. */
export function useForges() {
  const [got, setGot] = useState<Found | null>(null), [problem, setProblem] = useState(''), live = useRef(true), next = useRef(0);
  const read = useCallback(async (again = false) => {
    clearTimeout(next.current);
    const r = await ask<Found>('/fh/forges', again ? { json: {} } : {}).catch((e) => { if (live.current) setProblem(say(e, true)); return null; });
    if (!r || !live.current) return;
    setProblem('');
    setGot(r);
    if (r.looking) next.current = window.setTimeout(() => void read(), 600);
  }, []);
  useEffect(() => { live.current = true; void read(); return () => { live.current = false; clearTimeout(next.current); }; }, [read]);
  return { got, problem, again: () => void read(true) };
}
const when = (f: One) => (f.now ? 'In use now' : f.used ? `Last used ${ago(f.used).replace(/^(Just|Today|Yesterday)/, (w) => w.toLowerCase())}` : 'Not used yet');
export const Option = ({ on, pick, title, sub, right }: { on: boolean; pick: () => void; title: string; sub: string; right?: React.ReactNode }) => (
  <div className={`ch ${on ? 'on' : ''}`}><button type="button" role="radio" aria-checked={on} onClick={pick}><span className="ro" /><span className="grow"><b className="cut" title={title}>{title}</b><small className="cut">{sub}</small></span></button>{right}</div>
);
export const ForgeList = ({ list, value, set }: { list: One[]; value: string; set: (folder: string) => void }) => <div role="radiogroup" aria-label="Which Forge Neo">{list.map((f) => (
  <button type="button" key={f.folder} className={`fg ch ${f.folder === value ? 'on' : ''}`} role="radio" aria-checked={f.folder === value} onClick={() => set(f.folder)}>
    <span className="ro" /><span className="grow"><b>{f.folder.split('\\').filter(Boolean).at(-1)}</b><small>{f.folder}</small></span><small>{when(f)}</small>
  </button>
))}</div>;
/** How the look is going, and what it left out. */
export function Looked({ got, again }: { got: Found; again: () => void }) {
  if (got.looking) return <p className="row" role="status" style={{ gap: 12, margin: '18px 0 0' }}><Spin /><span className="mute">Looking on every drive of this PC</span></p>;
  const other = got.others[0];
  return (
    <div className="row" style={{ gap: 14, margin: '14px 0 0', alignItems: 'flex-start' }}>
      <p className="mute grow" style={{ margin: 0, paddingTop: 10, overflowWrap: 'anywhere' }}>{[got.found.length ? '' : 'No Forge Neo was found on this PC’s drives.', other && !got.found.length ? `Another kind of Forge is in ${other}. Forge Heart works with Forge Neo.` : '', got.whole ? '' : 'Some folders weren’t looked in, because it took too long.'].filter(Boolean).join(' ') || 'Somewhere else? Choose a folder.'}</p>
      <B onClick={again}>Look again</B>
    </div>
  );
}

/** Another Forge than the one in use, from the Forge page. */
export function OtherForge({ onClose }: { onClose: () => void }) {
  const { got, problem, again } = useForges(), [picked, setPicked] = useState(''), [busy, setBusy] = useState(false);
  const list = got?.found ?? [], value = picked || list.find((f) => f.now)?.folder || '', change = !!value && !list.find((f) => f.folder === value)?.now;
  const end = (ok: boolean) => { setBusy(false); if (ok) onClose(); };
  return (
    <Dialog title="Which Forge to use" onClose={onClose} wide={620}>
      <div className="scroll" style={{ maxHeight: 420, padding: 2, margin: '4px -2px 0' }}><ForgeList list={list} value={value} set={setPicked} />{problem ? <p className="mute">{problem}</p> : got ? <Looked got={got} again={again} /> : null}</div>
      <div className="q2" style={{ marginTop: 20 }}><B q icon="folder" style={{ marginRight: 'auto', flex: 'none' }} onClick={() => void chooseForge().then(end)}>Choose a folder</B><B q onClick={onClose}>Cancel</B><B l busy={busy} disabled={!change} onClick={() => { setBusy(true); void takeForge(value).then(end); }}>Use this one</B></div>
    </Dialog>
  );
}
