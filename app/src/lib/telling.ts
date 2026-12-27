import { openSettings } from 'expo-linking';
import { useEffect } from 'react';
import { AppState, PermissionsAndroid, Platform } from 'react-native';

import { tell } from '@/ui/say';

import { busy, jobs } from './jobs';
import { roadsAndKey } from './pc';
import { phone } from './phone';
import { prefs } from './prefs';

const needed = Platform.OS === 'android' && Number(Platform.Version) >= 33;

/** Turns on being told when the queue is done. Android asks for it once. */
export async function startTelling(): Promise<void> {
  if (needed && (await PermissionsAndroid.request(PermissionsAndroid.PERMISSIONS.POST_NOTIFICATIONS).catch(() => 'denied')) !== 'granted') {
    prefs.set({ tell: false });
    return tell('Allow notifications for Forge Heart in your phone’s settings first.', 'Open them', () => void openSettings().catch(() => {}));
  }
  prefs.set({ tell: true });
}

/** Said once, with the first picture that's sent from this phone. */
export function offerTelling() {
  const { tell: on, offered } = prefs.get();
  if (on || offered || !phone) return;
  prefs.set({ offered: true });
  tell('Tell you when it’s done?', 'Yes, tell me', () => void startTelling());
}

/** Leaving the app with something in the queue hands the waiting to Android. Coming back takes it over again. */
export function useTelling() {
  useEffect(() => {
    if (!phone) return;
    const change = (s: string) => {
      if (s === 'active') return phone!.unwatch();
      if (s !== 'background' || !prefs.get().tell) return;
      const ids = jobs.get().list.filter(busy).map((j) => j.id), to = roadsAndKey();
      if (ids.length && to) phone!.watch(to.urls, to.key, ids);
    };
    phone.unwatch(); // one left from before the app was closed
    const a = AppState.addEventListener('change', change);
    return () => a.remove();
  }, []);
}
