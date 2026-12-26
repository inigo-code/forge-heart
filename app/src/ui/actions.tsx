import { useState } from 'react';
import { ActivityIndicator, View } from 'react-native';

import { saveToPhone, share } from '@/lib/files';
import { favour } from '@/lib/folder';
import { goMake } from '@/lib/goMake';
import { applyInfo, coreValue, make, setCore, setPictures, undoable } from '@/lib/make';
import { ask, link } from '@/lib/pc';
import { isFav } from '@/lib/pictures';
import type { Seen } from '@/lib/pictures';
import { many, plain } from '@/lib/words';

import { Icon, Press, T } from './parts';
import type { IconName } from './parts';
import { confirm, tell, tellProblem } from './say';
import { useC } from './theme';

const nameOf = (p: Seen) => p.name ?? `${p.key.slice(-12)}.png`;

/** The settings Forge wrote into the picture. */
export const infoOf = async (p: Seen) => p.info ?? (await ask<{ info: string }>(`/fh/file/${p.key}?info`)).info;

export async function again(p: Seen) {
  const text = await infoOf(p), back = undoable('txt2img');
  const { model, ok } = applyInfo(text);
  if (!ok) return tell('There are no settings saved in that picture.');
  goMake('text');
  const now = plain(link.get().status?.checkpoint ?? '');
  if (model && now && plain(model) !== now)
    confirm({
      title: 'Use its model too?', text: `It was made with ${plain(model)}. ${now} is loaded now.`, yes: 'Use its model', no: 'Keep this one',
      onYes: () => void ask<{ title?: string; name: string }[]>('/fh/models/checkpoints').then((all) => {
        const hit = all.find((x) => x.name === model || plain(x.name) === plain(model));
        if (!hit) return tell('That model isn’t on your PC any more.');
        return ask('/fh/settings', { json: { sd_model_checkpoint: hit.title }, timeout: 120000 }).then(() => tell(`${plain(model)} is chosen`));
      }).catch(tellProblem),
    });
  else tell('Its settings are on Make', 'Undo', back);
}
/** The picture's real size, which its saved settings don't say once it was enlarged. */
export async function sizeOf(p: Seen): Promise<{ width: number; height: number }> {
  if (p.width && p.height) return { width: p.width, height: p.height };
  const r = await ask<{ width: number; height: number }>(`/fh/file/${p.key}?info`);
  return { width: r.width, height: r.height };
}
/** As on the desktop, the prompt and settings go along. The seed doesn't, and how much to change it stays as you had it. */
export async function toImage(p: Seen) {
  const info = await infoOf(p).catch(() => ''), strength = coreValue('img2img', 'denoising_strength');
  if (info && applyInfo(info, 'img2img', false).ok) setCore('img2img', { denoising_strength: strength ?? null });
  setPictures([{ ref: { key: p.key }, ...(await sizeOf(p)) }]);
  goMake('image');
}
export async function toUpscale(p: Seen) {
  const s = await sizeOf(p);
  make.set((m) => ({ upscale: { ...m.upscale, pictures: [{ ref: { key: p.key }, ...s }] } }));
  goMake('upscale');
}
export const send = (p: Seen) => share(p.key, nameOf(p));
export async function keep(p: Seen) {
  tell((await saveToPhone(p.key, nameOf(p))) ? 'Saved to this phone’s gallery' : NOT_ALLOWED);
}
const NOT_ALLOWED = 'Android didn’t allow it. You can allow photos for Forge Heart in your phone’s settings.';
/** Several, one after another. Says whether all of them are on this phone now. */
export async function keepAll(list: Seen[]): Promise<boolean> {
  for (const [n, p] of list.entries()) {
    if (list.length > 1) tell(`Saving ${n + 1} of ${list.length}`);
    if (!(await saveToPhone(p.key, nameOf(p)))) return tell(NOT_ALLOWED), false;
  }
  tell(`${many(list.length, 'picture')} saved to this phone’s gallery`);
  return true;
}
export async function star(p: Seen) {
  const on = !isFav(p);
  await favour([p], on);
  tell(on ? 'Added to Favourites' : 'Taken out of Favourites');
}

/** What can be done with a picture, each named under its sign. */
export function Actions({ items }: { items: { icon: IconName; filled?: boolean; label: string; onPress: () => void | Promise<unknown> }[] }) {
  const c = useC();
  const [busy, setBusy] = useState<string | null>(null);
  return (
    <View style={{ flexDirection: 'row', paddingHorizontal: 8, paddingVertical: 4 }}>
      {items.map((a) => (
        <Press key={a.label} disabled={!!busy} accessibilityLabel={a.label} style={{ flex: 1, alignItems: 'center', gap: 5, paddingVertical: 9, minHeight: 58, opacity: 1 }}
          onPress={() => {
            const r = a.onPress();
            if (!r) return;
            setBusy(a.label);
            r.catch(tellProblem).finally(() => setBusy(null));
          }}>
          {busy === a.label ? <ActivityIndicator size={24} color={c.act} /> : <Icon name={a.icon} filled={a.filled} color={a.filled ? c.act : undefined} />}
          <T v="tab" maxFontSizeMultiplier={1.2} numberOfLines={1}>{a.label}</T>
        </Press>
      ))}
    </View>
  );
}
