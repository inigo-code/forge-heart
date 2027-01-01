import { favour, removeAll } from '@/lib/folder';
import { added, againJob, forgetJob, jobs, moveJob, stopJob } from '@/lib/jobs';
import { applyInfo, coreValue, imagePayloads, make, payload, readPreset, schemas, send, setCore, setPictures, undoable, upscalePayloads } from '@/lib/make';
import { ask, check, forgeOn, link } from '@/lib/pc';
import { viewing } from '@/lib/pictures';
import type { Seen } from '@/lib/pictures';
import type { Job, Source } from '@/lib/types';
import { changeJob, pageOf, settingsFor } from '@/lib/sync';
import { finishTyping } from '@/lib/typing';
import { many, plain } from '@/lib/words';

import { toMake, ui } from './state';
import { fileUrl } from './ui/files';
import { confirm, tell, tellProblem } from './ui/say';

export const nameOf = (p: Seen) => p.name ?? 'picture.png';
export const infoOf = async (p: Seen) => p.info ?? (await ask<{ info: string }>(`/fh/file/${p.key}?info`)).info;

// ---- Forge itself
export async function power(action: 'start' | 'stop') {
  try {
    await ask(`/fh/forge/${action}`, { method: 'POST', timeout: 40000 });
    await check();
    return true;
  } catch (e) {
    tellProblem(e);
    return false;
  }
}
export const askToStop = () => confirm({ title: 'Stop Forge?', text: jobs.get().list.some((j) => j.state === 'working' || j.state === 'queued') ? 'The one being made stops. What’s waiting goes on once Forge is started again.' : 'Starting it again takes about a minute.', yes: 'Stop Forge', danger: true, onYes: () => void power('stop') });

// ---- Making pictures
/** Why what's on the page can't be made yet. */
function missing(): string | null {
  const m = make.get();
  if (m.page === 'image') {
    if (!m.pictures.length) return 'Choose a picture to work from first.';
    if ((m.mode === 'inpaint' || m.mode === 'inpaint_sketch') && !m.strokes.some((s) => !s.erase) && m.pictures.length === 1) return 'Paint over the part you want changed first.';
    if (m.mode === 'inpaint_upload' && !m.mask) return 'Choose the mask picture first.';
  }
  return m.page === 'upscale' && !m.upscale.pictures.length ? 'Choose a picture to upscale first.' : null;
}
let sending = false;
/** Sends what's on the page. Each picture chosen for Image or Upscale is a job of its own. With Forge off, it starts first. */
export async function generate(): Promise<void> {
  finishTyping();
  const why = missing();
  if (why) return tell(why);
  if (link.get().state === 'off') return tell('Forge Heart isn’t answering. Close this window and open it again.');
  if (link.get().status?.forge.state === 'stopping') return tell('Forge is stopping. Press Generate again in a moment.');
  if (!forgeOn(link.get()) || !schemas.get().txt2img) {
    if (link.get().status?.forge.state === 'off' && !(await power('start'))) return;
    return ui.set({ pending: true });
  }
  if (sending) return;
  sending = true;
  const m = make.get(), kind = m.page === 'text' ? 'txt2img' : m.page === 'image' ? 'img2img' : 'extras';
  const bodies = kind === 'txt2img' ? [payload('txt2img')] : kind === 'img2img' ? imagePayloads() : upscalePayloads(m.upscale), set = settingsFor(kind), sent: Job[] = [];
  try {
    for (const b of bodies) {
      const j = await send(kind, b, set);
      sent.push(j);
    }
  } catch (e) {
    tellProblem(e);
  } finally {
    added(sent);
    sending = false;
    if (sent.length) ui.set({ picked: null, paint: false });
  }
}

// ---- What's in the queue
export const tryAgain = (j: Job) => againJob(j.id).then(() => ui.set({ picked: null, paint: false })).catch(tellProblem);
export const makeNext = (j: Job) => moveJob(j.id, 'first').catch(tellProblem);
export const takeOut = (j: Job) => stopJob(j.id).then(() => tell('Taken out of the queue', 'Undo', () => void moveJob(j.id, 'back').catch(tellProblem))).catch(tellProblem);
/** Make's settings as they were for this one. */
export async function changeIt(j: Job) {
  try {
    const undo = await changeJob(j);
    toMake(pageOf(j.kind));
    tell(undo ? 'Make is set as it was for this one' : 'Make is still set as it was for this one', undo ? 'Undo' : undefined, undo ?? undefined);
    if (j.state === 'failed') { // as on the phone: it's in Make now
      ui.set({ picked: null });
      await forgetJob(j.id).catch(() => {});
    }
  } catch (e) {
    tellProblem(e);
  }
}

