import { memo, useCallback, useMemo, useRef, useState } from 'react';

import { useBringing } from '@/lib/civitai';
import { library, readShelf, useShelf } from '@/lib/library';
import type { Kind } from '@/lib/library';
import { make, setCore, useCore } from '@/lib/make';
import { forgeOn, link } from '@/lib/pc';
import { dropLora, join, loras as lorasIn, setLora } from '@/lib/prompt';
import { store } from '@/lib/store';
import type { Card, Choice } from '@/lib/types';
import { dayName, num, plain, size } from '@/lib/words';

import { power, show, useModel } from './acts';
import { Civitai } from './civitai';
import { Block, Numbered } from './ui/fields';
import { Img, cardUrl } from './ui/files';
import { Mark, useLight } from './ui/glow';
import { B, Chips, Find, I, IB, Miss, Seg, ToTop, Wait } from './ui/parts';
import { Pick } from './ui/pick';
import { say, tell, tellProblem } from './ui/say';

const KINDS: [string, Kind | 'civitai'][] = [['LoRAs', 'loras'], ['Checkpoints', 'checkpoints'], ['Embeddings', 'embeddings'], ['Civitai', 'civitai']], NOUN: Record<Kind, string> = { loras: 'LoRAs', checkpoints: 'checkpoints', embeddings: 'embeddings' };
export const shelf = store<{ kind: Kind | 'civitai'; sort: string; base: string; folder: string; name: string | null }>({ kind: 'loras', sort: 'name', base: '', folder: '', name: null }, { name: 'shelf-pc' });

