import { ask } from './pc';
import { store } from './store';
import type { Field, Value } from './types';

export type Setting = Field & { key: string };
export type Section = { title: string; fields: Setting[] };
export const settings = store<{ list: Section[] | null; problem: unknown }>({ list: null, problem: null });

export async function readSettings() {
  settings.set({ problem: null });
  await ask<Section[]>('/fh/settings', { timeout: 60000 }).then((list) => settings.set({ list })).catch((problem) => settings.set({ problem }));
}
/** Shows the new value at once, and puts the old one back if Forge won't have it. */
export async function changeSetting(key: string, value: Value) {
  const put = (v: Value, extra: Partial<Setting> = {}) => settings.set((s) => ({ list: s.list?.map((x) => ({ ...x, fields: x.fields.map((f) => (f.key === key ? { ...f, value: v, ...extra } : f)) })) ?? null }));
  const f = settings.get().list?.flatMap((s) => s.fields).find((x) => x.key === key);
  if (!f) return;
  put(f.secret ? '' : value, f.secret ? { filled: true } : {});
  try {
    const got = await ask<Record<string, Value>>('/fh/settings', { json: { [key]: value }, timeout: 60000 });
    if (key in got) put(got[key]!);
  } catch (e) {
    put(f.value, { filled: f.filled });
    throw e;
  }
}
export const titleOf = (t: string) => (t === 'Other' ? 'General' : t);
