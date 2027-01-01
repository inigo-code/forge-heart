import { useCallback, useEffect, useRef, useState } from 'react';

import { BASES, KEY_PAGE, KINDS, SORTS, again as retry, arrived, bring, downs, drop, factsOf, going, more as join, pageOf, paidNote, places as put, placesFor, posterOf, search, seek, shelfOf, short, tight as full, useArrived } from '@/lib/civitai';
import type { Found, Item, Place } from '@/lib/civitai';
import { Problem, ask } from '@/lib/pc';
import type { Choice } from '@/lib/types';
import { driveName, size, took } from '@/lib/words';

import { shelf } from './models';
import { Block } from './ui/fields';
import { Img } from './ui/files';
import { Mark } from './ui/glow';
import { B, Chips, Find, I, IB, Line, Miss, Spin, ToTop, Wait } from './ui/parts';
import { Menu, Pick } from './ui/pick';
import { say, tell, tellNet } from './ui/say';

arrived.say = (name) => tell(`${name} is ready to use`);
const visit = (url: string) => void window.open(url, '_blank', 'noreferrer');

// ---- What's on its way
function Downs() {
  const list = downs.useValue((d) => d.list);
  if (!list.length) return null;
  return (
    <div style={{ padding: '0 0 14px' }}>{list.slice(0, 5).map((d) => (
      <div className="e dl" key={d.id}>
        <div className="go"><span><b className="cut">{d.name}</b><small className={d.state === 'failed' ? 'bad' : ''}>{d.state === 'working' ? (d.total ? `${size(d.done)} of ${size(d.total)}${d.rate > 1e5 ? `, ${took((d.total - d.done) / d.rate)} left` : ''}` : 'Starting') : d.state === 'waiting' ? 'Waiting its turn' : d.state === 'done' ? 'Ready to use' : d.state === 'failed' ? say(new Problem(d.problem ?? ''), true) : 'Stopped. What came is kept.'}</small></span></div>
        {d.state === 'failed' || d.state === 'stopped' ? <B onClick={() => void retry(d).catch(tellNet)}>{d.state === 'failed' ? 'Try again' : 'Go on'}</B> : null}
        <IB icon="x" size={17} label={going(d) ? 'Stop it' : 'Clear it from the list'} onClick={() => void drop(d).catch(tellNet)} />
        {going(d) ? <span className="pg" style={{ '--p': `${d.total ? (d.done / d.total) * 100 : 0}%` } as React.CSSProperties} /> : null}
      </div>
    ))}</div>
  );
}

