import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';

const { findPc, pc, roads } = await import('../src/lib/pc.ts');

const HOME = { url: 'http://192.168.1.20:7870', kind: 'home' as const }, AWAY = { url: 'http://100.93.0.1:7870', kind: 'away' as const };
let open: Record<string, string> = {};
globalThis.fetch = (async (url: string) => {
  const name = open[new URL(url).origin];
  if (!name) throw new Error('nobody there');
  return { ok: true, json: async () => ({ app: 'forge-heart-helper', name }) };
}) as unknown as typeof fetch;
beforeEach(() => {
  roads.again();
  pc.set({ name: 'PC', addresses: [HOME, AWAY], at: AWAY.url });
});

test('with both roads open the one through the house is taken, even after Tailscale was used', async () => {
  open = { [HOME.url]: 'PC', [AWAY.url]: 'PC' };
  assert.equal(await findPc([AWAY, HOME], AWAY.url), HOME.url);
  await roads.homeward();
  assert.equal(pc.get().at, HOME.url);
});
test('away from home it stays with Tailscale', async () => {
  open = { [AWAY.url]: 'PC' };
  await roads.homeward();
  assert.equal(pc.get().at, AWAY.url);
});
test('another PC at the same address is not taken for this one', async () => {
  open = { [HOME.url]: 'A friend’s PC', [AWAY.url]: 'PC' };
  await roads.homeward();
  assert.equal(pc.get().at, AWAY.url);
});
test('Tailscale turned off: the house is found at once, and leaving it finds Tailscale', async () => {
  open = { [HOME.url]: 'PC' };
  await roads.moved();
  assert.equal(pc.get().at, HOME.url);
  open = { [AWAY.url]: 'PC' };
  await roads.moved();
  assert.equal(pc.get().at, AWAY.url);
});
