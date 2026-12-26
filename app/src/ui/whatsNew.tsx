import { View } from 'react-native';

import { link } from '@/lib/pc';
import { prefs } from '@/lib/prefs';

import { Sheet } from './say';
import { Button, T } from './parts';

/** What changed in this version, shown once after an update. A new number here shows it again. */
export const NEWS = { id: 6, title: 'Forge Heart 1.3.2', lines: ['Forge Heart now has an About page on the phone and PC, with versions, credits and links to the projects it uses.', 'Keep the phone and PC on the same version so shared settings and queued pictures stay in step.'] };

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
