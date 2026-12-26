// What the shared code asks of Android, answered by a window on a PC.
type Heard = (s: string) => void;
export const AppState = {
  get currentState() {
    return document.visibilityState === 'hidden' ? 'background' : 'active';
  },
  addEventListener(_what: string, f: Heard) {
    const go = () => f(AppState.currentState);
    document.addEventListener('visibilitychange', go);
    return { remove: () => document.removeEventListener('visibilitychange', go) };
  },
};
export const Platform = { OS: 'web' as string };
export const addNetworkStateListener = (_: () => void) => ({ remove: () => {} });
export const AndroidHaptics = { Segment_Tick: '' };
export const NotificationFeedbackType = { Success: '', Error: '' };
export const performAndroidHapticsAsync = async (_: string) => {};
export const notificationAsync = async (_: string) => {};
export type Href = string | { pathname: string; params?: Record<string, unknown> };
export const router = { push: (_: unknown) => {}, navigate: (_: unknown) => {}, dismissTo: (_: unknown) => {}, back: () => {} };
