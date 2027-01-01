import { memo, useCallback, useEffect, useMemo, useState } from 'react';

import { readInfo } from '@/lib/infotext';
import { busy, forgetJob, jobs, stopJob, takenOut, useBefore } from '@/lib/jobs';
import { useGone } from '@/lib/latest';
import { make, setPictures, useCore } from '@/lib/make';
import { forgeOn, link } from '@/lib/pc';
import { isFav, removed, stars, viewing } from '@/lib/pictures';
import type { Seen } from '@/lib/pictures';
import type { Job, Picture, Stroke } from '@/lib/types';
import { held, left, many, took } from '@/lib/words';

import { again, bin, changeIt, copyPicture, copyText, favourite, infoOf, makeNext, power, show, takeOut, toImage, toUpscale, tryAgain } from '~/acts';
import { left as leftOn, ui } from '~/state';
import { Canvas, Compare } from '~/ui/canvas';
import type { Tool } from '~/ui/canvas';
import { Img, addPictures, drag, fileUrl, sourceUrl } from '~/ui/files';
import { useLight } from '~/ui/glow';
import { comeIn } from '~/ui/motion';
import { B, I, IB, Miss, Seg, Spin } from '~/ui/parts';
import { Menu } from '~/ui/pick';
import { jobProblem, tell, tellProblem } from '~/ui/say';

import { Latest } from './latest';

type Made = Picture & { job: Job };
/** Every picture still there from the jobs the helper remembers, newest first. */
function useMade(): Made[] {
  const list = jobs.useValue((j) => j.list), out = removed.useValue((r) => r.keys);
  return useMemo(() => list.flatMap((job) => job.images.filter((i) => !out.has(i.key)).map((i) => ({ ...i, job }))), [list, out]);
}
export const pictureMenu = (p: Seen) => [
  { label: 'Use its settings', icon: 'hammer', on: () => void again(p) },
  { label: 'Copy the picture', icon: 'copy', on: () => void copyPicture(p.key) },
  { label: 'Copy its settings', icon: 'clipboard-text', on: () => void infoOf(p).then((t) => copyText(t, 'Settings copied')).catch(tellProblem) },
  { label: 'Show in folder', icon: 'folder-open', on: () => show({ key: p.key }) },
  { label: 'Delete', icon: 'trash', danger: true, on: () => void bin([p]) },
];
export function openViewer(items: Seen[], key: string, on?: { from: string; more: () => void; left: (key: string) => void }) {
  leftOn.on = on?.left ?? ((k) => ui.set({ picked: k, paint: false }));
  viewing.set({ items, at: Math.max(0, items.findIndex((i) => i.key === key)), title: '', more: on?.more ?? null, from: on?.from });
  ui.set({ full: true });
}

/** What was made, and what went wrong, newest first. */
type Past = { key: string; p: Made } | { key: string; bad: Job };
const badKey = (j: Job) => `job:${j.id}`;

