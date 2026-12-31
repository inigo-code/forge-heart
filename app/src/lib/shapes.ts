/** The sizes a model is at home in, from the tallest shape to the widest. The names are how such shapes are usually called. */
export type Shape = { name: string; width: number; height: number };
const of = (list: [string, number, number][]): Shape[] => list.map(([name, width, height]) => ({ name, width, height }));
export const SHAPES = {
  large: of([['9:16', 768, 1344], ['2:3', 832, 1216], ['3:4', 896, 1152], ['1:1', 1024, 1024], ['4:3', 1152, 896], ['3:2', 1216, 832], ['16:9', 1344, 768]]),
  small: of([['2:3', 512, 768], ['4:5', 512, 640], ['1:1', 512, 512], ['5:4', 640, 512], ['3:2', 768, 512]]),
};
/** How large to draw a shape so that all of them look equally heavy side by side: the same area, not the same side. */
export function drawn(s: { width: number; height: number }, side: number): { width: number; height: number } {
  const k = side / Math.sqrt(s.width * s.height);
  return { width: Math.round(s.width * k), height: Math.round(s.height * k) };
}
