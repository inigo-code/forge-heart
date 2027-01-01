import { useCallback, useEffect, useRef, useState } from 'react';

import { jobs } from '@/lib/jobs';
import { schemas } from '@/lib/make';
import { ask, forgeOn, link } from '@/lib/pc';
import { prefs } from '@/lib/prefs';
import { changeSetting, readSettings, settings, titleOf } from '@/lib/settings';
import type { Setting } from '@/lib/settings';
import { newer } from '@/lib/update';
import { ago, many, size, took } from '@/lib/words';

import { askToStop, power, show } from '../acts';
import { ui } from '../state';
import type { ForgePane } from '../state';
import { Block, Control } from '../ui/fields';
import { B, Find, I, IB, Miss, Seg, Spin, Sw, Wait } from '../ui/parts';
import { confirm, say, tell, tellNet, tellProblem } from '../ui/say';
import { Starter } from '../ui/starter';
import { About } from './about';
import { ExtensionsPage } from './extensions';
import { OtherForge } from './forges';
import css from './pages.css?raw';
import { SpacePage } from './space';
import { TunePage } from './tune';
import type { Tune } from './tune';

/** Something the helper knows, read when it's looked at. */
export function useAsk<T>(path: string, every = 0) {
  const [got, setGot] = useState<T | null>(null), [problem, setProblem] = useState(''), live = useRef(true);
  const read = useCallback((extra = '') => ask<T>(path + extra, { timeout: 150000 }).then((r) => { if (live.current) { setGot(r); setProblem(''); } return r; }).catch((e) => { if (live.current) setProblem(say(e, true)); return null; }), [path]);
  useEffect(() => {
    live.current = true;
    void read();
    const t = every ? setInterval(() => void read(), every) : undefined;
    return () => { live.current = false; clearInterval(t); };
  }, [read, every]);
  return { got, setGot, problem, read };
}
type Version = { now: string; at: number; newest: string; same: boolean; git: boolean; looked?: number; before: string | null; ours: string | null; page: string; caring: { what: 'update' | 'back' | 'repair'; state: 'working' | 'done' | 'failed'; problem?: string } | null };
type Phones = { code: string; qr: string; addresses: { url: string; kind: 'home' | 'away' }[]; open: boolean; phones: { id: string; name: string; paired: number; seen?: number; via?: 'home' | 'away' }[] };
export type Mine = { start_with_window: boolean; corner: boolean; corner_picture: boolean; ease: boolean; news: boolean; with_windows?: boolean };
const HERE = /^(txt2img|img2img|extras|pnginfo|settings|extensions)$/;

export async function restart() {
  if (jobs.get().list.some((j) => j.state === 'working' || j.state === 'queued')) return confirm({ title: 'Restart Forge?', text: 'The one being made stops. What’s waiting goes on afterwards.', yes: 'Restart', danger: true, onYes: () => void go() });
  return go();
  async function go() { if (await power('stop')) setTimeout(() => void power('start'), 1200); }
}

