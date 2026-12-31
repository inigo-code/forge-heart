import { useEffect, useLayoutEffect, useRef, useState } from 'react';

import { readInfo } from '@/lib/infotext';
import { ask } from '@/lib/pc';
import { isFav, stars, viewing } from '@/lib/pictures';
import type { Seen } from '@/lib/pictures';
import type { RefObject } from 'react';

import { bin, copyText, favourite, toImage, toUpscale } from '~/acts';
import { left, ui } from '~/state';

import { Canvas } from './canvas';
import { Img, fileUrl } from './files';
import { OUT, calm, ghost } from './motion';
import { I, IB } from './parts';
import { Said } from './said';

/** The prompt saved in the picture, over the full-screen view. */
function SavedPrompt({ item, onClose }: { item: Seen; onClose: () => void }) {
  const [got, setGot] = useState<{ key: string; prompt: string; negative: string } | null>(null);
  const [problem, setProblem] = useState(false);
  useEffect(() => {
    let live = true;
    setProblem(false);
    ask<{ info: string }>(`/fh/file/${item.key}?info`).then((r) => {
      if (!live) return;
      const info = readInfo(r.info || '');
      setGot({ key: item.key, prompt: info.prompt, negative: info.negative });
    }).catch(() => live && setProblem(true));
    return () => void (live = false);
  }, [item.key]);
  const ready = got?.key === item.key ? got : null;
  return (
    <div className="viewer-prompt" role="region" aria-label="Prompt">
      <div className="row">
        <b>Prompt</b>
        <span className="grow" />
        {ready?.prompt ? <button type="button" className="b q" onClick={() => copyText(ready.prompt, 'Prompt copied')}>Copy</button> : null}
        <IB icon="x" label="Hide the prompt" onClick={onClose} />
      </div>
      {problem ? <p className="mute">The prompt didn’t load.</p> : !ready ? <p className="mute">Reading the picture…</p> : ready.prompt ? <Said text={ready.prompt} /> : <p className="mute">There are no settings saved in this picture.</p>}
      {ready?.negative ? <p className="mute sel"><b>Negative </b>{ready.negative}</p> : null}
    </div>
  );
}

