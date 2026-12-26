import { AppState } from 'react-native';

/** One round after another, never two at once. A round says how long to rest after it. Behind another app nothing is asked;
 * coming back starts a round at once, and so does `now`. */
export function loop(round: () => Promise<number>): { now: () => void; stop: () => void } {
  let t: ReturnType<typeof setTimeout> | undefined, live = true, going = false, again = false;
  const go = async () => {
    clearTimeout(t);
    if (!live || AppState.currentState === 'background') return;
    if (going) {
      again = true;
      return;
    }
    going = true;
    let rest = 5000;
    do {
      again = false;
      rest = await round().catch(() => 5000);
    } while (again && live);
    going = false;
    if (live) t = setTimeout(go, rest);
  };
  const a = AppState.addEventListener('change', (s) => s === 'active' && void go());
  void go();
  return {
    now: () => void go(),
    stop: () => {
      live = false;
      clearTimeout(t);
      a.remove();
    },
  };
}
/** Waits until the app is in front. */
export const inFront = () =>
  new Promise<void>((r) => {
    if (AppState.currentState !== 'background') return r();
    const a = AppState.addEventListener('change', (s) => {
      if (s !== 'active') return;
      a.remove();
      r();
    });
  });