// ---- Looking
export function Civitai({ head }: { head: React.ReactNode }) {
  const [filled, setFilled] = useState<boolean | null>(null), s = seek.useValue((x) => x), [got, setGot] = useState<Found | null>(null), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false), [stuck, setStuck] = useState(''), [open, setOpen] = useState<number | null>(null), [n, setN] = useState(0), [anew, setAnew] = useState(false);
  const box = useRef<HTMLDivElement>(null), asked = useRef(0), here = useArrived();
  useEffect(() => { ask<{ filled: boolean }>('/fh/civitai/key').then((r) => setFilled(r.filled)).catch(() => setFilled(false)); }, []);
  // A key that no longer works brings back the page that asks for one, with the reason on it.
  const failed = useCallback((e: unknown) => { const why = say(e, true); if (e instanceof Problem && (e.code === 'no-key' || e.code === 'bad-key')) { setFilled(false); setProblem(why); setOpen(null); } return why; }, []);
  // Another search empties the list at once. The same one asked again leaves it standing until the answer is here.
  useEffect(() => {
    if (!filled) return;
    const mine = ++asked.current;
    setGot(null);
    setProblem('');
    setStuck('');
    setBusy(false);
    setAnew(false);
    const t = setTimeout(() => search(s).then((r) => { if (mine === asked.current) setGot(r); }).catch((e) => { if (mine === asked.current) setProblem(failed(e)); }), 450);
    return () => { asked.current++; clearTimeout(t); };
  }, [filled, s, n, failed]);
  const again = () => {
    if (!got) return setN(n + 1);
    const mine = ++asked.current;
    setAnew(true);
    setBusy(false);
    setStuck('');
    search(s).then((r) => { if (mine !== asked.current) return; setGot(r); box.current?.scrollTo(0, 0); tell('The list is up to date'); }).catch((e) => { if (mine !== asked.current) return; const why = failed(e); if (!(e instanceof Problem && (e.code === 'no-key' || e.code === 'bad-key'))) tell(why); }).finally(() => { if (mine === asked.current) setAnew(false); });
  };
  const more = useCallback(() => {
    if (!got?.next || busy || anew) return;
    const mine = asked.current;
    setBusy(true);
    setStuck('');
    search(s, got.next).then((r) => { if (mine === asked.current) setGot((g) => g && join(g, r)); }).catch((e) => { if (mine === asked.current) setStuck(failed(e)); }).finally(() => { if (mine === asked.current) setBusy(false); });
  }, [got, busy, anew, s, failed]);
  // On a tall window the first ones may not fill it, and then there would be nothing to scroll.
  const near = useCallback(() => { const b = box.current; if (b && !stuck && b.scrollHeight - b.scrollTop - b.clientHeight < 900) more(); }, [more, stuck]);
  useEffect(() => {
    near();
    addEventListener('resize', near);
    return () => removeEventListener('resize', near);
  }, [near]);
  const one = filled && got?.items.find((i) => i.id === open);
  return (
    <>
      <div className="pane">
        <div className="hdr two four">{head}<span className="grow" />{filled ? <><Find value={s.q} set={(q) => seek.set({ q })} placeholder="Search Civitai" style={{ width: 270 }} /><IB icon="arrows-clockwise" label="Look for new ones" disabled={anew || (!got && !problem)} onClick={again} /><Menu icon="gear-six" label="Civitai options" items={[{ label: s.mature ? 'Hide mature models' : 'Show mature models', icon: s.mature ? 'eye-slash' : 'eye', on: () => seek.set({ mature: !s.mature }) }, { label: 'Forget my key', icon: 'key', danger: true, on: () => void ask('/fh/civitai/key', { method: 'DELETE' }).then(() => { setFilled(false); setGot(null); setProblem(''); }).catch(tellNet) }]} /></> : null}</div>
        {filled === null ? <Wait /> : !filled ? <Key why={problem} done={() => setFilled(true)} /> : (
          <div className="gal scroll" ref={box} style={{ paddingLeft: 24 }} onScroll={near}>
            <div className="row" style={{ paddingBottom: 16, flexWrap: 'wrap' }}><Chips label="Kind" items={KINDS} on={(k) => k === s.kind} set={(k) => seek.set({ kind: String(k) })} /><span className="grow" />
              <div style={{ width: 176 }}><Pick label="Made for" custom choices={BASES} value={s.base} set={(b) => seek.set({ base: String(b) })} shown={s.base || 'Any base'} /></div><div style={{ width: 176 }}><Pick label="Sorted" choices={SORTS} value={s.sort} set={(v) => seek.set({ sort: String(v) })} shown={SORTS.find((x) => x[1] === s.sort)?.[0] ?? ''} /></div></div>
            <Downs />
            {problem ? <Miss title="Civitai didn’t answer" text={problem}><B q onClick={() => setN(n + 1)}>Try again</B></Miss> : !got ? <Wait /> : !got.items.length ? got.next && !stuck ? null : <Miss title="Nothing by that name" text="Try fewer words, or another base model." /> : (
              <div className="crd">{got.items.map((i) => { const v = i.versions[0]!, have = i.versions.some((x) => x.have || here.has(x.id)), poster = posterOf(i); return (
                <div className="k" key={i.id}><button type="button" aria-current={i.id === open} aria-label={i.name} onClick={() => setOpen(i.id)}>{poster ? <Img src={poster} /> : <Mark name={i.name} />}<span className="nm"><b className="two-lines" title={i.name}>{i.name}</b><small className="cut">{[v.base, `${short(i.downloads)} downloads`].filter(Boolean).join(', ')}</small></span>{have ? <span className="tag">You have it</span> : null}</button></div>); })}</div>
            )}
            {busy ? <div className="miss"><Spin /></div> : stuck ? <div className="miss"><p>{stuck}</p><B q onClick={more}>Try again</B></div> : null}
          </div>
        )}
        {filled ? <ToTop key={got ? 'list' : 'none'} of={box} /> : null}
      </div>
      {one ? <One key={one.id} item={one} /> : null}
    </>
  );
}
function Key({ why, done }: { /** What was wrong with the one before. */ why: string; done: () => void }) {
  const [text, setText] = useState(''), [busy, setBusy] = useState(false), [problem, setProblem] = useState(why);
  const go = (e: React.FormEvent) => { e.preventDefault(); setBusy(true); setProblem(''); ask('/fh/civitai/key', { json: { key: text }, timeout: 40000 }).then(() => { setText(''); done(); }).catch((x) => setProblem(say(x, true))).finally(() => setBusy(false)); };
  return (
    <div className="sheet scroll"><form className="nw" style={{ maxWidth: 640 }} onSubmit={go}>
      <h2>Get models from Civitai</h2>
      <p>Search and download LoRAs, checkpoints and more, straight into Forge’s folders. Civitai asks for a free key of your own: sign in there, open your account settings, and add one under API keys.</p>
      <div className="row"><input className="in" type="password" autoComplete="off" spellCheck={false} aria-label="Your Civitai key" placeholder="Paste your key here" value={text} onChange={(e) => setText(e.target.value)} style={{ background: 'var(--low)', height: 44 }} /><B l type="submit" busy={busy} disabled={text.trim().length < 8}>Save</B></div>
      <div style={{ margin: '10px 0 0 -14px' }}><B icon="arrow-square-out" onClick={() => visit(KEY_PAGE)}>Open your Civitai account</B></div>
      {problem ? <small className="bad" style={{ marginTop: 10 }}>{problem}</small> : <small style={{ marginTop: 10 }}>It’s kept locked on this PC, sent only to Civitai, and never shown again.</small>}
    </form><Downs /></div>
  );
}
function One({ item }: { item: Item }) {
  const [vid, setVid] = useState(item.versions[0]!.id), v = item.versions.find((x) => x.id === vid)!, [pic, setPic] = useState(0), [places, setPlaces] = useState<Place[] | null>(null), [place, setPlace] = useState(() => put.get().last[item.kind] ?? '0'), [busy, setBusy] = useState(false);
  const down = downs.useValue((d) => d.list.find((x) => x.version === vid && going(x))), done = downs.useValue((d) => d.list.some((x) => x.version === vid && x.state === 'done')), have = v.have || done, paid = have ? null : paidNote(v), home = shelfOf(item.kind);
  useEffect(() => { let live = true; placesFor(item.kind).then((p) => live && setPlaces(p)).catch(() => {}); return () => void (live = false); }, [item.kind]);
  const to = places?.find((p) => p.id === place) ?? places?.[0], tight = full(to, v);
  const go = () => { setBusy(true); bring(item, v, to?.id ?? '0').catch(tellNet).finally(() => setBusy(false)); };
  return (
    <aside className="det">
      <div className="scroll">
        <button type="button" className="pv" aria-label="The next picture" onClick={() => setPic((pic + 1) % Math.max(1, v.pictures.length))}>{v.pictures[pic] ? <Img key={v.pictures[pic].url} src={v.pictures[pic].url} /> : <I n="cube" s={52} />}</button>
        {v.pictures.length > 1 ? <small style={{ textAlign: 'center', paddingTop: 6 }}>{`${pic + 1} of ${v.pictures.length}`}</small> : null}
        <h3 className="sel" style={{ marginTop: 12, overflowWrap: 'anywhere' }}>{item.name}</h3><small>{factsOf(item)}</small>
        {item.versions.length > 1 ? <Block first label="Version"><Pick label="Version" choices={item.versions.map((x): Choice => [`${x.name}${x.base ? `, ${x.base}` : ''}`, x.id])} value={vid} set={(x) => { setVid(Number(x)); setPic(0); }} shown={v.name} /></Block> : null}
        <Block first={item.versions.length < 2} label="Goes into" info={to ? `${size(to.free)} free on ${driveName(to)}` : undefined}>{places ? <Pick label="Goes into" choices={places.map((p): Choice => [p.top ? `${p.name} (${p.drive})` : p.name, p.id])} value={to?.id ?? ''} set={(x) => setPlace(String(x))} shown={to?.name ?? ''} /> : <Spin />}</Block>
        <div style={{ marginTop: 14 }}>
          {home && have ? <Line title={`See it among your ${home[1]}`} go={() => shelf.set({ kind: home[0], base: '', folder: '', name: null })} /> : null}
          <Line title="Open its page on Civitai" icon="arrow-square-out" go={() => visit(pageOf(item, v))} />
        </div>
        <div className="kv sel" style={{ marginTop: 0 }}>{([['Made for', v.base ?? ''], ['Size', size(v.size)], ['Trigger words', v.words], ['About', item.about]] as [string, string][]).flatMap(([a, b]) => (b ? [<span key={a}>{a}</span>, <span key={`${a}v`}>{b}</span>] : []))}</div>
      </div>
      <div className="ft" style={{ flexWrap: 'wrap' }}>{paid ? <small style={{ width: '100%' }}>{paid}</small> : null}{tight && !have ? <small className="bad grow">There isn’t enough room there.</small> : <B l busy={busy || !!down} disabled={have} onClick={go}>{have ? 'You have it' : down ? 'On its way' : `Download, ${size(v.size)}`}</B>}</div>
    </aside>
  );
}