export function ModelsView() {
  const v = shelf.useValue((s) => s), bringing = useBringing();
  const head = <Seg words label="Which models" items={KINDS.map(([t, k]) => [k === 'civitai' && bringing ? `${t}, ${bringing} on the way` : t, k])} value={v.kind} set={(kind) => shelf.set({ kind, base: '', folder: '', name: null })} />;
  return v.kind === 'civitai' ? <Civitai head={head} /> : <Shelf key={v.kind} kind={v.kind} head={head} />;
}
function Shelf({ kind, head }: { kind: Kind; head: React.ReactNode }) {
  const v = shelf.useValue((s) => s), cards = useShelf(kind), on = link.useValue(forgeOn), problem = library.useValue((l) => l.problem), reading = library.useValue((l) => l.reading), now = link.useValue((l) => l.status?.checkpoint);
  const tab = make.useValue((m) => (m.page === 'image' ? 'img2img' : 'txt2img')), prompt = String(useCore(tab, 'prompt').value ?? ''), [q, setQ] = useState(''), box = useRef<HTMLDivElement>(null);
  const used = useMemo(() => new Map(lorasIn(prompt).map((l) => [l.name.toLowerCase(), l.weight])), [prompt]);
  const [first] = useState(() => new Set(used.keys()));
  const count = (get: (c: Card) => string | null | undefined) => { const m = new Map<string, number>(); for (const c of cards ?? []) { const k = get(c); if (k) m.set(k, (m.get(k) ?? 0) + 1); } return [...m].sort((a, b) => b[1] - a[1]); };
  const folders = useMemo(() => count((c) => c.folder), [cards]), bases = useMemo(() => count((c) => c.base), [cards]); // eslint-disable-line react-hooks/exhaustive-deps
  const shown = useMemo(() => {
    const words = q.toLowerCase().split(/[\s_]+/).filter(Boolean), text = (k: Card) => `${k.name} ${k.model ?? ''} ${k.words ?? ''} ${k.folder ?? ''}`.toLowerCase().replace(/_/g, ' ');
    const s = (cards ?? []).filter((k) => (!v.base || k.base === v.base) && (!v.folder || k.folder === v.folder) && words.every((w) => text(k).includes(w)));
    if (v.sort === 'new') s.sort((a, b) => (b.added ?? 0) - (a.added ?? 0));
    if (v.sort === 'size') s.sort((a, b) => (b.size ?? 0) - (a.size ?? 0));
    // What the prompt used when you came here is first. A click never moves a card.
    if (kind === 'loras' && !words.length) s.sort((a, b) => Number(first.has(b.name.toLowerCase())) - Number(first.has(a.name.toLowerCase())));
    return s;
  }, [cards, q, v.base, v.folder, v.sort, kind, first]);
  const chosen = cards?.find((k) => k.name === v.name) ?? null, inUse = (k: Card) => (kind === 'loras' ? used.get(k.name.toLowerCase()) : kind === 'checkpoints' && !!now && plain(now) === plain(k.name) ? 1 : undefined);
  const under = (k: Card) => { const n = inUse(k); return n === undefined ? (kind === 'embeddings' && k.fits === false ? 'Not for this model' : (k.base ?? k.folder ?? '')) : kind === 'loras' ? `In use at ${num(n)}` : 'In use'; };
  useLight('models', chosen?.preview ? cardUrl(kind, chosen.name, 160) : null);
  const hand = useRef((_: Card) => {});
  hand.current = (k) => use(kind, k, tab, prompt);
  const look = useCallback((k: Card) => shelf.set({ name: k.name }), []), twice = useCallback((k: Card) => hand.current(k), []);
  return (
    <>
      <div className="pane">
        <div className="hdr">{head}<span className="grow" /><Find value={q} set={setQ} placeholder={`Search ${cards?.length.toLocaleString('en') ?? ''} ${NOUN[kind]}`.replace('  ', ' ')} style={{ width: 270 }} />
          <div style={{ width: 150 }}><Pick label="Sorted" choices={[['By name', 'name'], ['Newest first', 'new'], ['Largest first', 'size']]} value={v.sort} set={(sort) => shelf.set({ sort: String(sort) })} shown={v.sort === 'new' ? 'Newest first' : v.sort === 'size' ? 'Largest first' : 'By name'} /></div>
          <IB icon="arrows-clockwise" label="Look for new ones" disabled={!on || reading} onClick={() => void readShelf(kind, true).then(() => tell(`Your ${NOUN[kind]} are up to date`)).catch(tellProblem)} /></div>
        <div className="row grow" style={{ alignItems: 'stretch', gap: 0 }}>
          {cards?.length ? (
            <nav className="fl scroll" aria-label="Folders and base models">
              <Side icon="folder-open" text="All folders" n={cards.length} on={!v.folder && !v.base} go={() => shelf.set({ folder: '', base: '' })} />
              {folders.length > 1 ? folders.map(([f, n]) => <Side key={f} icon="folder" text={f} n={n} on={v.folder === f} go={() => shelf.set({ folder: v.folder === f ? '' : f })} />) : null}
              {bases.length ? <><h4>Made for</h4>{bases.map(([b, n]) => <Side key={b} icon="cube" text={b} n={n} on={v.base === b} go={() => shelf.set({ base: v.base === b ? '' : b })} />)}</> : null}
            </nav>
          ) : null}
          <div className="gal scroll" ref={box}>
            {shown.length ? <div className="crd">{shown.map((k) => <Tile key={k.name} k={k} kind={kind} here={k === chosen} lit={inUse(k) !== undefined} under={under(k)} look={look} twice={twice} />)}</div>
              : cards?.length ? <Miss title="Nothing by that name" text="Search looks at names, trigger words and folders." /> : !on ? <Miss title="Forge lists its models once it’s on"><B l onClick={() => void power('start')}>Start Forge</B></Miss> : problem ? <Miss title="The list didn’t load" text={say(problem)}><B q onClick={() => void readShelf(kind, true).catch(() => {})}>Try again</B></Miss>
                : cards ? <Miss icon="cube" title={`No ${NOUN[kind]} yet`} text="Get some from Civitai, or put them in Forge’s own folder."><div className="q2"><B q onClick={() => show({ what: kind })}>Open the folder</B><B l onClick={() => shelf.set({ kind: 'civitai' })}>Look on Civitai</B></div></Miss> : <Wait />}
          </div>
        </div>
        <ToTop of={box} />
      </div>
      {chosen ? <One key={chosen.name} kind={kind} k={chosen} /> : null}
    </>
  );
}
const Tile = memo(function Tile({ k, kind, here, lit, under, look, twice }: { k: Card; kind: Kind; here: boolean; lit: boolean; under: string; look: (k: Card) => void; twice: (k: Card) => void }) {
  return (
    <div className="k">
      <button type="button" className={lit ? 'used' : undefined} aria-current={here} aria-label={`${plain(k.name)}. ${under}`} onClick={() => look(k)} onDoubleClick={() => twice(k)}>{k.preview ? <Img src={cardUrl(kind, k.name)} /> : <Mark name={plain(k.name)} />}<span className="nm"><b className="two-lines" title={plain(k.name)}>{plain(k.name)}</b><small className={`cut ${lit ? 'lit' : ''}`}>{under}</small></span></button>
    </div>
  );
});
export const Side = ({ icon, text, n, on, go }: { icon: string; text: string; n?: number; on: boolean; go: () => void }) => <button type="button" aria-current={on} onClick={go}><I n={icon} f={on && 'fill'} /><span className="cut" title={text.length > 18 ? text : undefined}>{text}</span>{n === undefined ? null : <small>{n.toLocaleString('en')}</small>}</button>;

