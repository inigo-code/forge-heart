import { useEffect, useMemo, useState } from 'react';

import { ask, forgeOn, link } from '@/lib/pc';
import { ago, many } from '@/lib/words';

import { show } from '../acts';
import { B, Find, I, IB, Miss, Seg, Spin, Sw, Wait } from '../ui/parts';
import { Menu } from '../ui/pick';
import { Dialog, confirm, say, tell, tellNet } from '../ui/say';
import { restart, useAsk } from './forge';

export type Packed = { id: string; name: string; about: string; have: boolean };
type One = { name: string; title: string; on: boolean; url: string; at: number; behind: number | null; busy: string | null; linked: boolean; packed?: boolean };
export type Known = { name: string; url: string; about: string; stars: number; neo: boolean; ads: boolean; online: boolean; language: boolean; at: string; by: string; have: boolean };
const nameOf = (e: One) => e.title || e.name.replace(/^(a1111[-_])?(sd|stable[-_]diffusion)[-_](webui[-_]|forge[-_])*/i, '').replace(/[-_]+/g, ' ').trim().replace(/^./, (c) => c.toUpperCase());

/** Everything added to Forge, and everything that can be. */
export function ExtensionsPage() {
  const [seg, setSeg] = useState<'have' | 'more'>('have'), [q, setQ] = useState(''), [checking, setChecking] = useState(false), [address, setAddress] = useState(false), on = link.useValue(forgeOn);
  const { got, setGot, problem, read } = useAsk<{ list: One[]; packed: Packed[]; restart: boolean }>('/fh/extensions'), [busy, setBusy] = useState<Set<string>>(new Set());
  useEffect(() => { void read(); }, [on, read]); // once Forge has started again, nothing is waiting any more
  const working = async (id: string, what: () => Promise<unknown>, said?: string) => { setBusy((b) => new Set(b).add(id)); try { await what(); await read(); if (said) tell(said); } catch (e) { tellNet(e); } finally { setBusy((b) => new Set([...b].filter((x) => x !== id))); } };
  const one = (e: One, json: unknown, said?: string) => working(e.name, () => ask(`/fh/extensions/${encodeURIComponent(e.name)}`, { json, timeout: 300000 }), said);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean), list = (got?.list ?? []).filter((e) => words.every((w) => `${e.name} ${nameOf(e)}`.toLowerCase().includes(w))), offered = got?.packed.filter((p) => !p.have) ?? [], news = got?.list.filter((e) => e.behind) ?? [];
  const add = (id: string, json: unknown, name: string) => working(id, () => ask('/fh/extensions', { json, timeout: 600000 }), `${name} is added${on ? '. Restart Forge to use it' : ''}`);
  return (
    <div className="pane">
      <div className="hdr two"><h2>Extensions</h2><Seg label="Which extensions" items={[[got ? `On this PC, ${got.list.length}` : 'On this PC', 'have'], ['Get more', 'more']]} value={seg} set={(v) => { setSeg(v); setQ(''); }} /><span className="grow" /><Find value={q} set={setQ} placeholder={seg === 'have' ? 'Search yours' : 'Search every extension'} style={{ width: 250 }} />
        <Menu icon="dots-three-outline" label="More" items={[{ label: 'Check for updates', icon: 'arrows-clockwise', on: () => { setChecking(true); void read('?check').then((r) => r && tell(r.list.some((e) => e.behind) ? `${many(r.list.filter((e) => e.behind).length, 'update')} to get` : 'They’re all up to date')).finally(() => setChecking(false)); } }, { label: 'Add one by its address', icon: 'link', on: () => setAddress(true) }, { label: 'Open their folder', icon: 'folder-open', on: () => show({ what: 'extensions' }) }]} /></div>
      <div className="sheet scroll"><div className="w1" style={{ maxWidth: 900 }}>
        {got?.restart && on ? <div className="nw row"><div className="grow"><h2>Restart Forge to finish</h2><small>What you changed here is used the next time it starts.</small></div><B l onClick={() => void restart()}>Restart Forge</B></div> : null}
        {offered.map((p) => <div className="nw row" key={p.id}><div className="grow"><h2>{p.name}</h2><small style={{ maxWidth: '62ch' }}>{p.about}</small></div><B l busy={busy.has(p.id)} onClick={() => void add(p.id, { packed: p.id }, p.name)}>Add to Forge</B></div>)}
        {seg === 'more' ? <More q={q} busy={busy} add={(e) => (e.ads || e.online ? confirm({ title: `Add ${e.name}?`, text: e.ads ? 'Forge’s list says this one shows advertising.' : 'Forge’s list says this one sends something over the internet.', yes: 'Add it', onYes: () => void add(e.url, { url: e.url }, e.name) }) : add(e.url, { url: e.url }, e.name))} read={got} />
          : !got ? problem ? <Miss title="The list didn’t load" text={problem}><B q onClick={() => void read()}>Try again</B></Miss> : <Wait />
            : <>
              {checking ? <div className="row mute" style={{ padding: '2px 0 14px' }}><Spin />Looking for updates</div> : news.length > 1 ? <div className="row" style={{ paddingBottom: 12 }}><small className="grow">{many(news.length, 'extension')} can be updated</small><B q onClick={() => void Promise.all(news.map((e) => one(e, { update: true })))}>Update them all</B></div> : null}
              {list.length ? list.map((e, k) => (
                <div className={`set ${k ? '' : 'z'}`} key={e.name}><p className="grow"><b>{nameOf(e)}</b><small className="cut">{[e.on ? null : 'Off', e.behind ? 'An update is out' : null, e.linked ? 'Kept in another folder' : e.packed ? 'Came with Forge Heart' : e.at ? `From ${ago(e.at)}` : null].filter(Boolean).join(', ') || 'Came without a date'}</small></p>
                  {busy.has(e.name) || e.busy ? <Spin /> : e.behind ? <B q onClick={() => void one(e, { update: true }, `${nameOf(e)} is updated`)}>Update</B> : null}
                  <Menu icon="dots-three-outline" label={`More for ${nameOf(e)}`} items={[...(e.url ? [{ label: 'Its page', icon: 'arrow-square-out', on: () => void window.open(e.url, '_blank', 'noreferrer') }] : []), { label: 'Remove', icon: 'trash', danger: true, on: () => confirm({ title: `Remove ${nameOf(e)}?`, text: e.linked ? 'Forge stops using it. Its own folder stays where it is.' : 'It goes to the Recycle Bin, with anything saved in its folder.', yes: 'Remove', danger: true, onYes: () => void working(e.name, () => ask(`/fh/extensions/${encodeURIComponent(e.name)}`, { method: 'DELETE', timeout: 120000 }), `${nameOf(e)} is removed`) }) }]} />
                  <Sw label={nameOf(e)} on={e.on} set={(v) => { setGot((g) => g && { ...g, list: g.list.map((x) => (x === e ? { ...x, on: v } : x)) }); void one(e, { on: v }); }} /></div>
              )) : <Miss icon="puzzle-piece" title={words.length ? 'Nothing by that name' : 'No extensions yet'} text={words.length ? 'It may be under Get more.' : 'They add new tools to Forge.'}><B q onClick={() => setSeg('more')}>Get more</B></Miss>}
            </>}
      </div></div>
      {address ? <Address close={() => setAddress(false)} done={() => void read()} /> : null}
    </div>
  );
}
function Address({ close, done }: { close: () => void; done: () => void }) {
  const [text, setText] = useState(''), [busy, setBusy] = useState(false), [problem, setProblem] = useState('');
  const go = (e: React.FormEvent) => { e.preventDefault(); setBusy(true); setProblem(''); ask('/fh/extensions', { json: { url: text.trim() }, timeout: 600000 }).then(() => { tell('It’s added'); done(); close(); }).catch((x) => setProblem(say(x, true))).finally(() => setBusy(false)); };
  return <Dialog title="Add one by its address" onClose={close}><form onSubmit={go}><p>An extension is a program that runs on your PC. Add only ones from people you trust.</p><input className="in" aria-label="Address" placeholder="https://github.com/…" value={text} onChange={(e) => setText(e.target.value)} spellCheck={false} />{problem ? <small className="bad" style={{ marginTop: 8 }}>{problem}</small> : null}<div className="q2" style={{ marginTop: 20 }}><B q onClick={close}>Cancel</B><B l type="submit" busy={busy} disabled={!text.trim()}>Add it</B></div></form></Dialog>;
}
export const useKnown = () => useAsk<Known[]>('/fh/extensions-known');
/** Best known first, and the ones made for Forge Neo before those. */
export const sorted = (list: Known[], q: string) => { const words = q.toLowerCase().split(/\s+/).filter(Boolean); return list.filter((e) => !e.language && words.every((w) => `${e.name} ${e.about} ${e.by}`.toLowerCase().includes(w))).sort((a, b) => Number(b.neo) - Number(a.neo) || b.stars - a.stars); };
export const Facts = ({ e }: { e: Known }) => <small className="cut">{[e.neo ? 'Made for Forge Neo' : null, `by ${e.by}`, e.stars ? `${many(e.stars, 'star')}` : null, e.ads ? 'shows ads' : null].filter(Boolean).join(', ').replace(/^./, (c) => c.toUpperCase())}</small>;
function More({ q, busy, add, read }: { q: string; busy: Set<string>; add: (e: Known) => void; read: unknown }) {
  const k = useKnown(), [n, setN] = useState(60), [last, setLast] = useState(read), list = useMemo(() => sorted(k.got ?? [], q), [k.got, q]);
  if (last !== read) { setLast(read); void k.read(); }
  if (!k.got) return k.problem ? <Miss title="The list didn’t load" text={k.problem}><B q onClick={() => void k.read()}>Try again</B></Miss> : <Wait />;
  return (
    <>
      <p className="mute" style={{ paddingBottom: 8, maxWidth: '70ch' }}>These come from Forge Neo’s own list. Their makers are independent, so look at an extension’s page before you add it.</p>
      {list.length ? list.slice(0, n).map((e, i) => (
        <div className={`set ${i ? '' : 'z'}`} key={e.url}><p className="grow"><b>{e.name}</b><small className="two-lines">{e.about}</small><Facts e={e} /></p><IB icon="arrow-square-out" label="Its page" onClick={() => void window.open(e.url, '_blank', 'noreferrer')} />{e.have ? <small className="row" style={{ width: 84, justifyContent: 'center', gap: 6 }}><I n="check" s={16} />Added</small> : <B q style={{ width: 84 }} busy={busy.has(e.url)} onClick={() => add(e)}>Add</B>}</div>
      )) : <Miss title="Nothing with those words" text="Try one word, or add it by its address from the menu above." />}
      {list.length > n ? <div style={{ display: 'grid', placeItems: 'center', padding: 18 }}><B q onClick={() => setN(n + 100)}>Show more</B></div> : null}
    </>
  );
}
