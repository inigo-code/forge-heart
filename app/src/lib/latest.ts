import { useEffect, useMemo } from 'react';

import { jobs } from './jobs';
import { make } from './make';
import { Problem, ask } from './pc';
import { removed } from './pictures';
import type { Source } from './types';

/** The pictures made last, newest first, to go on from without looking for them. */
export function useLatest(most: number): Source[] {
  const list = jobs.useValue((j) => j.list), out = removed.useValue((r) => r.keys);
  return useMemo(() => {
    const got = new Map<string, Source>();
    for (const p of list.flatMap((j) => j.images)) if (got.size < most && !out.has(p.key) && p.width && p.height) got.set(p.key, { ref: { key: p.key }, width: p.width, height: p.height });
    return [...got.values()];
  }, [list, out, most]);
}

/** Only a clear answer counts. A PC that can't be asked just now may well still have it. */
const isGone = (s: Source) =>
  ask('key' in s.ref ? `/fh/file/${s.ref.key}?info` : `/fh/upload/${s.ref.upload}?w=160`).then(() => false, (e: unknown) => e instanceof Problem && e.code === 'gone');

/**
 * Make remembers what it was set to for longer than the PC keeps a picture that was sent to it, and pictures get deleted.
 * One that's gone is taken out, instead of leaving an empty frame that nothing can be made from.
 */
export function useGone(/** The same one every time. */ say: () => void) {
  const pictures = make.useValue((m) => m.pictures), mask = make.useValue((m) => m.mask), ups = make.useValue((m) => m.upscale.pictures);
  useEffect(() => {
    const all = [...new Set([...pictures, ...ups, ...(mask ? [mask] : [])])].slice(0, 60);
    let live = true;
    void Promise.all(all.map(async (s) => ((await isGone(s)) ? s : null))).then((found) => {
      const gone = new Set(found.filter((s) => s !== null).map((s) => JSON.stringify(s.ref)));
      if (!live || !gone.size) return;
      const here = (s: Source) => !gone.has(JSON.stringify(s.ref));
      make.set((m) => ({
        pictures: m.pictures.filter(here), mask: m.mask && here(m.mask) ? m.mask : null, upscale: { ...m.upscale, pictures: m.upscale.pictures.filter(here) },
        // What was painted belongs to the picture it was painted on.
        ...(m.pictures[0] && !here(m.pictures[0]) ? { strokes: [] } : {}),
      }));
      say();
    });
    return () => void (live = false);
  }, [pictures, mask, ups, say]);
}
