/** Makes a picture smaller the careful way (Lanczos). The browser's own way loses about a third of the fine detail. Away from the page, so nothing waits for it. */
type Ask = { who: number; id: number; src: string; w: number; h: number };
type Whole = { src: string; w: number; h: number; px: Uint8ClampedArray };
const latest = new Map<number, number>();
let kept: Whole | null = null, forget = 0;

async function whole(src: string, tw: number, th: number): Promise<Whole> {
  if (kept?.src === src && kept.w >= tw * 2) return kept;
  const blob = await (await fetch(src)).blob();
  let b = await createImageBitmap(blob);
  // A very large one is halved by the browser first, still well over what's needed, so it fits in memory.
  if (b.width * b.height > 24e6 && b.width > tw * 3) { b.close(); b = await createImageBitmap(blob, { resizeWidth: tw * 3, resizeHeight: th * 3, resizeQuality: 'high' }); }
  const c = new OffscreenCanvas(b.width, b.height), x = c.getContext('2d', { willReadFrequently: true })!;
  x.drawImage(b, 0, 0);
  b.close();
  return (kept = { src, w: c.width, h: c.height, px: x.getImageData(0, 0, c.width, c.height).data });
}
const wave = (x: number) => (x === 0 ? 1 : Math.abs(x) >= 3 ? 0 : (3 * Math.sin(Math.PI * x) * Math.sin((Math.PI * x) / 3)) / (Math.PI * Math.PI * x * x));
/** For each new dot: the first old one it's made of, and how much of each. */
function shares(from: number, to: number) {
  const r = from / to, most = Math.ceil(r * 6) + 2, first = new Int32Array(to), count = new Int32Array(to), part = new Float32Array(to * most);
  for (let i = 0; i < to; i++) {
    const mid = (i + 0.5) * r - 0.5, a = Math.max(0, Math.ceil(mid - 3 * r)), z = Math.min(from - 1, Math.floor(mid + 3 * r));
    let sum = 0;
    for (let k = a; k <= z; k++) sum += part[i * most + k - a] = wave((k - mid) / r);
    for (let k = a; k <= z; k++) part[i * most + k - a]! /= sum;
    first[i] = a;
    count[i] = z - a + 1;
  }
  return { first, count, part, most };
}
function shrink({ px, w, h }: Whole, tw: number, th: number): ImageData | null {
  for (let i = 3; i < px.length; i += 4) if (px[i] !== 255) return null; // see-through ones stay as the browser draws them
  const across = shares(w, tw), down = shares(h, th), mid = new Float32Array(tw * h * 3), out = new ImageData(tw, th), o = out.data;
  for (let y = 0, m = 0; y < h; y++) for (let x = 0; x < tw; x++, m += 3) {
    let r = 0, g = 0, b = 0, p = (y * w + across.first[x]!) * 4;
    for (let k = x * across.most, z = k + across.count[x]!; k < z; k++, p += 4) { const s = across.part[k]!; r += px[p]! * s; g += px[p + 1]! * s; b += px[p + 2]! * s; }
    mid[m] = r; mid[m + 1] = g; mid[m + 2] = b;
  }
  const row = new Float32Array(tw * 3);
  for (let y = 0, q = 0; y < th; y++) {
    row.fill(0);
    for (let k = 0; k < down.count[y]!; k++) { const s = down.part[y * down.most + k]!, at = (down.first[y]! + k) * tw * 3; for (let i = 0; i < row.length; i++) row[i]! += mid[at + i]! * s; }
    for (let i = 0; i < row.length; i += 3, q += 4) { o[q] = row[i]!; o[q + 1] = row[i + 1]!; o[q + 2] = row[i + 2]!; o[q + 3] = 255; }
  }
  return out;
}
const post = (d: unknown, over: Transferable[] = []) => (self as unknown as Worker).postMessage(d, over);
let line = Promise.resolve();
onmessage = ({ data: a }: MessageEvent<Ask>) => {
  latest.set(a.who, a.id);
  line = line.then(async () => {
    if (latest.get(a.who) !== a.id) return; // something newer is wanted in its place
    latest.delete(a.who);
    clearTimeout(forget);
    let done: ImageBitmap | null = null;
    try {
      const p = await whole(a.src, a.w, a.h), d = p.w > a.w * 1.05 ? shrink(p, a.w, a.h) : null;
      done = d && (await createImageBitmap(d));
    } catch { /* it stays as the browser draws it */ }
    forget = setTimeout(() => (kept = null), 15000) as unknown as number;
    post({ who: a.who, id: a.id, done }, done ? [done] : []);
  });
};
