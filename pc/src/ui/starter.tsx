import { link } from '@/lib/pc';

import { power } from '../acts';
import { B, Spin } from './parts';

/** Where there is nothing to show until Forge is on, the way to get there. */
export function Starter() {
  const state = link.useValue((l) => l.status?.forge.state);
  return state === 'starting' ? <Spin /> : state === 'off' ? <B l onClick={() => void power('start')}>Start Forge</B> : null;
}