const sayGone = () => tell('The picture that was here is no longer on this PC');
export function Stage() {
  const page = make.useValue((m) => m.page), sources = make.useValue((m) => m.pictures), ups = make.useValue((m) => m.upscale.pictures), paint = ui.useValue((u) => u.paint), picked = ui.useValue((u) => u.picked);
  const live = jobs.useValue((j) => j.list.find((x) => x.state === 'working') ?? j.list.filter((x) => x.state === 'queued').at(-1) ?? null), latest = jobs.useValue((j) => j.list.find((x) => !busy(x) && !takenOut(x)) ?? null), bad = jobs.useValue((j) => (picked?.startsWith('job:') ? j.list.find((x) => badKey(x) === picked) ?? null : null)), on = link.useValue(forgeOn), beside = ui.useValue((u) => u.panel.length > 0);
  const made = useMade(), one = made.find((p) => p.key === picked) ?? (live ? null : made[0] ?? null);
  const seed = one?.info ? Number(readInfo(one.info).values.Seed) : NaN;
  useEffect(() => { if (Number.isInteger(seed) && seed >= 0 && make.get().lastSeed !== seed) make.set({ lastSeed: seed }); }, [seed]);
  useGone(sayGone);
  const seen = jobs.useValue((s) => (live && !one && s.now?.id === live.id ? s.now.preview : null));
  useLight('make', one ? fileUrl(one.key, 240) : seen);
  if (page === 'image' && !sources.length) return <div className="st"><div className="see"><div className="fit"><Miss icon="image" title="Choose a picture to start from" text="Redraw it, repaint a part of it, or sketch over it. You can also drop one here."><B q icon="image" onClick={() => addPictures(setPictures)}>Choose a picture</B><Latest onPick={(p) => setPictures([p])} /></Miss></div></div></div>;
  if (page === 'image' && paint) return <Painting />;
  if (page === 'upscale' && paint && ups[0] && !live) return <div className="st"><div className="see"><Canvas source={ups[0]} strokes={[]} /></div><div className="dn"><div className="w"><p><b>{ups.length > 1 ? `The first of ${many(ups.length, 'picture')}` : 'Ready to enlarge'}</b><small>{`${ups[0].width} × ${ups[0].height}`}</small></p></div></div></div>;
  // The one that just went wrong, until something newer or older is looked at.
  const wrong = bad ?? (!picked && !live && latest && !latest.images.length && (latest.state === 'failed' || latest.state === 'stopped') ? latest : null);
  // With Forge off, what waits stands in the strip, and here is what to press.
  const idle = live?.state === 'queued' && !on;
  const shape = one ? one.width / one.height : live ? (live.width ?? 1) / (live.height ?? 1) : 1;
  return (
    <div className={`st ${shape < 1.02 && (one || live) && !wrong ? 'stand' : ''} ${beside || page === 'image' ? '' : 'lone'}`}>
      {page === 'image' && sources.length === 1 ? <div className="tb"><PaintOrResult /></div> : null}
      {wrong ? <Wrong job={wrong} live={idle ? null : live} /> : idle && !one ? <Nothing /> : live && !one ? <Live job={live} /> : one ? <Done p={one} all={made} live={idle ? null : live} /> : <Nothing />}
    </div>
  );
}
const PaintOrResult = () => { const paint = ui.useValue((u) => u.paint), paints = make.useValue((m) => m.mode === 'sketch' || m.mode === 'inpaint' || m.mode === 'inpaint_sketch'); return <Seg label="What to look at" items={[[paints ? 'Paint' : 'Picture', 'p'], ['Result', 'r']]} value={paint ? 'p' : 'r'} set={(v) => ui.set({ paint: v === 'p' })} />; };

function Nothing() {
  const on = link.useValue(forgeOn), state = link.useValue((l) => l.state), forge = link.useValue((l) => l.status?.forge), pending = ui.useValue((u) => u.pending), waiting = jobs.useValue((j) => j.list.filter((x) => x.state === 'queued').length), [asked, setAsked] = useState(false);
  if (state === 'looking' || (!forge && state === 'on')) return <div className="see"><div className="fit"><Spin /></div></div>;
  if (on) return <div className="see"><div className="fit"><Miss icon="hammer" title="Nothing made yet" text="Say what to make, then press Generate." /></div></div>;
  if (state === 'off') return <div className="see"><div className="fit"><div className="off"><I n="plugs" f="fill" /><h2>Forge Heart isn’t answering</h2><p>Close this window and open it again.</p></div></div></div>;
  const starting = forge?.state === 'starting';
  return (
    <div className="see"><div className="fit"><div className="off"><I n="desktop-tower" f="fill" />
      <h2>{starting ? 'Forge is starting' : forge?.state === 'stopping' ? 'Forge is stopping' : forge?.failed ? 'Forge closed while starting' : 'Forge is off'}</h2>
      <p>{starting ? `${pending || waiting === 1 ? 'Your picture starts as soon as it’s ready. ' : waiting ? 'Your pictures start as soon as it’s ready. ' : ''}${forge.seconds && forge.seconds > 3 ? `${took(forge.seconds)} so far.` : 'It takes about a minute.'}` : forge?.failed ? 'Try once more. If it keeps closing, repair it on the Forge page.' : waiting ? `${many(waiting, 'waiting picture')} ${waiting === 1 ? 'goes' : 'go'} on once it’s started.` : 'It takes about a minute to start. Everything you set here is kept.'}</p>
      {starting || forge?.state === 'stopping' ? <div style={{ marginTop: 20 }}><Spin /></div> : <button type="button" className="big" disabled={asked} onClick={() => { setAsked(true); void power('start').finally(() => setAsked(false)); }}>{asked ? <Spin /> : null}Start Forge</button>}
    </div></div></div>
  );
}

