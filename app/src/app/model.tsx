import { Image } from 'expo-image';
import { memo, useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, FlatList, ScrollView, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { readShelf, useShelf } from '@/lib/library';
import { choosePreset, presets, readPreset } from '@/lib/make';
import { ask, check, forgeOn, link, previewOf } from '@/lib/pc';
import type { Card, Choice } from '@/lib/types';
import { plain, size } from '@/lib/words';
import { Block, DropDown } from '@/ui/fields';
import { Mark } from '@/ui/glow';
import { Chip, Head, Icon, IconButton, Page, Press, T, Top, Wait } from '@/ui/parts';
import { PowerButton } from '@/ui/power';
import { tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

/** The desktop's top row: UI Preset, checkpoint, VAE and text encoder, and low bits. */
export default function Model() {
  const insets = useSafeAreaInsets(), { mute } = useC();
  const on = link.useValue(forgeOn), live = link.useValue((l) => l.status?.checkpoint);
  const p = presets.useValue((s) => s.list), cards = useShelf('checkpoints'), modules = useShelf('modules');
  const [busy, setBusy] = useState<string | null>(null);
  const [chosen, setChosen] = useState<string | null>(null);
  const now = chosen ?? live;
  const act = (what: string, go: () => Promise<unknown>) => {
    if (busy) return;
    setBusy(what);
    go().then(check).catch((e) => { setChosen(null); tellProblem(e); }).finally(() => setBusy(null));
  };
  const option = (json: Record<string, unknown>) => () => ask('/fh/settings', { json, timeout: 120000 }).then(() => readPreset());
  const use = (k: Card) => {
    if (isNow(k, now)) return;
    setChosen(k.title ?? k.name);
    act(k.name, option({ sd_model_checkpoint: k.title ?? k.name }));
  };
  const hand = useRef(use);
  useEffect(() => {
    hand.current = use;
  });
  const press = useCallback((k: Card) => hand.current(k), []);
  if (!on) return <Page><Top title="Model" /><View style={{ margin: GUTTER }}><PowerButton /></View></Page>;
  return (
    <Page>
      <Top title="Model" right={<IconButton icon="arrows-clockwise" label="Look for new models" onPress={() => act('refresh', () => Promise.all([readShelf('checkpoints', true), readShelf('modules', true)]).then(() => tell('Models are up to date')))} />} />
      <FlatList data={cards ?? []} keyExtractor={(k) => k.name} showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled" initialNumToRender={6} windowSize={7} contentContainerStyle={{ paddingBottom: insets.bottom + 28 }}
        ListHeaderComponent={
          <>
            {p ? (
              <>
                <T v="label" style={{ marginHorizontal: GUTTER, marginTop: 6, marginBottom: 9 }}>Preset</T>
                <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: 8, paddingHorizontal: GUTTER, paddingBottom: 14 }}>
                  {p.names.map(([label, v]) => <Chip key={v} label={label} on={(busy?.startsWith('preset:') ? busy.slice(7) : p.now) === v} onPress={() => act(`preset:${v}`, () => choosePreset(String(v)))} />)}
                </ScrollView>
                <Block label="VAE and text encoder">
                  <DropDown label="VAE and text encoder" field={{ multi: true, choices: (modules ?? []).map((m): Choice => [plain(m.name), m.path]) }} value={p.modules.map((m) => modules?.find((x) => x.path === m || x.name === m)?.path ?? m)} onChange={(v) => act('modules', option({ forge_additional_modules: v }))} />
                </Block>
                <Block label="Diffusion in low bits"><DropDown label="Diffusion in low bits" field={{ choices: p.dtypes.map((d): Choice => [d, d]) }} value={p.dtype} onChange={(v) => act('dtype', option({ forge_unet_storage_dtype: v }))} /></Block>
              </>
            ) : <Wait />}
            <Head>Checkpoint</Head>
          </>
        }
        ListEmptyComponent={cards ? <T v="body" color={mute} style={{ marginHorizontal: GUTTER }}>There are no checkpoints on your PC yet.</T> : <Wait />}
        renderItem={({ item: k, index }) => <Line k={k} first={!index} is={isNow(k, now)} busy={busy === k.name} press={press} />} />
    </Page>
  );
}

const isNow = (k: Card, now?: string | null) => !!now && (now === k.title || plain(now) === plain(k.name));

const Line = memo(function Line({ k, first, is, busy, press }: { k: Card; first: boolean; is: boolean; busy: boolean; press: (k: Card) => void }) {
  const c = useC();
  return (
    <Press accessibilityRole="radio" accessibilityState={{ selected: is }} onPress={() => press(k)} style={{ flexDirection: 'row', alignItems: 'center', gap: 14, marginHorizontal: GUTTER, paddingVertical: 10, minHeight: 84, borderTopWidth: first ? 0 : 1, borderTopColor: c.line }}>
      <View style={{ width: 64, height: 64, borderRadius: 9, overflow: 'hidden', backgroundColor: c.low, alignItems: 'center', justifyContent: 'center' }}>
        {k.preview ? <Image source={previewOf('checkpoints', k.name, 240)} recyclingKey={k.name} style={{ position: 'absolute', inset: 0 }} contentFit="cover" /> : <Mark name={plain(k.name)} size={26} />}
      </View>
      <View style={{ flex: 1 }}>
        <T v="strong" color={is ? c.act : c.ink}>{plain(k.name)}</T>
        {k.base || k.size ? <T v="small">{[k.base, k.size ? size(k.size) : null].filter(Boolean).join(', ')}</T> : null}
      </View>
      {busy ? <ActivityIndicator color={c.act} /> : is ? <Icon name="check" size={21} color={c.act} /> : null}
    </Press>
  );
});
