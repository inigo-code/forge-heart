import { router, useLocalSearchParams } from 'expo-router';

import { ADDONS } from '@/addons/list';
import type { Tab } from '@/lib/types';
import { ADetailer } from '@/ui/ext/adetailer';
import { ControlNet } from '@/ui/ext/controlnet';
import { Generic } from '@/ui/ext/generic';
import { Hires, Refiner } from '@/ui/ext/own';
import { Empty, Page, Top } from '@/ui/parts';
import { schemas } from '@/lib/make';

/** An extension's page. One made for it if there is one, or else its own controls as Forge lists them. */
export default function Extension() {
  const { name, tab = 'txt2img', page } = useLocalSearchParams<{ name: string; tab?: Tab; page?: string }>();
  const script = schemas.useValue((s) => s[tab]?.scripts.find((x) => x.name === name));
  const own = ADDONS.find((a) => a.script === name);
  if (name === 'hires') return <Hires />;
  if (name === 'refiner') return <Refiner tab={tab} />;
  if (name === 'adetailer') return <ADetailer tab={tab} page={page} />;
  if (name === 'controlnet') return <ControlNet tab={tab} />;
  if (own && script) return <own.Screen tab={tab} page={page} />;
  if (script) return <Generic tab={tab} script={script} page={page} />;
  return <Page><Top title="" /><Empty title="It isn’t in Forge any more" text="The extension was removed or turned off on your PC." action="Back" onAction={() => router.back()} /></Page>;
}
