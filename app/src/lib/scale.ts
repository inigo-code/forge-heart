// The marks engraved on a rule, and the notch a finger lands on.

const NICE = [1, 2, 2.5, 5, 10];
const trim = (n: number) => Number(n.toFixed(6));

/** The numbers written on the rule: round ones, no more than `most` of them. */
export function marks(min: number, max: number, most: number): { big: number; at: number[] } {
  const span = max - min || 1;
  const ten = 10 ** Math.floor(Math.log10(span / most));
  const big = trim((NICE.find((n) => span / (n * ten) <= most) ?? 10) * ten);
  const at: number[] = [];
  for (let v = Math.ceil(trim(min / big)) * big; v <= max + big * 1e-6; v += big) at.push(trim(v));
  return { big, at };
}

/** The nearest value the control can have. Steps count from the least value, and the ends can always be reached. */
export function snap(v: number, min: number, max: number, step: number): number {
  'worklet';
  if (v >= max) return max;
  if (v <= min) return min;
  // A rule from 1 to 150 in steps of 5 should give 5, 10, 15, not 6, 11, 16.
  const from = step > 1 && min < step && min > 0 ? 0 : min;
  const n = from + Math.round((v - from) / step) * step;
  return Math.min(max, Math.max(min, Math.round(n * 1e6) / 1e6));
}

/** A sensible notch when Forge gives none. */
export const stepOf = (min: number, max: number, step?: number) => step || (max - min <= 2 ? 0.05 : max - min <= 30 ? 0.5 : 1);
