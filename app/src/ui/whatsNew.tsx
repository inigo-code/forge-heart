import { View } from 'react-native';

import { link } from '@/lib/pc';
import { prefs } from '@/lib/prefs';

import { Sheet } from './say';
import { Button, T } from './parts';

/** What changed in this version, shown once after an update. A new number here shows it again. */
export const NEWS = { id: 18, title: 'Forge Heart 1.3.15', lines: [
  'The time left is right from the first steps, and a picture says when it’s finishing.',
  'Pictures are as sharp as your screen can show, while they’re made and after.',
  'Sizes are drawn as shapes, and each LoRA in your prompt has its picture and its weight.',
  'If you had 1.3.10: the app lock, Civitai on the phone, the space page and the notice when pictures are done are back.',
  'In the PC app, Ctrl K finds anything, and ? lists every key.',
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