const act = (id: string, what: 'stop' | 'skip') => () => void stopJob(id, what).catch(tellProblem);
/** The bar heats from straw to blue as the picture forms, the way steel colours as a smith tempers it. */
export function useHeat(job: Job | null) {
  const p = jobs.useValue((s) => (job && s.now?.id === job.id ? s.now.progress : null)), waiting = jobs.useValue((s) => s.list.filter((j) => j.state === 'queued').length), status = link.useValue((l) => l.status), [most, setMost] = useState({ id: '', at: 0 });
  const part = Math.min(1, Math.max(0, p?.progress ?? 0)), id = job?.id ?? '';
  // It never cools: a second pass recounts, and the bar would jump back.
  // Nor does it empty at the end, while Forge finishes the picture and says nothing.
  useEffect(() => setMost((m) => (m.id !== id || part > m.at || (part > 0 && m.at - part > 0.5) ? { id, at: part } : m)), [id, part]);
  const queued = job?.state === 'queued', stuck = queued ? held(status, true) : null, steps = p?.steps ?? 0, on = !queued && part > 0 && steps > 0, extras = job?.kind === 'extras', begun = jobs.useValue((s) => !!job && s.now?.id === job.id && s.now.begun);
  const before = useBefore(job), rest = stuck ? stuck.text : queued ? null : on ? (p?.eta != null ? left(p.eta) : 'Working out how long it takes') : begun ? 'A few seconds left' : extras ? 'Large pictures take a minute or two' : before;
  return {
    step: on ? Math.min(steps, (p?.step ?? 0) + 1) : 0, steps, big: extras ? 'Upscaling' : 'Making your picture',
    at: most.id === id ? most.at * 100 : 0, title: stuck ? stuck.title : queued ? 'Waiting its turn' : extras ? 'Upscaling' : on ? `Step ${Math.min(steps, (p?.step ?? 0) + 1)} of ${steps}` : begun ? 'Finishing' : 'Getting ready',
    text: [rest, (p?.rounds ?? 0) > 1 ? `part ${(p?.round ?? 0) + 1} of ${p?.rounds}` : null, waiting && !queued ? `${waiting} waiting` : null].filter(Boolean).join(', '),
  };
}
export const Bar = ({ at }: { at: number }) => <div className={`bar ${at ? '' : 'none'}`} role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(at)} style={{ '--p': `${at}%` } as React.CSSProperties} />;
/** The picture so far. Each new look at it comes in over the last one, and the last of them waits under the finished picture. */
const formed = { id: '', src: '' };
function Forming({ id, src }: { id: string; src: string }) {
  const [two, setTwo] = useState([{ n: 0, src }]);
  if (two.at(-1)!.src !== src) setTwo([two.at(-1)!, { n: two.at(-1)!.n + 1, src }]);
  useEffect(() => { Object.assign(formed, { id, src }); }, [id, src]);
  return two.map((x) => <img key={x.n} ref={comeIn} src={x.src} alt={x.src === src ? 'The picture so far' : ''} />);
}
function Live({ job }: { job: Job }) {
  const h = useHeat(job), preview = jobs.useValue((s) => (s.now?.id === job.id ? s.now.preview : null)), w = job.width ?? 1024, t = job.height ?? 1024;
  return (
    <>
      <div className="see"><div className="fit">{preview ? <div className="shot" style={{ aspectRatio: `${w}/${t}`, width: `min(100cqw, ${(w / t) * 100}cqh)` }}><Forming key={job.id} id={job.id} src={preview} /></div> : <div className="off"><I n="hammer" f="fill" /></div>}</div></div>
      <div className="dn"><div className="w">{h.step ? <span className="stp" aria-hidden>{h.step}<small>of {h.steps}</small></span> : null}<p><b>{h.step ? h.big : h.title}</b><small className="cut">{h.text}</small></p>{job.state === 'working' && job.count > 1 ? <B onClick={act(job.id, 'skip')}>Skip</B> : null}{job.state === 'queued' ? <B icon="x" onClick={() => void takeOut(job)}>Take it out</B> : <B icon="stop" fill onClick={act(job.id, 'stop')}>Stop</B>}</div></div>
    </>
  );
}
function Wrong({ job, live }: { job: Job; live: Job | null }) {
  const [title, text] = job.state === 'stopped' ? ['Stopped', 'Nothing was kept from this one.'] : jobProblem(job.problem);
  return <><div className="see"><div className="fit"><Miss icon={job.state === 'stopped' ? 'stop-circle' : 'warning'} title={title} text={text}><div style={{ display: 'flex', gap: 10 }}>{job.asked ? <><B l onClick={() => void tryAgain(job)}>Try again</B><B q onClick={() => void changeIt(job)}>Change it</B></> : null}<B q onClick={() => void forgetJob(job.id).then(() => ui.set({ picked: null })).catch(tellProblem)}>Clear it</B></div></Miss></div></div>{job.prompt || live ? <div className="dn"><div className="w"><p><small className="two-lines">{job.prompt}</small></p>{live ? <B onClick={() => ui.set({ picked: null })}>Show the one being made</B> : null}</div></div> : null}</>;
}
function Done({ p, all, live }: { p: Made; all: Made[]; live: Job | null }) {
  const source = p.job.source, fav = stars.useValue((s) => isFav(p, s)), [compare, setCompare] = useState(true), [lost, setLost] = useState('');
  const v = p.info ? readInfo(p.info).values : null, a = source ? sourceUrl({ ref: source }) : '', sides = !!source && compare && lost !== a, group = p.job.images.length > 1 ? all.filter((x) => x.job.id === p.job.id) : [];
  const facts = [`${p.width} × ${p.height}`, v?.Steps ? `${v.Steps} steps` : null, v?.Sampler, v?.Seed ? `seed ${v.Seed}` : null].filter(Boolean).join(', ');
  const time = p.took ? took(p.took) : p.job.started && p.job.ended ? took(p.job.ended - p.job.started) : null;
  return (
    <>
      <div className="see" {...drag(p)}>
        {sides ? <><Compare a={a} b={fileUrl(p.key)} ratio={p.width / p.height} /><Img src={a} style={{ display: 'none' }} onGone={() => setLost(a)} /></> : <Canvas source={{ ref: { key: p.key }, width: p.width, height: p.height }} strokes={[]} under={formed.id === p.job.id && p.job.images.length === 1 ? formed.src : fileUrl(p.key, 240)} onOpen={() => openViewer(all, p.key)} />}
      </div>
      {group.length > 1 ? <div className="grp" style={{ display: 'flex', gap: 8, justifyContent: 'center', padding: '0 16px 14px', flex: 'none' }}>{group.map((g) => <button type="button" key={g.key} className="t" aria-current={g.key === p.key} aria-label="Look at this one" style={{ width: 54, height: 54 }} onClick={() => ui.set({ picked: g.key })}><Img src={fileUrl(g.key, 240)} /></button>)}</div> : null}
      <div className="dn">
        
        <div className="w">
          <p><b>{sides ? 'Before and after' : time ? `Finished in ${time}` : 'Finished'}</b><small className="cut" title={facts}>{sides && time ? `Took ${time}, ${facts}` : facts}</small></p>
          {live ? <B onClick={() => ui.set({ picked: null })}>Show the one being made</B> : p.job.kind === 'extras' ? <>{source && lost !== a ? <IB icon="square-split-horizontal" label="Before and after" on={compare} onClick={() => setCompare(!compare)} /> : null}<B icon="folder-open" onClick={() => show({ key: p.key })}>Show in folder</B></> : <><B icon="paint-brush" onClick={() => void toImage(p)}>To Image</B><B icon="frame-corners" onClick={() => void toUpscale(p)}>Upscale</B></>}
          <span className="ics"><IB icon="star" label={fav ? 'Take out of Favourites' : 'Add to Favourites'} aria-pressed={fav} fill={fav} lit={fav} onClick={() => void favourite([p], !fav)} /><IB icon="arrows-out" label="Fill the window" onClick={() => openViewer(all, p.key)} /><Menu icon="dots-three-outline" label="More" items={[...(p.job.asked ? [{ label: 'Make another', icon: 'arrows-clockwise', on: () => void tryAgain(p.job) }] : []), ...pictureMenu(p)]} /></span>
        </div>
      </div>
    </>
  );
}

