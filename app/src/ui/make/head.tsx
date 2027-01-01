import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { go } from '@/lib/go';
import { busy, jobs } from '@/lib/jobs';
import { useShelf } from '@/lib/library';
import { presets } from '@/lib/make';
import { link } from '@/lib/pc';
import { store } from '@/lib/store';
import { plain } from '@/lib/words';
import { Icon, Press, T } from '@/ui/parts';
import { useC } from '@/ui/theme';

import { Face } from './loras';

/** The model as it was last seen, so the bar has its name while Forge is off. */
const known = store({ checkpoint: '' }, { name: 'model' });

/** The model in use, and the queue. It opens the desktop's top row: preset, checkpoint, VAE. */
export function ModelBar() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const live = link.useValue((l) => l.status?.checkpoint);
  const old = known.useValue((k) => k.checkpoint);
  if (live && live !== old) queueMicrotask(() => known.set({ checkpoint: live }));
  const name = live ?? old;
  const list = presets.useValue((p) => p.list);
  const preset = list?.names.find((n) => n[1] === list.now)?.[0];
  const vae = list?.modules.length ? list.modules.map((m) => plain(m.split(/[\\/]/).pop()!)).join(', ') : 'automatic VAE';
  const card = useShelf('checkpoints')?.find((k) => !!name && (k.title === name || plain(k.name) === plain(name)));
  const n = jobs.useValue((j) => j.list.filter(busy).length);
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', paddingTop: insets.top + 6, paddingLeft: 20, paddingRight: 10, paddingBottom: 10, gap: 6 }}>
      <Press onPress={() => go('/model')} accessibilityLabel={`Model: ${name ? plain(name) : 'none chosen'}. Change it`} style={{ flex: 1, minHeight: 48, flexDirection: 'row', alignItems: 'center', gap: 12 }}>
        <Face kind="checkpoints" card={card} name={name ? plain(name) : 'Forge'} side={46} />
        <View style={{ flex: 1 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          <T v="model" numberOfLines={1} style={{ flexShrink: 1 }}>{name ? plain(name) : 'Choose a model'}</T>
          <Icon name="caret-down" size={16} color={c.mute} />
        </View>
        <T v="small" color={c.ink} numberOfLines={1} style={{ opacity: 0.8 }}>{preset ? `${preset} preset, ${vae}` : 'Your Forge'}</T>
        </View>
      </Press>
      <Press onPress={() => go('/queue')} accessibilityLabel={n ? `Queue, ${n} in it` : 'Queue'} style={{ minWidth: 48, height: 48, alignItems: 'center', justifyContent: 'center', flexDirection: 'row', gap: 5 }}>
        {n ? <T v="strong" color={c.act}>{n}</T> : null}
        <Icon name="queue" />
      </Press>
    </View>
  );
}
