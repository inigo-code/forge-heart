import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react';

import { useFolder } from '@/lib/folder';
import { readInfo } from '@/lib/infotext';
import { jobs } from '@/lib/jobs';
import { ask } from '@/lib/pc';
import { isFav, removed, stars } from '@/lib/pictures';
import type { Seen } from '@/lib/pictures';
import { store } from '@/lib/store';
import type { Shot as Any } from '@/lib/types';
import { dayName, many, plain, took } from '@/lib/words';

import { again, bin, copyText, favourite, manyToMake, show, toImage, toUpscale } from './acts';
import { openViewer, pictureMenu } from './make/stage';
import { Img, drag, fileUrl } from './ui/files';
import { useLight } from './ui/glow';
import { soft } from './ui/motion';
import { B, Find, I, IB, Miss, Spin, ToTop, Wait } from './ui/parts';
import { Menu } from './ui/pick';
import { say } from './ui/say';
import { Said } from './ui/said';

type Shot = Any & { name?: string };
const NAMES: [string, string, string][] = [['all', 'Everything', 'images'], ['favourites', 'Favourites', 'star'], ['txt2img', 'Text', 'text-t'], ['img2img', 'Image', 'paint-brush'], ['extras', 'Upscaled', 'frame-corners'], ['txt2img-grids', 'Grids', 'squares-four'], ['img2img-grids', 'Image grids', 'grid-nine'], ['videos', 'Videos', 'film-strip'], ['saved', 'Saved', 'bookmark-simple']];
const at = store<{ folder: string; q: string; day: string; key: string | null }>({ folder: 'all', q: '', day: '', key: null });
/** How tall the pictures on the wall are, kept between visits. */
const wall = store<{ tall: number }>({ tall: 200 }, { name: 'wall' });
const endOf = (day: string) => { const d = new Date(`${day}T00:00:00`); d.setDate(d.getDate() + 1); return d.getTime() / 1000; };
const nameOfDay = (day: string) => dayName(new Date(`${day}T12:00:00`).getTime() / 1000);

type Row = { h: number; row: { p: Shot; w: number }[] };
/** Rows as wide as the page, each picture in its own shape. */
function rowsOf(items: Shot[], width: number, tall: number) {
  const out: ({ day: string } | Row)[] = [], gap = 6;
  let day = '', row: Shot[] = [], sum = 0;
  const shape = (p: Shot) => (p.width && p.height ? Math.min(2.4, Math.max(0.5, p.width / p.height)) : 0.8);
  const end = (full: boolean) => {
    if (!row.length) return;
    // One or two left over join the row above, which gives way a little, rather than stand alone beside a hole.
    const above = out[out.length - 1];
    if (!full && above && 'row' in above && sum * tall < width * 0.3) { row = [...above.row.map((x) => x.p), ...row]; sum = row.reduce((n, p) => n + shape(p), 0); out.pop(); full = true; }
    const fits = (width - gap * (row.length - 1)) / sum, h = full ? fits : Math.min(tall, fits);
    out.push({ h, row: row.map((p) => ({ p, w: h * shape(p) })) });
    row = [];
    sum = 0;
  };
  for (const p of items) {
    const d = dayName(p.at);
    if (d !== day) { end(false); day = d; out.push({ day: d }); }
    row.push(p);
    sum += shape(p);
    if (sum * tall + gap * (row.length - 1) >= width) end(true);
  }
  end(false);
  return out;
}

