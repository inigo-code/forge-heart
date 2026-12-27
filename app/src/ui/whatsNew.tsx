import { View } from 'react-native';

import { link } from '@/lib/pc';
import { prefs } from '@/lib/prefs';

import { Sheet } from './say';
import { Button, T } from './parts';

/** What changed in this version, shown once after an update. A new number here shows it again. */
export const NEWS = { id: 9, title: 'Forge Heart 1.3.5', lines: [
  'Pictures that are waiting stay in the queue when your PC restarts or Forge is stopped, and go on by themselves.',
  'Try again, Make another and Change it use that picture’s own settings.',
  'In the queue, a waiting picture can be made next, and one you take out can be put back.',
  'When a picture goes wrong, you’re told, even while the next one is being made.',
  'When a drive is full, the queue waits for room. The PC app shows what takes up the space.',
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
