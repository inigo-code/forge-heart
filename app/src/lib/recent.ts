import { ask } from './pc';
import { store } from './store';

/** A prompt a picture was made with. The PC keeps the last ones, whichever device sent them. */
export type Said = { id: string; prompt: string; negative: string; at: number };
export const recent = store<{ list: Said[] | null; problem: unknown }>({ list: null, problem: null });

export async function readRecent(): Promise<void> {
  try {
    recent.set({ list: await ask<Said[]>('/fh/prompts'), problem: null });
  } catch (problem) {
    recent.set({ problem });
  }
}
/** Takes one out of the list, or all of them. */
export async function forgetPrompts(id: string): Promise<void> {
  await ask(`/fh/prompts/${id}`, { method: 'DELETE' });
  recent.set((r) => ({ list: id === 'all' ? [] : (r.list ?? []).filter((p) => p.id !== id) }));
}
