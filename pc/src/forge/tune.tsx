import { useEffect, useRef } from 'react';

import { jobs } from '@/lib/jobs';
import { ask } from '@/lib/pc';
import { ago } from '@/lib/words';

import { Block } from '../ui/fields';
import { B, I, Miss, Spin, Wait } from '../ui/parts';
import { confirm, tell, tellProblem } from '../ui/say';
import { restart } from './forge';

export type Tune = {
  card: string | null; memory?: number; old: boolean; ram: number; fits: boolean; settled: boolean; working: boolean; back: boolean;
  advice: { id: string; name: string; about: string; want: boolean; on: boolean }[];
  doing: { round: number; picture: number } | null;
  last: { at: number; before?: number; after?: number; kept?: boolean; problem?: string; round?: number } | null;
};
const gb = (n: number) => `${Math.ceil(n / 1073741824)} GB`;
const secs = (n: number) => `${n < 10 ? n.toFixed(1) : Math.round(n)} seconds`;
const WRONG: Record<string, string> = {
  memory: 'The card ran out of memory. Close other programs that use it, then try again.',
  'no-start': 'Forge didn’t start or closed partway.',
  'no-picture': 'Forge couldn’t make the picture. Check that it has a model, then try again.',
};

function said(l: NonNullable<Tune['last']>): [string, string] {
  if (l.problem) return ['The check didn’t finish', `${WRONG[l.problem] ?? 'Something went wrong partway.'} ${l.round ? 'That was with the suggestions, so they weren’t kept.' : 'Your options are as they were.'}`];
  const { before = 1, after = 1 } = l, less = Math.round((1 - after / before) * 100), times = `The same picture took ${secs(before)} before and ${secs(after)} with the suggestions`;
  return l.kept ? [`Pictures take ${less}% less time`, `${times}. They’re on now.`] : ['Your options were already as quick', `${times}, so nothing was changed.`];
}

/** Launch options that suit this PC's parts, and a check that keeps them only when they're quicker. */
export function TunePage({ got, set, problem, read }: { got: Tune | null; set: (t: Tune) => void; problem: string; read: () => void }) {
  const was = useRef(false);
  useEffect(() => { if (was.current && got && !got.working && got.last) tell(said(got.last)[0]); was.current = !!got?.working; }, [got]);
  const go = (what: 'use' | 'check' | 'back' | 'cancel') => ask<Tune>('/fh/tune', { json: { do: what }, timeout: 60000 }).then((r) => { set(r); return r; }).catch((e) => { tellProblem(e); read(); return null; });
  const check = () => confirm({ title: 'Check the speed?', text: 'Forge restarts twice and makes the same small landscape three times each way. That takes several minutes, and pictures you send wait until it’s done. The test pictures aren’t kept.', yes: 'Check', onYes: () => void go('check') });
  const use = () => void go('use').then((r) => { if (r) tell('Set. Forge uses them from its next start.', 'Restart Forge', () => void restart()); });
  const busy = jobs.useValue((j) => j.list.some((x) => x.state === 'working' || x.state === 'queued'));
  const n = got?.advice.filter((a) => a.on !== a.want).length ?? 0, d = got?.doing;
  return (
    <div className="pane"><div className="hdr"><h2>Tune for this PC</h2></div><div className="sheet scroll"><div className="w1">
      {!got ? problem ? <Miss title="That didn’t load" text={problem}><B q onClick={read}>Try again</B></Miss> : <Wait /> : <>
        {got.working ? (
          <div className="nw"><div className="row"><Spin /><div className="grow"><h2>{d?.round ? 'Trying it with the suggestions' : 'Timing it as it is now'}</h2><small>{d?.picture ? `Picture ${d.picture} of 3` : 'Starting Forge'}</small></div><B q style={{ flex: 'none' }} onClick={() => void go('cancel')}>Stop the check</B></div>
            <span className="pb" style={{ '--p': `${(((d?.round ?? 0) * 4 + (d?.picture ?? 0)) / 8) * 100}%`, marginTop: 16 } as React.CSSProperties} /></div>
        ) : got.advice.length && n && !got.settled ? (
          <div className="nw"><h2>{n === 1 ? 'One option could suit this PC better' : `${['', '', 'Two', 'Three', 'Four'][n] ?? n} options could suit this PC better`}</h2>
            <p>They change how quickly pictures are made, not how they look. The check makes a picture both ways and keeps the suggestions only if they’re quicker here.</p>
            <div className="q2"><B q style={{ flex: 'none' }} onClick={use}>Use without checking</B><B l style={{ flex: 'none', padding: '0 22px' }} disabled={busy} onClick={check}>Check and keep the faster</B></div></div>
        ) : null}
        {got.last && !got.working ? <Block wide end first label={said(got.last)[0]} info={`${said(got.last)[1]} Checked ${ago(got.last.at).toLowerCase()}.`}>{got.settled ? <B disabled={busy} onClick={check}>Check again</B> : null}</Block> : null}
        <h3>This PC</h3>
        <Block wide end first label={got.card ?? 'No NVIDIA card found'} info={got.card ? `Graphics card${got.memory ? `, ${gb(got.memory)}` : ''}${got.old ? '. Its driver is older than Forge needs' : ''}` : 'The suggestions are for NVIDIA cards, so there are none for this PC.'}>{null}</Block>
        <Block wide end label={gb(got.ram)} info="Memory">{null}</Block>
        {got.advice.length ? <>
          <h3>What suits it</h3>
          {got.advice.map((a, k) => <Block key={a.id} wide end first={!k} label={a.want ? a.name : `${a.name} off`} info={`${a.about}.`}>{a.on === a.want ? <span className="row mute" style={{ gap: 6 }}><I n="check" f="bold" />Set</span> : <span className="mute">{got.settled ? 'No quicker here' : 'Not set'}</span>}</Block>)}
          {!n && !got.last ? <p className="mute" style={{ paddingTop: 10 }}>Everything that suits this PC is already set.</p> : null}
        </> : null}
        {got.back && !got.working ? <><h3>Before</h3><Block wide end first label="Put your old options back" info="As they were before the suggestions"><B onClick={() => void go('back').then((r) => { if (r) tell('Your old options are back from Forge’s next start.', 'Restart Forge', () => void restart()); })}>Put back</B></Block></> : null}
      </>}
    </div></div></div>
  );
}
