import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { wanted } from '@/lib/getPicture';
import type { Shot } from '@/lib/types';
import { many } from '@/lib/words';
import { sizeOf } from '@/ui/actions';
import { Folders, folders } from '@/ui/folders';
import { Gallery } from '@/ui/gallery';
import { Button, Foot, Page, Search, Top } from '@/ui/parts';
import { tellProblem } from '@/ui/say';

/** Choosing one of the PC's pictures to work from. */
export default function PickOnPc() {
  const [want] = useState(wanted.get().onPc);
  const [folder, setFolder] = useState(folders.get().at);
  const [q, setQ] = useState('');
  const [chosen, setChosen] = useState<Shot[]>([]);
  const [busy, setBusy] = useState(false);
  const use = async (list: Shot[]) => {
    setBusy(true);
    try {
      const got = await Promise.all(list.map(async (s) => ({ ref: { key: s.key }, ...(await sizeOf(s)) })));
      want?.onPick(got);
      router.back();
    } catch (e) {
      tellProblem(e);
      setBusy(false);
    }
  };
  return (
    <Page>
      <Top title={want?.many ? 'Choose pictures' : 'Choose a picture'} close />
      <Gallery key={folder} folder={folder} search={q.trim()} empty="Pictures Forge saves in this folder are listed here." chosen={chosen.map((s) => s.key)} videos={false}
        onPick={(s) => (want?.many ? setChosen((l) => (l.some((x) => x.key === s.key) ? l.filter((x) => x.key !== s.key) : [...l, s])) : void use([s]))}
        top={<View><Search value={q} onChange={setQ} placeholder="Search your prompts" /><Folders value={folder} onChange={setFolder} /></View>} />
      {want?.many ? <Foot><Button label={chosen.length ? `Use ${many(chosen.length, 'picture')}` : 'Choose one or more'} disabled={!chosen.length} busy={busy} onPress={() => void use(chosen)} /></Foot> : null}
    </Page>
  );
}
