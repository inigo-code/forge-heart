import { Directory, File, Paths, UploadType } from 'expo-file-system';
import * as MediaLibrary from 'expo-media-library';
import * as Sharing from 'expo-sharing';

import { Problem, headers, onPc } from './pc';
import type { Source } from './types';
import { idOf } from './words';

/** Sends one of this phone's pictures to the PC, where it's kept for three days. */
export async function sendPicture(uri: string): Promise<Source> {
  const r = await new File(uri).upload(onPc('/fh/upload').uri, { uploadType: UploadType.BINARY_CONTENT, httpMethod: 'POST', headers: { ...headers(), 'Content-Type': 'application/octet-stream' } }).catch(() => {
    throw new Problem('offline');
  });
  const got = JSON.parse(r.body || '{}') as { upload?: string; width: number; height: number; problem?: string };
  if (!got.upload) throw new Problem(got.problem ?? 'unknown');
  return { ref: { upload: got.upload }, width: got.width, height: got.height, uri };
}

/** Pictures brought here to be saved or shared are kept only until the app is next opened. */
export function tidy() {
  try {
    const dir = new Directory(Paths.cache, 'pictures');
    if (dir.exists) dir.delete();
  } catch {
    // Something still has one open. There's always a next time.
  }
}

/** The picture itself, at full size and with its settings still inside, brought to this phone. */
async function bring(key: string, name: string): Promise<File> {
  // Forge gives two pictures the same name when they share a seed and a number, so each has a folder of its own.
  const dir = new Directory(Paths.cache, 'pictures', idOf(key));
  if (!dir.exists) dir.create({ intermediates: true });
  const to = new File(dir, name.replace(/[^\w.-]+/g, '_'));
  if (to.exists && to.size) return to;
  return File.downloadFileAsync(onPc(`/fh/file/${key}`).uri, to, { headers: headers(), idempotent: true }).catch(() => {
    throw new Problem('offline');
  });
}
const TYPES: Record<string, string> = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', avif: 'image/avif', gif: 'image/gif', mp4: 'video/mp4', webm: 'video/webm' };

export async function share(key: string, name: string) {
  const f = await bring(key, name);
  await Sharing.shareAsync(f.uri, { mimeType: TYPES[name.split('.').pop()!.toLowerCase()] ?? 'image/png', dialogTitle: 'Share this picture' });
}
export async function saveToPhone(key: string, name: string): Promise<boolean> {
  const may = await MediaLibrary.requestPermissionsAsync(true, ['photo']);
  if (!may.granted) return false;
  await MediaLibrary.Asset.create((await bring(key, name)).uri);
  return true;
}