const COLOURS = ['#ffffff', '#0b1117', '#7f8a93', '#b5402f', '#d98a3d', '#e9cf6b', '#5d8f4e', '#3f8f9c', '#3d5fa8', '#7a559c', '#c77a9b', '#8a5a3c', '#f0c9a8'];
function Painting() {
  const pictures = make.useValue((m) => m.pictures), strokes = make.useValue((m) => m.strokes), mode = make.useValue((m) => m.mode), invert = useCore('img2img', 'inpainting_mask_invert');
  const [tool, setTool] = useState<Tool>('brush'), [brush, setBrush] = useState(0.08), [color, setColor] = useState('#ffffff'), [undone, setUndone] = useState<{ after: number; stroke: Stroke }[]>([]);
  const one = pictures[0]!, batch = pictures.length > 1, paints = !batch && (mode === 'sketch' || mode === 'inpaint' || mode === 'inpaint_sketch'), sketch = mode === 'sketch' || mode === 'inpaint_sketch';
  const set = (s: Stroke[]) => make.set({ strokes: s }), redo = undone.at(-1)?.after === strokes.length ? undone.at(-1)! : null, inverse = invert.value !== invert.field?.choices?.[0]?.[1];
  const [title, text] = batch ? [many(pictures.length, 'picture'), 'Each one is redrawn by itself'] : !paints ? [mode === 'inpaint_upload' ? 'The mask says what changes' : 'The whole picture is redrawn', `${one.width} × ${one.height}`] : [sketch ? 'Paint what should be there' : inverse ? 'Everything but the marked part changes' : 'Paint over what should change', 'Scroll to zoom, hold space to move, [ and ] change the brush'];
  return (
    <div className="st">
      <div className="tb">
        {paints ? (
          <>
            <IB icon="paint-brush" label="Brush" on={tool === 'brush'} onClick={() => setTool('brush')} /><IB icon="eraser" label="Eraser" on={tool === 'eraser'} onClick={() => setTool('eraser')} />
            <input type="range" className="size" aria-label="Brush size" title="Brush size" min={0.5} max={40} step={0.5} value={brush * 100} onChange={(e) => setBrush(Number(e.target.value) / 100)} />
            {sketch ? <><span className="sep" /><input type="color" list="paints" aria-label="Brush colour" title="Brush colour" value={color} onChange={(e) => { setColor(e.target.value); setTool('brush'); }} style={{ width: 36, height: 36, border: 0, background: 'none', padding: 0, margin: '0 4px' }} /><datalist id="paints">{COLOURS.map((c) => <option key={c} value={c} />)}</datalist></> : null}
            <span className="sep" />
            <IB icon="arrow-counter-clockwise" label="Undo" disabled={!strokes.length} onClick={() => { setUndone([...(redo ? undone : []), { after: strokes.length - 1, stroke: strokes.at(-1)! }]); set(strokes.slice(0, -1)); }} />
            <IB icon="arrow-clockwise" label="Redo" disabled={!redo} onClick={() => { setUndone(undone.slice(0, -1)); set([...strokes, redo!.stroke]); }} />
            {mode === 'inpaint' ? <IB icon="selection-inverse" label={inverse ? 'Repaint only what’s marked' : 'Repaint everything but what’s marked'} on={inverse} onClick={() => invert.set(invert.field?.choices?.[inverse ? 0 : 1]?.[1] ?? null)} /> : null}
            <IB icon="broom" label="Clear the paint" disabled={!strokes.length} onClick={() => set([])} />
          </>
        ) : null}
        <IB icon="image" label="Change the picture" onClick={() => addPictures(setPictures)} /><IB icon="trash" label={batch ? 'Remove the pictures' : 'Remove the picture'} onClick={() => setPictures([])} />
        {batch ? null : <PaintOrResult />}
      </div>
      <div className="see"><Canvas key={sourceUrl(one)} source={one} strokes={paints ? strokes : []} onStrokes={paints ? set : undefined} tool={tool} brush={brush} setBrush={setBrush} color={sketch ? color : null} /></div>
      <Under title={title} text={text} />
    </div>
  );
}
function Under({ title, text }: { title: string; text: string }) {
  const live = jobs.useValue((j) => j.list.find((x) => x.state === 'working') ?? null);
  return <div className="dn"><div className="w"><p><b>{title}</b><small className="cut">{text}</small></p>{live ? <B onClick={() => ui.set({ paint: false, picked: null })}>Show the one being made</B> : null}</div></div>;
}

