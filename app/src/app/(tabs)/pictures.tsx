import { useIsFocused } from 'expo-router';
import { useEffect, useMemo, useState } from 'react';
import { BackHandler, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { tick } from '@/lib/feel';
import { favour, removeAll } from '@/lib/folder';
import { isFav } from '@/lib/pictures';
import type { Shot } from '@/lib/types';
import { many } from '@/lib/words';
import { Actions, keepAll } from '@/ui/actions';
import { Folders, folders } from '@/ui/folders';
import { Gallery } from '@/ui/gallery';
import { Foot, IconButton, Page, Search, T } from '@/ui/parts';
import { confirm, tell, tellProblem } from '@/ui/say';
import { GUTTER } from '@/ui/theme';

/** Everything Forge has saved. It's read from the PC's disk, so it works while Forge is off. Hold a picture to choose several. */
export default function Pictures() {
  const insets = useSafeAreaInsets(), front = useIsFocused();
  const folder = folders.useValue((f) => f.at);
  const [q, setQ] = useState('');
  const [chosen, setChosen] = useState<Shot[] | null>(null);
  const keys = useMemo(() => chosen?.map((s) => s.key), [chosen]);
  const choosing = !!chosen;
  useEffect(() => {
    if (!choosing || !front) return;
    const b = BackHandler.addEventListener('hardwareBackPress', () => (setChosen(null), true));
    return () => b.remove();
  }, [choosing, front]);

  const toggle = (s: Shot) => {
    tick();
    setChosen((l) => {
      const next = l?.some((x) => x.key === s.key) ? l.filter((x) => x.key !== s.key) : [...(l ?? []), s];
      return next.length ? next : null;
    });
  };
  const day = (all: Shot[]) => {
    tick();
    setChosen((l) => {
      const have = new Set(l?.map((x) => x.key)), here = new Set(all.map((x) => x.key));
      const next = all.every((x) => have.has(x.key)) ? (l ?? []).filter((x) => !here.has(x.key)) : [...(l ?? []), ...all.filter((x) => !have.has(x.key))];
      return next.length ? next : null;
    });
  };
  const list = chosen ?? [], liked = list.length > 0 && list.every((s) => isFav(s));
  const star = async () => {
    await favour(list, !liked);
    setChosen(null);
    tell(liked ? `${many(list.length, 'picture')} taken out of Favourites` : `${many(list.length, 'picture')} added to Favourites`);
  };
  const save = async () => {
    if (await keepAll(list)) setChosen(null);
  };
  const drop = () =>
    confirm({
      title: `Delete ${many(list.length, 'picture')}?`, text: 'They go to the Recycle Bin on your PC, where you can still get them back.', yes: 'Delete', danger: true,
      onYes: () => void removeAll(list.map((s) => s.key)).then(() => { setChosen(null); tell(`${many(list.length, 'picture')} moved to the Recycle Bin on your PC`); }).catch(tellProblem),
    });
  return (
    <Page>
      <Gallery key={folder} folder={folder} search={q.trim()} empty={folder === 'favourites' ? 'Touch the star on a picture you like, and it’s kept here.' : 'What you make goes here, on this phone and at your PC.'}
        /* Kept while choosing: taking it away under a finger still held down makes letting go count as a touch. */
        onHold={toggle} onPick={choosing ? toggle : undefined} onDay={day} chosen={keys}
        top={
          <View style={{ paddingTop: insets.top + 12 }}>
            <T v="title" accessibilityRole="header" style={{ paddingHorizontal: GUTTER, paddingBottom: 14 }}>Pictures</T>
            <Search value={q} onChange={setQ} placeholder="Search your prompts" />
            <Folders value={folder} onChange={(at) => { setChosen(null); folders.set({ at }); }} />
          </View>
        } />
      {chosen ? (
        <Foot tabs>
          <View style={{ flexDirection: 'row', alignItems: 'center', marginHorizontal: -10, marginVertical: -6 }}>
            <IconButton icon="x" label="Stop choosing" onPress={() => setChosen(null)} />
            <T v="strong" accessibilityLiveRegion="polite" style={{ flex: 1, paddingLeft: 4 }}>{`${list.length.toLocaleString('en')} chosen`}</T>
            <View style={{ flex: 1.7 }}><Actions items={[{ icon: 'star', filled: liked, label: 'Favourite', onPress: star }, { icon: 'download-simple', label: 'Save', onPress: save }, { icon: 'trash', label: 'Delete', onPress: drop }]} /></View>
          </View>
        </Foot>
      ) : null}
    </Page>
  );
}
