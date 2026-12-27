import { openURL } from 'expo-linking';
import { router } from 'expo-router';
import { View } from 'react-native';

import { away, link, pc, unpair } from '@/lib/pc';
import { prove } from '@/lib/lock';
import { prefs } from '@/lib/prefs';
import type { Prefs } from '@/lib/prefs';
import { startTelling } from '@/lib/telling';
import { Head, Page, Row, Scroll, Seg, SwitchRow, T, Top } from '@/ui/parts';
import { confirm, tell } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

const LOOKS: { value: Prefs['look']; label: string }[] = [{ value: 'system', label: 'Automatic' }, { value: 'light', label: 'Day' }, { value: 'dark', label: 'Night' }];

/** This phone's own choices. Forge's are under Settings. */
export default function ThisApp() {
  const c = useC();
  const p = prefs.useValue((x) => x), at = pc.useValue((x) => x), on = link.useValue((l) => l.state === 'on');
  const far = at.addresses.some((a) => a.kind === 'away');
  const shut = async (lock: boolean) => {
    const who = await prove(lock ? 'Lock Forge Heart' : 'Stop locking Forge Heart');
    if (who === 'none' && lock) return tell('Set a screen lock on this phone first. Forge Heart uses the same one.');
    if (who !== 'no') prefs.set({ lock });
  };
  return (
    <Page>
      <Top title="This app" />
      <Scroll>
        <Seg items={LOOKS} value={p.look} onChange={(look) => prefs.set({ look })} style={{ marginTop: 6, marginBottom: 14 }} />
        <SwitchRow title="Preview while it’s made" sub="Off uses less data when you’re away" on={p.preview} onChange={(preview) => prefs.set({ preview })} />
        <SwitchRow title="Keep the screen on while it’s made" on={p.awake} onChange={(awake) => prefs.set({ awake })} />
        <SwitchRow title="Say when it’s done" sub="A notification, without the picture or the prompt" on={p.tell} onChange={(on) => (on ? void startTelling() : prefs.set({ tell: false }))} />
        <SwitchRow title="Lock this app" sub="Asks for your fingerprint, face or PIN, and hides your pictures in the list of recent apps" on={p.lock} onChange={(on) => void shut(on)} />
        <SwitchRow title="Suggest tags as I type" sub="Tags, LoRAs, embeddings and wildcards" on={p.suggest} onChange={(suggest) => prefs.set({ suggest })} />
        <SwitchRow title="Spaces in tags" sub={p.spaces ? 'blue sky' : 'blue_sky'} on={p.spaces} onChange={(spaces) => prefs.set({ spaces })} />
        <Head>Your PC</Head>
        <Row first title={at.name || 'Your PC'} sub={on ? (away() ? 'Connected over Tailscale' : 'Connected at home') : 'Not answering'} />
        {on && away() ? <View style={{ paddingHorizontal: GUTTER, paddingBottom: 14 }}><T v="text" color={c.mute}>At home, the phone goes straight to your PC by itself, with Tailscale on or off. If this still says Tailscale on your own Wi-Fi, open Phones in Forge Heart on the PC and choose Ask again. If that doesn’t help, your router may be keeping devices apart. Look there for AP isolation or guest network.</T></View> : null}
        {far ? null : <>
          <View style={{ paddingHorizontal: GUTTER, paddingBottom: 6 }}><T v="text" color={c.mute}>To reach it away from home, install Tailscale from the Phones page of Forge Heart on your PC. Then get it on this phone and sign in to the same account. This app finds your PC by itself after that.</T></View>
          <Row title="Get Tailscale for this phone" onPress={() => void openURL('https://play.google.com/store/apps/details?id=com.tailscale.ipn').catch(() => {})} />
        </>}
        <Row title="Unpair this phone" danger onPress={() => confirm({ title: 'Unpair this phone?', text: 'Your prompt and settings stay here. You’ll need the square on your PC to pair again.', yes: 'Unpair', danger: true, onYes: () => { router.dismissTo('/'); void unpair(); } })} />
      </Scroll>
    </Page>
  );
}
