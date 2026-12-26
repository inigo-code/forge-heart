import { useEffect, useRef } from 'react';

const open = new Set<() => void>();
/** What's being typed counts from now on. Asked for before a picture is made: touching Generate doesn't leave the box. */
export const finishTyping = () => [...open].forEach((f) => f());

/** A box sends what was typed in it when you leave it. `end` also runs when the box goes away with your words still in it. */
export function useTyping(typing: boolean, end: () => void) {
  const last = useRef(end);
  useEffect(() => {
    last.current = end;
  });
  useEffect(() => {
    if (!typing) return;
    const f = () => last.current();
    open.add(f);
    return () => void open.delete(f);
  }, [typing]);
  useEffect(() => {
    const f = () => last.current();
    return f;
  }, []);
}
