/** The same as disk.ts, for a browser: the PC's window, and the preview while building. */
export const disk = {
  read<V>(name: string): V | null {
    try {
      return JSON.parse(localStorage.getItem(name) ?? 'null') as V | null;
    } catch {
      return null;
    }
  },
  write(name: string, value: unknown) {
    try {
      if (value == null) localStorage.removeItem(name);
      else localStorage.setItem(name, JSON.stringify(value));
    } catch {
      // No room left: it's still held until the window closes.
    }
  },
};
