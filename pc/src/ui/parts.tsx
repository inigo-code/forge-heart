import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { ButtonHTMLAttributes, CSSProperties, ReactNode, RefObject } from 'react';

import { OUT, calm } from './motion';

export const I = ({ n, f, s }: { n: string; f?: 'fill' | 'bold' | false; s?: number }) => <i aria-hidden className={`ph${f ? `-${f}` : ''} ph-${n}`} style={s ? { fontSize: s } : undefined} />;
export const Spin = () => <span className="spin" role="progressbar" aria-label="Working" />;

type BP = Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'children'> & { q?: boolean; l?: boolean; danger?: boolean; busy?: boolean; icon?: string; fill?: boolean; children: ReactNode };
export const B = ({ q, l, danger, busy, icon, fill, children, className = '', disabled, ...rest }: BP) => (
  <button type="button" className={`b ${q ? 'q' : ''} ${l ? 'l' : ''} ${danger ? 'danger' : ''} ${className}`} disabled={disabled || busy} {...rest}>{busy ? <Spin /> : icon ? <I n={icon} f={fill && 'fill'} /> : null}{children}</button>
);
export const Big = ({ q, busy, children, className = '', disabled, ...rest }: Omit<BP, 'l' | 'danger' | 'icon'>) => <button type="button" className={`big ${q ? 'q' : ''} ${className}`} disabled={disabled || busy} {...rest}>{busy ? <Spin /> : null}{children}</button>;
/** A sign without words. Its name shows when the pointer rests on it. */
export const IB = ({ icon, label, on, lit, fill, bold, size, className = '', ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { icon: string; label: string; on?: boolean; lit?: boolean; fill?: boolean; bold?: boolean; size?: number }) => (
  <button type="button" title={label} aria-label={label} aria-pressed={on} className={`ib ${on ? 'on' : ''} ${lit ? 'lit' : ''} ${className}`} {...rest}><I n={icon} f={fill || on ? 'fill' : bold ? 'bold' : false} s={size} /></button>
);
export const Sw = ({ on, set, label, disabled }: { on: boolean; set: (v: boolean) => void; label: string; disabled?: boolean }) => <button type="button" role="switch" aria-checked={on} aria-label={label} disabled={disabled} className="sw" onClick={() => set(!on)} />;

const arrows = (e: React.KeyboardEvent<HTMLElement>) => {
  const step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
  if (!step) return;
  e.preventDefault();
  const all = [...e.currentTarget.querySelectorAll('button')], to = all[(all.indexOf(document.activeElement as HTMLButtonElement) + step + all.length) % all.length];
  to?.focus();
  to?.click();
};
export function Seg<V extends string | number>({ items, value, set, label, style, words }: { /** Large words with a line under the one that's on: a page's own parts. */ words?: boolean; items: [string, V][]; value: V; set: (v: V) => void; label: string; style?: CSSProperties }) {
  const box = useRef<HTMLDivElement>(null), was = useRef(value);
  // The mark slides from the one that was on. It belongs to the button it's on, so it always fits it.
  useLayoutEffect(() => {
    const all = box.current!.children, a = all[items.findIndex(([, v]) => v === was.current)] as HTMLElement | undefined, b = all[items.findIndex(([, v]) => v === value)] as HTMLElement | undefined;
    was.current = value;
    if (!a || !b || a === b || !b.offsetWidth || calm()) return;
    b.querySelector('.thumb')?.animate({ transform: [`translateX(${a.offsetLeft + a.offsetWidth / 2 - b.offsetLeft - b.offsetWidth / 2}px) scaleX(${a.offsetWidth / b.offsetWidth})`, 'none'] }, { duration: 220, easing: OUT });
  }, [value]); // eslint-disable-line react-hooks/exhaustive-deps
  return <div className={words ? 'seg2 words' : 'seg2'} ref={box} role="radiogroup" aria-label={label} style={style} onKeyDown={arrows}>{items.map(([t, v]) => <button type="button" key={String(v)} role="radio" aria-checked={v === value} tabIndex={v === value ? 0 : -1} onClick={() => set(v)}>{v === value ? <span className="thumb" /> : null}<span>{t}</span></button>)}</div>;
}
export function Chips<V extends string | number>({ items, on, set, many, label }: { items: [string, V][]; on: (v: V) => boolean; set: (v: V) => void; many?: boolean; label: string }) {
  return <div className="chs" role={many ? 'group' : 'radiogroup'} aria-label={label}>{items.map(([t, v]) => <button type="button" key={String(v)} role={many ? 'checkbox' : 'radio'} aria-checked={on(v)} onClick={() => set(v)}>{t}</button>)}</div>;
}
/** A line that opens something, or turns something on, or both. */
export function Line({ title, sub, go, on, set, first, right, icon, lit }: { title: ReactNode; sub?: ReactNode; go?: () => void; on?: boolean; set?: (v: boolean) => void; first?: boolean; right?: ReactNode; icon?: string; lit?: boolean }) {
  const words = <><span><b className="cut">{title}</b>{sub ? <small className={`cut ${lit ? 'lit' : ''}`} title={typeof sub === 'string' ? sub : undefined}>{sub}</small> : null}</span>{go && !set && !right ? <I n={icon ?? 'caret-right'} f="bold" /> : null}</>;
  return <div className={`e ${first ? 'z' : ''}`}>{go ? <button type="button" className="go" onClick={go}>{words}</button> : <div className="go">{words}</div>}{right}{set ? <Sw on={!!on} set={set} label={typeof title === 'string' ? title : 'Switch'} /> : null}</div>;
}
export function Find({ value, set, placeholder, style, autoFocus }: { value: string; set: (t: string) => void; placeholder: string; style?: CSSProperties; autoFocus?: boolean }) {
  return <label className="fnd" style={style}><I n="magnifying-glass" /><input value={value} onChange={(e) => set(e.target.value)} placeholder={placeholder} aria-label={placeholder} spellCheck={false} autoFocus={autoFocus} onKeyDown={(e) => { if (e.key === 'Escape' && value) { e.stopPropagation(); set(''); } }} />{value ? <IB icon="x" label="Clear" size={16} onClick={() => set('')} /> : null}</label>;
}
export const Miss = ({ icon, title, text, children }: { icon?: string; title: string; text?: string; children?: ReactNode }) => <div className="miss">{icon ? <I n={icon} f="fill" s={44} /> : null}<h2>{title}</h2>{text ? <p>{text}</p> : null}{children}</div>;
export const Wait = ({ text }: { text?: string }) => <div className="miss"><Spin />{text}</div>;
/** Goes back to the start of a long list. It shows once you're a screen down, and stands in the list's corner. */
export function ToTop({ of }: { of: RefObject<HTMLElement | null> }) {
  const [far, setFar] = useState(false);
  useEffect(() => {
    const b = of.current;
    if (!b) return;
    const look = () => setFar(b.scrollTop > b.clientHeight);
    look();
    b.addEventListener('scroll', look, { passive: true });
    return () => b.removeEventListener('scroll', look);
  }, [of]);
  const up = () => {
    const b = of.current!;
    b.scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches || b.scrollTop > b.clientHeight * 8 ? 'auto' : 'smooth' });
    b.querySelector<HTMLElement>('button')?.focus({ preventScroll: true }); // the keys go on from the top too
  };
  return far ? <IB icon="caret-up" bold size={20} label="Back to the top" className="totop" onClick={up} /> : null;
}
