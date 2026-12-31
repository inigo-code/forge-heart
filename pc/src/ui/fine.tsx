import { useEffect, useRef } from 'react';

type Done = { who: number; id: number; done: ImageBitmap | null };
const waits = new Map<number, (d: Done) => void>();
let worker: Worker | null = null, people = 0, asks = 0;
function ask(who: number, src: string, w: number, h: number) {
  if (!worker) {
    worker = new Worker(new URL('./fine.worker.ts', import.meta.url), { type: 'module' });
    worker.onmessage = (e: MessageEvent<Done>) => { const to = waits.get(e.data.who); if (to) to(e.data); else e.data.done?.close(); };
  }
  worker.postMessage({ who, id: ++asks, src, w, h });
  return asks;
}
/** Lies on a picture shown smaller than it is, dot for dot as the screen has them, so it's as sharp as the screen can show it.
 * `k` is how far it's zoomed in, or 0 while that is changing: until this is ready, and whenever it isn't needed, the picture under it is what's seen. */
export function Fine({ src, w, h, k, dots, full }: { src: string; w: number; h: number; k: number; dots: number; full?: number }) {
  const ref = useRef<HTMLCanvasElement>(null), who = useRef(0);
  who.current ||= ++people;
  useEffect(() => {
    const c = ref.current!, me = who.current, tw = Math.round(w * k * dots), th = Math.round(h * k * dots);
    c.style.opacity = '0';
    if (!tw || !th || (full && full <= tw * 1.05)) return;
    let id = 0, live = true;
    const t = setTimeout(() => { id = ask(me, src, tw, th); }, 40);
    waits.set(me, ({ id: got, done }) => {
      if (!done) return;
      if (!live || got !== id) return done.close();
      c.width = tw;
      c.height = th;
      c.getContext('bitmaprenderer')!.transferFromImageBitmap(done);
      Object.assign(c.style, { width: `${tw / dots / k}px`, height: `${th / dots / k}px`, opacity: '1' });
    });
    return () => { live = false; clearTimeout(t); waits.delete(me); };
  }, [src, w, h, k, dots, full]);
  return <canvas ref={ref} className="fine" aria-hidden />;
}
