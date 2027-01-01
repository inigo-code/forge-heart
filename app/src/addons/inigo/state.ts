import { useMemo } from 'react';

import { argsOf, coreValue, fieldsOf, make, schemas, scriptOf, setArgs, setCore } from '@/lib/make';
import type { Draft } from '@/lib/make';
import { ask } from '@/lib/pc';
import { store } from '@/lib/store';
import type { Field, Tab, Value } from '@/lib/types';

export const SCRIPT = 'inigo prompt';

/** What each control is called when a scene is asked for. */
const KEYS: Record<string, string> = {
  Subject: 'subject', Mode: 'mode', Character: 'character', Place: 'setting', Pose: 'pose', 'Arms / hands': 'arms', Legs: 'legs', Action: 'action', Shot: 'framing', Angle: 'angle', Gaze: 'gaze',
  Lighting: 'lighting', Expression: 'expression', 'Specific outfit': 'outfit', Scenario: 'scenario', 'NSFW act': 'act', 'NSFW position': 'position', Fluids: 'fluids', Toy: 'toy', BDSM: 'bdsm', Nudity: 'nudity',
  'Keep my prompt, add the scene': 'add_in', 'Write the negative box': 'include_neg', 'Parts to write': 'parts', 'Place details': 'atmosphere', 'Polish the shot': 'perfect_image', Clothes: 'outfit_scope',
  'NSFW tone': 'nsfw_bias', Model: 'model_profile', 'Always include': 'always_include', 'Always exclude': 'always_exclude', "Character's own clothes": 'use_default_outfit', 'Story scenes': 'story_scenes',
  'Story genre': 'story_genre', 'Costume role': 'costume_role', 'Second character': 'partner', 'Also in the scene': 'cast', 'Body proportions': 'body_proportions', Together: 'together',
};
export const USE = 'Use Inigo', KEEP = 'Keep this scene';

/** The scene written last, beside your own words rather than mixed into them. */
export type Scene = { text: string; negative: string };
type Scenes = Record<Tab, Scene | null> & { /** The job each scene was last read from. */ from: Partial<Record<Tab, string>> };
export const scenes = store<Scenes>({ txt2img: null, img2img: null, from: {} }, { name: 'inigo-scenes' });
export const setScene = (tab: Tab, s: Scene | null) => scenes.set(tab === 'txt2img' ? { txt2img: s } : { img2img: s });

/** The scene in a finished prompt: what is left without your own words. With two people or more, who is there comes before them.
 *  Nothing when Forge wrote no scene, or when your words can't be found in it. */
export function sceneIn(prompt: string, words: string, sent = '') {
  const clean = (s: string) => s.trim().replace(/^[\s,]+|[\s,]+$/g, ''), mine = clean(words), all = clean(prompt), at = all.indexOf(mine);
  if (at < 0 || all === clean(sent)) return '';
  const text = [all.slice(0, at), all.slice(at + mine.length)].map(clean).filter(Boolean).join(', ');
  return text.length > 3 ? text : '';
}

export type Prompter = {
  fields: Record<string, Field>;
  value: (label: string) => Value;
  set: (values: Record<string, Value>) => void;
  on: boolean;
  kept: boolean;
};
function prompter(tab: Tab, mine = make.get()[tab].scripts[SCRIPT], script = scriptOf(tab, SCRIPT)): Prompter | null {
  if (!script) return null;
  const d: Pick<Draft, 'scripts'> = { scripts: mine ? { [SCRIPT]: mine } : {} }, args = argsOf(d, script), list = fieldsOf(d, script), at = new Map(script.args.map((a, k) => [a.label, k]));
  const value = (label: string) => args[at.get(label) ?? -1] ?? null;
  return {
    fields: Object.fromEntries(list.map((f) => [f.label, f])), value, on: !!value(USE), kept: !!value(KEEP),
    set: (values) => setArgs(tab, script, Object.fromEntries(Object.entries(values).flatMap(([label, v]) => (at.has(label) ? [[at.get(label)!, v]] : [])))),
  };
}
export function usePrompter(tab: Tab) {
  const mine = make.useValue((m) => m[tab].scripts[SCRIPT]), script = schemas.useValue((s) => scriptOf(tab, SCRIPT, s));
  return useMemo(() => prompter(tab, mine, script), [tab, mine, script]);
}

/** Asks for a scene, or for the same one in another pose. */
export async function write(tab: Tab, poseOnly = false) {
  const p = prompter(tab);
  if (!p) return;
  const body: Record<string, unknown> = { tab, pose_only: poseOnly, current_pos: String(coreValue(tab, 'prompt') ?? ''), current_neg: String(coreValue(tab, 'negative_prompt') ?? '') };
  for (const [label, key] of Object.entries(KEYS)) if (label in p.fields) body[key] = p.value(label);
  const r = await ask<{ prompt: string; negative: string; scene?: string }>('/fh/addon/inigo/scene', { json: body, timeout: 60000 });
  setScene(tab, { text: r.scene ?? r.prompt, negative: r.negative });
}
export const keep = (tab: Tab, kept: boolean) => prompter(tab)?.set({ [KEEP]: kept });
/** An earlier scene, kept until you let it go. */
export function reuse(tab: Tab, s: { prompt: string; negative: string }) {
  setScene(tab, { text: s.prompt, negative: s.negative });
  prompter(tab)?.set({ [USE]: true, [KEEP]: true });
}

const same = (t: string) => t.trim().toLowerCase().replace(/[\s_]+/g, ' ');
/** Your words, then the scene without what you already said. A tag inside brackets is left alone, so no bracket loses its pair. */
export function joinScene(words: string, scene: string): string {
  const mine = new Set(words.split(',').map(same).filter(Boolean));
  const rest = scene.split(',').filter((t) => t.trim() && (/[()[\]<>{}]/.test(t) || !mine.has(same(t))));
  return [words.trim().replace(/,\s*$/, ''), rest.join(',').trim()].filter(Boolean).join(', ');
}

/** A kept scene is sent as it was written. Otherwise your own words go alone, and every picture gets a scene of its own. */
export function sending(tab: Tab, body: Record<string, unknown>): Record<string, unknown> {
  const p = prompter(tab), scene = scenes.get()[tab];
  if (!p?.on || !p.kept || !scene) return body;
  const mine = p.value('Keep my prompt, add the scene') === false ? '' : String(body.prompt ?? '');
  return { ...body, prompt: joinScene(mine, scene.text), ...(p.value('Write the negative box') && scene.negative ? { negative_prompt: joinScene(String(body.negative_prompt ?? ''), scene.negative) } : {}) };
}

/** Moves a scene into your own prompt, to change its words by hand. */
export function takeOver(tab: Tab) {
  const scene = scenes.get()[tab], p = prompter(tab);
  if (!scene || !p) return;
  const old = { prompt: coreValue(tab, 'prompt'), negative_prompt: coreValue(tab, 'negative_prompt') };
  setCore(tab, { prompt: joinScene(String(old.prompt ?? ''), scene.text), negative_prompt: joinScene(String(old.negative_prompt ?? ''), scene.negative) });
  p.set({ [USE]: false, [KEEP]: false });
  setScene(tab, null);
  return () => {
    setCore(tab, old);
    prompter(tab)?.set({ [USE]: true, [KEEP]: p.kept });
    setScene(tab, scene);
  };
}
