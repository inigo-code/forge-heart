import { useEffect, useState } from 'react';

import { ask } from '@/lib/pc';
import type { Source } from '@/lib/types';

import { soft } from './motion';
import { tellProblem } from './say';

/** The cookie that came with the page lets pictures in; it opens nothing else. */
export const fileUrl = (key: string, w?: number) => `/fh/file/${key}${w ? `?w=${w}` : ''}`;
export const cardUrl = (kind: string, name: string, w = 480) => `/fh/models/${kind}/preview?name=${encodeURIComponent(name)}&w=${w}`;
export const sourceUrl = (s: Pick<Source, 'ref'>, w?: number) => ('key' in s.ref ? fileUrl(s.ref.key, w) : `/fh/upload/${s.ref.upload}${w ? `?w=${w}` : ''}`);

/** Hands pictures from this PC's folders to Forge. */
export async function sendFiles(files: Iterable<File>): Promise<Source[]> {
  const out: Source[] = [];
  for (const f of files) {
    if (!f.type.startsWith('image/')) continue;
    const got = await ask<{ upload: string; width: number; height: number }>('/fh/upload', { body: f, timeout: 60000 });
    out.push({ ref: { upload: got.upload }, width: got.width, height: got.height });
  }
  return out;
}
export function addPictures(then: (s: Source[]) => void, many = true) {
  const box = Object.assign(document.createElement('input'), { type: 'file', accept: 'image/*', multiple: many });
  box.onchange = () => void sendFiles(box.files ?? []).then((s) => s.length && then(s)).catch(tellProblem);
  box.click();
}

/** A picture dragged from the list or the gallery carries this. */
export const DRAG = 'application/x-forge-heart';
export const drag = (p: { key: string; width?: number; height?: number }) => ({ draggable: true, onDragStart: (e: React.DragEvent) => { e.dataTransfer.setData(DRAG, JSON.stringify(p)); e.dataTransfer.effectAllowed = 'copy'; } });

/** Reads a picture's address again if it was there and then went. */
export function Img({ src, alt = '', className, style, onGone }: { src: string; alt?: string; className?: string; style?: React.CSSProperties; onGone?: () => void }) {
  const [bad, setBad] = useState('');
  useEffect(() => setBad(''), [src]);
  return bad === src ? null : <img key={src} ref={soft} src={src} alt={alt} className={className} style={style} loading="lazy" decoding="async" draggable={false} onError={() => { setBad(src); onGone?.(); }} />;
}