export function ForgeView() {
  const pane = ui.useValue((u) => u.pane), own = ui.useValue((u) => u.own), link_ = link.useValue((l) => l), on = forgeOn(link_), forge = link_.status?.forge, drive = link_.status?.drive, mem = link_.status?.memory, tabs = schemas.useValue((s) => s.txt2img?.tabs) ?? [];
  const version = useAsk<Version>('/fh/version'), phones = useAsk<Phones>('/fh/phones', pane === 'phones' && !own ? 2500 : 30000), mine = useAsk<Mine>('/fh/mine'), tune = useAsk<Tune>('/fh/tune'), [busy, setBusy] = useState(false);
  const caring = version.got?.caring?.state === 'working';
  useEffect(() => { if (!caring) return; const t = setInterval(() => void version.read(), 1500); return () => clearInterval(t); }, [caring, version]);
  const tuning = !!tune.got?.working, readTune = tune.read;
  useEffect(() => { if (!tuning) return; const t = setInterval(() => void readTune(), 1500); return () => clearInterval(t); }, [tuning, readTune]);
  useEffect(() => { void readTune(); }, [on, pane, readTune]);
  const turn = (p: ForgePane) => ui.set({ pane: p, own: null }), at = (p: ForgePane) => pane === p && !own, seen = phones.got?.phones.reduce<Phones['phones'][number] | null>((a, b) => ((b.seen ?? 0) > (a?.seen ?? -1) ? b : a), null);
  const change = (v: Partial<Mine>) => { const old = mine.got; mine.setGot((m) => m && { ...m, ...v }); ask<Mine>('/fh/mine', { json: v }).then(mine.setGot).catch((e) => { mine.setGot(old); tellProblem(e); }); };
  const state = forge?.state, out = newer(link_.status?.latest, link_.status?.version) ? link_.status!.latest : null;
  return (
    <>
      <div className="side1"><div className="scroll">
        <h1>{on ? 'Forge is on' : state === 'starting' ? 'Forge is starting' : state === 'stopping' ? 'Forge is stopping' : 'Forge is off'}</h1>
        <small style={{ fontSize: 14.5, marginTop: 4 }}>{on ? (forge?.since ? `Running for ${long(Date.now() / 1000 - forge.since)}` : 'Running') : state === 'starting' ? (forge?.seconds ? `${took(forge.seconds)} so far` : 'It takes about a minute') : state === 'off' && forge?.failed ? 'It closed while starting. Try once more, or repair it below.' : state === 'stopping' ? 'This takes a few seconds' : 'Start it to make pictures'}</small>
        {on && mem?.gpu ? <Gauge name="Graphics memory" {...mem.gpu} /> : null}{on && mem ? <Gauge name="Memory" {...mem.ram} /> : null}
        <div className="q2" style={{ margin: '20px 0 14px' }}>
          {on ? <><B q busy={busy} onClick={() => { setBusy(true); ask('/fh/ask/unload', { method: 'POST', timeout: 60000 }).then(() => tell('The model is out of memory. It loads again with the next picture.')).catch(tellProblem).finally(() => setBusy(false)); }}>Free memory</B><B q disabled={tuning} onClick={() => void restart()}>Restart</B><B q disabled={tuning} onClick={askToStop}>Stop Forge</B></>
            : state === 'off' ? <B l disabled={caring || tuning} onClick={() => void power('start')}>Start Forge</B> : <B q busy>{state === 'stopping' ? 'Stopping' : 'Starting'}</B>}
        </div>
        <nav className="fl" aria-label="Forge">
          <Row icon="faders-horizontal" t="Settings" on={at('settings')} go={() => turn('settings')} />
          <Row icon="puzzle-piece" t="Extensions" on={at('extensions')} go={() => turn('extensions')} />
          <Row icon="arrows-clockwise" t="Updates and repair" s={!version.got ? '' : !version.got.git ? '' : caring ? 'Working on it' : version.got.same ? `Forge Neo ${tidy(version.got.now)}` : `${version.got.newest} is out`} lit={!!version.got?.git && !version.got.same} on={at('updates')} go={() => turn('updates')} />
          <Row icon="gauge" t="Tune for this PC" s={!tune.got ? '' : tuning ? 'Checking the speed' : tune.got.fits || tune.got.settled ? '' : 'Could be quicker'} lit={!!tune.got && !tuning && !tune.got.fits && !tune.got.settled} on={at('tune')} go={() => turn('tune')} />
          <Row icon="hard-drives" t="Space and memory" s={drive ? `${size(drive.free)} free` : ''} lit={!!drive?.low} on={at('space')} go={() => turn('space')} />
          <Row icon="rocket-launch" t="Launch options" on={at('launch')} go={() => turn('launch')} />
          <Row icon="device-mobile" t="Phones" s={seen ? (seen.seen && Date.now() / 1000 - seen.seen < 40 ? `${seen.name} is connected` : seen.name) : phones.got ? 'None paired yet' : ''} on={at('phones')} go={() => turn('phones')} />
          <Row icon="app-window" t="This app" on={at('app')} go={() => turn('app')} />
          <Row icon="info" t="About" s={out ? `${out} is out` : ''} lit on={at('about')} go={() => turn('about')} />
          <Row icon="magnifying-glass" t="Read a picture’s settings" on={false} go={() => ui.set({ reading: true })} />
        </nav>
        <h3 style={{ margin: '22px 0 8px' }}>Forge’s own pages</h3>
        {on ? <nav className="fl" aria-label="Forge’s own pages">{tabs.filter((t) => !HERE.test(t.id)).map((t) => <Row key={t.id} t={t.title} on={own === t.title} go={() => ui.set({ own: t.title })} />)}<Row t="The whole page" on={own === '*'} go={() => ui.set({ own: '*' })} /></nav> : <small>They open here once Forge is on.</small>}
      </div></div>
      {own ? <Own key={own} tab={own} on={on} /> : pane === 'settings' ? <Settings on={on} /> : pane === 'extensions' ? <ExtensionsPage /> : pane === 'updates' ? <Updates v={version.got} problem={version.problem} read={version.read} /> : pane === 'phones' ? <PhonesPage p={phones.got} read={phones.read} /> : pane === 'tune' ? <TunePage got={tune.got} set={tune.setGot} problem={tune.problem} read={() => void readTune()} /> : pane === 'launch' ? <Launch /> : pane === 'about' ? <About m={mine.got} change={change} /> : pane === 'space' ? <SpacePage m={mine.got} change={change} /> : <ThisApp m={mine.got} change={change} />}
    </>
  );
}
const long = (s: number) => (s < 90 ? 'a minute' : s < 5400 ? many(Math.round(s / 60), 'minute') : s < 129600 ? many(Math.round(s / 3600), 'hour') : many(Math.round(s / 86400), 'day'));
const tidy = (v: string) => v.replace(/-\d+-g[0-9a-f]+$/, ' and newer');
export const Gauge = ({ name, used, total, says }: { name: string; used: number; total: number; says?: string }) => <div className="ga"><p><span>{name}</span><span>{says ?? `${(used / 1073741824).toFixed(1)} of ${(total / 1073741824).toFixed(1)} GB`}</span></p><div style={{ '--p': `${(used / total) * 100}%` } as React.CSSProperties} /></div>;
const Row = ({ icon, t, s, on, lit, go }: { icon?: string; t: string; s?: string; on: boolean; lit?: boolean; go: () => void }) => <button type="button" aria-current={on} onClick={go}>{icon ? <I n={icon} f={on && 'fill'} /> : null}<span className="cut">{t}</span>{s ? <small className={`cut ${lit ? 'lit' : ''}`}>{s}</small> : null}</button>;

