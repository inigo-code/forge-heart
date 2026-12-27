import { SecurityLevel, authenticateAsync, getEnrolledLevelAsync } from 'expo-local-authentication';
import { useEffect } from 'react';
import { AppState } from 'react-native';

import { phone } from './phone';
import { prefs } from './prefs';
import { store } from './store';

/** Long enough to choose a photo or answer a message without being asked again. */
const GRACE = 30000;

/** Open, covered because the app was left, or shut until its owner shows who they are. */
export const lock = store<{ is: 'open' | 'covered' | 'shut' }>({ is: prefs.get().lock ? 'shut' : 'open' });
let left = 0, must = prefs.get().lock, asking = false;

/** Android's own question: fingerprint, face, or the phone's PIN. A phone with no screen lock can't ask, and says 'none'. */
export async function prove(why: string): Promise<'yes' | 'no' | 'none'> {
  if (asking) return 'no';
  asking = true;
  try {
    if ((await getEnrolledLevelAsync()) === SecurityLevel.NONE) return 'none';
    return (await authenticateAsync({ promptMessage: why, cancelLabel: 'Cancel', requireConfirmation: false })).success ? 'yes' : 'no';
  } catch {
    return 'no';
  } finally {
    asking = false;
  }
}
export async function unlock() {
  // With the phone's own lock taken off there is nothing left to ask for, and its owner must not be shut out.
  if ((await prove('Open Forge Heart')) === 'no') return;
  must = false;
  lock.set({ is: 'open' });
}

export function useLock() {
  const on = prefs.useValue((p) => p.lock);
  useEffect(() => phone?.hide(on), [on]);
  useEffect(() => {
    if (!on) return;
    const a = AppState.addEventListener('change', (s) => {
      if (asking) return;
      if (s === 'background') {
        left = Date.now();
        lock.set({ is: 'covered' });
      } else if (s === 'active' && lock.get().is === 'covered') {
        must ||= Date.now() - left > GRACE;
        lock.set({ is: must ? 'shut' : 'open' });
      }
    });
    return () => a.remove();
  }, [on]);
}
