import { useEffect } from 'react';
import { ScrollView } from 'react-native';

import { ask, link } from '@/lib/pc';
import { store } from '@/lib/store';

import { Chip } from './parts';
import { GUTTER } from './theme';

const NAMES: Record<string, string> = { favourites: 'Favourites', txt2img: 'Text', img2img: 'Image', extras: 'Upscaled', 'txt2img-grids': 'Grids', 'img2img-grids': 'Image grids', videos: 'Videos', saved: 'Saved' };
export const folders = store<{ list: string[]; at: string }>({ list: ['txt2img', 'img2img', 'extras', 'txt2img-grids'], at: 'txt2img' }, { name: 'folders' });

export function Folders({ value, onChange }: { value: string; onChange: (f: string) => void }) {
  const list = folders.useValue((f) => f.list), on = link.useValue((l) => l.state === 'on');
  useEffect(() => {
    if (on) ask<string[]>('/fh/gallery').then((l) => l.length && folders.set({ list: l })).catch(() => {});
  }, [on]);
  return (
    <ScrollView horizontal showsHorizontalScrollIndicator={false} keyboardShouldPersistTaps="handled" contentContainerStyle={{ gap: 8, paddingHorizontal: GUTTER, paddingTop: 14, paddingBottom: 2 }}>
      {list.map((f) => <Chip key={f} label={NAMES[f] ?? f} on={f === value} onPress={() => onChange(f)} />)}
    </ScrollView>
  );
}
