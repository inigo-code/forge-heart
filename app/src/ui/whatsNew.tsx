import { View } from 'react-native';

import { link } from '@/lib/pc';
import { prefs } from '@/lib/prefs';

import { Sheet } from './say';
import { Button, T } from './parts';

/** What changed in this version, shown once after an update. A new number here shows it again. */
export const NEWS = { id: 10, title: 'Forge Heart 1.3.6', lines: [
  'Get a notification when your pictures are done, even with the phone locked. Turn it on under Forge, This app.',
  'Lock the app with your fingerprint, face or PIN. That’s under This app too.',
  'Find models on Civitai from here, and your PC downloads them.',
  'Drag a line across an upscaled picture to see it before and after.',
  'See what takes up the room on your PC, and hear when a new version is out.',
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
