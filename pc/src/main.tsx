import '../node_modules/@phosphor-icons/web/src/bold/style.css';
import '../node_modules/@phosphor-icons/web/src/fill/style.css';
import '../node_modules/@phosphor-icons/web/src/regular/style.css';

import './style.css';

import { StrictMode, useEffect, useState, useSyncExternalStore } from 'react';
import { createRoot } from 'react-dom/client';

import { busy, jobs, useJobs, wentWrong } from '@/lib/jobs';
import { make, readPreset, readSchemas, schemas, setPictures } from '@/lib/make';
import { ask, forgeOn, link, pc, useWatch } from '@/lib/pc';
import { prefs } from '@/lib/prefs';
import { useSync } from '@/lib/sync';
import { newer } from '@/lib/update';
import type { Source } from '@/lib/types';

import { askToStop, generate, power } from './acts';
import { Corner } from './corner';
import { Finder } from './finder';
import { Keys } from './keys';
import { ForgeView } from './forge/forge';
import type { Mine } from './forge/forge';
import { MakeView } from './make/make';
import { ModelsView } from './models';
import { PicturesView } from './pictures';
import { Reading } from './reading';
import { SetUp, settingUp } from './setup/setup';
import { shell } from './shell';
import { back, toMake, ui } from './state';
import type { View } from './state';
import { DRAG, sendFiles } from './ui/files';
import { I, Miss, Wait } from './ui/parts';
import { Says, jobProblem, tell, tellProblem } from './ui/say';
import { Glow, light } from './ui/glow';
import { Viewer } from './ui/viewer';

// This window speaks to its own PC only, never to the other addresses a phone would try.
const here = () => { if (pc.get().addresses.length !== 1 || pc.get().at !== location.origin) pc.set({ at: location.origin, addresses: [{ url: location.origin, kind: 'home' }] }); };
here();
pc.on(here);

const VIEWS: [View, string, string][] = [['make', 'Make', 'hammer'], ['pictures', 'Pictures', 'images'], ['models', 'Models', 'cube'], ['forge', 'Forge', 'desktop-tower']];
const night = matchMedia('(prefers-color-scheme: dark)');
const useNight = () => useSyncExternalStore((f) => { night.addEventListener('change', f); return () => night.removeEventListener('change', f); }, () => night.matches);

function useLook() {
  const look = prefs.useValue((p) => p.look), dark = useNight(), day = look === 'light' || (look === 'system' && !dark);
  useEffect(() => {
    document.documentElement.dataset.look = day ? 'day' : 'night';
    light.set({ look: day ? 'day' : 'night' });
    const c = getComputedStyle(document.documentElement);
    shell({ bar: c.getPropertyValue('--bar').trim(), ink: c.getPropertyValue('--ink').trim(), night: !day });
  }, [day]);
}

/** Keeps the state of Forge, the queue and its controls up to date behind every page. */
function Keeper() {
  useWatch();
  useJobs();
  useEffect(() => {
    // One that went wrong while something else is looked at would otherwise pass by unseen.
    wentWrong.say = (j) => {
      if (ui.get().view !== 'make' || ui.get().picked || jobs.get().list.some(busy)) tell(jobProblem(j.problem)[0], 'See why', () => { ui.set({ view: 'make', panel: [], picked: `job:${j.id}`, paint: false }); });
    };
  }, []);
  useSync(true);
  const on = link.useValue(forgeOn), boot = link.useValue((l) => l.status?.boot ?? -1), ready = schemas.useValue((s) => !!s.txt2img && !!s.img2img), pending = ui.useValue((u) => u.pending), failed = link.useValue((l) => l.status?.forge.state === 'off' && !!l.status.forge.failed), removed = link.useValue((l) => l.removed);
  useLook();
  useEffect(() => { if (on) void readSchemas().then(() => readPreset(true)).catch(() => {}); }, [on, boot]);
  useEffect(() => { if (pending && on && ready) { ui.set({ pending: false }); void generate(); } }, [pending, on, ready]);
  useEffect(() => { if (failed) ui.set({ pending: false }); }, [failed]);
  // Stopped while a picture waited for it: nothing is coming any more.
  const gone = link.useValue((l) => l.status?.forge.state === 'off' || l.status?.forge.state === 'stopping');
  useEffect(() => { if (gone) ui.set({ pending: false }); }, [gone]);
  const out = link.useValue((l) => (newer(l.status?.latest, l.status?.version) ? l.status!.latest! : ''));
  useEffect(() => { if (out && prefs.get().heardOf !== out) { prefs.set({ heardOf: out }); tell(`Forge Heart ${out} is out`, 'See it', () => ui.set({ view: 'forge', pane: 'about', own: null })); } }, [out]);
  // The helper was started anew, and its key with it.
  useEffect(() => { if (removed) location.reload(); }, [removed]);
  // Forge starts with the window, once, if that was asked for.
  const off = link.useValue((l) => l.status?.found !== false && l.status?.forge.state === 'off');
  useEffect(() => { if (!off || sessionStorage.getItem('started')) return; sessionStorage.setItem('started', '1'); ask<Mine>('/fh/mine').then((m) => m.start_with_window && power('start')).catch(() => {}); }, [off]);
  return null;
}

