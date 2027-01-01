import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';

import { jobs } from '@/lib/jobs';
import { make, schemas, useCore } from '@/lib/make';
import type { Choice, Tab } from '@/lib/types';
import { num, plain } from '@/lib/words';

import { open, ui } from '~/state';
import { DropDown } from '~/ui/fields';
import { Img, cardUrl } from '~/ui/files';
import { Mark, sparks } from '~/ui/glow';
import { I, Sw } from '~/ui/parts';
import { Pop } from '~/ui/pick';

import { Extensions, useModelName } from './panels';
import { useHeat } from './stage';
import { Guidance, One, Seed, Size } from './values';

/** Every setting, on one plate under the picture. What sets a value opens right above it. */
export function Bench({ tab }: { tab: Tab }) {
  return (
    <section className="bench" aria-label="Settings">
      <Edge />
      <div className="r1"><ModelPlate /><Cells tab={tab} /></div>
      <div className="r2"><Extensions tab={tab} as={Plate} /></div>
    </section>
  );
}

/** The bench's edge heats from straw to blue as the picture forms. */
export function Edge() {
  const live = jobs.useValue((j) => j.list.find((x) => x.state === 'working') ?? null), { at } = useHeat(live), was = useRef(false), me = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (was.current && !live) { const r = me.current!.getBoundingClientRect(); if (r.width && !document.hidden) sparks(r.right - 40, r.top, 16); }
    was.current = !!live;
  }, [live]);
  return <div ref={me} className={`edge ${live ? 'on' : ''} ${at ? '' : 'none'}`} role="progressbar" aria-label="The picture being made" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(at)} style={{ '--p': `${at}%` } as React.CSSProperties}><span className="air"><i /></span><span className="hot"><i /></span><b /></div>;
}

function ModelPlate() {
  const m = useModelName(), name = plain(m.name), at = ui.useValue((u) => u.panel[0]?.name === 'model');
  return <button type="button" className="mod" aria-expanded={at} aria-label={`Model: ${name || 'none chosen'}. Change it`} title={name} onClick={() => (at ? ui.set({ panel: [] }) : open('model'))}><span className="pic">{m.pic ? <Img src={cardUrl('checkpoints', m.pic, 160)} /> : name ? <Mark name={name} /> : <I n="cube" />}</span><span><b className="cut">{name || 'Choose a model'}</b><small className="cut">{m.text}</small></span></button>;
}

const useText = (tab: Tab, name: string) => num(useCore(tab, name).value ?? 0);
function Cells({ tab }: { tab: Tab }) {
  const width = useText(tab, 'width'), height = useText(tab, 'height'), steps = useText(tab, 'steps'), cfg = useText(tab, 'cfg_scale'), seed = useText(tab, 'seed'), much = useText('img2img', 'denoising_strength');
  const by = Number(make.useValue((m) => m.img2img.core.scale_by ?? 0)), lists = schemas.useValue((x) => x[tab]?.lists), a = useCore(tab, 'sampler_name'), b = useCore(tab, 'scheduler');
  const of = (names?: string[]) => ({ choices: (names ?? []).map((n): Choice => [n, n]) });
  return (
    <div className={`cells ${tab === 'img2img' ? 'x7' : ''}`}>
      {tab === 'img2img' ? <Cell name="Denoising" value={much}><One tab={tab} name="denoising_strength" /></Cell> : null}
      <Cell name="Size" value={tab === 'img2img' && by ? `${num(by)} times` : `${width} × ${height}`}><Size tab={tab} /></Cell>
      <Cell name="Steps" value={steps}><One tab={tab} name="steps" /></Cell>
      <Cell name="CFG" value={cfg}><Guidance tab={tab} /></Cell>
      <Cell name="Seed" value={Number(seed) < 0 ? 'Random' : seed}><Seed tab={tab} /></Cell>
      <DropDown cell label="Sampler" field={of(lists?.samplers)} value={a.value} set={a.set} remember="sampler" />
      <DropDown cell label="Schedule" field={of(lists?.schedulers)} value={b.value} set={b.set} />
    </div>
  );
}
function Cell({ name, value, children }: { name: string; value: string; children: ReactNode }) {
  const [from, setFrom] = useState<DOMRect | null>(null), me = useRef<HTMLButtonElement>(null), close = useRef(() => setFrom(null)).current;
  return (
    <>
      <button type="button" ref={me} aria-haspopup="dialog" aria-expanded={!!from} aria-label={`${name}: ${value}`} onClick={() => setFrom(from ? null : me.current!.getBoundingClientRect())}><small>{name}</small><b title={value}>{value}</b></button>
      {from ? <Pop from={from} width={372} tall={470} label={name} onClose={() => { close(); me.current?.focus({ preventScroll: true }); }}><div className="set1 scroll"><p>{name}<b>{value}</b></p>{children}</div></Pop> : null}
    </>
  );
}

/** One extension: press it to set it up, or press its lamp to turn it on and off. */
function Plate({ title, sub, on, set, go, icon }: { title: ReactNode; sub?: ReactNode; on?: boolean; set?: (v: boolean) => void; go?: () => void; icon?: string }) {
  const says = typeof sub === 'string' ? sub : undefined;
  return (
    <div className={`plate ${on ? 'on' : ''}`}>
      {set ? <Sw on={!!on} set={set} label={typeof title === 'string' ? title : 'Switch'} /> : null}
      <button type="button" title={says} onClick={go}>{icon ? <I n={icon} /> : null}<b>{title}</b>{on && says ? <small className="cut">{says}</small> : null}</button>
    </div>
  );
}
