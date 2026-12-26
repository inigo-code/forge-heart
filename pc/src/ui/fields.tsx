import { useState } from 'react';
import type { ReactNode } from 'react';

import { stepOf } from '@/lib/scale';
import type { Choice, Field, Source, Value } from '@/lib/types';
import { useTyping } from '@/lib/typing';
import { plain } from '@/lib/words';

import { addPictures, sourceUrl } from './files';
import { Chips, I, Sw } from './parts';
import { Pick } from './pick';
import { Exact, Rule, RuleBox } from './rule';

/** File names lose their endings; Forge's "(random)" is Random. */
export const tidyName = (t: string) => {
  const m = /^\((\w[\w ]*)\)$/.exec(t);
  if (m) return m[1]![0]!.toUpperCase() + m[1]!.slice(1);
  return /\.(safetensors|ckpt|gguf|pth?|bin|tflite|task)(\s*\[\w+\])?$/i.test(t) ? plain(t.replace(/\.(tflite|task)$/i, '')) : t;
};
export const shownAs = (f: { choices?: Choice[] }, v: Value): string => {
  if (Array.isArray(v)) return v.length ? (v as (string | number)[]).map((x) => shownAs(f, x)).join(', ') : 'None';
  const hit = f.choices?.find((c) => c[1] === v)?.[0] ?? v;
  return hit === null || hit === '' ? 'None' : tidyName(String(hit));
};
/** What a folded group is set to: its first few values. */
export function inShort(fields: Field[], values: Value[]): string {
  const parts = fields.flatMap((f, k) => (f.hidden ? [] : f.type === 'checkbox' ? (values[k] ? [f.label] : []) : f.type === 'textbox' ? [] : [`${f.label} ${shownAs(f, values[k]!)}`]));
  return parts.slice(0, 3).join(', ') || 'Nothing on';
}
const nice = (label: string) => label.replace(/:$/, '').replace(/^./, (c) => c.toUpperCase());

/** Where a control sits: under its name on Make, or beside it among the settings. */
type Shape = { first?: boolean; wide?: boolean };
export function Block({ label, info, right, children, first, wide, end }: Shape & { label: string; info?: ReactNode; right?: ReactNode; children?: ReactNode; end?: boolean }) {
  if (wide) return <div className={`set ${first ? 'z' : ''}`}><p><b>{label}</b>{info ? <small>{info}</small> : null}</p><div className={`is ${end ? 'end' : ''}`}>{right ? <div className="top2">{right}</div> : null}{children}</div></div>;
  return <div className={`fd ${first ? 'z' : ''}`}><div className="hd"><span>{label}{info ? <small>{info}</small> : null}</span>{right}</div>{children}</div>;
}
export function Numbered({ label, value, min, max, step, set, info, ...shape }: Shape & { label: string; value: number; min: number; max: number; step?: number; set: (v: number) => void; info?: string }) {
  const whole = stepOf(min, max, step) % 1 === 0 && min % 1 === 0, p = { label, value, min, max, step, set };
  return <Block label={label} info={info} {...shape} right={<Exact label={label} value={value} min={min} max={max} set={set} whole={whole} />}>{shape.wide ? <Rule {...p} /> : <RuleBox {...p} />}</Block>;
}
/** Text that is sent on when you leave the box, not at every letter. */
export function Typed({ value, set, lines, placeholder, label, secret }: { value: string; set: (t: string) => void; lines?: number; placeholder?: string; label: string; secret?: boolean }) {
  const [text, setText] = useState<string | null>(null);
  const end = () => { if (text !== null && text !== value) set(text); setText(null); };
  useTyping(text !== null, end);
  const p = { className: 'in', value: text ?? value, placeholder, 'aria-label': label, spellCheck: false, onFocus: () => setText(value), onBlur: end };
  return lines && lines > 1 ? <textarea {...p} rows={Math.min(lines, 5)} onChange={(e) => setText(e.target.value)} /> : <input {...p} type={secret ? 'password' : 'text'} autoComplete="off" onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()} />;
}

