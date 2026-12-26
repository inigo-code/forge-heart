import type { Choice, Field, Value } from '@/lib/types';

/** The desktop's names, as a person would write them: "Studio / plain: White seamless" is White seamless. */
export function pretty(v: Value, whole = false): string {
  const t = String(v ?? '');
  const bare = /^\((.+)\)$/.exec(t);
  const text = (bare ? bare[1]! : whole ? t : t.replace(/^[^:]{2,40}: /, '')).replace(/_/g, ' ');
  return text === 'sfw' || text === 'nsfw' ? text : text.replace(/^./, (x) => x.toUpperCase());
}
export const list = (f: Field | undefined): Choice[] => (f?.choices ?? []).map(([, v]) => [v === '(random)' ? 'Random, a new one each time' : pretty(v, true), v]);

export const LOCKS: string[][] = [['Pose', 'Arms / hands'], ['Legs', 'Action'], ['Expression', 'Gaze'], ['Shot', 'Angle'], ['Lighting'], ['Specific outfit']];
export const NSFW: string[][] = [['Scenario', 'Nudity'], ['NSFW act', 'NSFW position'], ['Fluids', 'Toy'], ['BDSM']];
export const NOUNS: Record<string, string> = { Character: 'characters', Place: 'places', 'Costume role': 'roles', 'Specific outfit': 'outfits' };
