import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { Source, Stroke } from '@/lib/types';

import { sourceUrl } from './files';

export type Tool = 'brush' | 'eraser';
type Look = { k: number; x: number; y: number };

/** Moves and enlarges what it holds: the wheel zooms where the pointer is, dragging moves. */
export function useLook(fit: { w: number; h: number }, box: { w: number; h: number }, most = 12) {
  const [look, setLook] = useState<Look>({ k: 1, x: 0, y: 0 });
  const keep = useCallback((l: Look): Look => {
    const mx = Math.max(0, (fit.w * l.k - box.w) / 2), my = Math.max(0, (fit.h * l.k - box.h) / 2);
    return { k: l.k, x: Math.min(mx, Math.max(-mx, l.x)), y: Math.min(my, Math.max(-my, l.y)) };
  }, [fit.w, fit.h, box.w, box.h]);
  const zoom = (by: number, px = 0, py = 0) => setLook((l) => { const k = Math.min(most, Math.max(1, l.k * by)); return keep({ k, x: px - ((px - l.x) * k) / l.k, y: py - ((py - l.y) * k) / l.k }); });
  return { look, zoom, move: (dx: number, dy: number) => setLook((l) => keep({ ...l, x: l.x + dx, y: l.y + dy })), reset: () => setLook({ k: 1, x: 0, y: 0 }) };
}
export function useBox() {
  const ref = useRef<HTMLDivElement>(null);
  const [box, setBox] = useState({ w: 0, h: 0 });
  useLayoutEffect(() => {
    const o = new ResizeObserver(([e]) => setBox({ w: e!.contentRect.width, h: e!.contentRect.height }));
    o.observe(ref.current!);
    return () => o.disconnect();
  }, []);
  return [ref, box] as const;
}
/** The wheel has to be able to stop the page from scrolling, which React's own listener can't. */
export function useWheel(ref: React.RefObject<HTMLDivElement | null>, zoom: (by: number, x: number, y: number) => void) {
  const now = useRef(zoom);
  now.current = zoom;
  useEffect(() => {
    const el = ref.current!;
    const go = (e: WheelEvent) => { e.preventDefault(); const r = el.getBoundingClientRect(); now.current(Math.exp(-e.deltaY * (e.deltaMode ? 0.05 : 0.0016)), e.clientX - r.left - r.width / 2, e.clientY - r.top - r.height / 2); };
    el.addEventListener('wheel', go, { passive: false });
    return () => el.removeEventListener('wheel', go);
  }, [ref]);
}

const STRAW = '#f3dd9d';
export function drawStrokes(to: CanvasRenderingContext2D, strokes: Stroke[], w: number, h: number, colour: boolean) {
  to.clearRect(0, 0, w, h);
  to.lineCap = to.lineJoin = 'round';
  for (const s of strokes) {
    to.globalCompositeOperation = s.erase ? 'destination-out' : 'source-over';
    to.strokeStyle = colour ? (s.color ?? '#fff') : STRAW;
    to.lineWidth = s.w * w;
    to.beginPath();
    for (let i = 0; i < s.points.length; i += 2) to[i ? 'lineTo' : 'moveTo'](s.points[i]! * w, s.points[i + 1]! * h);
    if (s.points.length === 2) to.lineTo(s.points[0]! * w + 0.01, s.points[1]! * h);
    to.stroke();
  }
  to.globalCompositeOperation = 'source-over';
}

