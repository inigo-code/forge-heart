import { View } from 'react-native';

import { coreValue, make, schemas, setCore, useCore } from '@/lib/make';
import type { Tab, Value } from '@/lib/types';
import { Control } from '@/ui/fields';
import { Head, Page, Scroll, Seg, Switch, Top } from '@/ui/parts';

function One({ tab, name, label, first, info }: { tab: Tab; name: string; label?: string; first?: boolean; info?: string }) {
  const { field, value, set } = useCore(tab, name);
  if (!field) return null;
  return <Control field={{ ...field, hidden: false, label: label ?? field.label, info: info ?? field.info }} value={value} onChange={(v: Value) => set(v)} first={first} remember={name} />;
}
const On = ({ tab, name, label }: { tab: Tab; name: string; label: string }) => {
  const { value, set } = useCore(tab, name);
  return <View style={{ paddingHorizontal: 12 }}><Switch on={!!value} onChange={set} label={label} /></View>;
};

/** Hires. fix: a second pass, larger. */
export function Hires() {
  const distilled = make.useValue((m) => m.shape.txt2img.hr_distilled_cfg?.hidden === false || m.shape.txt2img.distilled_cfg_scale?.hidden === false);
  const toSize = make.useValue((m) => Number(coreValue('txt2img', 'hr_resize_x', m)) > 0 || Number(coreValue('txt2img', 'hr_resize_y', m)) > 0);
  const has = schemas.useValue((s) => !!s.txt2img?.core.enable_hr);
  if (!has) return <Page><Top title="Hires. fix" /></Page>;
  return (
    <Page>
      <Top title="Hires. fix" right={<On tab="txt2img" name="enable_hr" label="Hires. fix" />} />
      <Scroll>
        <Seg style={{ marginTop: 4, marginBottom: 6 }} items={[{ value: 'by', label: 'By times' }, { value: 'to', label: 'To a size' }]} value={toSize ? 'to' : 'by'}
          onChange={(v) => setCore('txt2img', v === 'by' ? { hr_resize_x: 0, hr_resize_y: 0 } : { hr_resize_x: Number(coreValue('txt2img', 'width')) * 2, hr_resize_y: Number(coreValue('txt2img', 'height')) * 2 })} />
        {toSize ? <><One first tab="txt2img" name="hr_resize_x" label="Width" info="0 follows the height" /><One tab="txt2img" name="hr_resize_y" label="Height" info="0 follows the width" /></> : <One first tab="txt2img" name="hr_scale" label="Times" />}
        <One tab="txt2img" name="hr_upscaler" />
        <One tab="txt2img" name="hr_second_pass_steps" label="Steps" info="0 uses as many as the first pass" />
        <One tab="txt2img" name="denoising_strength" label="Denoising strength" />
        <One tab="txt2img" name="hr_cfg" label="CFG" />
        {distilled ? <One tab="txt2img" name="hr_distilled_cfg" label="Distilled CFG" /> : null}
        <Head>For the second pass only</Head>
        <One first tab="txt2img" name="hr_checkpoint_name" label="Checkpoint" />
        <One tab="txt2img" name="hr_additional_modules" label="VAE and text encoder" />
        <One tab="txt2img" name="hr_sampler_name" label="Sampler" />
        <One tab="txt2img" name="hr_scheduler" label="Schedule" />
        <One tab="txt2img" name="hr_prompt" label="Prompt" info="Left empty, it uses the main one" />
        <One tab="txt2img" name="hr_negative_prompt" label="Negative prompt" info="Left empty, it uses the main one" />
      </Scroll>
    </Page>
  );
}

/** Refiner: another checkpoint takes over partway. */
export function Refiner({ tab }: { tab: Tab }) {
  return (
    <Page>
      <Top title="Refiner" right={<On tab={tab} name="refiner_on" label="Refiner" />} />
      <Scroll>
        <One first tab={tab} name="refiner_checkpoint" label="Checkpoint" />
        <One tab={tab} name="refiner_switch_at" label="Takes over at" info="0.8 leaves it the last fifth of the steps" />
        <One tab={tab} name="refiner_cfg" label="CFG" info="Below 1, the main one is used" />
      </Scroll>
    </Page>
  );
}