// ---- A picture, once it's there
export async function useModel(title: string, name: string) {
  await ask('/fh/settings', { json: { sd_model_checkpoint: title }, timeout: 120000 });
  await Promise.all([check(), readPreset(true)]);
  tell(`${plain(name)} is chosen`);
}
export async function useInfo(text: string) {
  const back = undoable('txt2img'), { model, ok } = applyInfo(text);
  if (!ok) return tell('There are no settings saved in that picture.');
  toMake('text');
  const now = plain(link.get().status?.checkpoint ?? '');
  if (!model || !now || plain(model) === now) return tell('Its settings are on Make', 'Undo', back);
  confirm({
    title: 'Use its model too?', text: `It was made with ${plain(model)}. ${now} is loaded now.`, yes: 'Use its model', no: 'Keep this one',
    onYes: () => void ask<{ title?: string; name: string }[]>('/fh/models/checkpoints').then((all) => {
      const hit = all.find((x) => x.name === model || plain(x.name) === plain(model));
      return hit ? useModel(hit.title ?? hit.name, hit.name) : tell('That model isn’t on this PC any more.');
    }).catch(tellProblem),
  });
}
export const again = (p: Seen) => infoOf(p).then(useInfo).catch(tellProblem);
async function sizeOf(p: Seen) {
  if (p.width && p.height) return { width: p.width, height: p.height };
  const { width, height } = await ask<{ width: number; height: number }>(`/fh/file/${p.key}?info`);
  return { width, height };
}
const sourceOf = async (p: Seen): Promise<Source> => ({ ref: { key: p.key }, ...(await sizeOf(p)) });
/** The prompt and settings go along. The seed doesn't, and how much to change it stays as you had it. */
export async function toImage(p: Seen) {
  try {
    const info = await infoOf(p).catch(() => ''), strength = coreValue('img2img', 'denoising_strength');
    if (info && applyInfo(info, 'img2img', false).ok) setCore('img2img', { denoising_strength: strength ?? null });
    setPictures([await sourceOf(p)]);
    ui.set({ paint: true });
    toMake('image');
  } catch (e) {
    tellProblem(e);
  }
}
export async function toUpscale(p: Seen) {
  try {
    const s = await sourceOf(p);
    make.set((m) => ({ upscale: { ...m.upscale, pictures: [s] } }));
    ui.set({ picked: null, paint: true });
    toMake('upscale');
  } catch (e) {
    tellProblem(e);
  }
}
/** Several at once: each one becomes a job of its own. */
export async function manyToMake(list: Seen[], page: 'image' | 'upscale') {
  try {
    const pictures = await Promise.all(list.map(sourceOf));
    if (page === 'image') setPictures(pictures); else make.set((m) => ({ upscale: { ...m.upscale, pictures } }));
    ui.set({ picked: null, paint: true });
    toMake(page);
  } catch (e) {
    tellProblem(e);
  }
}
export async function favourite(list: Seen[], on: boolean) {
  try {
    await favour(list, on);
    if (list.length > 1) tell(on ? `${many(list.length, 'picture')} added to Favourites` : `${many(list.length, 'picture')} taken out of Favourites`, 'Undo', () => void favourite(list, !on));
  } catch (e) {
    tellProblem(e);
  }
}
export const show = (what: Record<string, string>) => void ask('/fh/show', { json: what }).catch(tellProblem);
export async function copyPicture(key: string) {
  try {
    const blob = await (await fetch(fileUrl(key))).blob();
    const png = blob.type === 'image/png' ? blob : await createImageBitmap(blob).then((b) => { const c = new OffscreenCanvas(b.width, b.height); c.getContext('2d')!.drawImage(b, 0, 0); b.close(); return c.convertToBlob({ type: 'image/png' }); });
    await navigator.clipboard.write([new ClipboardItem({ 'image/png': png })]);
    tell('Picture copied');
  } catch {
    tell('That didn’t work. Try again.');
  }
}
export const copyText = (text: string, said: string) => void navigator.clipboard.writeText(text).then(() => tell(said)).catch(() => tell('That didn’t work. Try again.'));
/** Moves pictures to the Recycle Bin, asking first when there are several. Says whether they went. */
export async function bin(list: Seen[]): Promise<boolean> {
  if (list.length > 1 && !(await new Promise<boolean>((done) => confirm({ title: `Delete ${many(list.length, 'picture')}?`, text: 'They go to the Recycle Bin, so you can still get them back there.', yes: 'Delete', danger: true, onYes: () => done(true), onNo: () => done(false) })))) return false;
  try {
    const keys = list.map((p) => p.key);
    await removeAll(keys);
    const went = new Set(keys);
    ui.set((u) => ({ ...(u.picked && went.has(u.picked) ? { picked: null } : {}) }));
    viewing.set((v) => { const items = v.items.filter((i) => !went.has(i.key)); return { items, at: Math.max(0, Math.min(v.at, items.length - 1)) }; });
    if (!viewing.get().items.length) ui.set({ full: false });
    tell(list.length > 1 ? `${many(list.length, 'picture')} moved to the Recycle Bin` : 'Moved to the Recycle Bin');
    return true;
  } catch (e) {
    tellProblem(e);
    return false;
  }
}
