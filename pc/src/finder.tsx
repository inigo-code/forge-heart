import { useEffect, useMemo, useRef, useState } from 'react';

import { ADDONS } from '@/addons/list';
import { useShelf } from '@/lib/library';
import { setCore, make, schemas, undoable } from '@/lib/make';
import { forgeOn, link } from '@/lib/pc';
import { pieces, setLora } from '@/lib/prompt';
import { readRecent, recent } from '@/lib/recent';
import { readSettings, settings, titleOf } from '@/lib/settings';
import { ago, num, plain } from '@/lib/words';

import { askToStop, generate, power, useModel } from './acts';
import { shelf } from './models';
import { open, toMake, ui } from './state';
import type { ForgePane } from './state';
import { Img, cardUrl } from './ui/files';
import { useLeave } from './ui/motion';
import { I, IB } from './ui/parts';
import { tell, tellProblem } from './ui/say';

type Hit = { id: string; group: string; name: string; sub?: string; icon: string; pic?: string; keys?: string; also?: string; go: () => void };
const EACH = 6;
const PANES: [ForgePane, string, string, string][] = [
  ['settings', 'Settings', 'faders-horizontal', 'options preferences'], ['extensions', 'Extensions', 'puzzle-piece', 'add-ons plugins'], ['updates', 'Updates and repair', 'arrows-clockwise', 'version'], ['tune', 'Tune for this PC', 'gauge', 'speed faster'],
  ['space', 'Space and memory', 'hard-drives', 'disk drive storage'], ['launch', 'Launch options', 'rocket-launch', 'start arguments'], ['phones', 'Phones', 'device-mobile', 'pair connect'], ['app', 'This app', 'app-window', 'look dark light day night start with windows'], ['about', 'About', 'info', 'version what’s new'],
];
const pane = (p: ForgePane) => ui.set({ view: 'forge', pane: p, own: null });

