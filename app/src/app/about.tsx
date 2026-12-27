import Constants from 'expo-constants';
import { openURL } from 'expo-linking';
import { Image, View } from 'react-native';

import { HEART_APPS, MADE_BY, THANKS, WHAT } from '@/lib/about';
import { link } from '@/lib/pc';
import { GET, newer } from '@/lib/update';
import { Button, Head, Page, Row, Scroll, T, Top } from '@/ui/parts';
import { tell } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';
import { NEWS } from '@/ui/whatsNew';

const visit = (url: string) => () => void openURL(url).catch(() => tell('No app on this phone opens web pages.'));

/** What this is, who made it, and whose work it stands on. */
export default function About() {
  const c = useC(), pc = link.useValue((l) => (l.state === 'on' ? l.status?.version : undefined)), here = Constants.expoConfig?.version ?? '';
  const latest = link.useValue((l) => l.status?.latest), old = newer(latest, here), pcOld = newer(latest, pc);
  return (
    <Page>
      <Top title="About" />
      <Scroll>
        <View style={{ paddingHorizontal: GUTTER, paddingTop: 10, paddingBottom: 26 }}>
          <Image source={require('../../assets/mark.png')} style={{ width: 88, height: 88 }} accessible={false} />
          <T v="title" accessibilityRole="header" style={{ marginTop: 18 }}>Forge Heart</T>
          <T v="body" color={c.mute} style={{ marginTop: 4 }}>{WHAT}</T>
          <T v="value" color={c.act} style={{ marginTop: 14 }}>{MADE_BY}</T>
        </View>
        <Head>Versions</Head>
        <Row first title="On this phone" sub={old ? `${latest} is out. Your browser downloads it, then open the file to install it over this one` : null} right={<T v="label" color={c.mute}>{here}</T>} />
        {old ? <Button label={`Get ${latest}`} icon="download-simple" onPress={visit(GET.phone)} style={{ marginHorizontal: GUTTER, marginTop: 4, marginBottom: 16 }} /> : null}
        {pc ? <Row title="On your PC" sub={pcOld ? `${latest} is out. Get it on your PC, in About on the Forge page` : pc === here ? null : 'Set up the same version on both, so everything works together'} right={<T v="label" color={c.mute}>{pc}</T>} /> : null}
        <Head>What’s new</Head>
        <View style={{ paddingHorizontal: GUTTER, gap: 8, paddingBottom: 18 }}>{NEWS.lines.map((l) => <T key={l} v="body">{l}</T>)}</View>
        <Head>Made with</Head>
        {THANKS.map((t, n) => <Row key={t.name} first={!n} title={t.name} sub={t.about} onPress={visit(t.url)} />)}
        <Head>From the same maker</Head>
        <Row first title={HEART_APPS.name} sub={HEART_APPS.about} onPress={visit(HEART_APPS.url)} />
      </Scroll>
    </Page>
  );
}