type Hand = { click: (p: Shot, e: React.MouseEvent) => void; tick: (p: Shot) => void; open: (p: Shot) => void };
/** One row. `marks` says of each picture whether it's the one looked at (1), chosen (2) and a favourite (4). */
const Line = memo(function Line({ r, marks, several, hand }: { r: Row; marks: string; several: boolean; hand: Hand }) {
  return (
    <div className={`ln ${several ? 'many' : ''}`} style={{ height: r.h, contentVisibility: 'auto', containIntrinsicSize: `auto ${r.h}px` }}>{r.row.map(({ p, w }, k) => {
      const m = Number(marks[k]), now = !!(m & 1), on = !!(m & 2), fav = !!(m & 4);
      return (
        <button type="button" key={p.key} style={{ width: w, height: r.h }} tabIndex={now ? 0 : -1} aria-current={several ? undefined : now} aria-pressed={several ? on : undefined} data-now={now || undefined} data-key={p.key} aria-label={`${p.video ? 'Video' : 'Picture'} made ${dayName(p.at)}${fav ? ', a favourite' : ''}`} onClick={(e) => hand.click(p, e)} onDoubleClick={(e) => !several && !e.ctrlKey && !e.shiftKey && hand.open(p)} {...drag(p)}>
          <Img src={fileUrl(p.key, w > 400 || r.h > 400 ? 960 : 480)} />
          <span className="tk" aria-hidden title={on ? 'Leave it out' : 'Choose it'} onClick={(e) => { e.stopPropagation(); hand.tick(p); }} onDoubleClick={(e) => e.stopPropagation()}><I n="check" f="bold" /></span>
          {fav ? <span className="ph1 fav"><I n="star" f="fill" /></span> : null}{p.video ? <span className="ph1"><I n="play" f="fill" /></span> : null}
        </button>);
    })}</div>
  );
});

