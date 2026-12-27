import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';

import { Problem } from '@/lib/pc';
import { store } from '@/lib/store';
import { JOB, say as sayPhone } from '@/lib/words';

import { B } from './parts';

/** Reasons that need other words on the PC than on the phone. */
const HERE: Record<string, string> = {
  offline: 'Forge Heart isn’t answering. Close this window and open it again.',
  'forge-off': 'Forge isn’t running. Start it first.',
  'forge-error': 'Forge didn’t answer. Try again in a moment.',
  'no-forge': 'Forge isn’t in its folder any more. Say where it is on the Forge page.',
  'not-forge': 'Forge isn’t in that folder. It’s the one with webui-user.bat in it.', 'other-forge': 'That’s another kind of Forge. Forge Heart works with Forge Neo.',
  'many-forges': 'There’s more than one Forge in that folder. Open it and choose one of them.', 'forge-on': 'Stop Forge first, then choose another one.',
  'no-net': 'No connection. Check your internet and try again.',
  'no-key': 'Civitai needs your key first.',
  'bad-key': 'Civitai didn’t accept that key. Copy it again from your account there.',
  busy: 'It’s busy with something else. Try again in a moment.',
  'not-allowed': 'Its maker lets only some accounts download this one. Open its page on Civitai to see why.',
  'not-allowed-here': 'Windows wasn’t allowed to do it. Try again and choose Yes.',
  'not-there': 'It isn’t there any more.',
  'not-safe': 'That model comes only in a format that can hide programs, so it wasn’t downloaded.',
  damaged: 'The file arrived damaged and was thrown away. Try again.',
  'have-it': 'You already have that one.',
  'bad-address': 'That isn’t an address an extension can come from. It should start with https://',
  'no-git': 'Git isn’t on this PC, and Forge needs it to add extensions.',
  'changed-here': 'It was changed by hand on this PC, so it can’t be updated by itself.',
  'in-use': 'Another program is using its files. Stop Forge, then try again.',
  blocked: 'Windows or a virus checker stopped it. Allow it there, then try again.',
  'no-room': 'There isn’t enough room on that drive.',
  disk: 'That drive couldn’t be written to.',
  'bad-folder': 'Choose a folder of its own, with plain letters in its name, outside Windows and Program Files.',
  'not-empty': 'There is already something in that folder. Choose an empty one.',
  tuning: 'The speed check is using Forge. Wait for it, or stop it under Tune for this PC.',
  making: 'Wait for the pictures being made, or stop them first.',
  'not-ours': 'Only a Forge that was installed from here can be removed from here.',
  'adults-only': JOB['adults-only'][1],
  'only-here': 'That can only be done on the PC itself.',
};
/** Some of what the helper does needs the internet, and then "offline" means that instead. */
export const say = (e: unknown, net = false): string => (e instanceof Problem ? (HERE[net && e.code === 'offline' ? 'no-net' : e.code] ?? sayPhone(e)) : sayPhone(e));
export const jobProblem = (p?: keyof typeof JOB): [string, string] => (p === 'interrupted' ? ['Interrupted', 'The PC restarted while this one was being made. Try it again when you’re ready.'] : p === 'lost' ? ['Forge stopped partway', 'Start it again, then try once more.'] : p === 'memory' ? ['Out of graphics memory', 'Try a smaller size or fewer pictures at once, or free the memory on the Forge page.'] : p === 'space' ? ['No room left on the drive', 'Make some room on the drive with your pictures, then try again.'] : p === 'missing' ? ['Something it needs is missing', 'A model or an upscaler it names isn’t on this PC. Choose another and try again.'] : p === 'adults-only' ? JOB[p] : p === 'picture' ? ['The picture to work from is gone', 'Choose it again, then try once more.'] : ['Forge couldn’t make this one', 'Change a setting and try again.']);

type Ask = { title: string; text?: ReactNode; yes: string; no?: string; danger?: boolean; onYes: () => void; onNo?: () => void };
const now = store<{ told: { n: number; text: string; act?: string; on?: () => void } | null; ask: Ask | null }>({ told: null, ask: null });
let n = 0;
export const tell = (text: string, act?: string, on?: () => void) => now.set({ told: { n: ++n, text, act, on } });
export const tellProblem = (e: unknown) => tell(say(e));
export const tellNet = (e: unknown) => tell(say(e, true));
export const confirm = (ask: Ask) => now.set({ ask });

export function Says() {
  const { told, ask } = now.useValue((s) => s);
  const [over, hold] = useState(0), held = over === told?.n; // the one under the pointer stays; the next one is timed anew
  useEffect(() => {
    if (!told || held) return;
    const t = setTimeout(() => now.set({ told: null }), told.act ? 7000 : 2600 + told.text.length * 35);
    return () => clearTimeout(t);
  }, [told, held]);
  return (
    <>
      <div role="status" aria-live="polite">
        {told ? (
          <div className="toast" key={told.n} onPointerEnter={() => hold(told.n)} onPointerLeave={() => hold(0)}>
            <span>{told.text}</span>
            {told.act ? <B onClick={() => { told.on?.(); now.set({ told: null }); }}><span className="lit">{told.act}</span></B> : null}
          </div>
        ) : null}
      </div>
      {ask ? <Dialog title={ask.title} onClose={() => { now.set({ ask: null }); ask.onNo?.(); }}>
        {ask.text ? <p>{ask.text}</p> : <div style={{ height: 18 }} />}
        <div className="q2">
          <B q onClick={() => { now.set({ ask: null }); ask.onNo?.(); }}>{ask.no ?? 'Cancel'}</B>
          <B l={!ask.danger} q={ask.danger} danger={ask.danger} autoFocus onClick={() => { now.set({ ask: null }); ask.onYes(); }}>{ask.yes}</B>
        </div>
      </Dialog> : null}
    </>
  );
}

export function Dialog({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: number }) {
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const before = document.activeElement as HTMLElement | null;
    if (!box.current?.contains(document.activeElement)) (box.current?.querySelector<HTMLElement>('input,textarea,button') ?? box.current)?.focus();
    return () => before?.focus?.();
  }, []);
  return (
    <div className="veil" onPointerDown={(e) => e.target === e.currentTarget && onClose()}
      onKeyDown={(e) => {
        e.stopPropagation();
        if (e.key === 'Escape') onClose();
        if (e.key !== 'Tab') return;
        const all = [...(box.current?.querySelectorAll<HTMLElement>('button:not(:disabled),input,textarea,a[href]') ?? [])], first = all[0], last = all.at(-1);
        if (e.shiftKey ? document.activeElement === first : document.activeElement === last) { e.preventDefault(); (e.shiftKey ? last : first)?.focus(); }
      }}>
      <div className="dlg scroll" role="dialog" aria-modal="true" aria-label={title} ref={box} tabIndex={-1} style={wide ? { width: `min(${wide}px, 92vw)` } : undefined}><h2>{title}</h2>{children}</div>
    </div>
  );
}
