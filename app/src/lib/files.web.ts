import { Problem, ask, headers, onPc } from './pc';
import type { Source } from './types';

// The preview in a browser. The app itself uses files.ts.
export async function sendPicture(uri: string): Promise<Source> {
  const got = await ask<{ upload: string; width: number; height: number }>('/fh/upload', { body: await (await fetch(uri)).blob(), timeout: 60000 });
  return { ref: { upload: got.upload }, width: got.width, height: got.height, uri };
}
export async function share(key: string, name: string) {
  const r = await fetch(onPc(`/fh/file/${key}`).uri, { headers: headers() });
  if (!r.ok) throw new Problem('gone');
  const a = Object.assign(document.createElement('a'), { href: URL.createObjectURL(await r.blob()), download: name });
  a.click();
}
export const saveToPhone = async (key: string, name: string) => (await share(key, name), true);