export function PicturesView() {
  const { folder, q, day, key } = at.useValue((a) => a), out = removed.useValue((r) => r.keys), starred = stars.useValue((s) => s.of);
  const { name, got, again: retry, more } = useFolder({ folder, search: q, before: day ? endOf(day) : null, sizes: true });
  const [tally, setTally] = useState<{ folders: Record<string, number>; days: [string, number][] } | null>(null), finished = jobs.useValue((j) => j.list.find((x) => x.ended && x.images.length)?.id), box = useRef<HTMLDivElement>(null), [w, setW] = useState(0), [allDays, setAllDays] = useState(false);
  const [chosen, setChosen] = useState<Set<string>>(new Set()), from = useRef<string | null>(null), last = useRef(0);
  useEffect(() => {
    let live = true;
    const t = setTimeout(() => void ask<typeof tally>(`/fh/gallery?tally=${folder}`).then((x) => live && setTally(x)).catch(() => {}), 250);
    return () => { live = false; clearTimeout(t); };
  }, [folder, finished, out, starred]);
  useLayoutEffect(() => { const o = new ResizeObserver(() => box.current!.clientWidth && setW(box.current!.clientWidth - 26)); o.observe(box.current!); return () => o.disconnect(); }, []);
  const tall = wall.useValue((x) => x.tall);
  const items = useMemo(() => (got?.items ?? []).filter((i) => !out.has(i.key)), [got, out]), rows = useMemo(() => (w > 0 ? rowsOf(items, w, tall) : []), [items, w, tall]);
  const counts = useMemo(() => new Map((tally?.days ?? []).map(([d, n]) => [nameOfDay(d), n])), [tally]);
  // Deleting one goes on to the next, not back to the top.
  const found = items.findIndex((i) => i.key === key), index = found >= 0 ? found : key && out.has(key) ? Math.min(last.current, items.length - 1) : 0, now = items[index] ?? null;
  useEffect(() => { if (found >= 0) last.current = found; }, [found]);
  useLight('pictures', now ? fileUrl(now.key, 240) : null);
  const list = useMemo(() => items.filter((i) => chosen.has(i.key)), [items, chosen]), several = list.length > 0, problem = got?.problem ? say(got.problem) : '', busy = !got || got.busy;
  const go = (v: Partial<{ folder: string; day: string; q: string }>) => { at.set({ ...v, key: null }); setChosen(new Set()); from.current = null; box.current?.scrollTo(0, 0); };
  const open = (i: Shot) => openViewer(items, i.key, { from: name, more, left: (k) => { at.set({ key: k }); const b = box.current?.querySelector<HTMLElement>(`[data-key="${CSS.escape(k)}"]`); b?.scrollIntoView({ block: 'nearest' }); b?.focus({ preventScroll: true }); } });
  const flip = (p: Shot) => { from.current = p.key; at.set({ key: p.key }); setChosen((s) => { const n = new Set(s); if (!n.delete(p.key)) n.add(p.key); return n; }); };
  const reach = (p: Shot) => {
    const a = Math.max(0, items.findIndex((i) => i.key === (from.current ?? now?.key))), b = items.indexOf(p);
    setChosen(new Set(items.slice(Math.min(a, b), Math.max(a, b) + 1).map((i) => i.key)));
    at.set({ key: p.key });
  };
  const click = (p: Shot, e: React.MouseEvent) => {
    if (e.shiftKey) return reach(p);
    if (!e.ctrlKey && !several) { from.current = p.key; return at.set({ key: p.key }); }
    // The one already looked at comes along, the way Windows does it.
    if (!several && key && now && now.key !== p.key) { from.current = p.key; at.set({ key: p.key }); return setChosen(new Set([now.key, p.key])); }
    flip(p);
  };
  // The rows keep one set of hands, so choosing a picture draws again only the rows it changes.
  const real = useRef<Hand>({ click, tick: flip, open });
  real.current = { click, tick: flip, open };
  const hand = useMemo<Hand>(() => ({ click: (p, e) => real.current.click(p, e), tick: (p) => real.current.tick(p), open: (p) => real.current.open(p) }), []);
  const move = (e: React.KeyboardEvent) => {
    if (e.ctrlKey && e.key.toLowerCase() === 'a') { e.preventDefault(); return setChosen(new Set(items.map((i) => i.key))); }
    if (e.key === 'Escape' && several) { e.preventDefault(); return setChosen(new Set()); }
    if (e.key === 'Delete' && now) return void bin(several ? list : [now]).then((went) => went && setChosen(new Set()));
    if (e.key === 'Enter' && now) { e.preventDefault(); return open(now); }
    if (e.key === ' ' && now) { e.preventDefault(); return flip(now); }
    const by = { ArrowRight: 1, ArrowLeft: -1 }[e.key];
    let next = by && now ? items[Math.max(0, Math.min(items.length - 1, index + by))] : undefined;
    if ((e.key === 'ArrowDown' || e.key === 'ArrowUp') && now) {
      // Rows hold different numbers of pictures: go to the one straight above or below.
      const lines = rows.filter((r): r is Row => 'row' in r), n = lines.findIndex((r) => r.row.some((x) => x.p.key === now.key)), to = lines[n + (e.key === 'ArrowDown' ? 1 : -1)];
      const middle = (r: Row, k: number) => r.row.slice(0, k).reduce((a, x) => a + x.w + 6, 0) + r.row[k]!.w / 2;
      if (n >= 0 && to) { const x = middle(lines[n]!, lines[n]!.row.findIndex((y) => y.p.key === now.key)); next = to.row.map((y, k) => ({ p: y.p, far: Math.abs(middle(to, k) - x) })).sort((a, b) => a.far - b.far)[0]!.p; }
    }
    if (!next) return;
    e.preventDefault();
    if (e.shiftKey) reach(next); else { from.current = next.key; at.set({ key: next.key }); }
    requestAnimationFrame(() => { const b = box.current?.querySelector<HTMLElement>('[data-now]'); b?.focus(); b?.scrollIntoView({ block: 'nearest' }); });
  };
  const near = useCallback((b: HTMLElement) => { if (b.scrollHeight - b.scrollTop - b.clientHeight < 1800) more(); }, [more]);
  return (
    <>
      <div className="pane">
        <div className="hdr"><h2 className="grow">Pictures</h2><label className="tall" title="How large the pictures are"><I n="grid-nine" /><input type="range" min={120} max={440} step={20} value={tall} aria-label="How large the pictures are" onChange={(e) => wall.set({ tall: Number(e.target.value) })} /><I n="square" /></label><Find value={q} set={(t) => go({ q: t })} placeholder="Search the prompts" /></div>
        <div className="row grow" style={{ alignItems: 'stretch', gap: 0 }}>
          <nav className="fl scroll" aria-label="Folders and days">
            {NAMES.filter(([id]) => id === 'all' || id === folder || (tally?.folders[id] ?? 0) > 0).map(([id, t, icon]) => <button type="button" key={id} aria-current={folder === id && !day} onClick={() => go({ folder: id, day: '' })}><I n={icon} f={folder === id && !day && 'fill'} /><span className="cut">{t}</span><small>{tally?.folders[id]?.toLocaleString('en')}</small></button>)}
            {tally?.days.length ? <><h4>Days</h4>{tally.days.slice(0, allDays ? undefined : 9).map(([d, n]) => <button type="button" key={d} aria-current={day === d} onClick={() => go({ day: day === d ? '' : d })}><I n="calendar-blank" f={day === d && 'fill'} /><span className="cut">{nameOfDay(d)}</span><small>{n}</small></button>)}{tally.days.length > 9 ? <button type="button" onClick={() => setAllDays(!allDays)}><I n={allDays ? 'caret-up' : 'caret-down'} /><span>{allDays ? 'Fewer days' : 'More days'}</span></button> : null}</> : null}
          </nav>
          <div className="gal scroll" ref={box} onKeyDown={move} onScroll={(e) => near(e.currentTarget)}>
            {rows.map((r) => 'day' in r ? <h3 key={r.day}>{r.day}{counts.get(r.day) && !q ? <small>{many(counts.get(r.day)!, 'picture')}</small> : null}</h3>
              : <Line key={r.row[0]!.p.key} r={r} several={several} hand={hand} marks={r.row.map(({ p }) => (p === now ? 1 : 0) + (chosen.has(p.key) ? 2 : 0) + (isFav(p, { of: starred }) ? 4 : 0)).join('')} />)}
            {items.length ? busy ? <div className="miss"><Spin /></div> : null : problem ? <Miss title="Your pictures didn’t load" text={problem}><B q onClick={() => void retry()}>Try again</B></Miss> : busy ? <Wait /> : q ? <Miss title="No prompts with those words" text="Search looks inside the prompt saved in each picture of this folder." /> : folder === 'favourites' ? <Miss icon="star" title="No favourites yet" text="Press the star beside a picture you like, and it’s kept here." /> : <Miss icon="images" title="Nothing here yet" text="Every picture Forge makes is kept here, by day." />}
          </div>
        </div>
        <ToTop of={box} />
      </div>
      {several ? <Several list={list} all={items.length} leave={() => setChosen(new Set())} every={() => setChosen(new Set(items.map((i) => i.key)))} /> : now ? <Details key={now.key} p={now} open={() => open(now)} /> : null}
    </>
  );
}

