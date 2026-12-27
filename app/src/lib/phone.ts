import { requireOptionalNativeModule } from 'expo';

/** What only Android can do (modules/forge-heart). Nothing is there in a browser. */
type Phone = {
  /** Goes on asking the PC how the queue stands once the app is left, and says when it's done. */
  watch: (urls: string[], key: string, ids: string[]) => boolean;
  unwatch: () => void;
  /** Keeps the app's pictures out of the list of recent apps. */
  hide: (on: boolean) => void;
};
export const phone = requireOptionalNativeModule<Phone>('ForgeHeartPhone');
