import type { Choice, Field, Value } from '@/lib/types';

/** The desktop's names, as a person would write them: "Studio / plain: White seamless" is White seamless. */
export function pretty(v: Value, whole = false): string {
  if (Array.isArray(v)) {
    const names = v
      .filter((x): x is string | number => typeof x === 'string' || typeof x === 'number')
      .map((x) => pretty(x, true))
      .filter((x) => x && x !== 'None');
    return names.length ? names.join(', ') : 'None';
  }
  const t = String(v ?? '');
  const bare = /^\((.+)\)$/.exec(t);
  const text = (bare ? bare[1]! : whole ? t : t.replace(/^[^:]{2,40}: /, '')).replace(/_/g, ' ');
  return text === 'sfw' || text === 'nsfw' ? text : text.replace(/^./, (x) => x.toUpperCase());
}
export const list = (f: Field | undefined): Choice[] => (f?.choices ?? []).filter(([, v]) => !f?.multi || v !== '(none)').map(([, v]) => [v === '(random)' ? 'Random, a new one each time' : pretty(v, true), v]);

/** Friends or a couple only means something with someone else in an everyday scene. */
export const hasCompany = (value: (label: string) => Value) => {
  const also = value('Also in the scene');
  return value('Mode') !== 'nsfw' && (!['(none)', '', null].includes(value('Second character') as string | null) || (Array.isArray(also) && also.length > 0));
};

export const LOCKS: string[][] = [['Pose', 'Arms / hands'], ['Legs', 'Action'], ['Expression', 'Gaze'], ['Shot', 'Angle'], ['Lighting'], ['Specific outfit']];
export const NSFW: string[][] = [['Scenario', 'Nudity'], ['NSFW act', 'NSFW position'], ['Fluids', 'Toy'], ['BDSM']];
export const NOUNS: Record<string, string> = { Character: 'characters', 'Second character': 'characters', 'Also in the scene': 'characters', Place: 'places', 'Costume role': 'roles', 'Specific outfit': 'outfits' };
