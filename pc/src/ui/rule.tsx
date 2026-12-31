import { memo, useLayoutEffect, useRef, useState } from 'react';

import { marks, snap, stepOf } from '@/lib/scale';
import { useTyping } from '@/lib/typing';
import { num } from '@/lib/words';

import { I } from './parts';

const SIDE = 14;
const Engraved = memo(function Engraved({ w, min, max, big }: { w: number; min: number; max: number; big: number }) {
  const X = (v: number) => SIDE + ((w - SIDE * 2) * (v - min)) / (max - min || 1);
  const px = X(min + big) - X(min), parts = px >= 50 ? 10 : px >= 24 ? 5 : 2;
  let fine = '', long = '';
  for (let k = Math.ceil((min / big) * parts - 1e-6); k <= Math.floor((max / big) * parts + 1e-6); k++) {
    const x = X((k * big) / parts).toFixed(2);
    if (k % parts === 0) long += `M${x} 0V20`;
    else fine += `M${x} 0V${parts === 10 && k % 5 === 0 ? 14 : 9}`;
  }
  return <><path d={fine} stroke="var(--rule)" opacity=".6" /><path d={long} stroke="var(--rule)" strokeWidth="1.6" /></>;
});

type P = { value: number; min: number; max: number; step?: number; set: (v: number) => void; label: string };
/** A steel rule with a pointer on it. Drag along it, press where it should be, or use the arrow keys. */
export function Rule({ value, min, max, step: given, set, label }: P) {
  const box = useRef<HTMLDivElement>(null);
  const [w, setW] = useState(0);
  const step = stepOf(min, max, given), held = Math.min(max, Math.max(min, value)), inner = Math.max(1, w - SIDE * 2);
  const { big, at } = marks(min, max, w > 340 ? 6 : w > 260 ? 5 : 4), place = SIDE + (inner * (held - min)) / (max - min || 1);
  // Where the numbers would touch, every second one is written.
  const tight = Math.max(...at.map((m) => num(m).length)) * 8 + 8 > (inner * big) / (max - min || 1), told = tight ? at.filter((m) => Math.round(m / big) % 2 === 0) : at;
  useLayoutEffect(() => {
    const o = new ResizeObserver(([e]) => setW(Math.round(e!.contentRect.width)));
    o.observe(box.current!);
    return () => o.disconnect();
  }, []);
  const move = (e: React.PointerEvent) => {
    const x = e.clientX - box.current!.getBoundingClientRect().left, v = snap(min + ((Math.min(SIDE + inner, Math.max(SIDE, x)) - SIDE) / inner) * (max - min), min, max, step);
    if (v !== value) set(v);
  };
  return (
    <div ref={box} className="rl" role="slider" tabIndex={0} aria-label={label} aria-valuemin={min} aria-valuemax={max} aria-valuenow={held}
      onPointerDown={(e) => { if (e.button) return; e.currentTarget.setPointerCapture(e.pointerId); move(e); }} onPointerMove={(e) => e.currentTarget.hasPointerCapture(e.pointerId) && move(e)}
      onKeyDown={(e) => {
        const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10 }[e.key];
        if (by) set(snap(held + by * step, min, max, step));
        else if (e.key === 'Home') set(min);
        else if (e.key === 'End') set(max);
        else return;
        e.preventDefault();
      }}>
      {w ? (
        <svg width={w} height={54}>
          <Engraved w={w} min={min} max={max} big={big} />
          {told.map((m) => { const x = SIDE + (inner * (m - min)) / (max - min || 1), edge = x < 22 ? 'start' : x > w - 22 ? 'end' : 'middle'; return Math.abs(x - place) < 24 ? null : <text key={m} x={edge === 'start' ? 8 : edge === 'end' ? w - 8 : x} y={39} textAnchor={edge}>{num(m)}</text>; })}
          <path d="M-1.500 0h3v44l6 10h-15l6-10z" fill="var(--act)" transform={`translate(${place} 0)`} />
        </svg>
      ) : null}
    </div>
  );
}
/** A rule with a button at each end for one notch at a time. */
export function RuleBox(p: P) {
  const step = stepOf(p.min, p.max, p.step), by = (d: number) => () => p.set(snap(p.value + d * step, p.min, p.max, step));
  return (
    <div className="rb">
      <button type="button" aria-label={`${p.label}, less`} tabIndex={-1} disabled={p.value <= p.min} onClick={by(-1)}><I n="minus" f="bold" /></button>
      <Rule {...p} />
      <button type="button" aria-label={`${p.label}, more`} tabIndex={-1} disabled={p.value >= p.max} onClick={by(1)}><I n="plus" f="bold" /></button>
    </div>
  );
}
/** The number beside a control's name. Click it to type an exact one. */
export function Exact({ value, min, max, set, label, whole }: { value: number; min?: number; max?: number; set: (v: number) => void; label: string; whole?: boolean }) {
  const [text, setText] = useState<string | null>(null);
  const end = () => {
    const n = Number(text?.replace(',', '.'));
    if (text?.trim() && Number.isFinite(n)) set(Math.min(max ?? Infinity, Math.max(min ?? -Infinity, whole ? Math.round(n) : n)));
    setText(null);
  };
  useTyping(text !== null, end);
  return <input className="ex" value={text ?? num(value)} aria-label={`${label}, type a number`} title="Click to type a number" onFocus={(e) => { setText(num(value)); const t = e.currentTarget; requestAnimationFrame(() => t.select()); }} onChange={(e) => setText(e.target.value)} onBlur={end} onKeyDown={(e) => { if (e.key === 'Enter') e.currentTarget.blur(); if (e.key === 'Escape') { e.stopPropagation(); setText(null); requestAnimationFrame(() => (document.activeElement as HTMLElement)?.blur()); } }} />;
}
