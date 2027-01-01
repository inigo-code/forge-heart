import { memo } from 'react';
import { View } from 'react-native';

import { go } from '@/lib/go';
import { ADDONS } from '@/addons/list';
import { choose } from '@/lib/choose';
import { adSummary, argsOf, cnSummary, coreValue, hiresSummary, make, OWN_SCREEN, schemas, setAd, setArgs, setCore, setDraft, startFresh, summary, switchOf, undoable } from '@/lib/make';
import type { Script, Tab } from '@/lib/types';
import { plain } from '@/lib/words';
import { Row, Tile, Tiles } from '@/ui/parts';
import { confirm, tell, tellProblem } from '@/ui/say';

const open = (name: string, tab: Tab) => () => go({ pathname: '/ext/[name]', params: { name, tab } });

/** One extension: its name, what it is set to, and its switch. It's drawn again only when it changes itself. */
const One = memo(function One({ s, tab }: { s: Script; tab: Tab }) {
  const mine = make.useValue((m) => m[tab].scripts[s.name]);
  const d = { scripts: mine ? { [s.name]: mine } : {} }, at = switchOf(s), { text } = summary(d, s);
  return at === null ? <Tile title={s.title} sub={text} onPress={open(s.name, tab)} /> : <Tile title={s.title} sub={text} on={!!argsOf(d, s)[at]} onChange={(v) => setArgs(tab, s, { [at]: v })} onPress={open(s.name, tab)} />;
});

/** Everything that adds to a picture, and what each is set to. Built from Forge's own list, so a new extension is here by itself. */
export function Extensions({ tab }: { tab: Tab }) {
  const schema = schemas.useValue((s) => s[tab]);
  // A line of words each, so typing a prompt or moving a slider draws none of this again.
  const hires = make.useValue((m) => (tab === 'txt2img' ? hiresSummary(m) : '')), hiresOn = make.useValue((m) => !!coreValue(tab, 'enable_hr', m));
  const ad = make.useValue((m) => adSummary(m[tab], schema)), adOn = make.useValue((m) => m[tab].ad.on), cn = make.useValue((m) => cnSummary(m[tab]));
  const refinerOn = make.useValue((m) => !!coreValue(tab, 'refiner_on', m)), refiner = make.useValue((m) => { const r = coreValue(tab, 'refiner_checkpoint', m); return r && r !== 'None' ? `${plain(String(r))}, from ${coreValue(tab, 'refiner_switch_at', m)}` : 'On, with no checkpoint chosen'; });
  const script = make.useValue((m) => m[tab].script), picked = schema?.scripts.find((s) => s.name === script) ?? null;
  const said = make.useValue((m) => (picked ? summary(m[tab], picked).text : ''));
  if (!schema) return null;
  const has = (name: string) => schema.scripts.some((s) => s.name === name);
  return (
    <>
      <Tiles>
      {tab === 'txt2img' ? <Tile title="Hires. fix" sub={hires} on={hiresOn} onChange={(v) => setCore(tab, { enable_hr: v })} onPress={open('hires', tab)} /> : null}
      {has('adetailer') ? <Tile title="ADetailer" sub={ad} on={adOn} onChange={(v) => setAd(tab, v)} onPress={open('adetailer', tab)} /> : null}
      {ADDONS.map((a) => (has(a.script) ? <a.OnMake key={a.script} tab={tab} under="list" /> : null))}
      {has('controlnet') ? <Tile title="ControlNet" sub={cn} onPress={open('controlnet', tab)} /> : null}
      {has('refiner') ? <Tile title="Refiner" sub={refinerOn ? refiner : 'Off'} on={refinerOn} onChange={(v) => setCore(tab, { refiner_on: v })} onPress={open('refiner', tab)} /> : null}
      {schema.scripts.map((s) => (s.always && !OWN_SCREEN.has(s.name) && !ADDONS.some((a) => a.script === s.name) ? <One key={s.name} s={s} tab={tab} /> : null))}
      <Tile title="Script" sub={picked ? `${picked.title}. ${said}` : 'None'} onPress={() => (picked ? open(picked.name, tab)() : pickScript(tab))} />
      </Tiles>
      <View style={{ height: 10 }} />
      <Row first title="Start fresh" sub="Usual settings again, same words" right={null} onPress={() => fresh(tab)} />
    </>
  );
}

function fresh(tab: Tab) {
  confirm({
    title: 'Start fresh?', text: 'Size, steps, extensions and the rest go back to their usual settings, here and on your PC. Your prompts stay.', yes: 'Start fresh',
    onYes: () => { const back = undoable(tab); startFresh(tab).then(() => tell('Everything is back to its usual setting', 'Undo', back)).catch(tellProblem); },
  });
}

export function pickScript(tab: Tab) {
  const list = schemas.get()[tab]?.scripts.filter((s) => !s.always) ?? [];
  choose({
    title: 'Script', choices: [['None', ''], ...list.map((s): [string, string] => [s.title, s.name])], value: make.get()[tab].script ?? '',
    onPick: (v) => {
      setDraft(tab, () => ({ script: v ? String(v) : null }));
      if (v) requestAnimationFrame(open(String(v), tab));
    },
  });
}
