import { useEffect, useLayoutEffect, useRef, useState } from 'react';

import { busy, jobs, stopJob } from '@/lib/jobs';
import { ask, link } from '@/lib/pc';
import { many, took } from '@/lib/words';

import { show } from './acts';
import type { Mine } from './forge/forge';
import { shell } from './shell';
import { Bar, useHeat } from './make/stage';
import { Img, fileUrl } from './ui/files';
import { B, I, IB } from './ui/parts';
import { jobProblem } from './ui/say';

const opened = Date.now() / 1000 - 3;

/** The small window above the clock: what a phone is having made, for when the big one is closed. */
export function Corner() {
  const list = jobs.useValue((j) => j.list), read = jobs.useValue((j) => j.read), preview = jobs.useValue((j) => j.now), forge = link.useValue((l) => l.status?.forge);
  const [picture, setPicture] = useState<boolean | null>(null), [over, setOver] = useState(false), box = useRef<HTMLDivElement>(null);
  const live = list.find((j) => j.state === 'working') ?? (forge?.state === 'off' ? null : list.filter((j) => j.state === 'queued').at(-1)) ?? null, heat = useHeat(live);
  const since = list.filter((j) => !busy(j) && (j.ended ?? 0) > opened), last = since[0] ?? null, made = since.flatMap((j) => j.images), starting = forge?.state === 'starting', from = forge?.by && forge.by.id !== 'pc' ? forge.by.name : null;
  useEffect(() => { ask<Mine>('/fh/mine').then((m) => setPicture(m.corner_picture)).catch(() => setPicture(true)); }, []);
  // It leaves by itself a little after the last thing is done, but not from under the pointer.
  const rest = !live && !starting, wrong = !!last && !last.images.length && last.state === 'failed';
  useEffect(() => {
    if (!rest || over || !read || !forge) return;
    const t = setTimeout(() => shell({ do: 'close' }), wrong ? 20000 : 8000);
    return () => clearTimeout(t);
  }, [rest, over, wrong, read, !!forge]);
  const known = !!forge && read && picture !== null;
  useLayoutEffect(() => {
    if (!known || !box.current) return;
    const tell = () => shell({ height: Math.ceil(box.current!.getBoundingClientRect().height) }), o = new ResizeObserver(tell);
    tell(); // nothing is watched while the window is still hidden
    o.observe(box.current);
    return () => o.disconnect();
  }, [known]);
  if (!known) return null;
  const eye = (now: boolean) => { setPicture(now); ask('/fh/mine', { json: { corner_picture: now } }).catch(() => {}); };
  const done = made[0], problem = wrong ? jobProblem(last.problem) : null;
  const spent = last?.started && last.ended ? since.reduce((n, j) => n + (j.started && j.ended ? j.ended - j.started : 0), 0) : 0;
  const what = live ? { title: heat.title, text: heat.text, icon: 'hammer', src: preview?.id === live.id ? preview.preview : null }
    : problem ? { title: problem[0], text: problem[1], icon: 'warning', src: null }
      : done ? { title: `${many(made.length, 'picture')} made`, text: `Took ${took(spent)}`, icon: 'image', src: fileUrl(done.key, 240) }
        : last?.state === 'stopped' ? { title: 'Stopped', text: 'Nothing was kept from this one.', icon: 'stop-circle', src: null }
          : starting ? { title: 'Forge is starting', text: from ? `Started from ${from}` : 'It takes about half a minute', icon: 'desktop-tower', src: null }
            : forge.state === 'on' ? { title: 'Forge is on', text: from ? `Ready for ${from}` : 'Ready for a picture', icon: 'desktop-tower', src: null }
              : { title: 'Forge is off', text: forge.failed ? 'It closed while starting. Open the app to try again.' : 'Nothing is being made', icon: 'desktop-tower', src: null };
  const shown = !!(live || done) && !problem;
  return (
    <div className="corner" ref={box} onPointerEnter={() => setOver(true)} onPointerLeave={() => setOver(false)}>
      {live || (done && !problem) ? <Bar at={live ? heat.at : 100} /> : null}
      <div className="in">
        <div className={`th ${live ? 'soft' : ''}`}>{shown && !picture ? <I n="eye-slash" f="fill" /> : what.src ? (live ? <img src={what.src} alt="" /> : <Img src={what.src} />) : <I n={what.icon} f="fill" />}</div>
        <div className="tx">
          <div className="hd"><b>{what.title}</b>{shown ? <IB icon={picture ? 'eye' : 'eye-slash'} label={picture ? 'Hide the picture' : 'Show the picture'} onClick={() => eye(!picture)} /> : null}<IB icon="x" label="Close" onClick={() => shell({ do: 'close' })} /></div>
          <small>{what.text}</small>
          <div className="do">
            <B icon="arrows-out-simple" onClick={() => shell({ do: 'open' })}>Open</B>
            {live ? <B icon="stop" fill onClick={() => void stopJob(live.id).catch(() => {})}>Stop</B> : done && !problem ? <B icon="folder-open" onClick={() => show({ key: done.key })}>Show in folder</B> : null}
          </div>
        </div>
      </div>
    </div>
  );
}