/** A double click does the usual thing with it. */
function use(kind: Kind, k: Card, tab: 'txt2img' | 'img2img', prompt: string) {
  if (kind === 'checkpoints') return void useModel(k.title ?? k.name, k.name).catch(tellProblem);
  const [name, to] = kind === 'loras' ? ['prompt', setLora(prompt, k.name, k.weight || 0.8, k.words)] : ['negative_prompt', join(String(make.get()[tab].core.negative_prompt ?? ''), k.name)], old = make.get()[tab].core[name!] ?? '';
  setCore(tab, { [name!]: to! });
  tell(`${plain(k.name)} is in your ${kind === 'loras' ? 'prompt' : 'negative prompt'}`, 'Undo', () => setCore(tab, { [name!]: old }));
}
function One({ kind, k }: { kind: Kind; k: Card }) {
  const tab = make.useValue((m) => (m.page === 'image' ? 'img2img' : 'txt2img')), { value, set } = useCore(tab, 'prompt'), negative = useCore(tab, 'negative_prompt'), now = link.useValue((l) => l.status?.checkpoint), on = link.useValue(forgeOn), [busy, setBusy] = useState(false);
  const prompt = String(value ?? ''), here = kind === 'loras' ? lorasIn(prompt).find((l) => l.name.toLowerCase() === k.name.toLowerCase()) : undefined, words = (k.words ?? '').split(',').map((w) => w.trim()).filter(Boolean), has = prompt.split(',').map((w) => w.trim().toLowerCase()), inUse = kind === 'checkpoints' && !!now && plain(now) === plain(k.name);
  const facts: [string, string | null | undefined][] = [['Made for', k.base], ['Usual weight', k.weight ? num(k.weight) : null], ['Goes in the negative', k.negative], ['Your notes', k.notes], ['About', k.about], ['Folder', k.folder], ['Size', k.size ? size(k.size) : null], ['Added', k.added ? dayName(k.added) : null]];
  return (
    <aside className="det">
      <div className="scroll">
        <div className="pv" style={{ height: 'min(36vh,290px)', color: 'var(--rule)' }}>{k.preview ? <img src={cardUrl(kind, k.name, 960)} alt="" /> : <Mark name={plain(k.name)} />}</div>
        <div className="row" style={{ margin: '14px 0 2px', gap: 4 }}><h3 className="grow sel" style={{ overflowWrap: 'anywhere' }}>{plain(k.name)}</h3><IB icon="folder-open" label="Show in folder" onClick={() => show({ what: kind, name: k.name })} /></div>
        {here ? <Numbered first label="Weight" value={here.weight} min={Math.min(0, here.weight)} max={Math.max(2, here.weight)} step={0.05} set={(w) => set(setLora(prompt, k.name, w))} /> : null}
        {words.length ? <Block first={!here} label="Trigger words"><Chips many label="Trigger words" items={words.map((w): Choice => [w, w])} on={(w) => has.includes(String(w).toLowerCase())} set={(w) => set(has.includes(String(w).toLowerCase()) ? prompt.split(',').map((x) => x.trim()).filter((x) => x.toLowerCase() !== String(w).toLowerCase()).join(', ') : join(prompt, String(w)))} /></Block> : null}
        <div className="kv sel">{facts.flatMap(([a, b]) => (b ? [<span key={a}>{a}</span>, <span key={`${a}v`}>{b}</span>] : []))}</div>
      </div>
      <div className="ft">
        {kind === 'loras' ? here ? <B q onClick={() => { set(dropLora(prompt, k.name, k.words)); tell(`${plain(k.name)} is out of your prompt`, 'Undo', () => setCore(tab, { prompt })); }}>Take out of the prompt</B> : <B l icon="plus" onClick={() => set(setLora(prompt, k.name, k.weight || 0.8, k.words))}>Add to the prompt</B>
          : kind === 'embeddings' ? <><B q onClick={() => { set(join(prompt, k.name)); tell('Added to your prompt'); }}>To the prompt</B><B q onClick={() => { negative.set(join(String(negative.value ?? ''), k.name)); tell('Added to your negative prompt'); }}>To the negative</B></>
            : <B l busy={busy} disabled={inUse || !on} onClick={() => { setBusy(true); void useModel(k.title ?? k.name, k.name).catch(tellProblem).finally(() => setBusy(false)); }}>{inUse ? 'In use' : 'Use this checkpoint'}</B>}
      </div>
    </aside>
  );
}