type P = { source: Source; strokes: Stroke[]; onStrokes?: (s: Stroke[]) => void; tool?: Tool; brush?: number; setBrush?: (n: number) => void; color?: string | null; onOpen?: () => void; };
/** A picture to paint on. The left button paints; space or the middle button moves; the wheel zooms; [ and ] change the brush. */
export function Canvas({ source, strokes, onStrokes, tool = 'brush', brush = 0.08, setBrush, color = null, onOpen }: P) {
  const [ref, box] = useBox(), paint = useRef<HTMLCanvasElement>(null), ring = useRef<HTMLDivElement>(null);
  const fitK = Math.min((box.w - 32) / source.width, (box.h - 32) / source.height) || 0, w = Math.max(0, source.width * fitK), h = Math.max(0, source.height * fitK);
  const { look, zoom, move, reset } = useLook({ w, h }, { w: box.w - 32, h: box.h - 32 });
  const live = useRef<number[] | null>(null), hand = useRef(false), [space, setSpace] = useState(false);
  useWheel(ref, zoom);
  const src = sourceUrl(source);
  useEffect(reset, [src]); // eslint-disable-line react-hooks/exhaustive-deps

  const cw = Math.min(2048, source.width), ch = Math.round((cw * source.height) / source.width);
  const draw = useCallback(() => {
    const c = paint.current?.getContext('2d');
    if (c) drawStrokes(c, live.current ? [...strokes, { w: brush, points: live.current, ...(tool === 'eraser' ? { erase: true } : color ? { color } : {}) }] : strokes, cw, ch, !!color);
  }, [strokes, brush, tool, color, cw, ch]);
  useLayoutEffect(draw, [draw]);
  // While a stroke is being made only its new piece is drawn, so a long one is as quick as a short one.
  const drawn = useRef(0), extend = () => {
    const c = paint.current?.getContext('2d'), p = live.current;
    if (!c || !p) return;
    const i = Math.max(0, drawn.current - 2);
    c.globalCompositeOperation = tool === 'eraser' ? 'destination-out' : 'source-over';
    c.lineCap = c.lineJoin = 'round';
    c.strokeStyle = color ?? STRAW;
    c.lineWidth = brush * cw;
    c.beginPath();
    c.moveTo(p[i]! * cw, p[i + 1]! * ch);
    for (let k = i + 2; k < p.length; k += 2) c.lineTo(p[k]! * cw, p[k + 1]! * ch);
    if (p.length === 2) c.lineTo(p[0]! * cw + 0.01, p[1]! * ch);
    c.stroke();
    c.globalCompositeOperation = 'source-over';
    drawn.current = p.length;
  };

  useEffect(() => {
    if (!onStrokes) return;
    const typing = () => /^(INPUT|TEXTAREA|BUTTON)$/.test(document.activeElement?.tagName ?? '') || (document.activeElement as HTMLElement | null)?.isContentEditable || document.activeElement?.getAttribute('role') === 'slider';
    const down = (e: KeyboardEvent) => {
      if (typing() || !paint.current?.offsetParent) return;
      if (e.key === ' ') { e.preventDefault(); setSpace(true); }
      if (e.key === '[' || e.key === ']') setBrush?.(Math.min(0.5, Math.max(0.005, brush * (e.key === ']' ? 1.18 : 1 / 1.18))));
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z' && strokes.length) { e.preventDefault(); onStrokes(strokes.slice(0, -1)); }
    };
    const up = (e: KeyboardEvent) => e.key === ' ' && setSpace(false);
    addEventListener('keydown', down);
    const away = () => setSpace(false); // let go in another window, it would stay held here
    addEventListener('keyup', up);
    addEventListener('blur', away);
    return () => { removeEventListener('keydown', down); removeEventListener('keyup', up); removeEventListener('blur', away); };
  }, [onStrokes, setBrush, brush, strokes]);

  const place = (e: { clientX: number; clientY: number }) => {
    const r = ref.current!.getBoundingClientRect();
    return [((e.clientX - r.left - r.width / 2 - look.x) / look.k + w / 2) / w, ((e.clientY - r.top - r.height / 2 - look.y) / look.k + h / 2) / h].map((n) => Math.round(n * 1e4) / 1e4) as [number, number];
  };
  const follow = (e: React.PointerEvent) => {
    const r = ref.current!.getBoundingClientRect(), size = Math.max(6, brush * w * look.k);
    if (ring.current) Object.assign(ring.current.style, { width: `${size}px`, height: `${size}px`, transform: `translate(${e.clientX - r.left - size / 2}px, ${e.clientY - r.top - size / 2}px)`, opacity: '1' });
  };
  const paints = !!onStrokes && !space;
  const end = () => {
    hand.current = false;
    const points = live.current;
    live.current = null;
    if (points) onStrokes!([...strokes, { w: brush, points, ...(tool === 'eraser' ? { erase: true } : color ? { color } : {}) }]);
  };
  return (
    <div ref={ref} role="img" aria-label={onStrokes ? 'The picture. Paint on it with the mouse, scroll to zoom.' : 'The picture'} style={{ position: 'absolute', inset: 0, overflow: 'hidden', touchAction: 'none', cursor: space || !onStrokes ? (look.k > 1 ? 'grab' : 'default') : 'none' }}
      onDoubleClick={() => !onStrokes && (look.k > 1 || !onOpen ? reset() : onOpen())}
      onPointerDown={(e) => {
        (document.activeElement as HTMLElement | null)?.blur?.();
        e.currentTarget.setPointerCapture(e.pointerId);
        if (e.button === 0 && paints) { live.current = place(e); drawn.current = 0; extend(); } else { hand.current = true; e.preventDefault(); }
      }}
      onPointerMove={(e) => {
        if (onStrokes) follow(e);
        if (hand.current) return move(e.movementX, e.movementY);
        const p = live.current;
        if (!p) return;
        for (const c of e.nativeEvent.getCoalescedEvents?.() ?? [e]) { const [x, y] = place(c), n = p.length; if (Math.hypot((x - p[n - 2]!) * w, (y - p[n - 1]!) * h) * look.k >= 1.5) p.push(x, y); }
        if (p.length > drawn.current) extend();
      }}
      onPointerUp={end} onPointerCancel={() => { live.current = null; hand.current = false; draw(); }} onPointerLeave={() => ring.current && (ring.current.style.opacity = '0')}>
      <div style={{ position: 'absolute', left: '50%', top: '50%', width: w, height: h, marginLeft: -w / 2, marginTop: -h / 2, transform: `translate(${look.x}px, ${look.y}px) scale(${look.k})`, borderRadius: 4, overflow: 'hidden' }}>
        <img src={src} alt="" draggable={false} style={{ width: '100%', height: '100%', objectFit: 'fill' }} />
        <canvas ref={paint} width={cw} height={ch} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: color ? 1 : 0.62 }} />
      </div>
      {onStrokes ? <div ref={ring} style={{ position: 'absolute', left: 0, top: 0, borderRadius: '50%', border: '2px solid #fff', boxShadow: '0 0 0 1px #0b1117aa', pointerEvents: 'none', opacity: 0, display: space ? 'none' : undefined }} /> : null}
    </div>
  );
}

