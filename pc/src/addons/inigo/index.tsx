import { useEffect, useState } from 'react';

import { KEEP, SCRIPT, USE, keep, reuse, scenes, sending, setScene, takeOver, usePrompter, write } from '@/addons/inigo/state';
import type { Prompter } from '@/addons/inigo/state';
import { LOCKS, NSFW, hasCompany, list, pretty } from '@/addons/inigo/words';
import { readInfo } from '@/lib/infotext';
import { jobs } from '@/lib/jobs';
import { added, coreValue } from '@/lib/make';
import { ask, forgeOn, link } from '@/lib/pc';
import { pieces } from '@/lib/prompt';
import type { Choice, Tab, Value } from '@/lib/types';
import { ago, num, plain } from '@/lib/words';

import { copyText } from '~/acts';
import { Panel } from '~/make/panels';
import { open } from '~/state';
import { Control } from '~/ui/fields';
import { B, Chips, IB, Line, Miss, Sw, Wait } from '~/ui/parts';
import { Pick } from '~/ui/pick';
import { confirm, say, tell, tellProblem } from '~/ui/say';

import type { Addon } from '../types';

const bare = (l: string) => l.replace(/^NSFW (.)/, (_, x: string) => x.toUpperCase());
function One({ p, label, locks, cell }: { p: Prompter; label: string; locks?: boolean; cell?: boolean }) {
  const f = p.fields[label];
  if (!f || f.hidden) return null;
  const v = p.value(label), lit = !!locks && v !== f.value;
  const pick = f.multi
    ? <Pick cell={cell} many label={bare(label)} remember={`inigo:${label}`} custom={f.custom} choices={list(f)} value={Array.isArray(v) ? (v as (string | number)[]) : []} shown={pretty(v)} lit={lit} icon={lit ? 'lock' : undefined} set={(x) => p.set({ [label]: x })} />
    : <Pick cell={cell} label={bare(label)} remember={`inigo:${label}`} custom={f.custom} choices={list(f)} value={v as Choice[1]} shown={pretty(v)} lit={lit} icon={lit ? 'lock' : undefined} set={(x) => p.set({ [label]: x })} />;
  return cell ? pick : <div><label className="lab">{bare(label)}</label>{pick}</div>;
}
function Pair({ p, labels, locks, first }: { p: Prompter; labels: string[]; locks?: boolean; first?: boolean }) {
  return labels.some((l) => p.fields[l] && !p.fields[l].hidden) ? <div className={`fd tw ${labels.length > 1 ? '' : 'one'} ${first ? 'z' : ''}`}>{labels.map((l) => <One key={l} p={p} label={l} locks={locks} />)}</div> : null;
}
/** New pose and Write scene. Neither starts a picture. */
function Write({ tab }: { tab: Tab }) {
  const on = link.useValue(forgeOn), [busy, setBusy] = useState('');
  const go = (pose: boolean) => { setBusy(pose ? 'pose' : 'scene'); void write(tab, pose).catch(tellProblem).finally(() => setBusy('')); };
  return <div className="q2"><B q busy={busy === 'pose'} disabled={!on || !!busy} onClick={() => go(true)}>New pose</B><B q busy={busy === 'scene'} disabled={!on || !!busy} onClick={() => go(false)}>Write scene</B></div>;
}

