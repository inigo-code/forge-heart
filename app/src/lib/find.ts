import * as Network from 'expo-network';
import { PermissionsAndroid, Platform } from 'react-native';

import type { Address } from './types';

const PORT = 7870;
/** Set only while building, to reach a helper on another port. */
const DEV = process.env.EXPO_PUBLIC_PC;

/** From Android 17, an app may not talk to the home network until you allow it. */
export async function mayLookAround(): Promise<boolean> {
  if (Platform.OS !== 'android' || Number(Platform.Version) < 37) return true;
  const p = PermissionsAndroid.PERMISSIONS.ACCESS_LOCAL_NETWORK;
  if (await PermissionsAndroid.check(p)) return true;
  return (await PermissionsAndroid.request(p)) === 'granted';
}

const asks = (url: string, ms: number, name?: string) => {
  const stop = new AbortController();
  const t = setTimeout(() => stop.abort(), ms);
  return fetch(`${url}/fh/hello`, { signal: stop.signal })
    .then(async (r) => { const is = r.ok ? ((await r.json()) as { app?: string; name?: string }) : null; return is?.app === 'forge-heart-helper' && (!name || is.name === name); })
    .catch(() => false)
    .finally(() => clearTimeout(t));
};

/** Asks every address on this Wi-Fi whether Forge Heart is there, so a typed code needs nothing else. */
export async function search(name?: string): Promise<Address[]> {
  if (DEV && (await asks(DEV, 3000))) return [{ url: DEV, kind: 'home' }];
  const ip = await Network.getIpAddressAsync().catch(() => '');
  const m = /^(\d+\.\d+\.\d+)\.(\d+)$/.exec(ip);
  // With Tailscale on, Android gives Tailscale's number here, and there is no Wi-Fi to look through.
  if (!m || /^(0|100)\./.test(ip)) return [];
  // The likeliest first: numbers near this phone's own, and the low ones a router gives out.
  const me = Number(m[2]);
  const order = Array.from({ length: 254 }, (_, k) => k + 1).filter((n) => n !== me).sort((a, b) => Math.min(a, Math.abs(a - me)) - Math.min(b, Math.abs(b - me)));
  const found: Address[] = [];
  let next = 0;
  await Promise.all(
    Array.from({ length: 48 }, async () => {
      while (next < order.length && !found.length) {
        const url = `http://${m[1]}.${order[next++]}:${PORT}`;
        if (await asks(url, 1600, name)) found.push({ url, kind: 'home' });
      }
    }),
  );
  return found;
}

/** What a person types from the PC's screen, as an address: "192.168.1.20" is enough. */
export function addressFrom(text: string): Address | null {
  const m = /^(?:https?:\/\/)?([\w.-]+)(?::(\d{2,5}))?\/?$/.exec(text.trim());
  if (!m || !/[.\d]/.test(m[1]!)) return null;
  return { url: `http://${m[1]}:${m[2] ?? PORT}`, kind: /^100\.|\.ts\.net$/.test(m[1]!) ? 'away' : 'home' };
}

/** The square the PC shows: forgeheart://pair?code=12345678&at=http%3A%2F%2F192.168.1.20%3A7870 */
export function fromSquare(text: string): { code: string; addresses: Address[] } | null {
  const m = /^forgeheart:\/\/pair\?(.*)$/.exec(text.trim());
  if (!m) return null;
  const parts = m[1]!.split('&').map((p) => p.split('=') as [string, string]);
  const code = parts.find((p) => p[0] === 'code')?.[1] ?? '';
  const addresses = parts.flatMap(([k, v]) => { const a = k === 'at' && v ? addressFrom(decodeURIComponent(v)) : null; return a ? [a] : []; });
  return /^\d{8}$/.test(code) && addresses.length ? { code, addresses } : null;
}
