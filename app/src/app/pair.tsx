import { Redirect } from 'expo-router';
import { useEffect } from 'react';

import { link } from '@/lib/pc';
import { pcName } from '@/lib/words';
import { tell } from '@/ui/say';

/** The square on the PC, opened by the phone's own camera: Pairing (src/ui/pairing.tsx) reads the link itself. */
export default function Pair() {
  useEffect(() => {
    if (link.get().paired) tell(`This phone is already paired with ${pcName()}. To pair it again, unpair it first under Forge, This app.`);
  }, []);
  return <Redirect href="/" />;
}
