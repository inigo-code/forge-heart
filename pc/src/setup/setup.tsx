import { useEffect, useMemo, useState } from 'react';

import { jobs } from '@/lib/jobs';
import { ask, check, link } from '@/lib/pc';
import { left as remaining, size } from '@/lib/words';

import { Facts, sorted, useKnown } from '../forge/extensions';
import type { Packed } from '../forge/extensions';
import { useAsk } from '../forge/forge';
import { ForgeList, Looked, Option, chooseForge, pickFolder, takeForge, useForges } from '../forge/forges';
import { Bar, useHeat } from '../make/stage';
import { fileUrl } from '../ui/files';
import { B, Big, Find, I, Miss, Spin, Sw, Wait } from '../ui/parts';
import { Dialog, confirm, say, tellProblem } from '../ui/say';

type Step = { id: string; state: 'waiting' | 'working' | 'done'; done?: number; total?: number; rate?: number };
type State = { state: 'none' | 'working' | 'paused' | 'failed' | 'done'; problem: string; folder: string | null; model: string | null; version: string | null; picture: string | null; steps: Step[] };
type Look = State & { card: { name: string; memory: number; driver: string; old: boolean } | null; drives: { drive: string; free: number; outside: boolean }[]; folder: string; found: string | null; models: { id: string; name: string; about: string; size: number; page: string }[]; parts: number; packed: Packed[] };
const ART = { start: 'lake', model: 'forest', extras: 'windmill', work: 'bridge' };

/** Everything between a PC without Forge and its first picture. */
export function SetUp({ done }: { done: () => void }) {
  const { got, setGot, problem, read } = useAsk<State>('/fh/setup', 800);
  if (!got) return problem ? <Miss title="Forge Heart isn’t answering" text={problem} /> : <Wait />;
  return got.state === 'none' ? <Plan began={setGot} mine={done} /> : <Work s={got} read={() => void read()} put={setGot} done={done} />;
}
const Shell = ({ art, children, foot, right }: { art: string; children: React.ReactNode; foot: React.ReactNode; right?: React.ReactNode }) => (
  <div className="su"><div className="l"><div className="scroll grow">{children}</div><div className="ft">{foot}</div></div><div className="r0">{right ?? <img src={`/fh/page/art/${art}.webp`} alt="" />}</div></div>
);
const Terms = ({ url }: { url: string }) => <a className="b" href={url} target="_blank" rel="noreferrer">Terms</a>;

