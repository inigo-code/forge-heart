import Storage from 'expo-sqlite/kv-store';

/** Small things kept on the phone. Read at once, so the first screen is drawn with them. */
export const disk = {
  read<V>(name: string): V | null {
    try {
      const text = Storage.getItemSync(name);
      return text ? (JSON.parse(text) as V) : null;
    } catch {
      return null;
    }
  },
  write(name: string, value: unknown) {
    try {
      if (value == null) Storage.removeItemSync(name);
      else {
        const text = JSON.stringify(value);
        // A list of nine hundred models takes a moment to save. The screen doesn't wait for it.
        if (text.length > 60000) void Storage.setItemAsync(name, text).catch(() => {});
        else Storage.setItemSync(name, text);
      }
    } catch {
      // A full phone: it's still held until the app closes.
    }
  },
};
