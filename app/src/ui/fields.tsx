import { Image } from 'expo-image';
import { useState } from 'react';
import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import { choose } from '@/lib/choose';
import { stepOf } from '@/lib/scale';
import { getPicture } from '@/lib/getPicture';
import type { Choice, Field, Source, Value } from '@/lib/types';
import { useTyping } from '@/lib/typing';
import { plain } from '@/lib/words';

import { sourceOf } from './canvas';
import { Chip, Icon, IconButton, Input, Pick, Press, SwitchRow, T } from './parts';
import { Exact, Rule } from './rule';
import { GUTTER, useC } from './theme';

// Forge describes each control; this draws it. Every extension's screen, every setting and most of Make come from here, so a
// control never looks like two different things.

const EMPTYISH = /^(\(?(none|random|any)\)?|automatic|use same .*)$/i;

export const shownAs = (f: Listed, v: Value): string => {
  if (Array.isArray(v)) return v.length ? (v as (string | number)[]).map((x) => shownAs(f, x)).join(', ') : 'None';
  const hit = f.choices?.find((c) => c[1] === v)?.[0] ?? v;
  return hit === null || hit === '' ? 'None' : tidyName(String(hit));
};
type Listed = { choices?: Choice[] };
/** File names lose their endings; the desktop's "(random)" is Random. */
export const tidyName = (t: string) => {
  const m = /^\((\w[\w ]*)\)$/.exec(t);
  if (m) return m[1]![0]!.toUpperCase() + m[1]!.slice(1);
  return /\.(safetensors|ckpt|gguf|pth?|bin|tflite|task)(\s*\[\w+\])?$/i.test(t) ? plain(t.replace(/\.(tflite|task)$/i, '')) : t;
};
const nice = (label: string) => label.replace(/:$/, '').replace(/^./, (c) => c.toUpperCase());

/** A name over a control, with a value or an action beside it. */
export function Block({ label, info, right, children, first }: { label: string; info?: string; right?: ReactNode; children: ReactNode; first?: boolean }) {
  const c = useC();
  return (
    <View style={[s.block, !first && { borderTopWidth: 1, borderTopColor: c.line }]}>
      <View style={s.over}>
        <View style={{ flex: 1 }}>
          <T v="label">{label}</T>
          {info ? <T v="small">{info}</T> : null}
        </View>
        {right}
      </View>
      {children}
    </View>
  );
}

export function Numbered({ label, value, min, max, step, onChange, info, first }: { label: string; value: number; min: number; max: number; step?: number; onChange: (v: number) => void; info?: string; first?: boolean }) {
  return (
    <Block label={label} info={info} first={first} right={<Exact label={label} value={value} min={min} max={max} onChange={onChange} whole={stepOf(min, max, step) % 1 === 0 && min % 1 === 0} />}>
      <Rule label={label} value={value} min={min} max={max} step={step} onChange={onChange} />
    </Block>
  );
}

/** Text that is sent on when you leave the box, not at every letter. */
function Typed({ value, onChange, lines, placeholder, label, number, secret }: { value: string; onChange: (t: string) => void; lines?: number; placeholder?: string; label: string; number?: boolean; secret?: boolean }) {
  const [text, setText] = useState<string | null>(null);
  const end = () => {
    if (text !== null && text !== value) onChange(text);
    setText(null);
  };
  useTyping(text !== null, end);
  return (
    <Input value={text ?? value} onFocus={() => setText(value)} onChangeText={setText} onBlur={end} onEndEditing={end} multiline={!!lines && lines > 1} placeholder={placeholder} accessibilityLabel={label}
      keyboardType={number ? 'numbers-and-punctuation' : 'default'} secureTextEntry={secret} autoCapitalize="none" autoCorrect={false} />
  );
}

export function Control({ field: f, value, onChange, first, remember }: { field: Field; value: Value; onChange: (v: Value) => void; first?: boolean; remember?: string }) {
  const label = nice(f.label || f.placeholder || 'Text');
  const info = f.info && f.info.length < 220 ? f.info : undefined;
  switch (f.type) {
    case 'checkbox':
      return <SwitchRow title={label} sub={info} on={!!value} onChange={onChange} first={first} />;
    case 'slider': {
      const n = Number(value ?? f.min ?? 0);
      return <Numbered label={label} info={info} first={first} value={Number.isFinite(n) ? n : 0} min={f.min ?? 0} max={f.max ?? 100} step={f.step} onChange={onChange} />;
    }
    case 'rangeslider': {
      const [a, b] = Array.isArray(value) ? (value as number[]) : [f.min ?? 0, f.max ?? 1];
      const lo = f.min ?? 0, hi = f.max ?? 1;
      return (
        <>
          <Numbered label={`${label}, from`} info={info} first={first} value={a!} min={lo} max={hi} step={f.step ?? 0.01} onChange={(v) => onChange([v, Math.max(v, b!)])} />
          <Numbered label={`${label}, to`} value={b!} min={lo} max={hi} step={f.step ?? 0.01} onChange={(v) => onChange([Math.min(a!, v), v])} />
        </>
      );
    }
    case 'checkboxgroup': {
      const on = Array.isArray(value) ? (value as (string | number)[]) : [];
      const all = f.choices ?? [];
      return (
        <Block label={label} info={info} first={first}>
          <View style={s.chips}>
            {all.map(([name, v]) => (
              // Kept in the list's own order, as the desktop sends them.
              <Chip key={String(v)} role="checkbox" label={name} on={on.includes(v)} onPress={() => onChange(all.map((x) => x[1]).filter((x) => (x === v ? !on.includes(v) : on.includes(x))))} />
            ))}
          </View>
        </Block>
      );
    }
    case 'radio':
      if ((f.choices ?? []).length <= 6)
        return (
          <Block label={label} info={info} first={first}>
            <View style={s.chips}>{(f.choices ?? []).map(([name, v]) => <Chip key={String(v)} label={tidyName(name)} on={v === value} onPress={() => onChange(v)} />)}</View>
          </Block>
        );
    // A long one is a list.
    // falls through
    case 'dropdown':
      return <Block label={label} info={info} first={first}><DropDown field={f} value={value} onChange={onChange} label={label} remember={remember} /></Block>;
    case 'number':
      return (
        <Block label={label} info={info} first={first}>
          <Typed label={label} number value={String(value ?? '')} onChange={(t) => { const n = Number(t.replace(',', '.')); if (t.trim() && Number.isFinite(n)) onChange(n); }} />
        </Block>
      );
    case 'colorpicker':
      return <Block label={label} info={info} first={first}><Colours value={String(value ?? '#ffffff')} onChange={onChange} /></Block>;
    case 'textbox':
      return (
        <Block label={label} info={info ?? (f.secret && f.filled ? 'A key is saved on your PC. Type here only to change it.' : undefined)} first={first}>
          <Typed label={label} value={String(value ?? '')} lines={f.lines} placeholder={f.secret ? (f.filled ? 'Saved' : 'Not set') : f.placeholder && f.placeholder.length < 90 ? f.placeholder : undefined} secret={f.secret} onChange={onChange} />
        </Block>
      );
    case 'gallery':
      return <Block label={label} info={info} first={first}><PictureList pictures={(value as Source[] | null) ?? []} onChange={onChange} label={label} /></Block>;
    default:
      return null;
  }
}