/** The scene, under your own words. The lock keeps it for the next pictures. */
function InPrompt({ tab }: { tab: Tab }) {
  const p = usePrompter(tab), scene = scenes.useValue((s) => s[tab]), goes = p?.on && p.kept && scene ? scene.text : '';
  useEffect(() => added.set(tab === 'txt2img' ? { txt2img: goes } : { img2img: goes }), [tab, goes]);
  if (!p?.on || !scene) return null;
  return (
    <div className="scn" style={{ opacity: p.kept ? 1 : 0.78 }}>
      <p className="scroll sel">{pieces(scene.text).map((x) => (x.lora ? <span key={x.at} className="lora">{`${plain(x.lora.name)} ${num(x.lora.weight)}`}</span> : x.text.replace(/_/g, ' ')))}</p>
      <IB icon={p.kept ? 'lock' : 'lock-open'} fill={p.kept} lit={p.kept} label={p.kept ? 'Let this scene go' : 'Keep this scene'} onClick={() => { keep(tab, !p.kept); tell(p.kept ? 'Every picture gets a new scene again' : 'This scene stays until you let it go'); }} />
    </div>
  );
}
/** Who and where, right under the prompt. */
function Under({ tab }: { tab: Tab }) {
  const p = usePrompter(tab), last = jobs.useValue((j) => j.list.find((x) => x.kind === tab && x.state === 'done' && x.images.some((i) => i.info)) ?? null);
  const info = last?.images.find((i) => i.info)?.info, id = last?.id, skip = !p?.on || p.kept;
  // Forge wrote the last picture its own scene. It shows here, so one you like can be kept.
  useEffect(() => {
    if (!info || !id || skip || scenes.get().from[tab] === id) return;
    scenes.set((s) => ({ from: { ...s.from, [tab]: id } }));
    const { prompt, negative } = readInfo(info), words = String(coreValue(tab, 'prompt') ?? '').trim().replace(/,\s*$/, '');
    if (prompt.startsWith(words) && prompt.length > words.length + 3) setScene(tab, { text: prompt.slice(words.length).replace(/^[\s,]+/, ''), negative });
  }, [info, id, skip, tab]);
  if (!p?.on) return null;
  return <div style={{ flex: 'none' }}><div className="v x3" style={{ marginTop: 8 }}>{['Character', 'Place', p.value('Costume role') === '(none)' ? 'Clothes' : 'Costume role'].map((l) => <One key={l} p={p} label={l} cell />)}</div><Write tab={tab} /></div>;
}
function useLine(tab: Tab) {
  const p = usePrompter(tab);
  return p && { on: p.on, text: p.on ? (pretty(p.value('Character')) === 'Random' && pretty(p.value('Place')) === 'Random' ? 'Random character and place' : `${pretty(p.value('Character'))}, ${pretty(p.value('Place')).toLowerCase()}`) : 'Off, your prompt is used as it is', set: (v: boolean) => p.set({ [USE]: v }) };
}

