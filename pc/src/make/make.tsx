import { useEffect, useLayoutEffect, useRef, useState } from 'react';

import { ADDONS } from '@/addons/list';
import { useCount } from '@/lib/hints';
import { busy, jobs } from '@/lib/jobs';
import { added, applyInfo, make, readSchemas, schemas, setCore, setPictures, undoable, useCore } from '@/lib/make';
import type { ImageMode, Upscale } from '@/lib/make';
import { forgeOn, link } from '@/lib/pc';
import type { Choice, Source, Tab } from '@/lib/types';
import { many } from '@/lib/words';

import { generate } from '~/acts';
import { ui } from '~/state';
import { Block, DropDown, Numbered } from '~/ui/fields';
import { Img, addPictures, sourceUrl } from '~/ui/files';
import { sparks } from '~/ui/glow';
import { OUT, calm } from '~/ui/motion';
import { B, I, IB, Line, Miss, Seg, Spin, Wait } from '~/ui/parts';
import { Pick, Pop } from '~/ui/pick';
import { Dialog, tell } from '~/ui/say';
import { Starter } from '~/ui/starter';

import { Editor } from './editor';
import { Bench, Edge } from './bench';
import { OpenPanel } from './panels';
import { Recent } from './recent';
import { Latest } from './latest';
import { PickLora, Used } from './loras';
import { Stage, Strip } from './stage';
import { Counts } from './values';

const PAGES: [string, 'text' | 'image' | 'upscale'][] = [['Text', 'text'], ['Image', 'image'], ['Upscale', 'upscale']];
export const MODES: [string, ImageMode][] = [['Redraw', 'img2img'], ['Sketch', 'sketch'], ['Inpaint', 'inpaint'], ['Inpaint sketch', 'inpaint_sketch'], ['Inpaint with a mask picture', 'inpaint_upload']];

/** Prompt, settings and picture side by side. */
export function MakeView() {
  const shown = jobs.useValue((x) => x.list.some((y) => y.images.length > 0)); // a picture on the right leaves no room there for the way to start Forge
  const page = make.useValue((m) => m.page), known = schemas.useValue((s) => !!s.txt2img), problem = schemas.useValue((s) => !!s.problem), on = link.useValue(forgeOn);
  const deep = ui.useValue((u) => u.panel.length), panel = deep > 0;
  // What you open comes from the right, and what you go back to from the left.
  const side = useRef<HTMLDivElement>(null), was = useRef({ deep, page });
  useLayoutEffect(() => {
    const w = was.current, by = deep - w.deep;
    was.current = { deep, page };
    if (!by || w.page !== page || calm()) return;
    for (const el of side.current?.children ?? []) el.animate({ opacity: [0, 1], transform: [`translateX(${by > 0 ? 14 : -14}px)`, 'none'] }, { duration: 190, easing: OUT });
  }, [deep, page]);
  const ready = known || page === 'upscale', tab: Tab = page === 'image' ? 'img2img' : 'txt2img';
  return (
    <>
      <div className="write">
        {ready ? (
          <>
            <Seg words label="What to make" items={PAGES} value={page} set={(p) => { make.set({ page: p }); ui.set({ panel: [], ...(p === 'text' ? {} : { paint: true }) }); }} />
            <div className="mid">{page === 'text' ? <Prompts tab="txt2img" /> : page === 'image' ? <ImageLeft /> : <UpscaleLeft />}</div>
            <Foot />
          </>
        ) : <div className="grow" style={{ display: 'grid', placeItems: 'center' }}>{on && !problem ? <Wait text="Reading Forge’s controls" /> : problem && on ? <Miss title="Forge’s controls didn’t arrive" text="It may still be busy starting."><B q onClick={() => void readSchemas(true)}>Try again</B></Miss> : <div style={{ display: 'grid', justifyItems: 'center', gap: 18 }}><p className="mute" style={{ maxWidth: '36ch', textAlign: 'center', textWrap: 'balance' }}>The controls appear here once Forge has started for the first time.</p>{shown ? <Starter /> : null}</div>}</div>}
      </div>
      <div className="show">
        <div className="over">
          <Stage />
          {panel && ready ? <aside className="draw" ref={side}><OpenPanel tab={tab} /></aside> : null}
          <Strip />
        </div>
        {known && page !== 'upscale' ? <Bench tab={tab} /> : <Edge />}
      </div>
    </>
  );
}