const phone = (j: Job) => (j.by && j.by.id !== 'pc' ? <span className="ph1" title={`From ${j.by.name}`}><I n="device-mobile" /></span> : null);
const Small = memo(function Small({ p, here, look }: { p: Made; here: boolean; look: (key: string) => void }) {
  return <button type="button" className="t" aria-current={here} aria-label="Look at this picture" title={p.job.prompt.slice(0, 200)} style={{ height: Math.round(Math.min(118, Math.max(52, (84 * p.height) / p.width))) }} onClick={() => look(p.key)} {...drag(p)}><Img src={fileUrl(p.key, 240)} />{phone(p.job)}</button>;
});
/** The one being made. It changes every second, and nothing else in the strip does. */
function Making({ job, here }: { job: Job; here: boolean }) {
  const h = useHeat(job), preview = jobs.useValue((s) => (s.now?.id === job.id ? s.now.preview : null));
  return <button type="button" className="t" aria-current={here} aria-label={`${h.title}. Look at it`} title={job.prompt.slice(0, 200)} style={{ height: 78, background: 'var(--up)' }} onClick={() => ui.set({ picked: null, paint: false })}>{preview ? <img src={preview} alt="" /> : <span style={{ display: 'grid', placeItems: 'center', height: '100%', color: 'var(--mute)' }}><I n="hammer" f="fill" /></span>}<span style={{ position: 'absolute', left: 0, right: 0, bottom: 0 }}><Bar at={h.at} /></span></button>;
}