async function dropped(e: DragEvent): Promise<Source[]> {
  const own = e.dataTransfer?.getData(DRAG);
  if (!own) return sendFiles([...(e.dataTransfer?.files ?? [])]);
  const p = JSON.parse(own) as { key: string; width?: number; height?: number }, got = p.width && p.height ? p : await ask<{ width: number; height: number }>(`/fh/file/${p.key}?info`);
  return [{ ref: { key: p.key }, width: got.width!, height: got.height! }];
}
/** A picture can be dropped anywhere: it's worked from on Image and Upscale, and read everywhere else. */
function useDrop() {
  const [over, setOver] = useState(false);
  useEffect(() => {
    let n = 0;
    const ours = (e: DragEvent) => !!e.dataTransfer && (e.dataTransfer.types.includes('Files') || e.dataTransfer.types.includes(DRAG));
    const enter = (e: DragEvent) => { if (ours(e)) { n++; setOver(true); } }, leave = () => { if (--n <= 0) { n = 0; setOver(false); } }, move = (e: DragEvent) => { if (ours(e)) e.preventDefault(); };
    const drop = (e: DragEvent) => {
      n = 0;
      setOver(false);
      if (e.defaultPrevented || !ours(e)) return;
      e.preventDefault();
      void dropped(e).then((s) => {
        if (!s.length) return tell('That file isn’t a picture Forge can read.');
        const page = make.get().page;
        if (ui.get().view !== 'make' || page === 'text') return ui.set({ reading: s[0]! });
        if (page === 'image') setPictures(s); else make.set((m) => ({ upscale: { ...m.upscale, pictures: s } }));
        ui.set({ paint: true, picked: null });
      }).catch(tellProblem);
    };
    const all: [string, (e: DragEvent) => void][] = [['dragenter', enter], ['dragleave', leave], ['dragover', move], ['drop', drop], ['dragend', () => { n = 0; setOver(false); }]];
    all.forEach(([k, f]) => addEventListener(k, f as EventListener));
    return () => all.forEach(([k, f]) => removeEventListener(k, f as EventListener));
  }, []);
  return over;
}
function useKeys() {
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const u = ui.get();
      if (e.ctrlKey && !e.altKey && !e.shiftKey && e.key.toLowerCase() === 'k') { e.preventDefault(); if (!u.full && !document.querySelector('.veil')) ui.set({ finding: true }); return; }
      if (e.ctrlKey && e.key === 'Enter' && u.view === 'make') { e.preventDefault(); return void generate(); }
      if (e.ctrlKey && !e.altKey && /^[1-4]$/.test(e.key)) { e.preventDefault(); return ui.set({ view: VIEWS[Number(e.key) - 1]![0] }); }
      if (e.key === '?' && !e.ctrlKey && !u.full && !document.querySelector('.veil') && !(e.target as HTMLElement).closest?.('input,textarea,[contenteditable],[role=textbox]')) { e.preventDefault(); return ui.set({ keys: true }); }
      if (e.key === 'Escape' && !e.defaultPrevented && !u.full && !u.reading) { if (u.view === 'make' && u.panel.length) back(); else if (u.view === 'forge' && u.own) ui.set({ own: null }); }
    };
    addEventListener('keydown', key);
    return () => removeEventListener('keydown', key);
  }, []);
}

function App() {
  const view = ui.useValue((u) => u.view), full = ui.useValue((u) => u.full), finding = ui.useValue((u) => u.finding), reading = ui.useValue((u) => u.reading), status = link.useValue((l) => l.status), state = link.useValue((l) => l.state), setup = link.useValue(settingUp), over = useDrop(), [seen, setSeen] = useState<Set<View>>(new Set(['make']));
  useKeys();
  if (!seen.has(view)) setSeen(new Set(seen).add(view));
  if (!status) return <div className="main"><div className="view" style={{ alignItems: 'center' }}>{state === 'off' ? <Miss icon="plugs" title="Forge Heart isn’t answering" text="Close this window and open it again." /> : <Wait />}</div></div>;
  if (setup) return <><SetUp done={() => toMake('text')} /><Says /></>;
  const forge = status.forge.state, page = { make: MakeView, pictures: PicturesView, models: ModelsView, forge: ForgeView };
  return (
    <>
      <Glow />
      <div className="main">
        <nav className="rail" aria-label="Forge Heart">
          {VIEWS.map(([id, t, icon]) => <button type="button" key={id} aria-current={view === id ? 'page' : undefined} onClick={() => (id === view && id === 'make' ? ui.set({ panel: [] }) : ui.set({ view: id }))}><I n={icon} f={view === id && 'fill'} />{t}</button>)}
          <button type="button" className="end" title="Find anything (Ctrl K)" aria-haspopup="dialog" onClick={() => ui.set({ finding: true })}><I n="magnifying-glass" />Find</button>
          <button type="button" onClick={() => ui.set({ view: 'forge', pane: 'phones', own: null })}><I n="device-mobile" />Phone</button>
          <button type="button" className={forge === 'on' ? 'lit' : ''} disabled={forge === 'stopping'} onClick={() => (forge === 'off' ? void power('start') : askToStop())}><I n="power" f={forge === 'on' && 'bold'} />{forge === 'on' ? 'Forge on' : forge === 'starting' ? 'Starting' : forge === 'stopping' ? 'Stopping' : 'Forge off'}</button>
        </nav>
        {VIEWS.map(([id]) => { const Page = page[id]; return seen.has(id) ? <main className="view" key={id} hidden={view !== id}><Page /></main> : null; })}
      </div>
      {full ? <Viewer /> : null}
      {finding ? <Finder /> : null}
      <Keys />
      {reading ? <Reading of={reading} /> : null}
      {over ? <div className="drop"><h1>{view === 'make' && make.get().page !== 'text' ? 'Drop it to work from it' : 'Drop it to read its settings'}</h1></div> : null}
      <Says />
    </>
  );
}
function Small() {
  useWatch();
  useJobs();
  useLook();
  const removed = link.useValue((l) => l.removed);
  useEffect(() => { if (removed) location.reload(); }, [removed]);
  return <Corner />;
}
createRoot(document.getElementById('root')!).render(<StrictMode>{location.search === '?corner' ? <Small /> : <><Keeper /><App /></>}</StrictMode>);