function Foot() {
  const page = make.useValue((m) => m.page), up = make.useValue((m) => m.upscale.pictures.length), given = make.useValue((m) => m.pictures.length), on = link.useValue(forgeOn), there = link.useValue((l) => l.state !== 'off'), state = link.useValue((l) => l.status?.forge.state), going = jobs.useValue((j) => j.list.some(busy)), pending = ui.useValue((u) => u.pending);
  const [from, setFrom] = useState<DOMRect | null>(null), box = useRef<HTMLDivElement>(null);
  const tab: Tab = page === 'image' ? 'img2img' : 'txt2img', n = Number(useCore(tab, 'n_iter').value ?? 1), each = Number(useCore(tab, 'batch_size').value ?? 1);
  const all = page === 'upscale' ? up : page === 'image' ? given : 0, words = page === 'upscale' ? 'Upscale' : all > 1 ? 'Redraw' : 'Generate';
  const queues = on && going && page !== 'upscale', waits = pending || state === 'starting', shut = !there || state === undefined || state === 'stopping';
  // One short line says what it does. What has to happen first stands under it, so neither ever runs out of room.
  const what = pending ? 'Waiting' : queues ? 'Add to the queue' : words;
  const first = pending ? 'Press to cancel' : on ? (all > 1 ? many(all, 'picture') : null) : !there ? 'Forge Heart isn’t answering' : state === 'stopping' ? 'Forge is stopping' : waits ? 'Once Forge is ready' : state === 'off' ? 'Starts Forge first' : null;
  return (
    <div className="go2" ref={box}>
      {page === 'upscale' ? null : (
        <div className="num">
          <button type="button" aria-label="Fewer pictures" disabled={n <= 1} onClick={() => setCore(tab, { n_iter: n - 1 })}><I n="minus" f="bold" /></button>
          <button type="button" style={{ width: 'auto', padding: '0 4px' }} title="How many, one after another or at once" aria-haspopup="dialog" onClick={() => setFrom(from ? null : box.current!.firstElementChild!.getBoundingClientRect())}><b>{many(n * each, 'picture')}</b></button>
          <button type="button" aria-label="More pictures" onClick={() => setCore(tab, { n_iter: n + 1 })}><I n="plus" f="bold" /></button>
        </div>
      )}
      <button type="button" className={`big ${waits ? '' : 'heat'}`} disabled={shut} onClick={(e) => { if (pending) return ui.set({ pending: false }); if (e.detail) sparks(e.clientX, e.clientY); void generate(); }}>
        {waits ? <Spin /> : null}<span><b className="cut">{what}</b>{first ? <small className="cut">{first}</small> : null}</span>{waits || shut ? null : <em className={what.length > 10 ? 'far' : ''}>Ctrl Enter</em>}
      </button>
      {from ? <Pop from={from} width={330} onClose={() => setFrom(null)} label="How many pictures"><Counts tab={tab} /></Pop> : null}
    </div>
  );
}

// ---- The words

