import { router } from 'expo-router';
import type { Href } from 'expo-router';

let last = 0;
/** Opens a page. A second touch before the first page has come up opens nothing, or two would lie on top of each other.
 * `ready` hands the page what it shows, only when it does open. */
export function go(href: Href, ready?: () => void) {
  const now = Date.now();
  if (now - last < 600) return;
  last = now;
  ready?.();
  router.push(href);
}
