/** Where the newest Forge Heart is. The PC learns its number (helper/forge_heart/news.py), and both apps compare it with their own. */
const AT = 'https://github.com/inigo-code/forge-heart/releases/latest/download/';
export const GET = { phone: `${AT}ForgeHeart.apk`, pc: `${AT}Forge-Heart-Setup.exe` };

/** Whether `a` is a later version than `b`. */
export function newer(a: string | null | undefined, b: string | null | undefined): boolean {
  const parts = (v: string | null | undefined) => (/^\d+(\.\d+)*$/.test(v ?? '') ? v!.split('.').map(Number) : null), x = parts(a), y = parts(b);
  if (!x || !y) return false;
  for (let k = 0; k < Math.max(x.length, y.length); k++) if ((x[k] ?? 0) !== (y[k] ?? 0)) return (x[k] ?? 0) > (y[k] ?? 0);
  return false;
}
