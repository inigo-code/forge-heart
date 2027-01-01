import { Image } from 'expo-image';
import { useState } from 'react';
import { View } from 'react-native';
import { useShallow } from '@/lib/shallow';

import { added, againJob, busy, jobs } from '@/lib/jobs';
import { imagePayloads, make, payload, readSchemas, schemas, send, upscalePayloads } from '@/lib/make';
import type { Page as MakePage } from '@/lib/make';
import { forgeOn, link, pictureOf } from '@/lib/pc';
import { removed } from '@/lib/pictures';
import { settingsFor } from '@/lib/sync';
import { offerTelling } from '@/lib/telling';
import type { Job } from '@/lib/types';
import { finishTyping } from '@/lib/typing';
import { many } from '@/lib/words';
import { useLight } from '@/ui/glow';
import { Bench } from '@/ui/make/bench';
import { Heat } from '@/ui/make/heat';
import { ModelBar } from '@/ui/make/head';
import { ImagePage } from '@/ui/make/image';
import { PromptBox } from '@/ui/make/prompt';
import { Extensions } from '@/ui/make/rows';
import { Tray } from '@/ui/make/tray';
import { UpscalePage } from '@/ui/make/upscale';
import { Work } from '@/ui/make/work';
import { Empty, Foot, Page, Press, Scroll, Strike, Wait, Words } from '@/ui/parts';
import { PowerButton } from '@/ui/power';
import { tell, tellProblem } from '@/ui/say';
import { useC } from '@/ui/theme';

const PAGES: { value: MakePage; label: string }[] = [{ value: 'text', label: 'Text' }, { value: 'image', label: 'Image' }, { value: 'upscale', label: 'Upscale' }];

/** Sends what's on the page. Each picture chosen for Image or Upscale is a job of its own. */
async function generate(): Promise<void> {
  finishTyping();
  const m = make.get();
  if (m.page === 'image') {
    if (!m.pictures.length) return tell('Choose a picture to work from first.');
    if ((m.mode === 'inpaint' || m.mode === 'inpaint_sketch') && !m.strokes.some((s) => !s.erase) && m.pictures.length === 1) return tell('Paint over the part you want changed first.');
    if (m.mode === 'inpaint_upload' && !m.mask) return tell('Choose the mask picture first.');
  }
  if (m.page === 'upscale' && !m.upscale.pictures.length) return tell('Choose a picture to upscale first.');
  const kind = m.page === 'text' ? 'txt2img' : m.page === 'image' ? 'img2img' : 'extras';
  const bodies = kind === 'txt2img' ? [payload('txt2img')] : kind === 'img2img' ? imagePayloads() : upscalePayloads(m.upscale);
  const sent: Job[] = [], set = settingsFor(kind);
  try {
    for (const b of bodies) sent.push(await send(kind, b, set));
  } finally {
    added(sent);
    if (sent.length) offerTelling();
  }
}

function label(m: { page: MakePage; n: number; pictures: number; up: number; mode: string }): string {
  if (m.page === 'upscale') return m.up > 1 ? `Upscale ${many(m.up, 'picture')}` : 'Upscale';
  const all = m.n * (m.page === 'image' ? Math.max(1, m.pictures) : 1);
  if (m.page === 'image' && m.mode.startsWith('inpaint') && all === 1) return 'Repaint the marked part';
  return all > 1 ? `Generate ${many(all, 'picture')}` : 'Generate';
}

/** The picture made last, beside the button that makes the next one. */
function Last() {
  const c = useC(), out = removed.useValue((r) => r.keys);
  const last = jobs.useValue(useShallow((j) => { for (const x of j.list) { const p = x.ended ? x.images.find((i) => !out.has(i.key)) : undefined; if (p) return { id: x.id, key: p.key }; } return { id: '', key: '' }; }));
  if (!last.key) return null;
  return (
    <Press dim={0.75} onPress={() => jobs.set({ shown: last.id, follow: false })} accessibilityLabel="Show the picture made last" style={{ width: 60, borderRadius: 16, overflow: 'hidden', backgroundColor: c.low }}>
      <Image source={pictureOf(last.key, 240)} style={{ flex: 1 }} contentFit="cover" transition={160} />
    </Press>
  );
}

export default function Make() {
  const page = make.useValue((m) => m.page);
  const on = link.useValue(forgeOn);
  const starting = link.useValue((l) => l.status?.forge.state === 'starting');
  const known = schemas.useValue((s) => !!s.txt2img), problem = schemas.useValue((s) => !!s.problem);
  const shown = jobs.useValue((j) => j.list.find((x) => x.id === j.shown) ?? null);
  const running = jobs.useValue((j) => j.list.find((x) => x.state === 'working') ?? j.list.filter(busy).at(-1) ?? null);
  const parts = make.useValue(useShallow((m) => {
    const d = m.page === 'image' ? m.img2img : m.txt2img;
    return { page: m.page, n: Number(d.core.n_iter ?? 1) * Number(d.core.batch_size ?? 1), pictures: m.pictures.length, up: m.upscale.pictures.length, mode: m.mode };
  }));
  const lastKey = jobs.useValue((j) => j.list.find((x) => x.ended && x.images.length)?.images[0]?.key ?? '');
  useLight('make', shown ? null : lastKey);
  const [sending, setSending] = useState(false);
  const go = () => {
    setSending(true);
    void generate().catch(tellProblem).finally(() => setSending(false));
  };
  return (
    <Page>
      <ModelBar />
      {shown ? (
        <Work job={shown} onAgain={() => againJob(shown.id).catch(tellProblem)} />
      ) : (
        <>
          <Words items={PAGES} value={page} onChange={(p) => make.set({ page: p })} />
          {!known ? (
            <View style={{ flex: 1, justifyContent: 'center' }}>
              {on && !problem ? <Wait /> : problem && on ? <Empty title="Forge’s controls didn’t arrive" text="It may still be busy starting." action="Try again" onAction={() => void readSchemas(true)} /> : <Empty title={starting ? 'Forge is starting' : 'Forge is off'} text={starting ? 'Its controls appear here in a minute or two.' : 'Its controls appear here once it has started for the first time.'} />}
            </View>
          ) : (
            <Scroll key={page} foot={24}>
              {page === 'text' ? (
                <>
                  <PromptBox tab="txt2img" />
                  <Bench><Tray tab="txt2img" /><Extensions tab="txt2img" /></Bench>
                </>
              ) : page === 'image' ? <ImagePage /> : <UpscalePage />}
            </Scroll>
          )}
          <Foot tabs>
            {on ? (
              <View style={{ gap: 10 }}>
                {running ? <Heat job={running} small /> : null}
                <View style={{ flexDirection: 'row', gap: 12 }}>
                  <Last />
                  <Strike label={label(parts)} onPress={go} busy={sending} disabled={!known} style={{ flex: 1 }} />
                </View>
              </View>
            ) : (
              <View style={{ gap: 10 }}>
                {running ? <Heat job={running} small /> : null}
                <PowerButton />
              </View>
            )}
          </Foot>
        </>
      )}
    </Page>
  );
}