/** What can be done with all of the chosen ones at once. */
function Several({ list, all, leave, every }: { list: Shot[]; all: number; leave: () => void; every: () => void }) {
  const liked = stars.useValue((s) => list.every((p) => isFav(p, s))), films = list.some((p) => p.video), n = list.length;
  return (
    <aside className="det">
      <div className="scroll">
        <div className="fan" aria-hidden>{list.slice(-9).map((p) => <Img key={p.key} src={fileUrl(p.key, 240)} />)}</div>
        <h2 style={{ margin: '18px 0 2px' }}>{many(n, 'picture')} chosen</h2>
        <small>Ctrl click adds one. Shift click adds all up to there.</small>
        <div className="ac" style={{ marginTop: 14 }}>
          <button type="button" onClick={() => void favourite(list, !liked)}><I n="star" f={liked && 'fill'} />{liked ? 'Take out' : 'Favourite'}</button>
          <button type="button" disabled={films} onClick={() => void manyToMake(list, 'image')}><I n="paint-brush" />To Image</button><button type="button" disabled={films} onClick={() => void manyToMake(list, 'upscale')}><I n="frame-corners" />Upscale</button>
          <button type="button" className="bad" onClick={() => void bin(list).then((went) => went && leave())}><I n="trash" />Delete</button>
        </div>
      </div>
      <div className="ft">{n < all ? <B q onClick={every}>Choose all here</B> : null}<B q onClick={leave}>Choose none</B></div>
    </aside>
  );
}

