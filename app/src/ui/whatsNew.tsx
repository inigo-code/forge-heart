import { View } from 'react-native';

import { link } from '@/lib/pc';
import { prefs } from '@/lib/prefs';

import { Sheet } from './say';
import { Button, T } from './parts';

/** What changed in this version, shown once after an update. A new number here shows it again. */
export const NEWS = { id: 11, title: 'Forge Heart 1.3.7', lines: [
  'Civitai’s pictures show again in Forge Heart on your PC, and they load faster here.',
  'Look for new models with the button at the top, or pull the list down.',
  'A button brings you back to the top of a long list.',
  'Paid models say so before you download, and each model has a link to its page on Civitai.',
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
