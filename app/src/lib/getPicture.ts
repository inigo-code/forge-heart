import { store } from './store';
import type { Source, Stroke } from './types';

type Wanted = { title: string; many: boolean; onPick: (s: Source[]) => void };
/** A picture is wanted: a sheet asks where from (src/ui/pictureSheet.tsx). */
export const wanted = store<{ now: Wanted | null; /** Choosing among the PC's pictures. */ onPc: Wanted | null }>({ now: null, onPc: null });
export const getPicture = (w: { title?: string; many?: boolean; onPick: (s: Source[]) => void }) => wanted.set({ now: { title: w.title ?? 'Choose a picture', many: !!w.many, onPick: w.onPick } });

/** The big page for painting, over anything that has a picture. */
type Painting = { source: Source; strokes: Stroke[]; sketch: boolean; brush: number; onDone: (s: Stroke[]) => void };
export const painting = store<{ now: Painting | null }>({ now: null });
