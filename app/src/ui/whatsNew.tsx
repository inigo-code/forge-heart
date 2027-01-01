import { View } from 'react-native';

import { link } from '@/lib/pc';
import { prefs } from '@/lib/prefs';

import { Sheet } from './say';
import { Button, T } from './parts';

/** What changed in this version, shown once after an update. A new number here shows it again. */
export const NEWS = { id: 20, title: 'Forge Heart 1.3.17', lines: [
  'With pictures waiting, the next one says it starts in a moment, not that the model is loading.',
  'On the PC, your model’s name shows in full when there’s room for it.',
  'In a narrow PC window, the settings and the Generate button no longer get cut off.',
] };

export function WhatsNew() {
  const seen = prefs.useValue((p) => p.seenWhatsNew), paired = link.useValue((l) => l.paired);
  // Nothing is new to someone who has just arrived.
  const open = paired && seen > 0 && seen < NEWS.id;
  return (
    <Sheet open={open} onClose={() => prefs.set({ seenWhatsNew: NEWS.id })}>
      <T v="head" accessibilityRole="header">{NEWS.title}</T>
      <View style={{ gap: 10, marginVertical: 14 }}>{NEWS.lines.map((l) => <T key={l} v="body">{l}</T>)}</View>
      <Button label="Continue" onPress={() => prefs.set({ seenWhatsNew: NEWS.id })} />
    </Sheet>
  );
}
