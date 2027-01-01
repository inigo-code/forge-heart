import { useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { createPortal } from 'react-dom';

import { remember as keep, used } from '@/lib/choose';
import type { Choice } from '@/lib/types';

import { useLeave } from './motion';
import { B, Find, I } from './parts';

type V = Choice[1];
/** What floats now, the last one opened at the end. */
const floating: object[] = [];
/** A box that floats beside what opened it, and closes when you click away. */
export function Pop({ from, onClose, width, tall = 420, roomy, children, label }: { /** Opens where there's most room, not first of all below. */ roomy?: boolean; from: DOMRect; onClose: () => void; width?: number; tall?: number; children: ReactNode; label: string }) {
  const w = Math.max(from.width, width ?? 0), below = innerHeight - from.bottom - 14, above = from.top - 14, up = below < (roomy ? tall : Math.min(tall, 260)) && above > below;
  const box = useRef<HTMLDivElement>(null), left = Math.max(8, Math.min(from.left, innerWidth - w - 8));
  useLeave(box, 90);
  useEffect(() => {
    const away = (e: PointerEvent) => !box.current?.contains(e.target as Node) && onClose();
    const gone = () => onClose(), mine = {};
    // What was pressed keeps the keyboard, so Escape is heard wherever it is. Only the last one opened answers, and a search with words in it, or a number being typed, lets go first.
    const key = (e: KeyboardEvent) => { if (e.key !== 'Escape' || floating.at(-1) !== mine || (e.target as HTMLInputElement).closest?.('.pop :is(.ex, .fnd input:not(:placeholder-shown))')) return; e.preventDefault(); e.stopPropagation(); onClose(); };
    floating.push(mine);
    document.addEventListener('keydown', key, true);
    document.addEventListener('pointerdown', away, true);
    window.addEventListener('blur', gone);
    window.addEventListener('resize', gone);
    return () => { floating.splice(floating.indexOf(mine), 1); document.removeEventListener('keydown', key, true); document.removeEventListener('pointerdown', away, true); window.removeEventListener('blur', gone); window.removeEventListener('resize', gone); };
  }, [onClose]);
  return createPortal(
    <div ref={box} className="pop" role="dialog" aria-label={label} style={{ width: w, left, /* it grows from what was pressed */ transformOrigin: `${from.left + Math.min(from.width, w) / 2 - left}px ${up ? '100%' : '0'}`, maxHeight: Math.min(tall, up ? above : below), ...(up ? { bottom: innerHeight - from.top + 6 } : { top: from.bottom + 6 }) }}>{children}</div>, document.body);
}

const ROW = 38;
type Item = { label: string; value: V; head?: string };
type List = { choices: Choice[]; label: string; remember?: string; custom?: boolean };
/** The list itself: type to find, arrows to move, Enter to choose. Thousands of rows cost no more than twenty. */
function Options({ choices, label, remember, custom, isOn, pick, multi, onClose }: List & { isOn: (v: V) => boolean; pick: (v: V) => void; multi?: boolean; onClose: () => void }) {
  const [q, setQ] = useState(''), [at, setAt] = useState(-1), [top, setTop] = useState(0);
  const box = useRef<HTMLDivElement>(null), search = choices.length > 9 || custom;
  const [last] = useState(() => (remember && choices.length > 12 ? (used.get().last[remember] ?? []) : []));
  const items = useMemo(() => {
    const words = q.toLowerCase().replace(/_/g, ' ').split(/\s+/).filter(Boolean), clean = (c: Choice) => String(c[0]).toLowerCase().replace(/_/g, ' ');
    const hits = words.length ? choices.filter((c) => words.every((w) => clean(c).includes(w))) : choices, all = hits.map(([l, value]): Item => ({ label: l === '' ? 'None' : String(l), value }));
    if (words.length) all.sort((a, b) => Number(b.label.toLowerCase().startsWith(words[0]!)) - Number(a.label.toLowerCase().startsWith(words[0]!)));
    const recent = words.length ? [] : last.flatMap((v) => all.filter((i) => i.value === v));
    if (custom && q.trim() && !choices.some((c) => String(c[0]).toLowerCase() === q.trim().toLowerCase())) all.push({ label: `Use “${q.trim()}”`, value: q.trim() });
    return recent.length ? [...recent.map((r, n) => (n ? r : { ...r, head: 'Used last' })), ...all.map((r, n) => (n ? r : { ...r, head: 'All' }))] : all;
  }, [q, choices, last, custom]);
  const heads = items.filter((i) => i.head).length, first = items.findIndex((i) => isOn(i.value));
  const yOf = (n: number) => 6 + n * ROW + items.slice(0, n + 1).filter((i) => i.head).length * 32;
  useLayoutEffect(() => {
    if (first > 3) box.current!.scrollTop = yOf(first) - 100;
    if (!search) box.current!.focus();
    // Only where it opens.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  const see = (n: number) => { const y = yOf(n), b = box.current!; if (y < b.scrollTop + 6) b.scrollTop = y - 40; else if (y + ROW > b.scrollTop + b.clientHeight) b.scrollTop = y + ROW - b.clientHeight + 6; };
  const key = (e: React.KeyboardEvent) => {
    const now = at < 0 ? (q ? 0 : Math.max(0, first)) : at;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { const n = Math.max(0, Math.min(items.length - 1, at < 0 && e.key === 'ArrowDown' && (q || first < 0) ? 0 : now + (e.key === 'ArrowDown' ? 1 : -1))); setAt(n); see(n); }
    else if (e.key === 'Enter' && items[now]) pick(items[now].value);
    else if (e.key === 'Tab') onClose();
    else return;
    e.preventDefault();
  };
  const from = Math.max(0, Math.floor((top - 80) / ROW) - 2), shown = items.slice(from, from + 24);
  return (
    <div style={{ display: 'contents' }} onKeyDown={key}>
      {search ? <Find autoFocus value={q} set={(t) => { setQ(t); setAt(-1); setTop(0); box.current!.scrollTop = 0; }} placeholder={custom ? 'Find or type your own' : `Search ${choices.length > 40 ? choices.length.toLocaleString('en') : ''}`.trim()} /> : null}
      <div className="opts" ref={box} tabIndex={-1} role="listbox" aria-label={label} aria-multiselectable={multi} onScroll={(e) => setTop(e.currentTarget.scrollTop)}>
        <div style={{ height: items.length * ROW + heads * 32, position: 'relative' }}>
          <div style={{ position: 'absolute', left: 0, right: 0, top: from ? yOf(from) - 6 - (items[from]?.head ? 32 : 0) : 0 }}>
            {shown.map((i, k) => { const n = from + k, on = isOn(i.value); return (
              <div key={n}>{i.head ? <small className="g">{i.head}</small> : null}
                <button type="button" role="option" aria-selected={on} className={n === at ? 'at' : ''} tabIndex={-1} onPointerMove={() => n !== at && setAt(n)} onClick={() => pick(i.value)}>
                  <span className="grow cut" title={i.label.length > 34 ? i.label : undefined}>{i.label}</span>{on ? <I n="check" f="bold" /> : null}
                </button></div>); })}
          </div>
        </div>
        {!items.length ? <small style={{ padding: '4px 10px 10px' }}>Nothing by that name</small> : null}
      </div>
    </div>
  );
}

const quiet = /^(\(?(none|random|any)\)?|automatic|use same .*)$/i;
type One = List & { value: V | null; set: (v: V) => void; shown: string; lit?: boolean; icon?: string; cell?: boolean; /** Only a sign, in a row of tools. */ sign?: string; many?: undefined };
type Many = List & { value: V[]; set: (v: V[]) => void; shown: string; lit?: boolean; icon?: string; cell?: boolean; /** Only a sign, in a row of tools. */ sign?: string; many: true };
/** A list to choose from: closed, it shows what's chosen. */
export function Pick(p: One | Many) {
  const [from, setFrom] = useState<DOMRect | null>(null), me = useRef<HTMLButtonElement>(null);
  const close = useRef(() => setFrom(null)).current;
  const end = () => { close(); me.current?.focus(); };
  const pick = (v: V) => {
    if (p.many) return p.set(p.value.includes(v) ? p.value.filter((x) => x !== v) : [...p.value, v]);
    if (p.remember) keep(p.remember, v);
    p.set(v);
    end();
  };
  return (
    <>
      <button type="button" ref={me} className={p.sign ? `ib ${p.lit ? 'lit' : ''}` : p.cell ? '' : `pk ${p.lit ? 'lit' : ''}`} aria-haspopup="listbox" aria-expanded={!!from} aria-label={p.shown ? `${p.label}: ${p.shown}` : p.label} title={p.sign ? p.label : p.shown.length > 26 ? p.shown : undefined}
        onClick={() => setFrom(from ? null : me.current!.getBoundingClientRect())} onKeyDown={(e) => { if (e.key === 'ArrowDown') { e.preventDefault(); setFrom(me.current!.getBoundingClientRect()); } }}>
        {p.sign ? <I n={p.sign} /> : p.cell ? <><small>{p.label}</small><b>{p.shown}</b></> : <><span className={`cut ${!p.lit && quiet.test(p.shown) ? 'mute' : ''}`}>{p.shown}</span><I n={p.icon ?? 'caret-down'} f={p.icon ? 'fill' : 'bold'} /></>}
      </button>
      {from ? <Pop from={from} onClose={close} width={280} label={p.label}><Options {...p} multi={p.many} isOn={(v) => (p.many ? p.value.includes(v) : p.value === v)} pick={pick} onClose={end} />{p.many ? <div style={{ padding: 8, display: 'flex', justifyContent: 'flex-end', gap: 6 }}>{p.value.length ? <B onClick={() => p.set([])}>Clear</B> : null}<B q onClick={end}>Done</B></div> : null}</Pop> : null}
    </>
  );
}
/** The same list from any button: a menu. */
export function Menu({ items, label, children, icon, title, look }: { look?: string; items: { label: string; icon?: string; danger?: boolean; on: () => void }[]; label: string; children?: ReactNode; icon?: string; title?: string }) {
  const [from, setFrom] = useState<DOMRect | null>(null), close = useRef(() => setFrom(null)).current;
  return (
    <>
      <button type="button" className={look ?? (children ? 'b' : 'ib')} aria-haspopup="menu" aria-label={label} title={title ?? (children ? undefined : label)} onClick={(e) => setFrom(from ? null : e.currentTarget.getBoundingClientRect())}>{icon ? <I n={icon} /> : null}{children}</button>
      {from ? <Pop from={from} onClose={close} width={230} label={label}><div className="opts" role="menu" onKeyDown={(e) => { const s = e.key === 'ArrowDown' ? 1 : e.key === 'ArrowUp' ? -1 : 0; if (!s) return; e.preventDefault(); const a = [...e.currentTarget.querySelectorAll('button')]; a[(a.indexOf(document.activeElement as HTMLButtonElement) + s + a.length) % a.length]?.focus(); }}>{items.map((i, n) => <button type="button" role="menuitem" key={i.label} autoFocus={!n} className={i.danger ? 'bad' : ''} onPointerMove={(e) => e.currentTarget.focus()} onClick={() => { close(); i.on(); }}>{i.icon ? <I n={i.icon} /> : null}{i.label}</button>)}</div></Pop> : null}
    </>
  );
}