type Box = { x: number; y: number; width: number };
/** Where a picture stands on the page behind: the one just pressed if it's that one, or else the largest that can be seen. */
function placeOf(key: string): Box | null {
  const seen = (i: Element | null | undefined) => {
    if (!i) return null;
    const r = i.getBoundingClientRect(), n = (i as HTMLImageElement).naturalWidth / (i as HTMLImageElement).naturalHeight;
    if (!r.width || !r.height || r.bottom < 40 || r.top > innerHeight - 40 || !n) return null;
    const width = getComputedStyle(i).objectFit === 'contain' ? Math.min(r.width, r.height * n) : r.width; // without the room beside it
    return { x: r.x + r.width / 2, y: r.y + r.height / 2, width };
  };
  const of = `.main img[src*="${CSS.escape(key)}"]`, pressed = document.activeElement?.closest('button')?.querySelector('img');
  if (pressed?.matches(of)) return seen(pressed);
  return [...document.querySelectorAll(of)].map(seen).filter((b): b is Box => !!b).sort((a, b) => b.width - a.width)[0] ?? null;
}
/** The picture grows out of its place on the page, and goes back to the place of the one it's left on. */
function useGrow({ key, width: pw = 1, height: ph = 1 }: Seen) {
  const all = useRef<HTMLDivElement>(null), now = useRef(key), before = useRef(document.activeElement as HTMLElement | null);
  now.current = key;
  useLayoutEffect(() => {
    const el = all.current;
    if (!el || calm()) return;
    const cx = innerWidth / 2, cy = innerHeight / 2, whole = () => el.querySelector<HTMLImageElement>('.pic img[data-whole]');
    const from = placeOf(now.current), w = Math.min(innerWidth - 32, ((innerHeight - 32) * pw) / ph); // as wide as the canvas will draw it
    if (from) el.querySelector('.pic')?.animate({ transform: [`translate(${from.x - cx}px, ${from.y - cy}px) scale(${from.width / w})`, 'none'] }, { duration: 240, easing: OUT });
    return () => {
      const pic = el.querySelector<HTMLElement>('.pic'), near = !!el.querySelector('[data-near]'), at = pic ? getComputedStyle(pic).transform : 'none', width = whole()?.offsetWidth, to = near ? null : placeOf(now.current);
      if (el.querySelector('video')) return;
      const copy = ghost(el), how = { duration: 200, easing: OUT, fill: 'forwards' } as const;
      copy.querySelectorAll('.ib, .viewer-prompt, .film').forEach((x) => x.remove());
      copy.animate({ opacity: 0 }, { duration: 150, easing: 'ease-out', fill: 'forwards', pseudoElement: '::before' });
      if (to && width) copy.querySelector('.pic')!.animate({ transform: [at, `translate(${to.x - cx}px, ${to.y - cy}px) scale(${to.width / width})`] }, how);
      else copy.animate({ opacity: 0 }, how);
      setTimeout(() => copy.remove(), how.duration);
    };
  }, []); // eslint-disable-line react-hooks/exhaustive-deps
  // The keys go on from where they were, unless the page has already put them somewhere.
  useEffect(() => { const b = before.current; return () => { if (b?.isConnected && document.activeElement === document.body) b.focus({ preventScroll: true }); }; }, []);
  return all;
}
/** The ones on either side are fetched while you look at this one, so the arrows never wait. */
function useNext(items: Seen[], at: number) {
  useEffect(() => {
    const t = setTimeout(() => [items[at + 1], items[at - 1]].forEach((p) => { if (p && !p.video) new Image().src = fileUrl(p.key); }), 120);
    return () => clearTimeout(t);
  }, [items, at]);
}
/** After a moment without the mouse only the picture is left. Anything you do brings the rest back. */
function useStill(all: RefObject<HTMLDivElement | null>, hold: boolean) {
  useEffect(() => {
    const el = all.current;
    let t = 0;
    const wake = () => {
      el?.classList.remove('still');
      clearTimeout(t);
      if (!hold) t = window.setTimeout(() => (el?.querySelector('.ib:hover, .film:hover') ? wake() : el?.classList.add('still')), 2600);
    };
    wake();
    const how = ['pointermove', 'pointerdown', 'keydown', 'wheel'] as const;
    how.forEach((k) => addEventListener(k, wake, { capture: true, passive: true }));
    return () => { clearTimeout(t); how.forEach((k) => removeEventListener(k, wake, { capture: true })); };
  }, [all, hold]);
}
/** The ones around this one, along the bottom. */
function Film({ items, at }: { items: Seen[]; at: number }) {
  const n = 13, from = Math.max(0, Math.min(at - (n >> 1), items.length - n));
  return <div className="film" role="group" aria-label="The ones around it">{items.slice(from, from + n).map((p, k) => <button type="button" key={p.key} className="t" tabIndex={-1} aria-label={p.key === items[at]!.key ? 'This one' : 'Look at this one'} aria-current={from + k === at} onClick={() => viewing.set({ at: from + k })}>{p.video ? <I n="play" f="fill" /> : <Img src={fileUrl(p.key, 160)} />}</button>)}</div>;
}
export function Viewer() {
  const p = viewing.useValue((v) => v.items[v.at]);
  return p ? <Full /> : null;
}
/** One picture filling the window. The arrows go through the list it was opened from. */
function Full() {
  const { items, at, more } = viewing.useValue((v) => v), p = items[at]!, fav = stars.useValue((s) => !!p && isFav(p, s));
  const all = useGrow(p), opened = useRef(p.key);
  useNext(items, at);
  const close = () => { if (p.key !== opened.current) left.on?.(p.key); ui.set({ full: false }); };
  const [prompt, setPrompt] = useState(false);
  useStill(all, prompt || !!p.video);
  const go = (by: number) => { const n = at + by; if (n >= 0 && n < items.length) viewing.set({ at: n }); if (by > 0 && n > items.length - 8) more?.(); };
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { if (prompt) setPrompt(false); else close(); }
      else if (e.key === 'ArrowRight') go(1);
      else if (e.key === 'ArrowLeft') go(-1);
      else if (e.key === 'Delete' && p) void bin([p]);
      else return;
      e.preventDefault();
      e.stopImmediatePropagation();
    };
    addEventListener('keydown', key, true);
    return () => removeEventListener('keydown', key, true);
  });
  const known = p.width && p.height;
  return (
    <div className="viewer" ref={all} role="dialog" aria-modal aria-label="Picture">
      {p.video ? <div><video src={fileUrl(p.key)} controls autoPlay loop style={{ width: '100%', height: '100%' }} /></div> : known ? <div className="pic"><Canvas key={p.key} source={{ ref: { key: p.key }, width: p.width!, height: p.height! }} strokes={[]} under={fileUrl(p.key, 480)} onOpen={close} /></div> : <div><img key={p.key} src={fileUrl(p.key)} alt="" onLoad={(e) => { const i = e.currentTarget; viewing.set((v) => ({ items: v.items.map((x) => (x.key === p.key ? { ...x, width: i.naturalWidth, height: i.naturalHeight } : x)) })); }} /></div>}
      <IB icon="x" label="Close" style={{ right: 16, top: 16 }} autoFocus onClick={close} />
      <IB icon="star" label={fav ? 'Take out of Favourites' : 'Add to Favourites'} aria-pressed={fav} fill={fav} lit={fav} style={{ right: 66, top: 16 }} onClick={() => void favourite([p], !fav)} />
      <IB icon="trash" label="Delete" style={{ right: 116, top: 16 }} onClick={() => void bin([p])} />
      <IB icon="quotes" label="Prompt" on={prompt} style={{ right: 166, top: 16 }} onClick={() => setPrompt((v) => !v)} />
      {p.video ? null : <><IB icon="frame-corners" label="Upscale it" style={{ right: 216, top: 16 }} onClick={() => { close(); void toUpscale(p); }} /><IB icon="paint-brush" label="Take it to Image" style={{ right: 266, top: 16 }} onClick={() => { close(); void toImage(p); }} /></>}
      {items.length > 1 && !prompt && !p.video ? <Film items={items} at={at} /> : null}
      {at > 0 ? <IB icon="caret-left" bold label="The one before" style={{ left: 16, top: 'calc(50% - 21px)' }} onClick={() => go(-1)} /> : null}
      {at < items.length - 1 ? <IB icon="caret-right" bold label="The next one" style={{ right: 16, top: 'calc(50% - 21px)' }} onClick={() => go(1)} /> : null}
      {prompt ? <SavedPrompt item={p} onClose={() => setPrompt(false)} /> : null}
    </div>
  );
}