const RULES = ['Story scenes', 'Story genre', 'Place details', 'Polish the shot', 'Body proportions', "Character's own clothes", 'NSFW tone', 'Model'], BOX = ['Keep my prompt, add the scene', 'Write the negative box', 'Parts to write', 'Always include', 'Always exclude'], ALL = [...LOCKS, ...NSFW].flat();
const go = (page: string) => () => open(SCRIPT, page);
function Screen({ tab, page }: { tab: Tab; page?: string }) {
  const p = usePrompter(tab), scene = scenes.useValue((s) => s[tab]);
  if (!p) return <Panel title="Inigo Prompt"><Wait /></Panel>;
  const locked = ALL.filter((l) => p.fields[l] && !p.fields[l].hidden && p.value(l) !== p.fields[l].value);
  if (page === 'Recent scenes') return <Recent tab={tab} />;
  if (page === 'Lock a detail') return <Panel title={page} right={locked.length ? <B onClick={() => confirm({ title: 'Unlock everything?', text: 'Every detail is picked at random again.', yes: 'Unlock all', onYes: () => p.set(Object.fromEntries(ALL.flatMap((l) => (p.fields[l] ? [[l, p.fields[l].value]] : [])))) })}>Unlock all</B> : null}>{[...LOCKS, ...NSFW].map((row, n) => <Pair key={row[0]} p={p} labels={row} locks first={!n} />)}</Panel>;
  if (page) return <Panel title={page}>{(page === 'Scene rules' ? RULES : BOX).filter((l) => p.fields[l] && (l !== 'NSFW tone' || p.value('Mode') === 'nsfw')).map((l, n) => { const f = p.fields[l]!; return <Control key={l} first={!n} field={{ ...f, hidden: false, label: bare(l), choices: f.choices && list(f).map(([name, v]): Choice => [l === 'Model' ? pretty(v) : name, v]) }} value={p.value(l)} set={(v: Value) => p.set({ [l]: v })} remember={f.type === 'dropdown' && (f.choices?.length ?? 0) > 12 ? `inigo:${l}` : undefined} />; })}</Panel>;
  const rules = [p.value('Story scenes') ? 'Story scenes' : null, p.value('Place details') ? 'place details' : null, p.value('Polish the shot') ? 'polish' : null].filter(Boolean).join(', '), box = [p.value('Keep my prompt, add the scene') ? 'Keeps your prompt' : 'Replaces your prompt', p.value('Write the negative box') ? 'writes the negative' : null].filter(Boolean).join(', ');
  return (
    <Panel title="Inigo Prompt" right={<Sw on={p.on} label="Inigo Prompt" set={(v) => p.set({ [USE]: v })} />}>
      <div className="tw" style={{ margin: '8px 0 12px' }}>{['Subject', 'Mode'].map((l) => <div key={l}><label className="lab">{l}</label><Chips label={l} items={(p.fields[l]?.choices ?? []).map(([, v]): Choice => [pretty(v), v])} on={(v) => p.value(l) === v} set={(v) => p.set({ [l]: v })} /></div>)}</div>
      <Pair p={p} labels={['Character', 'Place']} /><Pair p={p} labels={['Second character', 'Also in the scene']} />{hasCompany(p.value) ? <Pair p={p} labels={['Together']} /> : null}<Pair p={p} labels={['Clothes', 'Costume role']} />
      {p.on ? null : <div className="fd"><Write tab={tab} /></div>}
      <Line title="Keep this scene" sub={!scene ? 'Write a scene first, then it can be kept' : p.kept ? 'Pictures use the scene already written' : 'Off, every picture gets a new scene'} on={p.kept && !!scene} set={(v) => (v && !scene ? tell('Write a scene first.') : p.set({ [KEEP]: v }))} />
      <Line title="Lock a detail" sub={locked.length ? `${locked.length} locked, the rest is random` : 'Nothing locked, all of it is random'} go={go('Lock a detail')} />
      <Line title="Scene rules" sub={rules ? rules.replace(/^./, (x) => x.toUpperCase()) : 'All off'} go={go('Scene rules')} /><Line title="Your prompt box" sub={box} go={go('Your prompt box')} /><Line title="Recent scenes" sub="The last twenty" go={go('Recent scenes')} />
      {scene ? <Line title="Put the scene in your prompt" sub="To change its words by hand" go={() => { const undo = takeOver(tab); tell('The scene is in your prompt, and Inigo Prompt is off', 'Undo', undo); }} /> : null}
    </Panel>
  );
}
type Old = { ts: number; character: string; prompt: string; negative: string };
function Recent({ tab }: { tab: Tab }) {
  const [got, setGot] = useState<Old[] | null>(null), [problem, setProblem] = useState(''), [n, setN] = useState(0);
  useEffect(() => { let live = true; ask<{ scenes: Old[] }>('/fh/addon/inigo/scenes').then((r) => live && (setGot(r.scenes), setProblem(''))).catch((e) => live && setProblem(say(e))); return () => void (live = false); }, [n]);
  return (
    <Panel title="Recent scenes">
      {problem ? <Miss title="The scenes didn’t load" text={problem}><B q onClick={() => setN(n + 1)}>Try again</B></Miss> : !got ? <Wait /> : !got.length ? <Miss title="No scenes yet" text="Every scene it writes is listed here, from this PC or your phone." /> : got.map((s, k) => (
        <div key={`${s.ts}-${k}`} className={`fd ${k ? '' : 'z'}`}>
          <div className="row"><b className="grow cut">{!s.character || s.character === '(random)' ? 'Random character' : pretty(s.character, true)}</b><small>{ago(s.ts > 1e11 ? s.ts / 1000 : s.ts)}</small></div>
          <p className="mute sel" style={{ margin: '4px 0 2px', display: '-webkit-box', WebkitBoxOrient: 'vertical', WebkitLineClamp: 4, overflow: 'hidden' }}>{s.prompt.replace(/_/g, ' ')}</p>
          <div style={{ marginLeft: -14 }}><B icon="arrow-counter-clockwise" onClick={() => { reuse(tab, s); tell('This scene stays until you let it go'); }}>Use again</B><B icon="copy" onClick={() => copyText(s.prompt, 'Scene copied')}>Copy</B></div>
        </div>
      ))}
    </Panel>
  );
}
export const inigo: Addon = { script: SCRIPT, title: 'Inigo Prompt', InPrompt, Under, useLine, Panel: Screen, sending, shared: scenes };
