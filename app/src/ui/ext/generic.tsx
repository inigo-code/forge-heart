import { router } from 'expo-router';
import { View } from 'react-native';

import { go } from '@/lib/go';
import { argsOf, fieldsOf, make, resetScript, setArgs, setDraft, switchOf } from '@/lib/make';
import type { Field, Script, Tab, Value } from '@/lib/types';
import { Control, shownAs } from '@/ui/fields';
import { Button, IconButton, Page, Row, Scroll, Switch, T, Top } from '@/ui/parts';
import { confirm, tell } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

import { pickScript } from '../make/rows';

/** What a folded group is set to: its first few values. */
export function inShort(fields: Field[], values: Value[]): string {
  const parts = fields.flatMap((f, k) => (f.hidden ? [] : f.type === 'checkbox' ? (values[k] ? [f.label] : []) : f.type === 'textbox' ? [] : [`${f.label} ${shownAs(f, values[k]!)}`]));
  return parts.slice(0, 3).join(', ') || 'Nothing on';
}

/** Any extension, from Forge's own list of its controls, folded the way the desktop folds them. */
export function Generic({ tab, script: s, page }: { tab: Tab; script: Script; page?: string }) {
  const c = useC();
  const d = make.useValue((m) => m[tab]);
  const args = argsOf(d, s), fields = fieldsOf(d, s), at = switchOf(s);
  const on = at === null || !!args[at];
  const groupOf = (f: Field) => (s.always ? (f.group ?? []).slice(1) : (f.group ?? []).filter((g) => g !== s.title)).join(', ');
  const all = fields.map((f, k) => ({ f, k, g: groupOf(f) })).filter(({ f, k }) => k !== at && !f.hidden && f.type !== 'unknown' && f.type !== 'state');
  const groups = [...new Set(all.map((x) => x.g).filter(Boolean))];
  const here = all.filter((x) => (page ? x.g === page : !x.g));
  const changed = JSON.stringify(args) !== JSON.stringify(s.args.map((a) => a.value));
  const reset = () => confirm({ title: `Put ${s.title} back as it was?`, text: 'Every value here goes back to the one Forge starts with.', yes: 'Put back', onYes: () => { resetScript(tab, s.name); tell(`${s.title} is back as it was`); } });
  return (
    <Page>
      <Top title={page ?? s.title} right={
        <>
          {changed && !page ? <IconButton icon="arrow-counter-clockwise" label="Put back Forge’s own values" onPress={reset} /> : null}
          {at !== null && !page ? <View style={{ paddingHorizontal: 12 }}><Switch on={on} onChange={(v) => setArgs(tab, s, { [at]: v })} label={s.title} /></View> : null}
        </>
      } />
      <Scroll>
        {here.map(({ f, k }, n) => <Control key={k} first={n === 0} field={f} value={args[k]!} onChange={(v) => setArgs(tab, s, { [k]: v })} remember={`${s.name}:${f.label}`} />)}
        {page ? null : groups.map((g, n) => {
          const list = all.filter((x) => x.g === g);
          return <Row key={g} first={!here.length && !n} title={g.split(', ').pop()!} sub={inShort(list.map((x) => x.f), list.map((x) => args[x.k]!))} onPress={() => go({ pathname: '/ext/[name]', params: { name: s.name, tab, page: g } })} />;
        })}
        {!all.length ? <T v="body" color={c.mute} style={{ marginHorizontal: GUTTER, marginTop: 8 }}>There’s nothing to set here. Its switch does it all.</T> : null}
        {!s.always && !page ? (
          <View style={{ margin: GUTTER, gap: 12 }}>
            <Button quiet label="Choose another script" onPress={() => { router.back(); requestAnimationFrame(() => pickScript(tab)); }} />
            <Button quiet label="Don’t use a script" onPress={() => { setDraft(tab, () => ({ script: null })); router.back(); }} />
          </View>
        ) : null}
      </Scroll>
    </Page>
  );
}
