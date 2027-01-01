import { useEffect, useMemo, useRef, useState } from 'react';

import { used as usedLast, remember } from '@/lib/choose';
import { useShelf } from '@/lib/library';
import { setCore, useCore } from '@/lib/make';
import { dropLora, loras as lorasIn, setLora } from '@/lib/prompt';
import type { Card, Tab } from '@/lib/types';
import { num, plain } from '@/lib/words';

import { shelf } from '~/models';
import { ui } from '~/state';
import { Img, cardUrl } from '~/ui/files';
import { Mark } from '~/ui/glow';
import { Find, I, IB } from '~/ui/parts';
import { Pop } from '~/ui/pick';
import { Exact } from '~/ui/rule';

const same = (a: string, b: string) => a.toLowerCase() === b.toLowerCase();
const cardOf = (all: Card[] | null, name: string) => all?.find((l) => same(l.name, name) || same(l.alias ?? l.name, name));

/** The LoRAs a prompt uses, each with its picture and weight, under the words. */
export function Used({ tab }: { tab: Tab }) {
  const { value, set } = useCore(tab, 'prompt'), text = String(value ?? ''), all = useShelf('loras');
  const mine = useMemo(() => lorasIn(text).filter((l, n, a) => a.findIndex((x) => same(x.name, l.name)) === n), [text]);
  if (!mine.length) return null;
  return (
    <div className="us scroll" role="group" aria-label="LoRAs in this prompt">
      {mine.map((l) => {
        const k = cardOf(all, l.name), name = plain(l.name), by = (d: number) => () => set(setLora(text, l.name, Math.round((l.weight + d) * 100) / 100));
        return (
          <div key={l.name} className={all?.length && !k ? 'gone' : ''}>
            <button type="button" className="to" title={k ? `See ${name} on Models` : undefined} disabled={!k} onClick={() => { shelf.set({ kind: 'loras', folder: '', base: '', name: k!.name }); ui.set({ view: 'models' }); }}>
              <span className="pic">{k?.preview ? <Img src={cardUrl('loras', k.name, 160)} /> : <Mark name={name} />}</span>
              <b className={`cut ${all?.length && !k ? 'bad' : ''}`}>{name}</b>{all?.length && !k ? <small className="bad">Not on your PC</small> : null}
            </button>
            <IB icon="minus" bold size={14} label={`${name}, less`} disabled={l.weight <= -4} onClick={by(-0.05)} />
            <Exact label={`${name}, weight`} value={l.weight} min={-4} max={4} set={(w) => set(setLora(text, l.name, w))} />
            <IB icon="plus" bold size={14} label={`${name}, more`} disabled={l.weight >= 4} onClick={by(0.05)} />
            <IB icon="x" size={16} label={`Take ${name} out of the prompt`} onClick={() => set(dropLora(text, l.name, k?.words))} />
          </div>);
      })}
    </div>
  );
}

const ACROSS = 4, STEP = 48;
/** The LoRAs by their pictures. One press puts it in the prompt, another takes it out. */
export function PickLora({ tab, onNone }: { tab: Tab; onNone: () => void }) {
  const all = useShelf('loras'), me = useRef<HTMLButtonElement>(null), [from, setFrom] = useState<DOMRect | null>(null), close = useRef(() => setFrom(null)).current;
  return (
    <>
      <button type="button" ref={me} className="ib" title="Add a LoRA" aria-label="Add a LoRA" aria-haspopup="dialog" aria-expanded={!!from} onClick={() => (all?.length ? setFrom(from ? null : me.current!.getBoundingClientRect()) : onNone())}><I n="cube" /></button>
      {from ? <Pop roomy from={from} width={540} tall={560} label="LoRAs" onClose={close}><Wall tab={tab} all={all ?? []} onClose={() => { close(); me.current?.focus(); }} /></Pop> : null}
    </>
  );
}
function Wall({ tab, all, onClose }: { tab: Tab; all: Card[]; onClose: () => void }) {
  const text = String(useCore(tab, 'prompt').value ?? ''), [q, setQ] = useState(''), [at, setAt] = useState(-1), [room, setRoom] = useState(STEP), box = useRef<HTMLDivElement>(null);
  const [last] = useState(() => usedLast.get().last.lora ?? []);
  const on = useMemo(() => new Map(lorasIn(text).map((l) => [l.name.toLowerCase(), l.weight])), [text]);
  const shown = useMemo(() => {
    const words = q.toLowerCase().split(/[\s_]+/).filter(Boolean), hits = all.filter((k) => { const t = `${k.name} ${k.words ?? ''} ${k.base ?? ''} ${k.folder ?? ''}`.toLowerCase().replace(/_/g, ' '); return words.every((w) => t.includes(w)); });
    // The ones used last come first, until you look for something.
    const rank = (k: Card) => { const n = last.indexOf(k.name); return n < 0 ? 99 : n; };
    return words.length ? hits : [...hits].sort((a, b) => rank(a) - rank(b));
  }, [all, q, last]);
  const flip = (k: Card) => {
    const has = on.has(k.name.toLowerCase());
    if (!has) remember('lora', k.name);
    setCore(tab, { prompt: has ? dropLora(text, k.name, k.words) : setLora(text, k.name, k.weight || 0.8, k.words) });
  };
  useEffect(() => { if (at >= 0) box.current?.querySelector(`[data-n="${at}"]`)?.scrollIntoView({ block: 'nearest' }); }, [at]);
  const key = (e: React.KeyboardEvent) => {
    const by = { ArrowDown: ACROSS, ArrowUp: -ACROSS, ...(at >= 0 ? { ArrowRight: 1, ArrowLeft: -1 } : {}) }[e.key];
    if (by) { const n = at < 0 ? 0 : at + by; if (n < 0) setAt(-1); else { const to = Math.min(shown.length - 1, n); setAt(to); if (to >= room) setRoom(to + STEP); } }
    else if (e.key === 'Enter' && (e.target as HTMLElement).tagName === 'INPUT') { const k = shown[Math.max(0, at)]; if (k) flip(k); }
    else if (e.key === 'Tab') onClose();
    else return;
    e.preventDefault();
  };
  return (
    <div style={{ display: 'contents' }} onKeyDown={key}>
      <Find autoFocus value={q} set={(t) => { setQ(t); setAt(-1); setRoom(STEP); box.current?.scrollTo(0, 0); }} placeholder={`Search ${all.length.toLocaleString('en')} LoRAs`} />
      <div className="wall scroll" ref={box} role="group" aria-label="LoRAs" onScroll={(e) => { const b = e.currentTarget; if (b.scrollHeight - b.scrollTop - b.clientHeight < 600 && room < shown.length) setRoom(room + STEP); }}>
        {shown.slice(0, room).map((k, n) => {
          const w = on.get(k.name.toLowerCase()), name = plain(k.name);
          return <button type="button" key={k.name} data-n={n} tabIndex={-1} className={n === at ? 'at' : ''} aria-pressed={w !== undefined} title={name} onClick={() => flip(k)}><span className="pic">{k.preview ? <Img src={cardUrl('loras', k.name)} /> : <Mark name={name} />}</span><b className="cut">{name}</b><small className={`cut ${w === undefined ? '' : 'lit'}`}>{w === undefined ? (k.base ?? '') : `In use at ${num(w)}`}</small></button>;
        })}
        {shown.length ? null : <small style={{ gridColumn: '1 / -1', padding: '4px 4px 12px' }}>Nothing by that name</small>}
      </div>
    </div>
  );
}
