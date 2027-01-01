/** The colours polished steel turns as it is heated, from pale straw to blue. The app's own colours, on the PC and the phone. */
export const TEMPER = ['#f8e8b0', '#f0c46c', '#d98a4a', '#b0617c', '#6a6cc0', '#63b4dc'] as const;

/** Where on that scale a name belongs, from 0 to 1. Always the same for the same name. */
export function hue(name: string): number {
  let h = 2166136261;
  for (const c of name.toLowerCase()) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return ((h >>> 0) % 1000) / 1000;
}

/** The one or two letters that stand for a name. */
export function initials(name: string): string {
  const words = name.replace(/[^\p{L}\p{N} ]+/gu, ' ').trim().split(/\s+/);
  const two = ((words[0]?.[0] ?? '') + (words.length > 1 ? words[1]![0]! : (words[0]?.[1] ?? ''))) || '?';
  return two.charAt(0).toUpperCase() + two.slice(1).toLowerCase();
}
