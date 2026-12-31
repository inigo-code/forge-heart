import * as ImagePicker from 'expo-image-picker';
import { useState } from 'react';
import { ActivityIndicator, View } from 'react-native';

import { go } from '@/lib/go';
import { sendPicture } from '@/lib/files';
import { wanted } from '@/lib/getPicture';
import type { Source } from '@/lib/types';
import { say } from '@/lib/words';

import { Row, T } from './parts';
import { Sheet } from './say';
import { useC } from './theme';

export function PictureSheet() {
  const c = useC();
  const asked = wanted.useValue((w) => w.now), [now, setNow] = useState(asked); // it still says what it asked while it goes down
  if (asked && asked !== now) setNow(asked);
  const [sending, setSending] = useState<[number, number] | null>(null);
  const [problem, setProblem] = useState('');
  const close = () => {
    if (sending) return;
    setProblem('');
    wanted.set({ now: null });
  };
  if (!now) return null;
  const take = async (from: 'photos' | 'camera') => {
    setProblem('');
    try {
      if (from === 'camera' && !(await ImagePicker.requestCameraPermissionsAsync()).granted) return setProblem('The camera isn’t allowed for this app. You can choose a photo instead.');
      const r = from === 'camera' ? await ImagePicker.launchCameraAsync({ quality: 0.95 }) : await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], allowsMultipleSelection: now.many, selectionLimit: 30, quality: 1 });
      if (r.canceled) return;
      const got: Source[] = [];
      for (const a of r.assets) {
        setSending([got.length + 1, r.assets.length]);
        got.push(await sendPicture(a.uri));
      }
      setSending(null);
      wanted.set({ now: null });
      now.onPick(got);
    } catch (e) {
      setSending(null);
      setProblem(say(e));
    }
  };
  return (
    <Sheet open={!!asked} onClose={close}>
      <T v="head" accessibilityRole="header" style={{ marginBottom: 6 }}>{now.title}</T>
      {sending ? (
        <View style={{ minHeight: 186, alignItems: 'center', justifyContent: 'center', gap: 14 }} accessibilityLiveRegion="polite">
          <ActivityIndicator size="large" color={c.act} />
          <T v="body" color={c.mute}>{sending[1] > 1 ? `Sending ${sending[0]} of ${sending[1]} to your PC` : 'Sending it to your PC'}</T>
        </View>
      ) : (
        <>
          <Row first inset={0} icon="image" title={now.many ? 'Photos on this phone' : 'A photo on this phone'} onPress={() => void take('photos')} />
          <Row inset={0} icon="camera" title="Take a photo" onPress={() => void take('camera')} />
          <Row inset={0} icon="desktop-tower" title="Pictures on your PC" onPress={() => { wanted.set({ now: null, onPc: now }); go('/pick'); }} />
          {problem ? <T v="text" color={c.bad} style={{ marginTop: 10 }}>{problem}</T> : null}
        </>
      )}
    </Sheet>
  );
}
