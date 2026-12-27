import Constants from 'expo-constants';
import { useState } from 'react';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { MADE_BY } from '@/lib/about';
import { go } from '@/lib/go';
import { openDesktop } from '@/lib/desktop';
import { schemas } from '@/lib/make';
import { ask, away, check, forgeOn, link } from '@/lib/pc';
import type { Drive } from '@/lib/types';
import { driveName, many, spaceNote, took } from '@/lib/words';
import { Button, Head, Page, Row, Scroll, T } from '@/ui/parts';
import { PowerButton, askToStop } from '@/ui/power';
import { confirm, tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

/** Desktop pages the app has screens of its own for. */
const HERE = /^(txt2img|img2img|extras|pnginfo|settings)$/;
const gb = (b: number) => (b / 1073741824).toFixed(1);

function Gauge({ name, used, total, says }: { name: string; used: number; total: number; says?: string }) {
  const c = useC();
  return (
    <View accessible accessibilityLabel={`${name}: ${says ?? `${gb(used)} of ${gb(total)} gigabytes used`}`} style={{ paddingHorizontal: GUTTER, paddingTop: 18 }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', marginBottom: 8 }}><T v="label">{name}</T><T v="label">{says ?? `${gb(used)} of ${gb(total)} GB`}</T></View>
      <View style={{ height: 12, borderRadius: 4, backgroundColor: c.low, overflow: 'hidden' }}><View style={{ height: 12, width: `${Math.min(100, (used / total) * 100)}%`, backgroundColor: c.rule }} /></View>
    </View>
  );
}

/** The drive the pictures go to: what's left matters here, not what's used. */
function Room({ d }: { d: Drive }) {
  const c = useC(), note = spaceNote(d);
  return (
    <>
      <Gauge name={`Space on ${driveName(d)}`} used={d.total - d.free} total={d.total} says={`${gb(d.free)} GB free`} />
      {note ? <T v="small" color={d.full ? c.bad : c.mute} style={{ paddingHorizontal: GUTTER, paddingTop: 8 }}>{note}</T> : null}
    </>
  );
}

export default function Forge() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const { state, status } = link.useValue((l) => l), on = link.useValue(forgeOn);
  const tabs = schemas.useValue((s) => s.txt2img?.tabs) ?? [];
  const [busy, setBusy] = useState(false);
  const forge = status?.forge, m = status?.memory, drive = state === 'on' ? status?.drive : null;
  // The PC's own clock may differ from the phone's by a little; nobody minds here.
  const [opened] = useState(() => Date.now() / 1000);
  const ran = forge?.since ? Math.max(0, opened - forge.since) : 0;
  const title = state === 'looking' ? 'Finding your PC' : state === 'off' ? 'Your PC isn’t answering' : forge?.state === 'on' ? 'Forge is on' : forge?.state === 'starting' ? 'Forge is starting' : forge?.state === 'stopping' ? 'Forge is stopping' : 'Forge is off';
  const sub = state === 'off' ? 'It may be off or asleep, or this phone may be away without Tailscale.' : state !== 'on' ? '' : `Connected ${away() ? 'over Tailscale' : 'at home'}.${on && ran > 90 ? ` Running for ${ran > 5400 ? `${many(Math.round(ran / 3600), 'hour')}` : took(ran - (ran % 60))}.` : ''}`;
  const free = () => {
    setBusy(true);
    ask('/fh/ask/unload', { json: {}, timeout: 60000 }).then(check).then(() => tell('Memory is free. The next picture loads the model again.')).catch(tellProblem).finally(() => setBusy(false));
  };
  return (
    <Page>
      <Scroll foot={24}>
        <T v="title" accessibilityRole="header" style={{ paddingHorizontal: GUTTER, paddingTop: insets.top + 12, paddingBottom: 10 }}>{title}</T>
        {sub ? <T v="text" color={c.mute} style={{ paddingHorizontal: GUTTER }}>{sub}</T> : null}
        {on ? (
          <>
            {m?.gpu ? <Gauge name="Graphics memory" used={m.gpu.used} total={m.gpu.total} /> : null}
            {m?.ram ? <Gauge name="Memory" used={m.ram.used} total={m.ram.total} /> : null}
            {drive ? <Room d={drive} /> : null}
            <View style={{ flexDirection: 'row', gap: 12, paddingHorizontal: GUTTER, paddingTop: 18, paddingBottom: 20 }}>
              <Button quiet label="Free memory" busy={busy} onPress={() => (status?.working ? confirm({ title: 'Free the memory now?', text: 'A picture is being made. It could fail without its model.', yes: 'Free it', onYes: free }) : free())} style={{ flex: 1, minHeight: 56 }} />
              <Button quiet label="Stop Forge" onPress={askToStop} style={{ flex: 1, minHeight: 56 }} />
            </View>
          </>
        ) : (
          <>
            {drive?.low ? <Room d={drive} /> : null}
            <View style={{ paddingHorizontal: GUTTER, paddingTop: 20, paddingBottom: 20 }}><PowerButton /></View>
          </>
        )}
        {on ? <Row title="Settings" sub="Every one of Forge’s settings, searchable" onPress={() => go('/settings')} /> : null}
        {on ? <Row title="Read a picture’s settings" sub="From this phone or your PC" onPress={() => go('/read')} /> : null}
        <Row title="This app" sub="Look, preview, suggestions, pairing" onPress={() => go('/this-app')} />
        <Row title="About" sub={`Forge Heart ${Constants.expoConfig?.version ?? ''}. ${MADE_BY}`} onPress={() => go('/about')} />
        {on ? (
          <>
            <Head>Pages from the desktop</Head>
            {tabs.filter((t) => !HERE.test(t.id)).map((t, n) => <Row key={t.id} first={!n} title={t.title} onPress={() => openDesktop(t.title)} />)}
            <Row title="The whole page" sub="Everything, as your PC shows it" onPress={() => openDesktop()} />
          </>
        ) : null}
      </Scroll>
    </Page>
  );
}
