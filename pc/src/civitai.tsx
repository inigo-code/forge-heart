import { useEffect, useState } from 'react';

import { BASES, KINDS, SORTS, again, arrived, bring, downs, drop, factsOf, going, more as join, places as put, placesFor, search, seek, short, tight as full } from '@/lib/civitai';
import type { Found, Item, Place } from '@/lib/civitai';
import { Problem, ask } from '@/lib/pc';
import type { Choice } from '@/lib/types';
import { driveName, size, took } from '@/lib/words';

import { shelf } from './models';
import { Block } from './ui/fields';
import { Img } from './ui/files';
import { B, Chips, Find, I, IB, Line, Miss, Spin, Wait } from './ui/parts';
import { Menu, Pick } from './ui/pick';
import { say, tell, tellNet } from './ui/say';

arrived.say = (name) => tell(`${name} is ready to use`);

// ---- What's on its way
function Downs() {
  const list = downs.useValue((d) => d.list);
  if (!list.length) return null;
  return (
    <div style={{ padding: '0 0 14px' }}>{list.slice(0, 5).map((d) => (
      <div className="e dl" key={d.id}>
        <div className="go"><span><b className="cut">{d.name}</b><small className={d.state === 'failed' ? 'bad' : ''}>{d.state === 'working' ? (d.total ? `${size(d.done)} of ${size(d.total)}${d.rate > 1e5 ? `, ${took((d.total - d.done) / d.rate)} left` : ''}` : 'Starting') : d.state === 'waiting' ? 'Waiting its turn' : d.state === 'done' ? 'Ready to use' : d.state === 'failed' ? say(new Problem(d.problem ?? ''), true) : 'Stopped. What came is kept.'}</small></span></div>
        {d.state === 'failed' || d.state === 'stopped' ? <B onClick={() => void again(d).catch(tellNet)}>{d.state === 'failed' ? 'Try again' : 'Go on'}</B> : null}
        <IB icon="x" size={17} label={going(d) ? 'Stop it' : 'Clear it from the list'} onClick={() => void drop(d).catch(tellNet)} />
        {going(d) ? <span className="pg" style={{ '--p': `${d.total ? (d.done / d.total) * 100 : 0}%` } as React.CSSProperties} /> : null}
      </div>
    ))}</div>
  );
}