/** Forge's own page inside the window, in this app's colours. */
function Own({ tab, on }: { tab: string; on: boolean }) {
  const box = useRef<HTMLIFrameElement>(null), [ready, setReady] = useState(false), [n, setN] = useState(0), day = document.documentElement.dataset.look === 'day';
  const turn = () => {
    const w = box.current?.contentWindow as (Window & { gradioApp?: () => HTMLElement }) | null, d = w?.document;
    if (!w || !d?.head) return;
    if (day) d.documentElement.dataset.forgeHeart = 'day';
    d.head.append(Object.assign(d.createElement('style'), { textContent: tab === '*' ? css.replace(/#quicksettings,#tabs>\.tab-nav,/, '') : css }));
    let k = 0;
    const t = setInterval(() => {
      const root = w.gradioApp?.() ?? d, hit = tab === '*' ? root.querySelector('#tabs') : [...root.querySelectorAll<HTMLButtonElement>('#tabs > .tab-nav button, #tabs button[role=tab]')].find((x) => x.textContent?.trim() === tab);
      if (!hit && ++k < 240) return;
      clearInterval(t);
      if (hit && tab !== '*') (hit as HTMLElement).click();
      setTimeout(() => setReady(true), 120);
    }, 250);
  };
  if (!on) return <div className="pane"><Miss icon="desktop-tower" title="Forge is off" text="Its own pages open here once it’s on." /></div>;
  return (
    <div className="pane">
      <div className="hdr"><h2 className="grow cut">{tab === '*' ? 'Forge’s own page' : tab}</h2><IB icon="arrows-clockwise" label="Load it again" onClick={() => { setReady(false); setN(n + 1); }} /><IB icon="x" label="Close" onClick={() => ui.set({ own: null })} /></div>
      <div className="grow" style={{ position: 'relative', display: 'flex' }}><iframe key={n} ref={box} className="frame" title={tab} src={`/?__theme=${day ? 'light' : 'dark'}`} onLoad={turn} style={{ opacity: ready ? 1 : 0 }} />{ready ? null : <div style={{ position: 'absolute', inset: 0 }}><Wait /></div>}</div>
    </div>
  );
}

function Settings({ on }: { on: boolean }) {
  const { list, problem } = settings.useValue((s) => s), [at, setAt] = useState<string | null>(null), [q, setQ] = useState(''), page = useRef<HTMLDivElement>(null);
  useEffect(() => { if (on) void readSettings(); }, [on]);
  const seek = ui.useValue((u) => u.seek);
  useEffect(() => { if (!seek) return; setQ(seek); ui.set({ seek: '' }); page.current?.scrollTo(0, 0); }, [seek]);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean), here = list?.find((s) => s.title === at) ?? list?.[0], n = list?.reduce((a, s) => a + s.fields.length, 0) ?? 0;
  const found = words.length ? (list ?? []).flatMap((s) => s.fields.filter((f) => words.every((w) => `${s.title} ${f.label} ${f.info ?? ''}`.toLowerCase().includes(w))).map((f): Setting & { of?: string } => ({ ...f, of: s.title }))).slice(0, 80) : ((here?.fields ?? []) as (Setting & { of?: string })[]);
  return (
    <div className="pane">
      <div className="hdr"><h2 className="grow">Settings</h2><Find value={q} set={setQ} placeholder={n ? `Search ${n} settings` : 'Search the settings'} /></div>
      {!on ? <Miss title="Forge shows its settings once it’s on"><Starter /></Miss> : !list ? problem ? <Miss title="The settings didn’t load" text={say(problem)}><B q onClick={() => void readSettings()}>Try again</B></Miss> : <Wait /> : (
        <div className="row grow" style={{ alignItems: 'stretch', gap: 0 }}>
          <nav className="fl scroll" aria-label="Kinds of settings">{list.map((s) => <button type="button" key={s.title} aria-current={!words.length && s === here} onClick={() => { setAt(s.title); setQ(''); page.current?.scrollTo(0, 0); }}><span className="cut" title={titleOf(s.title)}>{titleOf(s.title)}</span></button>)}</nav>
          <div className="sheet scroll" ref={page}><div className="w1">
            {words.length ? null : <h3>{titleOf(here?.title ?? '')}</h3>}
            {found.length ? found.map((f, k) => { const head = f.of && f.of !== found[k - 1]?.of; return <div key={f.key}>{head ? <h3>{titleOf(f.of!)}</h3> : null}<Control wide first={!k || !!head} field={{ ...f, hidden: false }} value={f.value} set={(v) => void changeSetting(f.key, v).catch(tellProblem)} /></div>; }) : <Miss title="No setting with those words" text="Try one word, such as preview or folder." />}
          </div></div>
        </div>
      )}
    </div>
  );
}

const CARING = { update: ['Updating Forge', 'Forge is up to date'], back: ['Going back', 'Forge is as it was before'], repair: ['Repairing Forge', 'Forge is repaired'] } as const;
function Updates({ v, problem, read }: { v: Version | null; problem: string; read: (extra?: string) => Promise<Version | null> }) {
  const [busy, setBusy] = useState(false), [other, setOther] = useState(false), was = useRef('');
  useEffect(() => { if (v && (!v.looked || Date.now() / 1000 - v.looked > 43200)) void read('?check'); }, [v === null]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { const c = v?.caring, s = c ? `${c.what} ${c.state}` : ''; if (was.current.endsWith('working') && c?.state === 'done') tell(CARING[c.what][1]); was.current = s; }, [v]);
  const go = (what: string) => ask('/fh/version', { json: { do: what } }).then(() => read()).catch(tellNet), c = v?.caring, on = c?.state === 'working';
  const sure = (title: string, text: string, yes: string, what: string) => () => confirm({ title, text, yes, onYes: () => void go(what) });
  const remove = () => confirm({ title: 'Remove Forge?', text: 'Forge and its parts go. Your models and pictures move to a folder called Kept from Forge, next to where it was.', yes: 'Remove Forge', danger: true, onYes: () => void ask('/fh/version', { json: { do: 'remove', keep: true }, timeout: 600000 }).then(() => tell('Forge is gone. Your models and pictures are kept.')).catch(tellProblem) });
  return (
    <div className="pane"><div className="hdr"><h2 className="grow">Updates and repair</h2><B q busy={busy} disabled={on || !v?.git} onClick={() => { setBusy(true); void read('?check').then((r) => r?.same && tell('Forge is up to date')).finally(() => setBusy(false)); }}>Check now</B></div>
      <div className="sheet scroll"><div className="w1">
        {!v ? problem ? <Miss title="That didn’t load" text={problem}><B q onClick={() => void read()}>Try again</B></Miss> : <Wait /> : <>
          {on ? <div className="nw row"><Spin /><div className="grow"><h2>{CARING[c!.what][0]}</h2><small>{c!.what === 'repair' ? 'This takes a while: its parts are downloaded again. Leave Forge Heart open.' : 'This takes a moment.'}</small></div></div>
            : c?.state === 'failed' ? <div className="nw"><h2>{c.what === 'repair' ? 'The repair didn’t work out' : 'The update didn’t work out'}</h2><p style={{ marginBottom: 0 }}>{`${CARE_WHY[c.problem ?? ''] ?? 'Forge is as it was before.'}`}</p></div>
              : v.git && !v.same ? <div className="nw"><h2>{`Forge Neo ${v.newest} is out`}</h2><p>Your models, pictures, settings and extensions stay as they are. If something breaks, you can go back.</p><div className="q2"><a className="b q" style={{ color: 'inherit', textDecoration: 'none', flex: 'none' }} href={v.page} target="_blank" rel="noreferrer">What’s new</a><B l style={{ flex: 'none', padding: '0 22px' }} onClick={() => void go('update')}>Update</B></div></div> : null}
          <h3>Versions</h3>
          {v.git ? <><Block wide first end label={`Forge Neo ${tidy(v.now)}`} info={v.same ? `The newest version${v.looked ? `, looked ${ago(v.looked)}` : ''}` : 'The one you have'}><I n="check" f="bold" /></Block>
            {v.before ? <Block wide end label={tidy(v.before)} info="The one you had before"><B disabled={on} onClick={sure('Go back?', `Forge goes back to ${tidy(v.before)}. You can update again at any time.`, 'Go back', 'back')}>Go back</B></Block> : null}</> : <p className="mute">This Forge was copied here without its history, so it can’t be updated from here.</p>}
          <h3>Looking after Forge</h3>
          <Block wide first end label="Repair Forge" info="Downloads its parts again, about 3 GB. Models, pictures and settings stay."><B disabled={on} onClick={sure('Repair Forge?', 'Its parts are downloaded again, about 3 GB. If that doesn’t work out, the old ones come back.', 'Repair', 'repair')}>Repair</B></Block>
          <Block wide end label="Forge’s folder" info="Models, extensions and everything else"><B onClick={() => show({ what: 'forge' })}>Open</B></Block>
          <Block wide end label="Use another Forge" info="If you have more than one, or moved it"><B onClick={() => setOther(true)}>Choose</B></Block>
          {other ? <OtherForge onClose={() => { setOther(false); void read(); }} /> : null}
          {v.ours ? <Block wide end label="Remove Forge" info="Your models and pictures are kept"><B danger disabled={on} onClick={remove}>Remove</B></Block> : null}
        </>}
      </div></div>
    </div>
  );
}
export const CARE_WHY: Record<string, string> = { offline: 'No connection. Check your internet and try again. Forge is as it was before.', 'changed-here': 'Forge’s own files were changed by hand on this PC, so it can’t update by itself. Nothing was changed.', 'in-use': 'Another program is using Forge’s files. Close it, then try again. Forge is as it was before.', 'no-room': 'There isn’t enough room on that drive. It needs about 6.5 GB for a moment. Forge is as it was before.' };
export { pickFolder } from './forges';

type AwayState = { state: 'none' | 'signed-out' | 'waiting' | 'paused' | 'starting' | 'on'; doing: '' | 'download' | 'install' | 'sign-in'; problem: string; done: number; total: number; account: string | null; phones: { name: string; on: boolean }[]; qr?: string };
const AWAY_WRONG: Record<string, string> = {
  offline: 'No connection. Check your internet and try again.', damaged: 'The download wasn’t Tailscale’s own, so it was thrown away. Try again.', 'not-allowed-here': 'Windows wasn’t allowed to install it. Try again and choose Yes.',
  'not-signed-in': 'The sign-in wasn’t finished. Try again when you’re ready.', 'no-room': 'There isn’t enough room on this PC for the download.',
};
/** Tailscale is what carries the phone's connection from outside. It is installed, signed in to and watched from here. */
function Away({ url }: { url: string }) {
  const { got, setGot, problem } = useAsk<AwayState>('/fh/away', 2500);
  if (!got) return <><h3>Away from home</h3>{problem ? <p className="mute">{problem}</p> : <Wait />}</>;
  const go = (what: 'install' | 'sign-in') => () => void ask<AwayState>('/fh/away', { json: { do: what } }).then(setGot).catch(tellProblem);
  const some = got.phones.some((x) => x.on), part = got.total ? got.done / got.total : 0;
  const [title, text, button] = got.doing === 'download' ? ['Downloading Tailscale', got.total ? `${size(got.done)} of ${size(got.total)}` : 'From its official page', null]
    : got.doing === 'install' ? ['Installing Tailscale', 'Windows asks if it may be installed. Choose Yes.', null]
      : got.doing === 'sign-in' && got.state !== 'on' ? ['Sign in to Tailscale', 'Its page is open in your browser. Come back here when you’re done.', null]
        : got.state === 'none' ? ['Reach this PC from anywhere', 'Tailscale makes a private connection between your phone and this PC. It’s free for personal use, and you sign in with an account you have.', <B l key="b" onClick={go('install')}>Install Tailscale</B>]
          : got.state === 'signed-out' ? ['Tailscale is installed', 'Sign in to connect this PC.', <B l key="b" onClick={go('sign-in')}>Sign in</B>]
            : got.state === 'paused' ? ['Tailscale is off', 'Your phone can’t reach this PC from outside until it’s on.', <B l key="b" onClick={go('sign-in')}>Turn on</B>]
              : got.state === 'waiting' ? ['Waiting for approval', 'Whoever looks after this Tailscale account has to let this PC in.', null]
                : got.state === 'starting' ? ['Tailscale is starting', 'This takes a few seconds.', null]
                  : ['This PC can be reached from anywhere', <>{got.account ? <>Signed in as <span className="sel">{got.account}</span>. </> : null}{url ? <>Its address is <span className="sel">{url}</span>.</> : null}</>, null];
  return (
    <>
      <h3>Away from home</h3>
      <Block wide end first label={title as string} info={text}>{got.doing && got.state !== 'on' ? <Spin /> : button}</Block>
      {got.doing === 'download' && got.total ? <span className="pb" style={{ '--p': `${part * 100}%` } as React.CSSProperties} /> : null}
      {got.problem && !got.doing ? <p className="bad" role="alert" style={{ padding: '4px 0 10px' }}>{AWAY_WRONG[got.problem] ?? 'That didn’t work. Try again.'}</p> : null}
      {got.state === 'on' ? got.phones.map((x) => <Block key={x.name} wide end label={x.name} info={x.on ? 'Connected to Tailscale' : 'Not connected right now'}>{null}</Block>) : null}
      {got.state === 'on' && !some && got.qr ? (
        <div className="row" style={{ gap: 24, alignItems: 'center', padding: '16px 0' }}>
          <div className="qr" style={{ width: 132, height: 132 }} role="img" aria-label="The square that opens Tailscale in the Play Store" dangerouslySetInnerHTML={{ __html: got.qr }} />
          <div className="grow"><b>{got.phones.length ? 'Turn Tailscale on in the phone' : 'Now the phone'}</b><p className="mute" style={{ marginTop: 4, maxWidth: '46ch' }}>{got.phones.length ? 'Open the Tailscale app there and switch it on. Scan this if it isn’t installed any more.' : 'Scan this to get the Tailscale app, then sign in to the same account.'}</p></div>
        </div>
      ) : null}
    </>
  );
}

/** Windows keeps phones out until it is asked once. */
function LetIn({ open, read }: { open: boolean; read: () => void }) {
  const [asking, setAsking] = useState(false);
  const go = () => { setAsking(true); void ask('/fh/let-in', { json: {}, timeout: 130000 }).then(() => { tell('Phones on your home network can reach this PC'); read(); }).catch((e) => tellProblem(e)).finally(() => setAsking(false)); };
  if (!open) return <div className="nw row" style={{ marginBottom: 24 }}><div className="grow"><h2>Let phones reach this PC first</h2><small>Windows asks you once. Only your home network and your own Tailscale get in.</small></div><B l busy={asking} onClick={go}>Let them in</B></div>;
  return <Block wide end first label="Phone can’t find this PC, or only over Tailscale?" info="Ask Windows to let your home network in once more."><B busy={asking} onClick={go}>Ask again</B></Block>;
}

function PhonesPage({ p, read }: { p: Phones | null; read: () => void }) {
  const drop = (x: Phones['phones'][number]) => confirm({ title: `Remove ${x.name}?`, text: 'It can’t reach this PC again until you pair it.', yes: 'Remove', danger: true, onYes: () => void ask(`/fh/phones/${x.id}`, { method: 'DELETE' }).then(read).catch(tellProblem) });
  const home = p?.addresses.find((a) => a.kind === 'home'), away = p?.addresses.find((a) => a.kind === 'away'), plain = (u: string) => u.replace(/^https?:\/\//, '');
  return (
    <div className="pane"><div className="hdr"><h2>Phones</h2></div><div className="sheet scroll"><div className="w1">{!p ? <Wait /> : <>
      {p.open ? null : <LetIn open={false} read={read} />}
      <div className="row" style={{ gap: 32, alignItems: 'center', paddingBottom: 10 }}>
        <div className="qr" role="img" aria-label="The square to scan with your phone" dangerouslySetInnerHTML={{ __html: p.qr }} />
        <div className="grow"><h2>Pair a phone</h2><p className="mute" style={{ margin: '6px 0 14px', maxWidth: '46ch' }}>Open Forge Heart on the phone and scan the square, or type these eight numbers. They work once, for ten minutes.</p><p className="code" aria-label={p.code.split('').join(' ')}>{`${p.code.slice(0, 4)} ${p.code.slice(4)}`}</p>{home ? <small style={{ marginTop: 10 }}>If the phone asks for an address, it’s <span className="sel">{plain(home.url)}</span></small> : null}</div>
      </div>
      {p.open ? <LetIn open read={read} /> : null}
      <h3>Paired</h3>
      {p.phones.length ? p.phones.map((x, k) => <Block key={x.id} wide end first={!k} label={x.name} info={x.seen ? (Date.now() / 1000 - x.seen < 40 ? `Connected now, ${x.via === 'away' ? 'over Tailscale' : 'on your home network'}` : `Last here ${ago(x.seen)}`) : `Paired ${ago(x.paired)}`}><B onClick={() => drop(x)}>Remove</B></Block>) : <p className="mute">No phone is paired yet.</p>}
      <Away url={away ? plain(away.url) : ''} />
    </>}</div></div></div>
  );
}

function Launch() {
  const { got, setGot, problem, read } = useAsk<{ switches: { id: string; name: string; about: string; on: boolean }[]; rest: string[]; restart: boolean }>('/fh/launch'), [text, setText] = useState<string | null>(null), on = link.useValue(forgeOn);
  useEffect(() => { void read(); }, [on, read]);
  const put = (json: unknown) => ask<typeof got>('/fh/launch', { json }).then((r) => { setGot(r); setText(null); }).catch((e) => { tellProblem(e); void read(); });
  return (
    <div className="pane"><div className="hdr"><h2 className="grow">Launch options</h2>{got?.restart && on ? <B l onClick={() => void restart()}>Restart to use them</B> : null}</div><div className="sheet scroll"><div className="w1">{!got ? problem ? <Miss title="That didn’t load" text={problem} /> : <Wait /> : <>
      <p className="mute" style={{ paddingBottom: 10 }}>These are given to Forge when it starts. A copy of the old ones is kept.</p>
      {got.switches.map((s, k) => <Block key={s.id} wide end first={!k} label={s.name} info={s.about}><Sw label={s.name} on={s.on} set={(v) => { setGot({ ...got, switches: got.switches.map((x) => (x.id === s.id ? { ...x, on: v } : x)) }); void put({ switches: { [s.id]: v } }); }} /></Block>)}
      <h3>Everything else</h3><p className="mute" style={{ paddingBottom: 10 }}>One on each line. Leave the ones you don’t know.</p>
      <textarea className="in" rows={Math.max(4, Math.min(12, (text ?? got.rest.join('\n')).split('\n').length + 1))} spellCheck={false} aria-label="Everything else" value={text ?? got.rest.join('\n')} onChange={(e) => setText(e.target.value)} />
      {text !== null && text !== got.rest.join('\n') ? <div className="q2" style={{ justifyContent: 'flex-end', marginTop: 12 }}><B q style={{ flex: 'none' }} onClick={() => setText(null)}>Put back</B><B l style={{ flex: 'none' }} onClick={() => void put({ rest: text })}>Save</B></div> : null}
    </>}</div></div></div>
  );
}

function ThisApp({ m, change }: { m: Mine | null; change: (v: Partial<Mine>) => void }) {
  const p = prefs.useValue((x) => x);
  return (
    <div className="pane"><div className="hdr"><h2>This app</h2></div><div className="sheet scroll"><div className="w1">
      <Block wide first label="Look"><Seg label="Look" items={[['Dark', 'dark'], ['Light', 'light'], ['As Windows', 'system']]} value={p.look} set={(look) => prefs.set({ look })} /></Block>
      <Block wide end label="Show the picture while it forms" info="Off is a little quicker"><Sw label="Show the picture while it forms" on={p.preview} set={(preview) => prefs.set({ preview })} /></Block>
      <Block wide end label="Suggest tags while typing" info="From the tag list your Forge uses"><Sw label="Suggest tags while typing" on={p.suggest} set={(suggest) => prefs.set({ suggest })} /></Block>
      <Block wide end label="Spaces instead of underscores" info="In the tags it adds"><Sw label="Spaces instead of underscores" on={p.spaces} set={(spaces) => prefs.set({ spaces })} /></Block>
      {m ? <><h3>With Windows</h3>
        {m.with_windows === undefined ? null : <Block wide end first label="Start with Windows" info="So your phone can reach this PC any time it’s on"><Sw label="Start with Windows" on={m.with_windows} set={(v) => change({ with_windows: v })} /></Block>}
        <Block wide end first={m.with_windows === undefined} label="Start Forge with this window" info="So it’s ready when you are"><Sw label="Start Forge with this window" on={m.start_with_window} set={(v) => change({ start_with_window: v })} /></Block>
        <Block wide end label="Small window in the corner" info="When your phone makes something and this window is closed"><Sw label="Small window in the corner" on={m.corner} set={(v) => change({ corner: v })} /></Block>
        {m.corner ? <Block wide end label="Show the picture in it"><Sw label="Show the picture in it" on={m.corner_picture} set={(v) => change({ corner_picture: v })} /></Block> : null}</> : null}
      <h3>Keys</h3>
      <div className="kv" style={{ gridTemplateColumns: '180px 1fr', marginTop: 0 }}>{[['Ctrl and Enter', 'Generate'], ['Ctrl and the arrows', 'Make the words you’re on count more or less'], ['Ctrl and 1 to 4', 'Make, Pictures, Models, Forge'], ['Space, held', 'Move the picture while painting'], ['[ and ]', 'Smaller and larger brush'], ['Delete', 'Move a picture to the Recycle Bin'], ['F11', 'Fill the screen']].flatMap(([a, b]) => [<span key={a}>{a}</span>, <span key={b}>{b}</span>])}</div>
    </div></div></div>
  );
}
