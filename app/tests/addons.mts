import { SCRIPT, scenes, sending } from '../src/addons/inigo/state.ts';

export const ADDONS = [{ script: SCRIPT, sending: (...a: Parameters<typeof sending>) => sending(...a), shared: { get: () => scenes.get(), set: (v: object) => scenes.set(v), on: (f: () => void) => scenes.on(f) } }];