function Prompts({ tab, short }: { tab: Tab; short?: boolean }) {
  const { value } = useCore(tab, 'prompt'), text = String(value ?? ''), negative = String(useCore(tab, 'negative_prompt').value ?? ''), more = added.useValue((a) => a[tab]);
  const styles = (useCore(tab, 'styles').value as string[] | null) ?? [], names = schemas.useValue((s) => s[tab]?.lists.styles) ?? [];
  const n = useCount(tab, [text, more].filter(Boolean).join(', ')), [big, setBig] = useState(false), [past, setPast] = useState(false), [low, setLow] = useState(false);
  const tools = (
    <div className="tl">
      <PickLora tab={tab} onNone={() => tell('Your LoRAs appear here once Forge has started.')} />
      <Tool icon="swatches" label="Styles" lit={styles.length > 0} many value={styles} choices={names.map((s) => [s.name, s.name])} set={(v) => setCore(tab, { styles: v as string[] })} none="There are no saved styles yet. Make one on Forge’s whole page." />
      <IB icon="clipboard-text" label="Paste a prompt or a picture’s settings" onClick={() => void navigator.clipboard.readText().then((t) => { if (!t.trim()) return tell('There’s nothing copied yet. Copy a prompt or a picture’s settings first.'); const undo = undoable(tab); applyInfo(t, tab); tell('Pasted', 'Undo', undo); }).catch(() => tell('Windows didn’t let it read what’s copied. Click in the prompt and press Ctrl V.'))} />
      <IB icon="clock-counter-clockwise" label="Recent prompts" onClick={() => setPast(true)} />
      <IB icon="arrows-out-simple" label="Write in a larger box" onClick={() => setBig(true)} />
      {n ? <em className={n.count > n.of ? 'bad' : ''}>{`${n.count} of ${n.of} tokens`}</em> : null}
    </div>
  );
  return (
    <>
      <div className={`say ${short ? 'short' : ''}`} onFocus={() => setLow(false)}>
        <Editor tab={tab} name="prompt" label="Prompt" placeholder="Say what to make" />
        {styles.length ? <small className="lit cut" style={{ padding: '2px 0', flex: 'none' }}>{styles.join(', ')}</small> : null}
      </div>
      {ADDONS.map((a) => (a.InPrompt ? <a.InPrompt key={a.script} tab={tab} /> : null))}
      {ADDONS.map((a) => (a.Under ? <a.Under key={a.script} tab={tab} /> : null))}
      <Used tab={tab} />
      {tools}
      <div className={`not ${low ? 'open' : ''}`}>
        {low ? <><button type="button" className="nt" aria-expanded onClick={() => setLow(false)}><small>Negative</small><I n="caret-down" f="bold" s={14} /></button><Editor tab={tab} name="negative_prompt" label="Negative prompt" placeholder="Say what to keep out" className="neg" autoFocus /></>
          : <button type="button" className="nt" aria-expanded={false} aria-label={negative ? `Negative prompt: ${negative.slice(0, 120)}` : 'Negative prompt, empty'} onClick={() => setLow(true)}><small>Negative</small><span className="cut">{negative || 'Nothing to keep out'}</span><I n="caret-up" f="bold" s={14} /></button>}
      </div>
      {past ? <Recent tab={tab} onClose={() => setPast(false)} /> : null}
      {big ? <Dialog title={tab === 'txt2img' ? 'Prompt' : 'Prompt for Image'} wide={1000} onClose={() => setBig(false)}>
        <div className="box" style={{ background: 'var(--low)', height: '40vh' }}><Editor tab={tab} name="prompt" label="Prompt" placeholder="Say what to make" autoFocus /></div>
        <span className="lab" style={{ margin: '16px 0 0' }}>Negative</span>
        <div className="box" style={{ background: 'var(--low)', height: '16vh', marginTop: 8 }}><Editor tab={tab} name="negative_prompt" label="Negative prompt" placeholder="Say what to keep out" className="neg" /></div>
        <div className="q2" style={{ marginTop: 18 }}><span className="grow mute" style={{ alignSelf: 'center' }}>{negative || text ? 'Kept as you type' : ''}</span><B l onClick={() => setBig(false)}>Done</B></div>
      </Dialog> : null}
    </>
  );
}
/** A sign that opens a list. */
function Tool({ icon, label, choices, set, none, lit, remember, many: more, value }: { icon: string; label: string; choices: Choice[]; set: (v: Choice[1] | Choice[1][]) => void; none: string; lit?: boolean; remember?: string; many?: boolean; value?: Choice[1][] }) {
  return choices.length ? (more ? <Pick many sign={icon} label={label} lit={lit} choices={choices} value={value ?? []} set={set} shown="" /> : <Pick sign={icon} label={label} lit={lit} remember={remember} choices={choices} value={null} set={set} shown="" />) : <IB icon={icon} label={label} onClick={() => tell(none)} />;
}

// ---- Image

function ImageLeft() {
  const pictures = make.useValue((m) => m.pictures), mode = make.useValue((m) => m.mode), mask = make.useValue((m) => m.mask);
  const pick = (v: ImageMode) => {
    // Paint in colours means nothing as a mask, and the other way round.
    const kind = (m: ImageMode) => (m === 'sketch' || m === 'inpaint_sketch' ? 'colour' : 'mark');
    make.set({ mode: v, ...(kind(v) !== kind(mode) ? { strokes: [] } : {}) });
    ui.set({ paint: true });
  };
  return (
    <>
      {pictures.length > 1 ? <div style={{ marginTop: 14 }}><Several pictures={pictures} set={(p) => (p.length ? make.set({ pictures: p }) : setPictures([]))} /></div> : <div style={{ marginTop: 12, flex: 'none' }}><span className="lab" style={{ marginBottom: 7 }}>What to do with it</span><DropDown label="What to do with it" field={{ choices: MODES }} value={mode} set={(v) => pick(v as ImageMode)} /></div>}
      {mode === 'inpaint_upload' && pictures.length < 2 ? (
        <div className="row" style={{ marginTop: 12, flex: 'none' }}>{mask ? <Img src={sourceUrl(mask, 160)} style={{ width: 52, height: 52, borderRadius: 7, objectFit: 'contain', background: 'var(--low)' }} /> : null}<small className="grow">{mask ? 'White is repainted, black stays.' : 'A black and white picture of the same shape. White is repainted.'}</small><B q onClick={() => addPictures(([p]) => make.set({ mask: p! }), false)}>{mask ? 'Change' : 'Choose'}</B></div>
      ) : null}
      <Prompts tab="img2img" short />
    </>
  );
}
function Several({ pictures, set }: { pictures: Source[]; set: (p: Source[]) => void }) {
  return (
    <>
      <div className="scroll" style={{ display: 'grid', gridTemplateColumns: 'repeat(3,1fr)', gap: 8, maxHeight: 340, alignContent: 'start' }}>
        {pictures.map((p, k) => <button type="button" key={k} className="t w0" style={{ width: '100%', height: 128 }} title="Remove this one" aria-label={`Remove picture ${k + 1}`} onClick={() => set(pictures.filter((x) => x !== p))}><Img src={sourceUrl(p, 320)} /><span className="x"><I n="x" /></span></button>)}
      </div>
      <div className="q2" style={{ marginTop: 12 }}><B q onClick={() => addPictures((more) => set([...pictures, ...more]))}>Add pictures</B><B q onClick={() => set([])}>Remove all</B></div>
    </>
  );
}