/** What waits, and what was just made. A phone in the corner marks what a phone sent. */
export function Strip() {
  const list = jobs.useValue((j) => j.list), picked = ui.useValue((u) => u.picked), paint = ui.useValue((u) => u.paint), page = make.useValue((m) => m.page), on = link.useValue(forgeOn), made = useMade(), queued = list.filter((j) => j.state === 'queued').reverse(), live = list.find((j) => j.state === 'working') ?? null;
  const past = useMemo(() => list.flatMap((j): Past[] => (j.state === 'failed' && !j.images.length ? [{ key: badKey(j), bad: j }] : made.filter((p) => p.job === j).map((p) => ({ key: p.key, p })))), [list, made]);
  const look = useCallback((key: string) => ui.set({ picked: key, paint: false }), []);
  const cut = list.find((j) => !busy(j) && !takenOut(j)), stopped = cut?.state === 'stopped' && !cut.images.length; // it has no place here, so nothing is marked
  const now = picked ?? (live || stopped || (queued.length && !on) || (page !== 'text' && paint) ? null : past[0]?.key);
  return (
    <aside className="strip scroll" aria-label="Waiting and done">
      {live ? <><small>Making</small><Making job={live} here={!picked && !(page !== 'text' && paint)} /></> : null}
      {queued.length ? <><small>Waiting</small>{queued.map((j, k) => <Menu key={j.id} look="t w0" title={j.prompt.slice(0, 200) || 'Upscale'} label={`Waiting: ${j.prompt.slice(0, 80) || 'a picture to enlarge'}`} items={[...(k ? [{ label: 'Make this one next', icon: 'skip-forward', on: () => void makeNext(j) }] : []), { label: 'Take it out', icon: 'x', on: () => void takeOut(j) }]}><I n="clock" />{phone(j)}</Menu>)}</> : null}
      {past.length ? <small>Done</small> : null}
      {past.slice(0, 40).map((x) => ('p' in x ? <Small key={x.key} p={x.p} here={x.key === now} look={look} /> : <button type="button" key={x.key} className="t w0" aria-current={x.key === now} title={x.bad.prompt.slice(0, 200) || 'Upscale'} aria-label={`${jobProblem(x.bad.problem)[0]}. See why`} onClick={() => look(x.key)}><span className="bad"><I n="warning" /></span>{phone(x.bad)}</button>))}
    </aside>
  );
}
