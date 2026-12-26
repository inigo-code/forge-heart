import { useState } from 'react';
import { View } from 'react-native';

import { go } from '@/lib/go';
import { make, schemas, setAd, setDraft, setUnit, unitValue } from '@/lib/make';
import type { Field, Tab } from '@/lib/types';
import { Control } from '@/ui/fields';
import { Page, Row, Scroll, Seg, Switch, SwitchRow, Top } from '@/ui/parts';

import { inShort } from './generic';

const NTH = ['1st', '2nd', '3rd', '4th'];
const NAMES: Record<string, string> = { ad_model: 'Detector', ad_prompt: 'Prompt', ad_denoising_strength: 'Inpaint denoising strength', ad_mask_merge_invert: 'Masks merge mode' };
/** The ones used most, on the first page. */
const FRONT = ['ad_model', 'ad_model_classes', 'ad_prompt', 'ad_negative_prompt', 'ad_confidence', 'ad_denoising_strength', 'ad_mask_merge_invert'];
let last = 0;

export function ADetailer({ tab, page }: { tab: Tab; page?: string }) {
  const d = make.useValue((m) => m[tab]), schema = schemas.useValue((s) => s[tab]);
  const [n, setN] = useState(last);
  const pick = (k: number) => { last = k; setN(k); };
  if (!schema) return <Page><Top title="ADetailer" /></Page>;
  const unit = d.ad.units[n]!;
  const val = (key: string) => unitValue(schema, unit, n, key);
  const all = schema.adetailer.filter((f) => f.key && !/^ad_main|^ad_skip|^ad_tab_enable$/.test(f.key));
  // "Use a different sampler" shows the sampler: what is hidden waits for the switch before it.
  const shown = (f: Field) => {
    if (!f.hidden) return true;
    if (f.key === 'ad_model_classes') return /world/i.test(String(val('ad_model')));
    const at = all.indexOf(f), lead = all.slice(0, at).findLast((x) => x.key!.startsWith('ad_use_'));
    return !f.key!.startsWith('ad_use_') && !!lead && !lead.hidden && !!val(lead.key!);
  };
  const draw = (list: Field[]) => list.filter(shown).map((f, k) => (
    <Control key={f.key} first={!k} field={{ ...f, label: NAMES[f.key!] ?? f.label, placeholder: /prompt/.test(f.key!) ? 'Same as the main prompt' : f.placeholder }} value={val(f.key!)} onChange={(v) => setUnit(tab, n, { [f.key!]: v })} remember={f.key} />
  ));
  const groups = [...new Set(all.map((f) => f.group?.[0]).filter((g): g is string => !!g))];
  const inGroup = (g: string) => all.filter((f) => f.group?.[0] === g && !FRONT.includes(f.key!));
  if (page) return <Page><Top title={page} /><Scroll>{draw(inGroup(page))}</Scroll></Page>;
  return (
    <Page>
      <Top title="ADetailer" right={<View style={{ paddingHorizontal: 12 }}><Switch on={d.ad.on} onChange={(v) => setAd(tab, v)} label="ADetailer" /></View>} />
      <Seg style={{ marginBottom: 6 }} items={NTH.map((label, value) => ({ label, value }))} value={n} onChange={pick} />
      <Scroll key={n}>
        <SwitchRow first title={`Use the ${NTH[n]} detector`} on={!!val('ad_tab_enable')} onChange={(v) => setUnit(tab, n, { ad_tab_enable: v })} />
        <View style={{ height: 0 }} />
        {all.filter((f) => FRONT.includes(f.key!)).sort((a, b) => FRONT.indexOf(a.key!) - FRONT.indexOf(b.key!)).filter(shown).map((f) => (
          <Control key={f.key} field={{ ...f, label: NAMES[f.key!] ?? f.label, placeholder: /prompt/.test(f.key!) ? 'Same as the main prompt' : f.placeholder }} value={val(f.key!)} onChange={(v) => setUnit(tab, n, { [f.key!]: v })} remember={f.key} />
        ))}
        {groups.map((g) => {
          const list = inGroup(g).filter(shown);
          return <Row key={g} title={g.replace(/ (\w)/g, (_, x: string) => ` ${x.toLowerCase()}`)} sub={inShort(list, list.map((f) => val(f.key!)))} onPress={() => go({ pathname: '/ext/[name]', params: { name: 'adetailer', tab, page: g } })} />;
        })}
        {tab === 'img2img' ? <SwitchRow title="Only ADetailer" sub="Skips redrawing the picture itself" on={d.ad.skip} onChange={(skip) => setDraft(tab, (x) => ({ ad: { ...x.ad, skip } }))} /> : null}
      </Scroll>
    </Page>
  );
}
