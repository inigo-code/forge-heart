import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { Source, Stroke } from '@/lib/types';

import { sourceUrl } from './files';
import { Fine } from './fine';
import { calm, soft } from './motion';

export type Tool = 'brush' | 'eraser';
type Look = { k: number; x: number; y: number };

const HOME: Look = { k: 1, x: 0, y: 0 };
/** Moves and enlarges what it holds: the wheel zooms where the pointer is, dragging moves.
 * A wheel turns in steps, so the picture glides to each one. A drag stays under the hand. Both write to the picture itself,
 * once a frame, and the page is only drawn again when it goes from its own size to a larger one or back. */
export function useLook(fit: { w: number; h: number }, box: { w: number; h: number }, most = 12) {
  const [near, setNear] = useState(false), [rest, setRest] = useState(1), held = useRef(new Set<HTMLElement>());
  const now = useRef<Look>(HOME), aim = useRef<Look>(HOME); // where it is, and where it's going
  const bounds = useRef({ fit, box, most });
  bounds.current = { fit, box, most };
  const frame = useRef(0), last = useRef(0);
  const keep = (l: Look): Look => {
    const { fit: f, box: b, most: cap } = bounds.current;
    const k = Math.min(cap, Math.max(1, l.k));
    const mx = Math.max(0, (f.w * k - b.w) / 2), my = Math.max(0, (f.h * k - b.h) / 2);
    return { k, x: Math.min(mx, Math.max(-mx, l.x)), y: Math.min(my, Math.max(-my, l.y)) };
  };
  // At rest it stands on whole dots of the screen, or everything in it would be smeared over two.
  const put = (el: HTMLElement) => {
    const l = now.current, f = bounds.current.fit, on = (n: number, size: number) => { const edge = (size * (1 - l.k)) / 2; return frame.current ? n : dot(n + edge) - edge; };
    el.style.transform = `translate3d(${on(l.x, f.w)}px, ${on(l.y, f.h)}px, 0) scale(${l.k})`;
  };
  const draw = () => { held.current.forEach(put); setNear(aim.current.k > 1); };
  const step = (t: number) => {
    const l = now.current, to = aim.current, part = 1 - Math.exp(-Math.min(50, t - last.current) / 42);
    last.current = t;
    const there = Math.abs(to.k - l.k) < 0.002 * to.k && Math.abs(to.x - l.x) < 0.4 && Math.abs(to.y - l.y) < 0.4;
    now.current = there ? to : { k: l.k + (to.k - l.k) * part, x: l.x + (to.x - l.x) * part, y: l.y + (to.y - l.y) * part };
    frame.current = there ? 0 : requestAnimationFrame(step);
    draw();
    if (there) setRest(to.k);
  };
  const glide = (l: Look) => {
    aim.current = keep(l);
    if (calm()) { now.current = aim.current; setRest(aim.current.k); return draw(); }
    if (aim.current.k !== now.current.k) setRest(0);
    if (!frame.current) { last.current = performance.now(); frame.current = requestAnimationFrame(step); }
  };
  const stay = () => { cancelAnimationFrame(frame.current); frame.current = 0; };
  useEffect(() => stay, []);
  const zoom = (by: number, px = 0, py = 0) => {
    const l = aim.current, k = Math.min(bounds.current.most, Math.max(1, l.k * by));
    glide({ k, x: px - ((px - l.x) * k) / l.k, y: py - ((py - l.y) * k) / l.k });
  };
  const move = (dx: number, dy: number) => { stay(); aim.current = now.current = keep({ ...now.current, x: now.current.x + dx, y: now.current.y + dy }); draw(); setRest(now.current.k); };
  const reset = (softly?: boolean) => { if (softly) return glide(HOME); stay(); aim.current = now.current = HOME; draw(); setRest(1); };
  /** For the ref of what is moved. */
  const hold = useCallback((el: HTMLElement | null) => { if (!el) return; const all = held.current; all.add(el); put(el); return () => void all.delete(el); }, []);
  return { near, rest, now, zoom, move, reset, hold };
}
/** The nearest whole dot of the screen. The browser keeps places in 64ths and cuts off the rest, which would land just short of it. */
const dot = (n: number) => Math.ceil((Math.round(n * devicePixelRatio) / devicePixelRatio) * 64 - 1e-6) / 64;
/** A picture in the middle of a box, with all four sides on whole dots. */
function fitIn(box: Box, ratio: number) {
  const w = dot(Math.max(0, Math.min(box.w - 32, (box.h - 32) * ratio))), h = dot(w / ratio);
  return { w, h, style: { position: 'absolute', left: dot(box.x + (box.w - w) / 2) - box.x, top: dot(box.y + (box.h - h) / 2) - box.y, width: w, height: h, willChange: 'transform' } as const };
}
type Box = { x: number; y: number; w: number; h: number; dots: number };
export function useBox() {
  const ref = useRef<HTMLDivElement>(null);
  const [box, setBox] = useState<Box>({ x: 0, y: 0, w: 0, h: 0, dots: 1 });
  useLayoutEffect(() => {
    const read = () => { const e = ref.current!, r = (e.closest('.pic')?.parentElement ?? e).getBoundingClientRect(); setBox({ x: r.left, y: r.top, w: e.clientWidth, h: e.clientHeight, dots: devicePixelRatio }); }; // .pic may still be growing into place
    read(); // before it's first seen, so nothing jumps into place
    const o = new ResizeObserver(read);
    o.observe(ref.current!);
    addEventListener('resize', read); // also when the window goes to a screen with another scale
    return () => { o.disconnect(); removeEventListener('resize', read); };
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

type P = { source: Source; strokes: Stroke[]; onStrokes?: (s: Stroke[]) => void; tool?: Tool; brush?: number; setBrush?: (n: number) => void; color?: string | null; onOpen?: () => void; /** A small or unfinished one to show until the real one is here. */ under?: string };
/** A picture to paint on. The left button paints; space or the middle button moves; the wheel zooms; [ and ] change the brush. */
export function Canvas({ source, strokes, onStrokes, tool = 'brush', brush = 0.08, setBrush, color = null, onOpen, under }: P) {
  const [ref, box] = useBox(), paint = useRef<HTMLCanvasElement>(null), ring = useRef<HTMLDivElement>(null);
  const { w, h, style } = fitIn(box, source.width / source.height);
  const { near, rest, now, zoom, move, reset, hold } = useLook({ w, h }, { w: box.w - 32, h: box.h - 32 });
  const live = useRef<number[] | null>(null), hand = useRef(false), [space, setSpace] = useState(false);
  useWheel(ref, zoom);
  const src = sourceUrl(source);
  const [here, setHere] = useState(''); // the one under it goes once the real one covers it
  useEffect(() => reset(), [src]); // eslint-disable-line react-hooks/exhaustive-deps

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
    const r = ref.current!.getBoundingClientRect(), l = now.current;
    return [((e.clientX - r.left - r.width / 2 - l.x) / l.k + w / 2) / w, ((e.clientY - r.top - r.height / 2 - l.y) / l.k + h / 2) / h].map((n) => Math.round(n * 1e4) / 1e4) as [number, number];
  };
  const follow = (e: React.PointerEvent) => {
    const r = ref.current!.getBoundingClientRect(), size = Math.max(6, brush * w * now.current.k);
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
    <div ref={ref} role="img" aria-label={onStrokes ? 'The picture. Paint on it with the mouse, scroll to zoom.' : 'The picture'} style={{ position: 'absolute', inset: 0, overflow: 'hidden', touchAction: 'none', cursor: space || !onStrokes ? (near ? 'grab' : 'default') : 'none' }}
      onDoubleClick={() => !onStrokes && (near || !onOpen ? reset(true) : onOpen())}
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
        for (const c of e.nativeEvent.getCoalescedEvents?.() ?? [e]) { const [x, y] = place(c), n = p.length; if (Math.hypot((x - p[n - 2]!) * w, (y - p[n - 1]!) * h) * now.current.k >= 1.5) p.push(x, y); }
        if (p.length > drawn.current) extend();
      }}
      onPointerUp={end} onPointerCancel={() => { live.current = null; hand.current = false; draw(); }} onPointerLeave={() => ring.current && (ring.current.style.opacity = '0')}>
      <div ref={hold} data-near={near || undefined} style={{ ...style, borderRadius: 4, overflow: 'hidden' }}>
        {under && here !== src ? <img src={under} alt="" draggable={false} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', objectFit: 'fill' }} /> : null}
        <img key={src} ref={soft} src={src} alt="" draggable={false} data-whole onLoad={() => setTimeout(() => setHere(src), 220)} style={{ position: 'relative', width: '100%', height: '100%', objectFit: 'fill' }} />
        <Fine src={src} w={w} h={h} k={rest} dots={box.dots} full={source.width} />
        <canvas ref={paint} width={cw} height={ch} style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', opacity: color ? 1 : 0.62 }} />
      </div>
      {onStrokes ? <div ref={ring} style={{ position: 'absolute', left: 0, top: 0, borderRadius: '50%', border: '2px solid #fff', boxShadow: '0 0 0 1px #0b1117aa', pointerEvents: 'none', opacity: 0, display: space ? 'none' : undefined }} /> : null}
    </div>
  );
}

/** The same picture before and after, with a line to drag between them. */
export function Compare({ a, b, ratio }: { a: string; b: string; ratio: number }) {
  const [ref, box] = useBox(), [at, setAt] = useState(0.5);
  const { w, h, style } = fitIn(box, ratio);
  const { near, rest, zoom, move, hold } = useLook({ w, h }, { w: box.w - 32, h: box.h - 32 }, 16);
  const grip = useRef<'line' | 'hand' | null>(null);
  useWheel(ref, zoom);
  const whole = { width: '100%', height: '100%', objectFit: 'fill' } as const;
  const line = (e: React.PointerEvent) => { const r = ref.current!.getBoundingClientRect(); setAt(Math.min(1, Math.max(0, (e.clientX - r.left) / r.width))); };
  return (
    <div ref={ref} style={{ position: 'absolute', inset: 0, overflow: 'hidden', touchAction: 'none', cursor: near ? 'grab' : 'default' }}
      onPointerDown={(e) => { e.currentTarget.setPointerCapture(e.pointerId); const r = ref.current!.getBoundingClientRect(); grip.current = Math.abs(e.clientX - r.left - at * r.width) < 26 ? 'line' : 'hand'; }}
      onPointerMove={(e) => (grip.current === 'line' ? line(e) : grip.current === 'hand' ? move(e.movementX, e.movementY) : undefined)} onPointerUp={() => (grip.current = null)}>
      <div ref={hold} style={style}><img src={b} alt="After" draggable={false} style={whole} /><Fine src={b} w={w} h={h} k={rest} dots={box.dots} /></div>
      <div style={{ position: 'absolute', inset: 0, clipPath: `inset(0 ${(1 - at) * 100}% 0 0)` }}><div ref={hold} style={style}><img src={a} alt="Before" draggable={false} style={whole} /><Fine src={a} w={w} h={h} k={rest} dots={box.dots} /></div></div>
      <div role="slider" tabIndex={0} aria-label="Before and after" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(at * 100)} onKeyDown={(e) => { const d = { ArrowLeft: -0.02, ArrowRight: 0.02 }[e.key]; if (d) setAt(Math.min(1, Math.max(0, at + d))); }}
        style={{ position: 'absolute', left: `${at * 100}%`, top: 0, bottom: 0, width: 3, marginLeft: -1.5, background: '#fff', cursor: 'ew-resize' }}>
        <span style={{ position: 'absolute', left: '50%', top: '50%', width: 44, height: 44, margin: -22, borderRadius: '50%', background: '#fff', color: '#1b2530', display: 'grid', placeItems: 'center' }}><i className="ph-bold ph-arrows-left-right" /></span>
      </div>
    </div>
  );
}
