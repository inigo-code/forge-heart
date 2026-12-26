import * as Haptics from 'expo-haptics';
import { Platform } from 'react-native';

const quiet = () => {};
/** A choice made: a switch, a notch on the rule. */
export const tick = () => void (Platform.OS === 'android' ? Haptics.performAndroidHapticsAsync(Haptics.AndroidHaptics.Segment_Tick).catch(quiet) : undefined);
/** A picture is ready, or didn't work. */
export const done = (ok: boolean) => void (Platform.OS !== 'web' && Haptics.notificationAsync(ok ? Haptics.NotificationFeedbackType.Success : Haptics.NotificationFeedbackType.Error).catch(quiet));
