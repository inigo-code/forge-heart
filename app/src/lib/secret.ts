import * as SecureStore from 'expo-secure-store';

/** The key this phone was given when it was paired, kept in Android's keystore. */
export const secret = {
  read: () => {
    try {
      return SecureStore.getItem('pc-key');
    } catch {
      return null;
    }
  },
  write: (key: string | null) => (key ? SecureStore.setItemAsync('pc-key', key) : SecureStore.deleteItemAsync('pc-key')),
};