function PictureList({ pictures, onChange, label }: { pictures: Source[]; onChange: (v: Source[]) => void; label: string }) {
  const c = useC();
  return (
    <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 10 }}>
      {pictures.map((p, k) => (
        <View key={k}>
          <Image source={sourceOf(p, 480)} style={{ width: 96, height: 96, borderRadius: 10, backgroundColor: c.low }} contentFit="cover" />
          <View style={{ position: 'absolute', right: 2, top: 2, borderRadius: 23, backgroundColor: '#0b1117b8' }}><IconButton icon="x" size={16} label={`Remove picture ${k + 1}`} color="#fff" onPress={() => onChange(pictures.filter((x) => x !== p))} /></View>
        </View>
      ))}
      <Press onPress={() => getPicture({ title: label, many: true, onPick: (more) => onChange([...pictures, ...more]) })} accessibilityLabel="Add a picture" style={{ width: 96, height: 96, borderRadius: 10, backgroundColor: c.up, alignItems: 'center', justifyContent: 'center' }}><Icon name="plus" color={c.mute} /></Press>
    </View>
  );
}

export function DropDown({ field: f, value, onChange, label, remember, lit, icon }: { field: Listed & { multi?: boolean; custom?: boolean }; value: Value; onChange: (v: Value) => void; label: string; remember?: string; lit?: boolean; icon?: 'lock' }) {
  const text = shownAs(f, value);
  const open = () => {
    const base = { title: label, choices: f.choices ?? [], custom: f.custom, remember };
    if (f.multi) choose({ ...base, multi: true, value: Array.isArray(value) ? (value as (string | number)[]) : [], onPick: onChange });
    else choose({ ...base, value: value as Choice[1], onPick: onChange });
  };
  return <Pick label={label} value={text} quiet={EMPTYISH.test(text)} onPress={open} lit={lit} icon={icon} />;
}

export const SWATCHES = ['#ffffff', '#c9c9c9', '#7a7a7a', '#000000', '#f3dd9d', '#e8b04b', '#d9713c', '#b3342c', '#e48aa6', '#8d5aa8', '#4f63b5', '#5aa6d6', '#3f8f8a', '#5f9c4c', '#8a5a3a', '#f1c9a5'];
export function Colours({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const c = useC();
  const [text, setText] = useState<string | null>(null);
  const end = () => {
    if (text && /^#?[0-9a-f]{6}$/i.test(text.trim())) onChange(`#${text.trim().replace('#', '').toLowerCase()}`);
    setText(null);
  };
  useTyping(text !== null, end);
  return (
    <View style={{ gap: 12 }}>
      <View style={s.swatches}>
        {SWATCHES.map((x) => (
          <View key={x} style={[s.ring, { borderColor: x === value.toLowerCase() ? c.act : 'transparent' }]}>
            <Dot colour={x} onPress={() => onChange(x)} />
          </View>
        ))}
      </View>
      <Input value={text ?? value} onFocus={() => setText(value)} onChangeText={setText} onBlur={end} onSubmitEditing={end} accessibilityLabel="Colour, as #rrggbb" autoCapitalize="none" autoCorrect={false} maxLength={7} />
    </View>
  );
}
const Dot = ({ colour, onPress }: { colour: string; onPress: () => void }) => {
  const c = useC();
  return <Press accessibilityLabel={`Colour ${colour}`} onPress={onPress} style={[s.dot, { backgroundColor: colour, borderColor: c.line }]} />;
};

const s = StyleSheet.create({
  block: { marginHorizontal: GUTTER, paddingTop: 12, paddingBottom: 14 },
  over: { flexDirection: 'row', alignItems: 'center', gap: 12, marginBottom: 9, minHeight: 24 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  swatches: { flexDirection: 'row', flexWrap: 'wrap', gap: 2 },
  ring: { borderWidth: 2.5, borderRadius: 24, padding: 2.5 },
  dot: { width: 34, height: 34, borderRadius: 17, borderWidth: 1 },
});