// ---- Upscale

const setUp = (next: Partial<Upscale>) => make.set((m) => ({ upscale: { ...m.upscale, ...next } }));
const sizeUp = (u: Upscale, p: Source) => (u.toSize ? `${u.width} × ${u.height}` : `${Math.round(p.width * u.by)} × ${Math.round(p.height * u.by)}`);
function UpscaleLeft() {
  const u = make.useValue((m) => m.upscale), one = u.pictures[0], n = u.pictures.length;
  if (!one) return <div className="grow" style={{ display: 'grid', placeItems: 'center' }}><Miss title="Make a picture larger and sharper" text="Drop pictures on this window, or choose them here."><B q icon="image" onClick={() => addPictures((pictures) => { setUp({ pictures }); ui.set({ picked: null, paint: true }); })}>Choose pictures</B><Latest onPick={(p) => { setUp({ pictures: [p] }); ui.set({ picked: null, paint: true }); }} /></Miss></div>;
  return <div className="scroll grow"><Several pictures={u.pictures} set={(pictures) => setUp({ pictures })} /><small style={{ marginTop: 14 }}>{n > 1 ? `${many(n, 'picture')}. The first goes from ${one.width} × ${one.height} to ${sizeUp(u, one)}.` : `From ${one.width} × ${one.height} to ${sizeUp(u, one)}.`} You can also drop more on this window.</small><UpscaleRight /></div>;
}
function UpscaleRight() {
  const u = make.useValue((m) => m.upscale), names = schemas.useValue((s) => s.txt2img?.lists.upscalers) ?? [], choices = names.map((n): Choice => [n, n]);
  const first = u.first || names.find((n) => /ultrasharp|esrgan/i.test(n)) || names.find((n) => n !== 'None') || 'None';
  // The one shown is the one used: nothing was chosen yet, so the best there is stands in.
  useEffect(() => { if (!u.first && first !== 'None') setUp({ first }); }, [u.first, first]);
  return (
    <div style={{ paddingTop: 18 }}>
      <Seg label="How much larger" items={[['By times', 'by'], ['To a size', 'to']]} value={u.toSize ? 'to' : 'by'} set={(v) => setUp({ toSize: v === 'to' })} />
      {u.toSize ? <><Numbered first label="Width" value={u.width} min={64} max={8192} step={64} set={(width) => setUp({ width })} /><Numbered label="Height" value={u.height} min={64} max={8192} step={64} set={(height) => setUp({ height })} /><Line title="Crop to fit" sub="Off, the picture keeps its shape inside that size" on={u.crop} set={(crop) => setUp({ crop })} /></>
        : <Numbered first label="Times" value={u.by} min={1} max={8} step={0.05} set={(by) => setUp({ by })} />}
      <Block label="Upscaler"><DropDown label="Upscaler" field={{ choices }} value={first} set={(v) => setUp({ first: String(v) })} remember="upscaler" /></Block>
      <Block label="Second upscaler" info="Blended over the first"><DropDown label="Second upscaler" field={{ choices }} value={u.second} set={(v) => setUp({ second: String(v), visible: v === 'None' ? 0 : u.visible || 0.5 })} remember="upscaler" /></Block>
      {u.second !== 'None' ? <Numbered label="How much of the second" value={u.visible} min={0} max={1} step={0.05} set={(visible) => setUp({ visible })} /> : null}
      <Line title="Folders and videos" sub="Opens Forge’s own Extras page" go={() => ui.set({ view: 'forge', own: 'Extras' })} />
    </div>
  );
}
