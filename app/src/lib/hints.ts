import { useEffect, useState } from 'react';

import { busy, jobs } from './jobs';
import { coreValue, make } from './make';
import { ask, forgeOn, link } from './pc';
import { prefs } from './prefs';
import { escape, typing } from './prompt';
import type { Card, Tab } from './types';
import { num } from './words';

export type Hint = { show: string; put: string; side: string };
type Tag = { tag: string; type: number; count: number; alias?: string };
const short = (n: number) => (n >= 1e6 ? `${(n / 1e6).toFixed(1)}m` : n >= 1000 ? `${Math.round(n / 1000)}k` : String(n));

/** What fits where the cursor is: a LoRA after <, a wildcard after __, and tags anywhere else. */
export function useHints(text: string, at: number, loras: Card[] | null, embeddings: Card[] | null, wildcards: string[] | null) {
  const on = prefs.useValue((p) => p.suggest), spaces = prefs.useValue((p) => p.spaces);
  const [tags, setTags] = useState<{ q: string; list: Tag[] }>({ q: '', list: [] });
  const before = text.slice(0, at);
  const lora = /<(?:l|lo|lor|lora|lora:)?([^<>:]*)$/.exec(before), wild = /__([\w/-]*)$/.exec(before);
  const inside = !lora && /<[^<>]*$/.test(before); // in a LoRA's weight, or past its name: no tag belongs there
  const span = typing(text, at), word = span.word;
  const q = on && !lora && !wild && !inside && word.length >= 2 ? word : '';
  useEffect(() => {
    if (!q) return;
    let live = true;
    const t = setTimeout(() => ask<Tag[]>(`/fh/tags?q=${encodeURIComponent(q)}`, { timeout: 6000 }).then((list) => live && setTags({ q, list })).catch(() => {}), 90);
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [q]);
  if (!on) return { hints: [], span };
  const match = (list: string[], w: string, n: number) => {
    const s = w.toLowerCase().replace(/_/g, ' ');
    const hits = list.filter((x) => x.toLowerCase().replace(/_/g, ' ').includes(s));
    return hits.sort((a, b) => Number(b.toLowerCase().startsWith(s)) - Number(a.toLowerCase().startsWith(s))).slice(0, n);
  };
  if (lora) {
    const start = at - lora[0].length, by = new Map((loras ?? []).map((l) => [l.name, l]));
    // In the middle of one that is already there, the whole of it makes way.
    const rest = /^[^<>\n,]*>/.exec(text.slice(at))?.[0] ?? '';
    if (rest && by.has(lora[1]! + rest.split(/[:>]/)[0])) return { hints: [], span };
    return { span: { start, end: at + rest.length }, hints: match([...by.keys()], lora[1]!, 12).map((n): Hint => { const l = by.get(n)!; return { show: n, side: 'LoRA', put: `<lora:${n}:${num(l.weight || 0.8)}>${l.words ? `, ${l.words}` : ''}` }; }) };
  }
  if (wild) return { span: { start: at - wild[0].length, end: at }, hints: match(wildcards ?? [], wild[1]!, 12).map((n): Hint => ({ show: `__${n}__`, side: 'Wildcard', put: `__${n}__` })) };
  if (!q) return { hints: [], span };
  const list = tags.q && q.startsWith(tags.q.slice(0, 2)) ? tags.list : [];
  return {
    span,
    hints: [
      ...match((embeddings ?? []).filter((e) => e.fits !== false).map((e) => e.name), q, 2).map((n): Hint => ({ show: n, side: 'Embedding', put: n })),
      ...list.map((t): Hint => ({ show: t.alias ? `${t.alias}, ${t.tag}` : t.tag, side: short(t.count), put: escape(t.tag, spaces) })),
    ],
  };
}

/** Forge's own count of the prompt's tokens. */
export function useCount(tab: Tab, prompt: string, negative = false) {
  const on = link.useValue(forgeOn);
  const [n, setN] = useState<{ count: number; of: number } | null>(null);
  const picked = make.useValue((m) => m[tab].core.styles);
  const made = jobs.useValue((j) => j.list.find((x) => !busy(x))?.id); // the first one loads a model, and only then can Forge count
  useEffect(() => {
    if (!on) return;
    let live = true;
    const t = setTimeout(() => {
      const styles = (picked as string[] | undefined) ?? [];
      // Forge calls an empty box one token until a model is loaded.
      const empty = !prompt.trim() && !styles.length;
      ask<{ count?: number; of?: number }>(`/fh/count/${tab}`, { json: { prompt, negative, steps: coreValue(tab, 'steps'), styles } })
        .then((r) => live && setN(r.of ? { count: empty ? 0 : r.count ?? 0, of: r.of } : null))
        .catch(() => {});
    }, 450);
    return () => {
      live = false;
      clearTimeout(t);
    };
  }, [on, tab, prompt, negative, made, picked]);
  return on ? n : null;
}