/** One box that finds any page, setting, model or prompt. */
export function Finder() {
  const box = useRef<HTMLDivElement>(null), list = useRef<HTMLDivElement>(null), [q, setQ] = useState(''), [at, setAt] = useState(0);
  const close = () => ui.set({ finding: false });
  const on = link.useValue(forgeOn), forge = link.useValue((l) => l.status?.forge.state), schema = schemas.useValue((s) => s.txt2img), sets = settings.useValue((s) => s.list), said = recent.useValue((r) => r.list), loras = useShelf('loras'), models = useShelf('checkpoints'), page = make.useValue((m) => m.page);
  useLeave(box, 90);
  useEffect(() => { void readRecent(); if (on && !settings.get().list) void readSettings(); }, [on]);
  useEffect(() => { const before = document.activeElement as HTMLElement | null; box.current?.querySelector('input')?.focus(); return () => { if (document.activeElement === document.body) before?.focus?.(); }; }, []);

  const all = useMemo<Hit[]>(() => {
    const tab = page === 'image' ? 'img2img' : 'txt2img';
    const panel = (name: string) => () => { toMake(page === 'upscale' ? 'text' : page); open(name); };
    const has = new Set(schema?.scripts.map((s) => s.name)), titled = new Set<string>();
    const parts: [string, string][] = schema ? [['model', 'Model, preset and VAE'], ...(page === 'image' ? [] : [['hires', 'Hires. fix'] as [string, string]]), ...(has.has('refiner') ? [['refiner', 'Refiner'] as [string, string]] : []), ...(has.has('adetailer') ? [['adetailer', 'ADetailer'] as [string, string]] : []), ...(has.has('controlnet') ? [['controlnet', 'ControlNet'] as [string, string]] : []), ...ADDONS.filter((a) => has.has(a.script)).map((a): [string, string] => [a.script, a.title]), ...schema.scripts.filter((s) => s.always).map((s): [string, string] => [s.name, s.title])] : [];
    return [
      { id: 'text', group: 'Go to', name: 'Text', icon: 'text-t', also: 'make txt2img prompt', go: () => toMake('text') },
      { id: 'image', group: 'Go to', name: 'Image', icon: 'paint-brush', also: 'make img2img inpaint sketch redraw', go: () => toMake('image') },
      { id: 'upscale', group: 'Go to', name: 'Upscale', icon: 'frame-corners', also: 'make extras larger', go: () => toMake('upscale') },
      { id: 'pictures', group: 'Go to', name: 'Pictures', icon: 'images', keys: 'Ctrl 2', also: 'gallery output', go: () => ui.set({ view: 'pictures' }) },
      { id: 'models', group: 'Go to', name: 'Models', icon: 'cube', keys: 'Ctrl 3', also: 'loras checkpoints embeddings', go: () => ui.set({ view: 'models' }) },
      { id: 'civitai', group: 'Go to', name: 'Civitai', icon: 'globe-simple', also: 'models download', go: () => { shelf.set({ kind: 'civitai', base: '', folder: '', name: null }); ui.set({ view: 'models' }); } },
      ...PANES.map(([p, name, icon, also]): Hit => ({ id: `pane-${p}`, group: 'Go to', name, icon, also: `forge ${also}`, go: () => pane(p) })),
      { id: 'make', group: 'Do', name: 'Generate', icon: 'hammer', keys: 'Ctrl Enter', also: 'make picture', go: () => { ui.set({ view: 'make' }); void generate(); } },
      { id: 'keys', group: 'Do', name: 'Keyboard shortcuts', icon: 'keyboard', keys: '?', also: 'keys help', go: () => ui.set({ keys: true }) },
      { id: 'read', group: 'Do', name: 'Read a picture’s settings', icon: 'magnifying-glass', also: 'png info metadata', go: () => ui.set({ reading: true }) },
      ...(forge === 'off' ? [{ id: 'on', group: 'Do', name: 'Start Forge', icon: 'power', go: () => void power('start') }] : forge === 'on' ? [{ id: 'off', group: 'Do', name: 'Stop Forge', icon: 'power', go: askToStop }] : []),
      ...parts.filter(([, t]) => !titled.has(t) && titled.add(t)).map(([name, t]): Hit => ({ id: `part-${name}`, group: 'On Make', name: t, icon: 'faders-horizontal', go: panel(name) })),
      ...(models ?? []).map((k): Hit => ({ id: `model-${k.name}`, group: 'Checkpoints', name: plain(k.name), sub: k.base ?? undefined, icon: 'cube', pic: k.preview ? cardUrl('checkpoints', k.name, 160) : undefined, also: k.folder ?? '', go: () => { if (!on) { shelf.set({ kind: 'checkpoints', base: '', folder: '', name: k.name }); return ui.set({ view: 'models' }); } tell(`Changing to ${plain(k.name)}`); void useModel(k.title ?? k.name, k.name).then(() => tell(`${plain(k.name)} is in use`)).catch(tellProblem); } })),
      ...(loras ?? []).map((k): Hit => ({ id: `lora-${k.name}`, group: 'LoRAs', name: plain(k.name), sub: k.base ?? undefined, icon: 'cube', pic: k.preview ? cardUrl('loras', k.name, 160) : undefined, also: `${k.words ?? ''} ${k.folder ?? ''}`, go: () => { const undo = undoable(tab); setCore(tab, { prompt: setLora(String(make.get()[tab].core.prompt ?? ''), k.name, k.weight || 0.8, k.words) }); tell(`${plain(k.name)} is in your prompt`, 'Undo', undo); } })),
      ...(sets ?? []).flatMap((s) => s.fields.map((f): Hit => ({ id: `set-${f.key}`, group: 'Settings', name: f.label, sub: titleOf(s.title), icon: 'gear-six', also: f.info ?? '', go: () => ui.set({ view: 'forge', pane: 'settings', own: null, seek: f.label }) }))),
      ...(schema?.tabs ?? []).filter((t) => !/^(txt2img|img2img|extras|pnginfo|settings|extensions)$/.test(t.id)).map((t): Hit => ({ id: `own-${t.id}`, group: 'Forge’s own pages', name: t.title, icon: 'desktop-tower', go: () => ui.set({ view: 'forge', own: t.title }) })),
      ...(said ?? []).map((p): Hit => ({ id: `said-${p.id}`, group: 'Recent prompts', name: pieces(p.prompt).map((x) => (x.lora ? `${plain(x.lora.name)} ${num(x.lora.weight)}` : x.text)).join('').replace(/\s+/g, ' '), sub: ago(p.at), icon: 'clock-counter-clockwise', go: () => { const undo = undoable(tab); setCore(tab, { prompt: p.prompt, negative_prompt: p.negative }); toMake(page === 'upscale' ? 'text' : page); tell('That prompt is on Make', 'Undo', undo); } })),
    ];
  }, [forge, loras, models, on, page, said, schema, sets]);

  const hits = useMemo(() => {
    const words = q.toLowerCase().replace(/_/g, ' ').split(/\s+/).filter(Boolean);
    if (!words.length) return [...all.filter((h) => h.group === 'Go to').slice(0, 7), ...all.filter((h) => h.group === 'Do'), ...all.filter((h) => h.group === 'Recent prompts').slice(0, 4)];
    // Names that start with what was typed come before names that hold it, and those before words about it.
    const score = (h: Hit) => {
      const n = h.name.toLowerCase(), t = `${n} ${h.sub ?? ''} ${h.also ?? ''}`.toLowerCase();
      if (!words.every((w) => t.includes(w))) return 0;
      return n === words.join(' ') ? 5 : n.startsWith(words[0]!) ? 4 : words.every((w) => n.includes(w)) ? (words.every((w) => n.split(/[^\p{L}\p{N}]+/u).some((x) => x.startsWith(w))) ? 3 : 2) : 1;
    };
    const by = new Map<string, { h: Hit; s: number }[]>();
    for (const h of all) { const s = score(h); if (!s) continue; if (!by.has(h.group)) by.set(h.group, []); by.get(h.group)!.push({ h, s }); }
    const groups = [...by.values()].map((g) => g.sort((a, b) => b.s - a.s).slice(0, EACH));
    return groups.sort((a, b) => b[0]!.s - a[0]!.s).flatMap((g) => g.map((x) => x.h));
  }, [all, q]);

  const run = (h?: Hit) => { if (!h) return; close(); h.go(); };
  const key = (e: React.KeyboardEvent) => {
    e.stopPropagation();
    if (e.key === 'Escape' || (e.ctrlKey && e.key.toLowerCase() === 'k')) close();
    else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { const n = hits.length ? (at + (e.key === 'ArrowDown' ? 1 : -1) + hits.length) % hits.length : 0; setAt(n); requestAnimationFrame(() => list.current?.querySelector('.at')?.scrollIntoView({ block: 'nearest' })); }
    else if (e.key === 'Enter') run(hits[at]);
    else if (e.key !== 'Tab') return;
    e.preventDefault();
  };
  return (
    <div className="veil top" onPointerDown={(e) => e.target === e.currentTarget && close()} onKeyDown={key}>
      <div className="finder" role="dialog" aria-modal="true" aria-label="Find anything" ref={box}>
        <label className="what"><I n="magnifying-glass" s={22} /><input value={q} onChange={(e) => { setQ(e.target.value); setAt(0); list.current?.scrollTo(0, 0); }} placeholder="Find a page, setting, model or prompt" aria-label="Find a page, setting, model or prompt" spellCheck={false} role="combobox" aria-expanded aria-controls="found" aria-activedescendant={hits[at] ? `f-${at}` : undefined} />{q ? <IB icon="x" label="Clear" size={16} onClick={() => { setQ(''); setAt(0); box.current?.querySelector('input')?.focus(); }} /> : null}</label>
        <div className="opts" id="found" role="listbox" aria-label="Found" ref={list}>
          {hits.map((h, n) => (
            <div key={h.id}>{h.group !== hits[n - 1]?.group ? <small className="g">{h.group}</small> : null}
              <button type="button" role="option" id={`f-${n}`} aria-selected={false} className={n === at ? 'at' : ''} tabIndex={-1} onPointerMove={() => n !== at && setAt(n)} onClick={() => run(h)}>
                {h.pic ? <Img src={h.pic} className="pic" /> : <span className="pic"><I n={h.icon} /></span>}<span className="cut">{h.name}</span>{h.sub ? <small className="cut">{h.sub}</small> : null}{h.keys ? <kbd>{h.keys}</kbd> : null}
              </button></div>))}
          {hits.length ? null : <div className="miss"><h2>Nothing by that name</h2><p>Try fewer letters, or another word.{on ? '' : ' Settings can be found once Forge is on.'}</p></div>}
        </div>
      </div>
    </div>
  );
}