function Plan({ began, mine }: { began: (s: State) => void; mine: () => void }) {
  const look = useAsk<Look>('/fh/setup?look'), l = look.got, known = useKnown(), [page, setPage] = useState(0), forges = useForges(), here = forges.got?.found ?? [], [said, setWay] = useState<'new' | 'mine' | null>(null), [which, setWhich] = useState(''), [folder, setFolder] = useState(''), [model, setModel] = useState('illustrious'), [own, setOwn] = useState(''), [packed, setPacked] = useState<Set<string> | null>(null), [extra, setExtra] = useState<Set<string>>(new Set()), [q, setQ] = useState(''), [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  // A Forge that is already here is the likelier wish, until something is chosen.
  const way = said ?? (here.length ? 'mine' : 'new'), mineIs = which || here[0]?.folder || '', use = (ok: boolean) => { if (ok) void check().then(mine); };
  const list = useMemo(() => sorted(known.got ?? [], q), [known.got, q]);
  if (!l) return look.problem ? <Miss title="Forge Heart isn’t answering" text={look.problem} /> : <Wait />;
  const to = folder || l.folder, chosen = packed ?? new Set(l.packed.map((p) => p.id)), drive = l.drives.find((d) => d.drive.toLowerCase() === to.slice(0, 2).toLowerCase()), need = l.parts + (l.models.find((m) => m.id === model)?.size ?? 0) + 1.5e9, tight = !!drive && drive.free < need, best = l.drives.filter((d) => !d.outside).sort((a, b) => b.free - a.free)[0];
  const toggle = (set: (v: Set<string>) => void, from: Set<string>, id: string) => { const n = new Set(from); if (!n.delete(id)) n.add(id); set(n); };
  const choose = () => void pickFolder('Choose where Forge goes', to).then((f) => f && setFolder(/forge/i.test(f) ? f : `${f.replace(/\\$/, '')}\\Forge Heart`)).catch(tellProblem);
  const start = () => { setBusy(true); setProblem(''); ask<State>('/fh/setup', { json: { do: 'begin', folder: to, model, own, extensions: [...extra], packed: [...chosen] } }).then(began).catch((e) => setProblem(say(e, true))).finally(() => setBusy(false)); };
  const back = <B onClick={() => { setProblem(''); setPage(page - 1); }}>Back</B>;
  if (page === 0) {
    const stop = way === 'new' && (!l.card ? 'card' : l.card.old ? 'driver' : null);
    return (
      <Shell art={ART.start} foot={way === 'new' ? <><small style={{ maxWidth: '36ch' }}>Forge and its parts stay in that one folder, so it’s easy to remove.</small><Big disabled={!!stop} onClick={() => setPage(1)}>Next</Big></> : <><span className="grow" />{mineIs ? <B q onClick={() => void chooseForge(true).then(use)}>Choose a folder</B> : null}<Big onClick={() => void (mineIs ? takeForge(mineIs, true) : chooseForge(true)).then(use)}>{mineIs ? 'Use this Forge' : 'Choose a folder'}</Big></>}>
        <h2>Make pictures on your own PC</h2><p>Forge Heart runs Forge Neo, a free image generator by Haoming02. It can install the official version for you.</p>
        <div role="radiogroup" aria-label="Which Forge" style={{ marginTop: 14 }}>
          <Option on={way === 'new'} pick={() => setWay('new')} title="Install Forge Neo" sub={`About ${size(l.parts)}, plus the model you choose next`} />
          <Option on={way === 'mine'} pick={() => setWay('mine')} title="Use the Forge Neo I have" sub={here.length > 1 ? `${here.length} found on this PC` : here[0] ? `Found in ${here[0].folder}` : !forges.got || forges.got.looking ? 'Looking for it on this PC' : 'Choose the folder it’s in'} />
        </div>
        {way === 'mine' ? <div style={{ marginTop: 20 }}>{here.length > 1 ? <ForgeList list={here} value={mineIs} set={setWhich} /> : null}{forges.got ? <Looked got={forges.got} again={forges.again} /> : null}</div> : null}
        {way === 'new' ? <div style={{ marginTop: 20 }}>
          <div className={`ck ${stop ? 'no' : ''}`}><I n={stop ? 'warning-circle' : 'check-circle'} f="fill" /><span>Graphics card</span><b className="cut">{l.card ? `${l.card.name}, ${Math.round(l.card.memory / 1073741824)} GB` : 'No NVIDIA card found'}</b>{stop ? <B onClick={() => void look.read()}>Check again</B> : null}</div>
          <div className="ck"><I n="folder" f="fill" /><span>Install in</span><b className="cut" title={to}>{to}</b><B onClick={choose}>Change</B></div>
          <div className={`ck ${drive && drive.free < l.parts + 1.5e9 ? 'no' : ''}`}><I n={drive && drive.free < l.parts + 1.5e9 ? 'warning-circle' : 'check-circle'} f="fill" /><span>Free space</span><b>{drive ? size(drive.free) : 'Not known'}</b></div>
          {stop ? <p className="why">{stop === 'card' ? <>Forge Neo installs by itself only on NVIDIA cards. For AMD, <a href="https://github.com/Haoming02/sd-webui-forge-classic/tree/neo#installation" target="_blank" rel="noreferrer">its own guide</a> shows the steps by hand.</> : <>Your graphics driver is too old for Forge Neo. <a href="https://www.nvidia.com/drivers" target="_blank" rel="noreferrer">Get the newest one from NVIDIA</a>, restart your PC and open this window again.</>}</p> : null}
        </div> : null}
      </Shell>
    );
  }
  if (page === 1)
    return (
      <Shell art={ART.model} foot={<>{back}<Big disabled={model === 'own' && !own} onClick={() => setPage(2)}>Next</Big></>}>
        <h2>Choose your first model</h2><p>A model is what Forge draws with. You can add more at any time.</p>
        <div role="radiogroup" aria-label="Your first model" style={{ marginTop: 12 }}>
          {l.models.map((m) => <Option key={m.id} on={model === m.id} pick={() => setModel(m.id)} title={m.name} sub={`${m.about}, ${size(m.size)}`} right={<Terms url={m.page} />} />)}
          <Option on={model === 'own'} pick={() => setModel('own')} title="Models I already have" sub={own || 'They stay where they are, nothing is copied'} right={<B onClick={() => void pickFolder('Choose the folder your models are in').then((f) => { if (f) { setOwn(f); setModel('own'); } }).catch(tellProblem)}>{own ? 'Change' : 'Choose folder'}</B>} />
          <Option on={model === 'none'} pick={() => setModel('none')} title="None for now" sub="You can’t make pictures until you add one" />
        </div>
      </Shell>
    );
  return (
    <Shell art={ART.extras} foot={<>{back}{problem ? <small className="bad grow">{problem}</small> : tight ? <small className="bad grow">{`This needs about ${size(need)}, and ${size(drive!.free)} is free on ${drive!.drive}`}</small> : <small className="grow">{`About ${size(l.parts + (l.models.find((m) => m.id === model)?.size ?? 0))} in all`}</small>}{tight && best && best.free > need && best.drive !== drive!.drive ? <B q onClick={() => setFolder(`${best.drive}\\Forge Heart`)}>{`Use ${best.drive}`}</B> : tight ? <B q onClick={choose}>Choose a folder</B> : <Big busy={busy} onClick={start}>Install</Big>}</>}>
      <h2>Add extensions, if you like</h2><p>They give Forge new tools. You can add or remove them later on the Forge page.</p>
      <div style={{ marginTop: 14 }}>
        {l.packed.map((p) => <div className="ch" key={p.id}><p className="grow"><b>{p.name}</b><small>{p.about}</small></p><Sw label={p.name} on={chosen.has(p.id)} set={() => toggle((v) => setPacked(v), chosen, p.id)} /></div>)}
        <Find value={q} set={setQ} placeholder="Search Forge Neo’s list of extensions" style={{ width: '100%', margin: '18px 0 6px' }} />
        {!known.got ? known.problem ? <p className="why">{known.problem} You can also add them later.</p> : <Wait /> : list.slice(0, q ? 60 : 24).map((e, i) => <div className={`set ${i ? '' : 'z'}`} key={e.url}><p className="grow"><b>{e.name}</b><small className="two-lines">{e.about}</small><Facts e={e} /></p><Sw label={e.name} on={extra.has(e.url)} set={() => toggle(setExtra, extra, e.url)} /></div>)}
      </div>
    </Shell>
  );
}

const NAMES: Record<string, string> = { tools: 'Tools to install with', forge: 'Forge Neo, from its official page', python: 'Python, only for Forge', torch: 'PyTorch, which runs the graphics card', rest: 'The rest of Forge', extensions: 'Your extensions', picture: 'A first picture, to see that it all works' };
const WRONG: Record<string, [string, string]> = {
  offline: ['No connection', 'Check your internet and try again. What’s already downloaded is kept.'],
  'no-room': ['Not enough room', 'Make some room on that drive, or start over and choose another folder.'],
  'old-driver': ['Your graphics driver is too old', 'Forge Neo needs a newer one from NVIDIA. Install it, restart your PC and open this window again.'],
  'no-card': ['Forge can’t use this graphics card', 'It may be too old for Forge Neo, or its driver needs an update from NVIDIA.'],
  memory: ['Out of graphics memory', 'Forge is installed, but the first picture was too much for the card. Close other programs that use it, then try again.'],
  'no-model': ['No model was found', 'Forge is installed, but there is no model in that folder. Start over and choose another.'],
  'no-start': ['Forge didn’t start', 'It’s installed, but it didn’t open. Try once more.'],
  'no-picture': ['The first picture didn’t work out', 'Forge is installed and running. Try once more.'],
  'in-use': ['Its files are in use', 'Another program is holding on to them, perhaps a virus checker. Try again in a moment.'],
  blocked: ['Something stopped it', 'Windows or a virus checker didn’t allow a file. Allow it there, then try again.'],
  damaged: ['A download arrived damaged', 'It was thrown away. Try again.'],
  'bad-folder': ['That folder can’t be used', 'Start over and choose one with plain letters in its name.'],
};
function Work({ s, read, put, done }: { s: State; read: () => void; put: (s: State) => void; done: () => void }) {
  const [log, setLog] = useState(false), say_ = (what: string) => ask<State>('/fh/setup', { json: { do: what } }).then(put).catch(tellProblem), on = s.state === 'working', wrong = s.state === 'failed' ? (WRONG[s.problem] ?? ['That didn’t work', 'Try again. What’s already downloaded is kept.']) : null;
  const job = jobs.useValue((j) => j.list.find((x) => x.id === s.picture) ?? null), last = s.steps.at(-1), first = last?.id === 'picture' && last.state !== 'waiting', shot = job?.images[0]?.key, heat = useHeat(job && (job.state === 'working' || job.state === 'queued') ? job : null), preview = jobs.useValue((j) => (job && j.now?.id === job.id ? j.now.preview : null));
  // Only what is being downloaded now can be told in minutes.
  const left = s.steps.flatMap((x) => (x.state === 'working' && x.total && x.rate && x.rate > 1e5 ? [(x.total - (x.done ?? 0)) / x.rate] : [])), over = s.state === 'done';
  useEffect(() => { if (over && !s.steps.some((x) => x.id === 'picture')) read(); }, [over]); // eslint-disable-line react-hooks/exhaustive-deps
  const finish = () => void ask('/fh/setup', { json: { do: 'forget' } }).then(check).then(done).catch(tellProblem);
  const start = () => confirm({ title: 'Start over?', text: 'You choose the folder, the model and the extensions again. What’s already downloaded is kept.', yes: 'Start over', onYes: () => void say_('forget') });
  const title = over ? (shot ? 'Your first picture' : 'Forge is installed') : wrong ? wrong[0] : first ? 'Your first picture' : on ? 'Installing' : 'Paused';
  const text = over ? (shot ? 'It works: Forge, your graphics card and the model.' : 'Add a model next, on the Models page or from Civitai.') : wrong ? wrong[1] : first ? 'Forge is installed and running. It’s making one picture to check your graphics card and the model.' : on ? `${left.length ? `${remaining(Math.max(...left))} for this download. ` : ''}You can close this window, it keeps going.` : 'Go on whenever you like. What’s already downloaded is kept.';
  return (
    <>
      <Shell art={ART.work} right={first && (shot || preview) ? <div className="one"><div className="pv0">{shot ? <img src={fileUrl(shot)} alt="Your first picture" /> : <img className="soft" src={preview!} alt="The picture as it forms" />}</div>{shot ? null : <div className="dn"><Bar at={heat.at} /><div className="w"><p><b>{heat.title}</b><small>{heat.text}</small></p></div></div>}</div> : undefined}
        foot={over ? <><small style={{ maxWidth: '34ch' }}>{shot ? 'It’s kept with your pictures.' : ''}</small><Big onClick={finish}>{shot ? 'Start making pictures' : 'Open Forge Heart'}</Big></> : <><B icon="list" onClick={() => setLog(true)}>Show details</B>{on ? null : <B onClick={start}>Start over</B>}{on ? <Big q onClick={() => void say_('pause')}>Pause</Big> : <Big onClick={() => void say_('go')}>{wrong ? 'Try again' : 'Go on'}</Big>}</>}>
        <h2>{title}</h2><p>{text}</p>
        <div style={{ marginTop: 16 }} aria-live="polite">{s.steps.map((x) => { const now = x.state === 'working' && on; return (
          <div key={x.id} className={`sp ${x.state === 'done' ? 'ok' : now ? 'now' : 'to'}`}>{x.state === 'done' ? <I n="check-circle" f="fill" /> : now ? <span className="hold"><Spin /></span> : <I n="circle" />}<p>{x.id === 'model' ? s.model : x.id === 'forge' && s.version && x.state === 'done' ? `Forge Neo ${s.version}, from its official page` : NAMES[x.id]}{now && x.total ? <><span className="pb" style={{ '--p': `${Math.min(100, ((x.done ?? 0) / x.total) * 100)}%` } as React.CSSProperties} /><small>{`${size(x.done ?? 0)} of ${size(x.total)}${x.rate && x.rate > 1e5 ? `, ${(x.rate / 1048576).toFixed(1)} MB a second` : ''}`}</small></> : null}</p></div>); })}</div>
      </Shell>
      {log ? <Log close={() => setLog(false)} /> : null}
    </>
  );
}
function Log({ close }: { close: () => void }) {
  const { got } = useAsk<{ lines: string[] }>('/fh/setup/log', 1500);
  return <Dialog title="Details" onClose={close} wide={780}><p>What the installers themselves are saying.</p><pre className="log scroll sel">{got ? got.lines.join('\n') || 'Nothing yet' : ''}</pre><div className="q2" style={{ marginTop: 18 }}><B q onClick={close}>Close</B></div></Dialog>;
}
export const settingUp = (l: ReturnType<typeof link.get>) => !!l.status && (l.status.found === false || ['working', 'paused', 'failed', 'done'].includes(l.status.setup ?? 'none'));
