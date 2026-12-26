import * as Clipboard from 'expo-clipboard';
import { Image } from 'expo-image';
import { useState } from 'react';
import { View, useWindowDimensions } from 'react-native';

import { getPicture } from '@/lib/getPicture';
import { goMake } from '@/lib/goMake';
import { applyInfo, setPictures, undoable } from '@/lib/make';
import { ask } from '@/lib/pc';
import type { Source } from '@/lib/types';
import { sourceOf } from '@/ui/canvas';
import { Button, Page, Scroll, T, Top, Wait } from '@/ui/parts';
import { tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

/** The desktop's PNG Info: what made this picture? */
export default function Read() {
  const c = useC();
  const { width, height } = useWindowDimensions();
  const [p, setP] = useState<Source | null>(null);
  const [info, setInfo] = useState<string | null>(null);
  const choose = () =>
    getPicture({
      onPick: ([s]) => {
        if (!s) return;
        setP(s);
        setInfo(null);
        ask<{ info: string | null }>('/fh/info', { json: s.ref, timeout: 60000 }).then((r) => setInfo(r.info ?? '')).catch((e) => { setInfo(''); tellProblem(e); });
      },
    });
  const use = (tab: 'txt2img' | 'img2img') => {
    const back = undoable(tab);
    applyInfo(info!, tab);
    if (tab === 'img2img') setPictures([p!]);
    goMake(tab === 'txt2img' ? 'text' : 'image');
    tell('Its settings are on Make', 'Undo', back);
  };
  return (
    <Page>
      <Top title="Read a picture’s settings" />
      <Scroll>
        {p ? <Image source={sourceOf(p)} style={{ width, height: Math.min((width * p.height) / p.width, height * 0.42) }} contentFit="contain" /> : null}
        <View style={{ padding: GUTTER, gap: 14 }}>
          {p ? null : <T v="body" color={c.mute}>Forge writes the prompt and every setting into its pictures. Many apps strip them out when they send a picture on, so use the original file.</T>}
          <Button quiet={!!p} icon="image" label={p ? 'Choose another' : 'Choose a picture'} onPress={choose} />
          {p && info === null ? <Wait /> : null}
          {info ? (
            <>
              <View style={{ flexDirection: 'row', gap: 12 }}>
                <Button label="Use on Text" onPress={() => use('txt2img')} style={{ flex: 1 }} />
                <Button label="Use on Image" onPress={() => use('img2img')} style={{ flex: 1 }} />
              </View>
              <T v="body" selectable style={{ marginTop: 6 }}>{info}</T>
              <Button quiet icon="copy" label="Copy it all" onPress={() => void Clipboard.setStringAsync(info).then(() => tell('Settings copied'))} />
            </>
          ) : p && info === '' ? <T v="body" color={c.mute}>There are no settings saved in that picture.</T> : null}
        </View>
      </Scroll>
    </Page>
  );
}
