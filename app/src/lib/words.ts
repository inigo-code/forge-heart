import { Problem, link } from './pc';
import type { Drive, Job, Status } from './types';

/** Every reason something didn't work, in plain words. Nothing technical is ever shown. */
const WORDS: Record<string, string> = {
  offline: 'No connection. Check your internet and try again.',
  'no-pc': 'Your PC didn’t answer. Check that it’s on, and that this phone is on the same Wi-Fi or on Tailscale.',
  'wrong-code': 'That code didn’t match. Check the numbers on your PC, they change every ten minutes.',
  unpaired: 'This phone isn’t paired with your PC any more.',
  'forge-off': 'Forge isn’t running. Start it from the Forge tab.',
  'forge-error': 'Forge didn’t answer. Try again in a moment.',
  'no-forge': 'Forge wasn’t found on your PC. Open Forge Heart there to say where it is.',
  'not-running': 'Forge is already off.',
  gone: 'That isn’t on your PC any more.',
  refused: 'Forge didn’t accept that.',
  'too-big': 'That picture is too big to send. The limit is 60 MB.',
  'not-a-picture': 'That file isn’t a picture Forge can read.',
  'no-picture': 'Choose a picture first.',
  'no-info': 'There are no settings saved in that picture.',
  'no-room': 'There’s no room left on your PC’s drive. Make some there, then try again.',
  'no-key': 'Civitai needs a key first. Give it one in Forge Heart on your PC, under Models.',
  'bad-key': 'Civitai doesn’t accept your key any more. Give it a new one in Forge Heart on your PC, under Models.',
  busy: 'It’s busy with something else. Try again in a moment.',
  'site-busy': 'Civitai is busy just now. Try again in a moment.',
  'not-allowed': 'Its maker lets only some accounts download this one. Open its page on Civitai to see why.',
  'not-there': 'It isn’t there any more.',
  'not-safe': 'That model comes only in a format that can hide programs, so it wasn’t downloaded.',
  damaged: 'The file arrived damaged and was thrown away. Try again.',
  'have-it': 'You already have that one.',
  disk: 'That drive couldn’t be written to.',
  'adults-only': 'Choose an adult character for that Inigo scene, or use an everyday scene.',
};
export const FAILED = 'That didn’t work. Try again.';

export const say = (e: unknown): string => (e instanceof Problem ? (WORDS[e.code] ?? FAILED) : FAILED);

export const JOB: Record<NonNullable<Job['problem']>, [string, string]> = {
  memory: ['Out of graphics memory', 'Try a smaller size or fewer pictures at once, or free the memory on the Forge tab.'],
  space: ['No room left on your PC', 'Make some room on the drive with your pictures, then try again.'],
  missing: ['Something it needs is missing', 'A model or an upscaler it names isn’t on your PC. Choose another and try again.'],
  lost: ['Forge stopped partway', 'Start it again on the Forge tab, then try once more.'],
  interrupted: ['Your PC restarted during this one', 'Try it again when you’re ready.'],
  picture: ['The picture to work from is gone', 'Choose it again. Pictures from your phone are kept on the PC for three days.'],
  'adults-only': ['Choose an adult character', 'Revealing Inigo scenes are limited to characters on the adult allow-list. Choose another character or use an everyday scene.'],
  unknown: ['Forge couldn’t make this one', 'Change a setting and try again. The PC keeps the details in Forge’s own window.'],
};

/** A drive by its letter. One on the network has a long address instead, which says nothing to anyone. */
export const driveName = (d: { drive: string }) => (/^[A-Z]:/i.test(d.drive) ? `drive ${d.drive[0]!.toUpperCase()}` : 'the drive with your pictures');
export const spaceNote = (d: Drive, here = false): string => {
  const name = driveName(d);
  return d.full ? `${name[0]!.toUpperCase()}${name.slice(1)} is full. The queue goes on once there’s room.` : d.low ? `Room is running low. Deleted pictures still take some until ${here ? 'the' : 'the PC’s'} Recycle Bin is emptied.` : '';
};