// ---- Looking
export function Civitai({ head }: { head: React.ReactNode }) {
  const [filled, setFilled] = useState<boolean | null>(null), s = seek.useValue((x) => x), [got, setGot] = useState<Found | null>(null), [problem, setProblem] = useState(''), [busy, setBusy] = useState(false), [open, setOpen] = useState<number | null>(null), [n, setN] = useState(0);
  useEffect(() => { ask<{ filled: boolean }>('/fh/civitai/key').then((r) => setFilled(r.filled)).catch(() => setFilled(false)); }, []);
  useEffect(() => {
    if (!filled) return;
    let live = true;
    setGot(null);
    setProblem('');
    const t = setTimeout(() => search(s).then((r) => live && setGot(r)).catch((e) => { if (!live) return; if (e.code === 'no-key' || e.code === 'bad-key') setFilled(false); setProblem(say(e, true)); }), 450);
    return () => { live = false; clearTimeout(t); };
  }, [filled, s, n]);
  const more = () => { if (!got?.next || busy) return; setBusy(true); search(s, got.next).then((r) => setGot((g) => g && join(g, r))).catch(tellNet).finally(() => setBusy(false)); };
  const one = got?.items.find((i) => i.id === open);
  return (
    <>
      <div className="pane">
        <div className="hdr">{head}<span className="grow" />{filled ? <><Find value={s.q} set={(q) => seek.set({ q })} placeholder="Search Civitai" style={{ width: 270 }} /><Menu icon="gear-six" label="Civitai options" items={[{ label: s.mature ? 'Hide mature models' : 'Show mature models', icon: s.mature ? 'eye-slash' : 'eye', on: () => seek.set({ mature: !s.mature }) }, { label: 'Forget my key', icon: 'key', danger: true, on: () => void ask('/fh/civitai/key', { method: 'DELETE' }).then(() => { setFilled(false); setGot(null); }).catch(tellNet) }]} /></> : null}</div>
        {filled === null ? <Wait /> : !filled ? <Key done={() => setFilled(true)} /> : (
          <div className="gal scroll" style={{ paddingLeft: 24 }} onScroll={(e) => { const b = e.currentTarget; if (b.scrollHeight - b.scrollTop - b.clientHeight < 900) more(); }}>
            <div className="row" style={{ paddingBottom: 16, flexWrap: 'wrap' }}><Chips label="Kind" items={KINDS} on={(k) => k === s.kind} set={(k) => seek.set({ kind: String(k) })} /><span className="grow" />
              <div style={{ width: 176 }}><Pick label="Made for" custom choices={BASES} value={s.base} set={(b) => seek.set({ base: String(b) })} shown={s.base || 'Any base'} /></div><div style={{ width: 176 }}><Pick label="Sorted" choices={SORTS} value={s.sort} set={(v) => seek.set({ sort: String(v) })} shown={SORTS.find((x) => x[1] === s.sort)?.[0] ?? ''} /></div></div>
            <Downs />
            {problem ? <Miss title="Civitai didn’t answer" text={problem}><B q onClick={() => setN(n + 1)}>Try again</B></Miss> : !got ? <Wait /> : !got.items.length ? <Miss title="Nothing by that name" text="Try fewer words, or another base model." /> : (
              <div className="crd">{got.items.map((i) => { const v = i.versions[0]!, have = i.versions.some((x) => x.have); return (
                <div className="k" key={i.id}><button type="button" aria-current={i.id === open} aria-label={i.name} onClick={() => setOpen(i.id)}><I n="cube" />{v.pictures[0] ? <Img src={v.pictures[0].url} /> : null}{have ? <span className="tag">You have it</span> : null}</button><b className="cut" title={i.name}>{i.name}</b><small className="cut">{[v.base, `${short(i.downloads)} downloads`].filter(Boolean).join(', ')}</small></div>); })}</div>
            )}
            {busy ? <div className="miss"><Spin /></div> : null}
          </div>
        )}
      </div>
      {one ? <One key={one.id} item={one} /> : null}
    </>
  );
}
function Key({ done }: { done: () => void }) {
  const [text, setText] = useState(''), [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  const go = (e: React.FormEvent) => { e.preventDefault(); setBusy(true); setProblem(''); ask('/fh/civitai/key', { json: { key: text }, timeout: 40000 }).then(() => { setText(''); done(); }).catch((x) => setProblem(say(x, true))).finally(() => setBusy(false)); };
  return (
    <div className="sheet scroll"><form className="nw" style={{ maxWidth: 640 }} onSubmit={go}>
      <h2>Get models from Civitai</h2>
      <p>Search and download LoRAs, checkpoints and more, straight into Forge’s folders. Civitai asks for a free key of your own: sign in there, open your account settings, and add one under API keys.</p>
      <div className="row"><input className="in" type="password" autoComplete="off" spellCheck={false} aria-label="Your Civitai key" placeholder="Paste your key here" value={text} onChange={(e) => setText(e.target.value)} style={{ background: 'var(--low)', height: 44 }} /><B l type="submit" busy={busy} disabled={text.trim().length < 8}>Save</B></div>
      {problem ? <small className="bad" style={{ marginTop: 10 }}>{problem}</small> : <small style={{ marginTop: 10 }}>It’s kept locked on this PC, sent only to Civitai, and never shown again.</small>}
    </form><Downs /></div>
  );
}
function One({ item }: { item: Item }) {
  const [vid, setVid] = useState(item.versions[0]!.id), v = item.versions.find((x) => x.id === vid)!, [pic, setPic] = useState(0), [places, setPlaces] = useState<Place[] | null>(null), [place, setPlace] = useState(() => put.get().last[item.kind] ?? '0'), [busy, setBusy] = useState(false);
  const down = downs.useValue((d) => d.list.find((x) => x.version === vid && going(x))), done = downs.useValue((d) => d.list.some((x) => x.version === vid && x.state === 'done')), have = v.have || done;
  useEffect(() => { let live = true; placesFor(item.kind).then((p) => live && setPlaces(p)).catch(() => {}); return () => void (live = false); }, [item.kind]);
  const to = places?.find((p) => p.id === place) ?? places?.[0], tight = full(to, v);
  const go = () => { setBusy(true); bring(item, v, to?.id ?? '0').catch(tellNet).finally(() => setBusy(false)); };
  return (
    <aside className="det">
      <div className="scroll">
        <button type="button" className="pv" aria-label="The next picture" onClick={() => setPic((pic + 1) % Math.max(1, v.pictures.length))}>{v.pictures[pic] ? <img src={v.pictures[pic].url} alt="" /> : <I n="cube" s={52} />}</button>
        {v.pictures.length > 1 ? <small style={{ textAlign: 'center', paddingTop: 6 }}>{`${pic + 1} of ${v.pictures.length}`}</small> : null}
        <h3 className="sel" style={{ marginTop: 12, overflowWrap: 'anywhere' }}>{item.name}</h3><small>{factsOf(item)}</small>
        {item.versions.length > 1 ? <Block first label="Version"><Pick label="Version" choices={item.versions.map((x): Choice => [`${x.name}${x.base ? `, ${x.base}` : ''}`, x.id])} value={vid} set={(x) => { setVid(Number(x)); setPic(0); }} shown={v.name} /></Block> : null}
        <Block first={item.versions.length < 2} label="Goes into" info={to ? `${size(to.free)} free on ${driveName(to)}` : undefined}>{places ? <Pick label="Goes into" choices={places.map((p): Choice => [p.top ? `${p.name} (${p.drive})` : p.name, p.id])} value={to?.id ?? ''} set={(x) => setPlace(String(x))} shown={to?.name ?? ''} /> : <Spin />}</Block>
        <div className="kv sel">{([['Made for', v.base ?? ''], ['Size', size(v.size)], ['Trigger words', v.words], ['About', item.about]] as [string, string][]).flatMap(([a, b]) => (b ? [<span key={a}>{a}</span>, <span key={`${a}v`}>{b}</span>] : []))}</div>
        {item.kind === 'LORA' && have ? <Line title="See it among your LoRAs" go={() => shelf.set({ kind: 'loras' })} /> : null}
      </div>
      <div className="ft">{tight && !have ? <small className="bad grow">There isn’t enough room there.</small> : <B l busy={busy || !!down} disabled={have || v.early} onClick={go}>{have ? 'You have it' : down ? 'On its way' : v.early ? 'Early access only' : `Download, ${size(v.size)}`}</B>}</div>
    </aside>
  );
}
