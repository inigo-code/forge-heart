import { useLatest } from '@/lib/latest';
import type { Source } from '@/lib/types';

import { Img, sourceUrl } from '~/ui/files';

/** What was made last, to start from with one press. Nothing made yet: nothing here. */
export function Latest({ onPick }: { onPick: (s: Source) => void }) {
  const all = useLatest(8), list = all.length < 8 ? all.slice(0, 4) : all; // whole rows
  if (!list.length) return null;
  return (
    <div className="lat" role="group" aria-label="Or one you made lately">
      <small>Or one you made lately</small>
      <div>{list.map((s, n) => <button type="button" key={sourceUrl(s)} className="t" aria-label={`Use picture ${n + 1}, ${s.width} by ${s.height}`} title={`${s.width} × ${s.height}`} onClick={() => onPick(s)}><Img src={sourceUrl(s, 240)} /></button>)}</div>
    </div>
  );
}