export function Control({ field: f, value, set, remember, ...shape }: Shape & { field: Field; value: Value; set: (v: Value) => void; remember?: string }) {
  const label = nice(f.label || f.placeholder || 'Text'), info = f.info && f.info.length < 260 ? f.info : undefined, all = f.choices ?? [], at = { label, info, ...shape };
  switch (f.type) {
    case 'checkbox':
      return shape.wide ? <Block {...at} end><Sw on={!!value} set={set} label={label} /></Block>
        : <div className={`e ${shape.first ? 'z' : ''}`}><div className="go"><span><b>{label}</b>{info ? <small>{info}</small> : null}</span></div><Sw on={!!value} set={set} label={label} /></div>;
    case 'slider': {
      const n = Number(value ?? f.min ?? 0);
      return <Numbered {...at} value={Number.isFinite(n) ? n : 0} min={f.min ?? 0} max={f.max ?? 100} step={f.step} set={set} />;
    }
    case 'rangeslider': {
      const lo = f.min ?? 0, hi = f.max ?? 1, [a, b] = Array.isArray(value) ? (value as number[]) : [lo, hi];
      return <><Numbered {...at} label={`${label}, from`} value={a!} min={lo} max={hi} step={f.step ?? 0.01} set={(v) => set([v, Math.max(v, b!)])} /><Numbered {...shape} first={false} label={`${label}, to`} value={b!} min={lo} max={hi} step={f.step ?? 0.01} set={(v) => set([Math.min(a!, v), v])} /></>;
    }
    case 'checkboxgroup': {
      const on = Array.isArray(value) ? (value as (string | number)[]) : [];
      // Kept in the list's own order, as Forge's page sends them.
      return <Block {...at}><Chips many label={label} items={all} on={(v) => on.includes(v)} set={(v) => set(all.map((x) => x[1]).filter((x) => (x === v ? !on.includes(v) : on.includes(x))))} /></Block>;
    }
    case 'radio':
      if (all.length <= 6) return <Block {...at}><Chips label={label} items={all.map(([t, v]): Choice => [tidyName(t), v])} on={(v) => v === value} set={set} /></Block>;
    // A long one is a list.
    // falls through
    case 'dropdown':
      return <Block {...at}><DropDown field={f} value={value} set={set} label={label} remember={remember} /></Block>;
    case 'number':
      return <Block {...at}><Typed label={label} value={String(value ?? '')} set={(t) => { const n = Number(t.replace(',', '.')); if (t.trim() && Number.isFinite(n)) set(n); }} /></Block>;
    case 'colorpicker':
      return <Block {...at}><div className="row"><input type="color" value={String(value ?? '#ffffff').slice(0, 7)} aria-label={label} onChange={(e) => set(e.target.value)} style={{ width: 52, height: 42, border: 0, background: 'none', padding: 0 }} /><Typed label={label} value={String(value ?? '')} set={(t) => { if (/^#?[0-9a-f]{6}$/i.test(t.trim())) set(`#${t.trim().replace('#', '').toLowerCase()}`); }} /></div></Block>;
    case 'textbox':
      return <Block {...at} info={info ?? (f.secret && f.filled ? 'One is saved. Type here only to change it.' : undefined)}><Typed label={label} value={String(value ?? '')} lines={f.lines} placeholder={f.secret ? (f.filled ? 'Saved' : 'Not set') : f.placeholder && f.placeholder.length < 90 ? f.placeholder : undefined} secret={f.secret} set={set} /></Block>;
    case 'gallery':
      return <Block {...at}><PictureList pictures={(value as Source[] | null) ?? []} set={set} label={label} /></Block>;
    default:
      return null;
  }
}
export function DropDown({ field: f, value, set, label, remember, lit, icon, cell }: { field: { choices?: Choice[]; multi?: boolean; custom?: boolean }; value: Value; set: (v: Value) => void; label: string; remember?: string; lit?: boolean; icon?: string; cell?: boolean }) {
  const base = { label, remember, lit, icon, cell, custom: f.custom, choices: (f.choices ?? []).map(([t, v]): Choice => [tidyName(String(t)), v]), shown: shownAs(f, value) };
  return f.multi ? <Pick {...base} many value={Array.isArray(value) ? (value as (string | number)[]) : []} set={set} /> : <Pick {...base} value={value as Choice[1]} set={set} />;
}
function PictureList({ pictures, set, label }: { pictures: Source[]; set: (v: Source[]) => void; label: string }) {
  return (
    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
      {pictures.map((p, k) => <button type="button" key={k} className="t w0" style={{ width: 82, height: 82 }} aria-label={`Remove picture ${k + 1}`} title="Remove" onClick={() => set(pictures.filter((x) => x !== p))}><img src={sourceUrl(p, 240)} alt="" style={{ position: 'absolute', inset: 0 }} /><span className="x"><I n="x" /></span></button>)}
      <button type="button" className="t w0" style={{ width: 82, height: 82 }} aria-label={`${label}: add pictures`} title="Add pictures" onClick={() => addPictures((more) => set([...pictures, ...more]))}><I n="plus" /></button>
    </div>
  );
}