/** What takes the room on the PC. */
export type Part = { id: 'pictures' | 'models' | 'forge' | 'own' | 'bin'; size: number; on?: { drive: string; size: number }[] };
export const PARTS: Record<Part['id'], [string, string]> = {
  pictures: ['Pictures', 'Everything Forge has made and kept'],
  models: ['Models', 'Checkpoints, LoRAs and the rest'],
  forge: ['Forge', 'The program and what it needs to run'],
  own: ['Forge Heart', 'It keeps itself small'],
  bin: ['Recycle Bin', 'Deleted pictures stay here until it’s emptied'],
};
export const partNote = (p: Part) => ((p.on?.length ?? 0) > 1 ? p.on!.map((o) => `${size(o.size)} on ${driveName(o)}`).join(', ') : PARTS[p.id][1]);

/** Why nothing in the queue is being made, when that isn't just its turn. */
export function held(status: Status | null, here = false): { title: string; text: string } | null {
  if (status?.drive?.full) return { title: 'Waiting for room', text: spaceNote(status.drive, here) };
  const state = status?.forge.state;
  return !state || state === 'on' ? null : { title: 'Waiting for Forge', text: state === 'starting' ? 'It’s starting. The queue goes on by itself.' : 'The queue goes on once Forge is started.' };
}

export const pcName = () => link.get().status?.name ?? 'your PC';

export const many = (n: number, one: string, more = `${one}s`) => `${n.toLocaleString('en')} ${n === 1 ? one : more}`;

export function ago(at: number): string {
  const s = Date.now() / 1000 - at;
  if (s < 60) return 'Just now';
  if (s < 3600) return `${Math.floor(s / 60)} min ago`;
  const then = new Date(at * 1000), today = new Date();
  const days = Math.round((new Date(today.toDateString()).getTime() - new Date(then.toDateString()).getTime()) / 864e5);
  if (days === 0) return many(Math.floor(s / 3600), 'hour') + ' ago';
  return dayName(at);
}

// A folder has hundreds of pictures from the same few days, and writing out a date is slow on a phone.
const names = new Map<number, string>();
let named = 0;
const dayOf = (d: Date) => Date.UTC(d.getFullYear(), d.getMonth(), d.getDate()) / 864e5;
export function dayName(at: number): string {
  const then = new Date(at * 1000), today = new Date(), day = dayOf(then), now = dayOf(today);
  if (now !== named) {
    names.clear();
    named = now;
  }
  let name = names.get(day);
  if (name === undefined) names.set(day, (name = writeDay(then, now - day)));
  return name;
}
function writeDay(then: Date, days: number): string {
  if (days <= 0) return 'Today';
  if (days === 1) return 'Yesterday';
  if (days < 7) return then.toLocaleDateString('en-GB', { weekday: 'long' });
  // In January, "25 December" can only be last month's: the year is said once a day could be mistaken for another.
  return then.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', ...(days < 300 ? {} : { year: 'numeric' }) });
}

export function took(s: number): string {
  if (s < 60) return `${Math.max(1, Math.round(s))} s`;
  const m = Math.floor(s / 60), r = Math.round(s % 60);
  return r && m < 10 ? `${m} min ${r} s` : `${m} min`;
}

export function left(s: number): string {
  if (s < 5) return 'A few seconds left';
  if (s < 55) return `About ${Math.round(s / 5) * 5} seconds left`;
  if (s < 90) return 'About a minute left';
  return `About ${Math.round(s / 60)} minutes left`;
}

export const size = (bytes: number) => (bytes > 1e9 ? `${(bytes / 1073741824).toFixed(1)} GB` : `${Math.max(1, Math.round(bytes / 1048576))} MB`);
export const plain = (file: string) => file.replace(/\s*\[[0-9a-f]+\]$/i, '').replace(/\.(safetensors|ckpt|gguf|pt|pth|bin)$/i, '').replace(/\.fp16$/i, '').replace(/_/g, ' ');
/** A number as a person writes it: 0.30000000000000004 is 0.3. */
export const num = (n: unknown) => (typeof n === 'number' ? String(Number(n.toFixed(4))) : String(n ?? ''));

/** A short name for a picture's place on the PC. */
export function idOf(key: string): string {
  let a = 5381, b = 52711;
  for (let i = 0; i < key.length; i++) {
    a = (a * 33) ^ key.charCodeAt(i);
    b = (b * 31) ^ key.charCodeAt(i);
  }
  return (a >>> 0).toString(36) + (b >>> 0).toString(36);
}
