import { useEffect, useRef, useState } from 'react';

import { store } from '@/lib/store';
import { hue, initials } from '@/lib/temper';

import { ui } from '~/state';

import { calm } from './motion';

/** The picture each page is lit by. A page without one borrows Make's. */
export const light = store<{ make: string; pictures: string; models: string; look: string }>({ make: '', pictures: '', models: '', look: '' });
export function useLight(page: 'make' | 'pictures' | 'models', src: string | null | undefined) {
  useEffect(() => { if (src) light.set({ [page]: src }); }, [page, src]);
}

const W = 96, H = 54;
/** A little grain, or so soft a light would show in steps. */
function grain() {
  const c = document.createElement('canvas'), g = c.getContext('2d')!, d = g.createImageData(160, 160);
  c.width = c.height = 160;
  for (let i = 0; i < d.data.length; i += 4) { d.data[i] = d.data[i + 1] = d.data[i + 2] = Math.random() < 0.5 ? 0 : 255; d.data[i + 3] = Math.random() * 7; }
  g.putImageData(d, 0, 0);
  return `url(${c.toDataURL()})`;
}
/** The window takes its light from the picture you look at. The picture is drawn once, tiny and soft, and stretched: nothing is worked out
 * again until another one comes, so it costs the graphics card nothing while Forge needs it. */
export function Glow() {
  const view = ui.useValue((u) => u.view), src = light.useValue((l) => (view === 'forge' ? '' : l[view]) || l.make), shade = light.useValue((l) => l.look), box = useRef<HTMLCanvasElement>(null), [look] = useState(() => ({ '--grain': grain() }) as React.CSSProperties);
  useEffect(() => {
    const c = box.current?.getContext('2d');
    if (!c || !src) return;
    let live = true, n = 0, t = 0;
    const img = new Image();
    img.onload = () => {
      // A very bright picture is held back by night, and a very dark one lifted by day, so the words on it can always be read.
      const small = document.createElement('canvas').getContext('2d', { willReadFrequently: true })!;
      small.canvas.width = small.canvas.height = 12;
      small.drawImage(img, 0, 0, 12, 12);
      const px = small.getImageData(0, 0, 12, 12).data;
      let sum = 0;
      for (let i = 0; i < px.length; i += 4) sum += px[i]! * 0.3 + px[i + 1]! * 0.59 + px[i + 2]! * 0.11;
      const bright = Math.max(0.04, sum / 144 / 255), day = document.documentElement.dataset.look === 'day', by = day ? Math.min(2.4, Math.max(1, 0.62 / bright)) : Math.min(1, 0.4 / bright);
      const s = Math.max(W / img.width, H / img.height) * 1.25, w = img.width * s, h = img.height * s, last = calm() ? 1 : 9;
      const step = () => {
        if (!live) return;
        c.filter = `brightness(${by.toFixed(2)}) blur(9px) saturate(1.45)`;
        c.globalAlpha = ++n >= last ? 1 : 0.28;
        c.drawImage(img, (W - w) / 2, (H - h) / 2, w, h);
        if (n < last) t = window.setTimeout(step, 45);
      };
      step();
    };
    img.src = src;
    return () => { live = false; clearTimeout(t); };
  }, [src, shade]);
  return <div className="glow" aria-hidden style={look}><canvas ref={box} width={W} height={H} /></div>;
}

/** Stands in for a picture that isn't there: the first letters, struck into tempered steel. */
export const Mark = ({ name }: { name: string }) => <span className="mark" aria-hidden style={{ '--h': hue(name) } as React.CSSProperties}><svg viewBox="0 0 100 100"><text x="50" y="66" textAnchor="middle">{initials(name)}</text></svg></span>;

/** Sparks, as from a hammer: a few, and gone in under a second. */
export function sparks(x: number, y: number, many = 22) {
  if (calm()) return;
  const c = document.createElement('canvas'), R = 190, d = devicePixelRatio, g = c.getContext('2d')!;
  Object.assign(c, { width: R * 2 * d, height: R * 2 * d });
  Object.assign(c.style, { position: 'fixed', left: `${x - R}px`, top: `${y - R}px`, width: `${R * 2}px`, height: `${R * 2}px`, pointerEvents: 'none', zIndex: '80' });
  document.body.append(c);
  g.scale(d, d);
  g.lineCap = 'round';
  const all = Array.from({ length: many }, () => { const a = -Math.PI * (0.12 + Math.random() * 0.76), v = 120 + Math.random() * 300; return { vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: 0.3 + Math.random() * 0.45, w: 1 + Math.random() * 1.4 }; });
  const t0 = performance.now();
  const draw = (now: number) => {
    const t = (now - t0) / 1000;
    g.clearRect(0, 0, R * 2, R * 2);
    let left = 0;
    for (const s of all) {
      if (t > s.life) continue;
      left++;
      const at = (u: number): [number, number] => [R + s.vx * u, R + s.vy * u + 420 * u * u], k = 1 - t / s.life;
      g.strokeStyle = k > 0.6 ? '#fff6d8' : k > 0.3 ? '#f4c566' : '#cf7a45';
      g.globalAlpha = Math.min(1, k * 1.8);
      g.lineWidth = s.w;
      g.beginPath(); g.moveTo(...at(Math.max(0, t - 0.035))); g.lineTo(...at(t)); g.stroke();
    }
    if (left) requestAnimationFrame(draw); else c.remove();
  };
  requestAnimationFrame(draw);
  setTimeout(() => c.remove(), 1200); // a window that isn't drawn never gets to the end
}
