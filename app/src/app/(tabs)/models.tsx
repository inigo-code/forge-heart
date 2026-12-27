import { memo, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { FlatList, View, useWindowDimensions } from 'react-native';
import { Image } from 'expo-image';
import { useFocusEffect } from 'expo-router';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { go } from '@/lib/go';
import { choose } from '@/lib/choose';
import { library, readShelf, useShelf } from '@/lib/library';
import type { Kind } from '@/lib/library';
import { make, setCore, useCore } from '@/lib/make';
import { ask, check, forgeOn, link, previewOf } from '@/lib/pc';
import { dropLora, join, loras as lorasIn, setLora } from '@/lib/prompt';
import { store } from '@/lib/store';
import type { Card } from '@/lib/types';
import { num, plain, say } from '@/lib/words';
import { Empty, Icon, IconButton, Page, Press, Search, Seg, T, Wait } from '@/ui/parts';
import { PowerButton } from '@/ui/power';
import { tell, tellProblem } from '@/ui/say';
import { GUTTER, useC } from '@/ui/theme';

const KINDS: { value: Kind; label: string }[] = [{ value: 'loras', label: 'LoRAs' }, { value: 'checkpoints', label: 'Checkpoints' }, { value: 'embeddings', label: 'Embeddings' }];
const NOUN: Record<Kind, [string, string]> = { loras: ['LoRA', 'LoRAs'], checkpoints: ['checkpoint', 'checkpoints'], embeddings: ['embedding', 'embeddings'] };
/** How each shelf is sorted and narrowed, kept between visits. */
const shelfView = store<{ kind: Kind; sort: 'name' | 'new' | 'size'; base: string; folder: string }>({ kind: 'loras', sort: 'name', base: '', folder: '' }, { name: 'shelf' });

export default function Models() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const view = shelfView.useValue((v) => v), { kind } = view;
  const cards = useShelf(kind), on = link.useValue(forgeOn), problem = library.useValue((l) => l.problem), reading = library.useValue((l) => l.reading);
  const page = make.useValue((m) => m.page), tab = page === 'image' ? 'img2img' : 'txt2img';
  const prompt = String(useCore(tab, 'prompt').value ?? '');
  const now = link.useValue((l) => l.status?.checkpoint);
  const [q, setQ] = useState('');
  const [busy, setBusy] = useState<string | null>(null);
  const [first, setFirst] = useState(new Set<string>());
  useFocusEffect(useCallback(() => setFirst(new Set(lorasIn(String(make.get()[make.get().page === 'image' ? 'img2img' : 'txt2img'].core.prompt ?? '')).map((l) => l.name.toLowerCase()))), []));
  const inPrompt = useMemo(() => new Map(lorasIn(prompt).map((l) => [l.name.toLowerCase(), l.weight])), [prompt]);
  const { base, folder, sort } = view;
  const shown = useMemo(() => {
    const words = q.toLowerCase().split(/[\s_]+/).filter(Boolean);
    const text = (k: Card) => `${k.name} ${k.model ?? ''} ${k.words ?? ''} ${k.folder ?? ''}`.toLowerCase().replace(/_/g, ' ');
    const list = (cards ?? []).filter((k) => {
      if (kind !== 'embeddings' && ((base && k.base !== base) || (folder && k.folder !== folder))) return false;
      const t = words.length ? text(k) : '';
      return words.every((w) => t.includes(w));
    });
    if (sort === 'new') list.sort((a, b) => (b.added ?? 0) - (a.added ?? 0));
    if (sort === 'size') list.sort((a, b) => (b.size ?? 0) - (a.size ?? 0));
    // What the prompt used when you came here is first, so its weight is a tap away. A tap never moves a card.
    if (kind === 'loras' && !words.length && first.size) list.sort((a, b) => Number(first.has(b.name.toLowerCase())) - Number(first.has(a.name.toLowerCase())));
    return list;
  }, [cards, q, kind, base, folder, sort, first]);
  const across = Math.max(2, Math.floor(width / 200)), side = (width - GUTTER * 2 - 12 * (across - 1)) / across;
  const narrowed = view.sort !== 'name' || !!view.base || !!view.folder;

  const act = (k: Card) => {
    if (kind === 'loras') {
      if (inPrompt.has(k.name.toLowerCase())) return go({ pathname: '/card', params: { kind, name: k.name } });
      setCore(tab, { prompt: setLora(prompt, k.name, k.weight || 0.8, k.words) });
      return tell(`${plain(k.name)} is in your prompt`, 'Undo', () => setCore(tab, { prompt: dropLora(prompt, k.name) }));
    }
    if (kind === 'embeddings') {
      setCore(tab, { negative_prompt: join(String(make.get()[tab].core.negative_prompt ?? ''), k.name) });
      return tell(`${plain(k.name)} is in your negative prompt`);
    }
    if (busy) return;
    setBusy(k.name);
    ask('/fh/settings', { json: { sd_model_checkpoint: k.title ?? k.name }, timeout: 120000 }).then(check).then(() => tell(`${plain(k.name)} is chosen`)).catch(tellProblem).finally(() => setBusy(null));
  };
  const hand = useRef(act);
  useEffect(() => {
    hand.current = act;
  });
  const press = useCallback((k: Card) => hand.current(k), []), hold = useCallback((k: Card) => go({ pathname: '/card', params: { kind, name: k.name } }), [kind]);
  const narrow = () => {
    const bases = [...new Set((cards ?? []).map((k) => k.base).filter((b): b is string => !!b))].sort(), dirs = [...new Set((cards ?? []).map((k) => k.folder).filter((f): f is string => !!f))].sort();
    choose({
      title: 'Sort and narrow', value: null,
      choices: [['By name', 's:name'], ['Newest first', 's:new'], ['Largest first', 's:size'], ['Every base model', 'b:'], ...bases.map((b): [string, string] => [`Only ${b}`, `b:${b}`]), ...(dirs.length > 1 ? [['Every folder', 'f:'] as [string, string], ...dirs.map((f): [string, string] => [`Folder ${f}`, `f:${f}`])] : [])],
      onPick: (v) => { const s = String(v), x = s.slice(2); shelfView.set(s[0] === 's' ? { sort: x as 'name' } : s[0] === 'b' ? { base: x } : { folder: x }); },
    });
  };
  return (
    <Page>
      <View style={{ paddingTop: insets.top + 12, paddingBottom: 14 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', paddingLeft: GUTTER, paddingRight: 8, paddingBottom: 8 }}>
          <T v="title" accessibilityRole="header" style={{ flex: 1 }}>Models</T>
          <View style={{ marginVertical: -6 }}><IconButton icon="download-simple" label="Get models from Civitai" onPress={() => go('/civitai')} /></View>
          {on ? <View style={{ marginVertical: -6 }}><IconButton icon="arrows-clockwise" label="Look for new ones" disabled={reading} onPress={() => void readShelf(kind, true).then(() => tell(`${NOUN[kind][1]} are up to date`)).catch(tellProblem)} /></View> : null}
        </View>
        <Seg items={KINDS} value={kind} onChange={(k) => { setQ(''); shelfView.set({ kind: k, base: '', folder: '' }); }} style={{ marginBottom: 12 }} />
        <Search value={q} onChange={setQ} placeholder={`Search ${cards?.length ?? ''} ${NOUN[kind][1]}`.replace('  ', ' ')} right={kind === 'embeddings' ? undefined : <IconButton icon="sliders-horizontal" size={22} label="Sort and narrow" color={narrowed ? c.act : c.ink} onPress={narrow} />} />
        {narrowed ? (
          <Press onPress={() => shelfView.set({ sort: 'name', base: '', folder: '' })} style={{ marginHorizontal: GUTTER, minHeight: 44, flexDirection: 'row', alignItems: 'center', gap: 8, marginBottom: -10 }}>
            <T v="label" color={c.act} style={{ flex: 1 }}>{[view.sort === 'new' ? 'Newest first' : view.sort === 'size' ? 'Largest first' : null, view.base ? `only ${view.base}` : null, view.folder ? `in ${view.folder}` : null].filter(Boolean).join(', ').replace(/^./, (x) => x.toUpperCase())}</T>
            <T v="label">Show all</T>
          </Press>
        ) : null}
      </View>
      <FlatList key={across} data={shown} numColumns={across} keyExtractor={(k) => k.name} columnWrapperStyle={{ gap: 12, paddingHorizontal: GUTTER }} contentContainerStyle={{ gap: 18, paddingBottom: 24, flexGrow: 1 }} showsVerticalScrollIndicator={false} keyboardShouldPersistTaps="handled" keyboardDismissMode="on-drag" initialNumToRender={6} windowSize={7}
        ListEmptyComponent={
          cards?.length ? <Empty title="Nothing by that name" text="Search looks at names, trigger words and folders." /> : !on ? <View style={{ paddingHorizontal: GUTTER, paddingTop: 30, gap: 16 }}><T v="body" color={c.mute} style={{ textAlign: 'center' }}>Forge lists its models once it’s on.</T><PowerButton /></View>
            : problem ? <Empty title="The list didn’t load" text={say(problem)} action="Try again" onAction={() => void readShelf(kind, true).catch(() => {})} /> : cards ? <Empty title={`No ${NOUN[kind][1]} yet`} text="Put them in Forge’s models folder on your PC, or get some from Civitai." action="Open Civitai" onAction={() => go('/civitai')} /> : <Wait />
        }
        renderItem={({ item: k }) => {
          const weight = kind === 'loras' ? inPrompt.get(k.name.toLowerCase()) : undefined, chosen = kind === 'checkpoints' && !!now && plain(now) === plain(k.name);
          const lit = weight !== undefined || chosen;
          const under = weight !== undefined ? `In your prompt at ${num(weight)}` : chosen ? (busy ? 'Changing' : 'In use') : busy === k.name ? 'Loading' : kind === 'loras' ? k.words || k.base || '' : kind === 'embeddings' ? (k.fits === false ? 'Not for this model' : k.base ?? '') : k.base ?? '';
          return <Tile k={k} kind={kind} side={side} lit={lit} under={under} press={press} hold={hold} />;
        }} />
    </Page>
  );
}

const Tile = memo(function Tile({ k, kind, side, lit, under, press, hold }: { k: Card; kind: Kind; side: number; lit: boolean; under: string; press: (k: Card) => void; hold: (k: Card) => void }) {
  const c = useC();
  return (
    <Press onPress={() => press(k)} onLongPress={() => hold(k)} accessibilityLabel={`${plain(k.name)}. ${under}`} accessibilityHint="Hold for more about it" dim={0.75} style={{ width: side }}>
      <View style={{ height: side * 1.14, borderRadius: 12, overflow: 'hidden', backgroundColor: c.low, alignItems: 'center', justifyContent: 'center' }}>
        <Icon name="cube" size={34} color={c.rule} />
        {k.preview ? <Image source={previewOf(kind, k.name)} recyclingKey={k.name} style={{ position: 'absolute', inset: 0 }} contentFit="cover" contentPosition="top" transition={120} /> : null}
        {lit ? <View style={{ position: 'absolute', inset: 0, borderRadius: 12, borderWidth: 3, borderColor: c.act }} /> : null}
      </View>
      <T v="strong" numberOfLines={2} style={{ marginTop: 8 }}>{plain(k.name)}</T>
      {under ? <T v="small" numberOfLines={1} color={lit ? c.act : c.mute}>{under}</T> : null}
    </Press>
  );
});
