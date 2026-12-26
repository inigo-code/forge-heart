export const secret = {
  read: () => localStorage.getItem('pc-key'),
  write: async (key: string | null) => (key ? localStorage.setItem('pc-key', key) : localStorage.removeItem('pc-key')),
};
