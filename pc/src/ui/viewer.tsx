import { useEffect } from 'react';

import { isFav, stars, viewing } from '@/lib/pictures';

import { bin, favourite } from '~/acts';
import { ui } from '~/state';

import { Canvas } from './canvas';
import { fileUrl } from './files';
import { IB } from './parts';

/** One picture filling the window. The arrows go through the list it was opened from. */
export function Viewer() {
  const { items, at, more } = viewing.useValue((v) => v), full = ui.useValue((u) => u.full), p = items[at], fav = stars.useValue((s) => !!p && isFav(p, s));
  const go = (by: number) => { const n = at + by; if (n >= 0 && n < items.length) viewing.set({ at: n }); if (by > 0 && n > items.length - 8) more?.(); };
  useEffect(() => {
    if (!full) return;
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') ui.set({ full: false });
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
  if (!full || !p) return null;
  const known = p.width && p.height;
  return (
    <div className="viewer" role="dialog" aria-modal aria-label="Picture">
      {p.video ? <div><video src={fileUrl(p.key)} controls autoPlay loop style={{ width: '100%', height: '100%' }} /></div> : known ? <Canvas key={p.key} source={{ ref: { key: p.key }, width: p.width!, height: p.height! }} strokes={[]} onOpen={() => ui.set({ full: false })} /> : <div><img key={p.key} src={fileUrl(p.key)} alt="" onLoad={(e) => { const i = e.currentTarget; viewing.set((v) => ({ items: v.items.map((x) => (x.key === p.key ? { ...x, width: i.naturalWidth, height: i.naturalHeight } : x)) })); }} /></div>}
      <IB icon="x" label="Close" style={{ right: 16, top: 16 }} autoFocus onClick={() => ui.set({ full: false })} />
      <IB icon="star" label={fav ? 'Take out of Favourites' : 'Add to Favourites'} aria-pressed={fav} fill={fav} lit={fav} style={{ right: 66, top: 16 }} onClick={() => void favourite([p], !fav)} />
      <IB icon="trash" label="Delete" style={{ right: 116, top: 16 }} onClick={() => void bin([p])} />
      {at > 0 ? <IB icon="caret-left" bold label="The one before" style={{ left: 16, top: 'calc(50% - 21px)' }} onClick={() => go(-1)} /> : null}
      {at < items.length - 1 ? <IB icon="caret-right" bold label="The next one" style={{ right: 16, top: 'calc(50% - 21px)' }} onClick={() => go(1)} /> : null}
    </div>
  );
}