type About = { info: string; name: string; size: number; at: number; width: number; height: number; took?: number | null };
const known = new Map<string, About>();
const learn = (key: string, a: About) => { if (known.size > 300) known.delete(known.keys().next().value!); known.set(key, a); };
function Details({ p, open }: { p: Shot; open: () => void }) {
  const [a, setA] = useState<About | null>(known.get(p.key) ?? null), fav = stars.useValue((s) => isFav(p, s));
  useEffect(() => { if (a) return; let live = true; ask<About>(`/fh/file/${p.key}?info`).then((r) => { learn(p.key, r); if (live) setA(r); }).catch(() => {}); return () => void (live = false); }, [a, p.key]);
  const info = a?.info ? readInfo(a.info) : null, v = info?.values ?? {}, when = new Date(p.at * 1000), seen: Seen = { ...p, info: a?.info };
  const facts: [string, string | null | undefined][] = [['Made', `${dayName(p.at)} at ${when.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })}`], ['Size', a ? `${a.width} × ${a.height}` : null], ['Model', v.Model && plain(v.Model)], ['Settings', [v.Steps && `${v.Steps} steps`, v.Sampler, v['CFG scale'] && `CFG\u00a0${v['CFG scale']}`].filter(Boolean).join(', ')], ['Hires. fix', v['Hires upscale'] && `${v['Hires upscale']} times, ${v['Hires upscaler'] ?? ''}`], ['Seed', v.Seed], ['Time taken', a?.took ? took(a.took) : null], ['Negative', info?.negative]];
  return (
    <aside className="det">
      <div className="scroll">
        <button type="button" className="pv" onClick={open} aria-label="Fill the window with it" title="Fill the window">{p.video ? <video src={fileUrl(p.key)} muted loop autoPlay style={{ maxWidth: '100%', maxHeight: '100%' }} /> : <img ref={soft} src={fileUrl(p.key, devicePixelRatio > 1.4 ? 960 : 480)} alt="" />}</button>
        <div className="ac">
          <button type="button" disabled={!a?.info} onClick={() => void again(seen)}><I n="hammer" />Use settings</button><button type="button" disabled={p.video} onClick={() => void toImage(seen)}><I n="paint-brush" />To Image</button>
          <button type="button" disabled={p.video} onClick={() => void toUpscale(seen)}><I n="frame-corners" />Upscale</button><button type="button" onClick={() => show({ key: p.key })}><I n="folder-open" />In folder</button>
        </div>
        {info?.prompt ? <Said text={info.prompt} /> : a ? <p className="mute">There are no settings saved in this one.</p> : null}
        <div className="kv sel">{facts.flatMap(([k, t]) => (t ? [<span key={k}>{k}</span>, <span key={`${k}v`}>{t}</span>] : []))}</div>
        <div className="row" style={{ margin: '8px 0 0 -14px', gap: 0 }}>{a?.info ? <B icon="clipboard-text" onClick={() => copyText(a.info, 'Settings copied')}>Copy settings</B> : null}<span className="grow" /><IB icon="star" label={fav ? 'Take out of Favourites' : 'Add to Favourites'} aria-pressed={fav} fill={fav} lit={fav} onClick={() => void favourite([p], !fav)} /><Menu icon="dots-three-outline" label="More" items={pictureMenu(seen).slice(1)} /></div>
      </div>
    </aside>
  );
}
