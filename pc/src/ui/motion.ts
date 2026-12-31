import { useLayoutEffect } from 'react';
import type { RefObject } from 'react';

/** How things move here. What you do all day (changing page, the arrow keys, typing) doesn't move at all. What comes and goes
 * takes under a quarter of a second, starts fast, and leaves faster than it came. The same curve is `--out` in style.css. */
export const OUT = 'cubic-bezier(.23,1,.32,1)';
export const calm = () => matchMedia('(prefers-reduced-motion: reduce)').matches;

/** A still copy of a box that is about to go, over everything and out of reach. */
export function ghost(el: HTMLElement): HTMLElement {
  const copy = el.cloneNode(true) as HTMLElement;
  // A copy forgets what was typed and how far it was scrolled.
  const was = el.querySelectorAll<HTMLElement>('*'), is = copy.querySelectorAll<HTMLElement>('*');
  copy.classList.add('ghost');
  copy.inert = true;
  copy.setAttribute('aria-hidden', 'true');
  document.body.append(copy);
  was.forEach((a, k) => {
    const b = is[k]!;
    if (a.scrollTop) b.scrollTop = a.scrollTop;
    if (a instanceof HTMLInputElement || a instanceof HTMLTextAreaElement) (b as HTMLInputElement).value = a.value;
  });
  return copy;
}
/** Lets a box fade when it goes, instead of vanishing. Nothing waits for it: what's underneath can be used at once. */
export function useLeave(ref: RefObject<HTMLElement | null>, ms = 110) {
  useLayoutEffect(() => {
    const el = ref.current;
    return () => {
      if (!el?.isConnected || calm()) return;
      const copy = ghost(el);
      copy.animate({ opacity: 0 }, { duration: ms, easing: 'ease-out', fill: 'forwards' });
      setTimeout(() => copy.remove(), ms); // by the clock: a window that isn't drawn has no end to its movements
    };
  }, [ref, ms]);
}
/** For a ref: it comes in over what was there. Only as it's added, not each time its page is shown again. */
export const comeIn = (el: HTMLElement | null) => void (el && !calm() && el.animate({ opacity: [0, 1] }, { duration: 320, easing: 'ease-out' }));

/** For a ref on a picture: one that has to be waited for comes in softly, one that's already here is just there. */
export const soft = (el: HTMLImageElement | null) => {
  if (!el || (el.complete && el.naturalWidth)) return;
  el.classList.add('wait');
  const here = () => el.classList.remove('wait');
  el.addEventListener('load', here, { once: true });
  el.addEventListener('error', here, { once: true });
};