/** The same picture before and after, with a line to drag between them. */
export function Compare({ a, b, ratio }: { a: string; b: string; ratio: number }) {
  const [ref, box] = useBox(), [at, setAt] = useState(0.5);
  const w = Math.min(box.w - 32, (box.h - 32) * ratio) || 0, h = w / ratio || 0;
  const { look, zoom, move } = useLook({ w, h }, { w: box.w - 32, h: box.h - 32 }, 16);
  const grip = useRef<'line' | 'hand' | null>(null);
  useWheel(ref, zoom);
  const style = { position: 'absolute', left: '50%', top: '50%', width: w, height: h, marginLeft: -w / 2, marginTop: -h / 2, transform: `translate(${look.x}px, ${look.y}px) scale(${look.k})`, objectFit: 'fill' } as const;
  const line = (e: React.PointerEvent) => { const r = ref.current!.getBoundingClientRect(); setAt(Math.min(1, Math.max(0, (e.clientX - r.left) / r.width))); };
  return (
    <div ref={ref} style={{ position: 'absolute', inset: 0, overflow: 'hidden', touchAction: 'none', cursor: look.k > 1 ? 'grab' : 'default' }}
      onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); const r = ref.current!.getBoundingClientRect(); grip.current = Math.abs(e.clientX - r.left - at * r.width) < 26 ? 'line' : 'hand'; }}
      onPointerMove={(e) => (grip.current === 'line' ? line(e) : grip.current === 'hand' ? move(e.movementX, e.movementY) : undefined)} onPointerUp={() => (grip.current = null)}>
      <img src={b} alt="After" draggable={false} style={style} />
      <div style={{ position: 'absolute', inset: 0, clipPath: `inset(0 ${(1 - at) * 100}% 0 0)` }}><img src={a} alt="Before" draggable={false} style={style} /></div>
      <div role="slider" tabIndex={0} aria-label="Before and after" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(at * 100)} onKeyDown={(e) => { const d = { ArrowLeft: -0.02, ArrowRight: 0.02 }[e.key]; if (d) setAt(Math.min(1, Math.max(0, at + d))); }}
        style={{ position: 'absolute', left: `${at * 100}%`, top: 0, bottom: 0, width: 3, marginLeft: -1.5, background: '#fff', cursor: 'ew-resize' }}>
        <span style={{ position: 'absolute', left: '50%', top: '50%', width: 44, height: 44, margin: -22, borderRadius: '50%', background: '#fff', color: '#1b2530', display: 'grid', placeItems: 'center' }}><i className="ph-bold ph-arrows-left-right" /></span>
      </div>
    </div>
  );
}
