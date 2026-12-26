/** This window's key, given by the helper with the page itself. A new one comes each time the helper starts. */
export const here = document.querySelector<HTMLMetaElement>('meta[name=forge-heart]');
export const secret = {
  read: () => (here && !here.content.startsWith('%') ? here.content : (import.meta.env.DEV && localStorage.getItem('pc-key')) || null),
  write: async (_: string | null) => {},
};
