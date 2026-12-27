export type Choice = [label: string, value: string | number];
export type Value = string | number | boolean | null | (string | number)[] | Source[];

/** One of Forge's own controls, as the helper describes it (helper/forge_heart/schema.py). */
export type Field = {
  type: string;
  label: string;
  value: Value;
  min?: number;
  max?: number;
  step?: number;
  info?: string;
  placeholder?: string;
  choices?: Choice[];
  multi?: boolean;
  custom?: boolean;
  lines?: number;
  hidden?: boolean;
  /** Forge wants the choice's place in the list, not its words. */
  index?: boolean;
  group?: string[];
  /** Changing it reloads other lists of the same extension. */
  refresh?: boolean;
  key?: string;
  secret?: boolean;
  filled?: boolean;
};

export type Script = { name: string; title: string; always: boolean; args: Field[] };
export type Tab = 'txt2img' | 'img2img';
export type ControlType = { module_list: string[]; model_list: string[]; default_option: string; default_model: string };
export type Schema = {
  core: Record<string, Field>;
  scripts: Script[];
  adetailer: Field[];
  tabs: { id: string; title: string }[];
  controlnet: { types: Record<string, ControlType>; models: string[] } | null;
  lists: { samplers: string[]; schedulers: string[]; upscalers: string[]; latent: string[]; styles: { name: string; prompt: string | null; negative_prompt: string | null }[] };
  boot: number;
};

export type Picture = { key: string; name?: string; width: number; height: number; info: string; /** Seconds. */ took?: number; fav?: boolean };
export type JobKind = Tab | 'extras';
export type Job = {
  id: string;
  kind: JobKind;
  state: 'queued' | 'working' | 'done' | 'failed' | 'stopped';
  made: number;
  started?: number;
  ended?: number;
  images: Picture[];
  prompt: string;
  width: number | null;
  height: number | null;
  count: number;
  hires?: boolean;
  /** The phone, or this PC, that sent it. */
  by?: { id: string; name: string } | null;
  /** The PC still knows what it was asked to make, so it can be made again. */
  asked?: boolean;
  /** What an upscale was made from. */
  source?: Ref;
  problem?: 'memory' | 'space' | 'missing' | 'lost' | 'interrupted' | 'picture' | 'adults-only' | 'unknown';
};
export type Progress = { progress?: number; eta?: number | null; live_preview?: string | null; id_live_preview?: number; step?: number; steps?: number; round?: number; rounds?: number };

export type Address = { url: string; kind: 'home' | 'away' };
/** The drive the pictures go to. Low is worth saying; full makes the queue wait. */
export type Drive = { drive: string; free: number; total: number; low: boolean; full: boolean };
export type Status = {
  forge: { state: 'on' | 'off' | 'starting' | 'stopping'; step?: string; seconds?: number; failed?: boolean; since?: number | null; by?: { id: string; name: string } | null };
  name: string;
  version: string;
  addresses: Address[];
  addons: string[];
  boot: number;
  queued: number;
  working: string | null;
  checkpoint?: string;
  preset?: string;
  /** The preset, VAE and low bits as one word, to see when any of them changes. */
  model?: string;
  /** Whether Forge is where it's said to be, and how setting it up stands. */
  found?: boolean;
  setup?: 'none' | 'working' | 'paused' | 'failed' | 'done';
  by?: { id: string; name: string } | null;
  drive?: Drive | null;
  /** The newest Forge Heart there is, as far as the PC knows. */
  latest?: string | null;
  /** Models on their way from Civitai. */
  bringing?: number;
  memory?: { gpu: { free: number; used: number; total: number } | null; ram: { free: number; used: number; total: number } };
};

export type Card = {
  name: string; words?: string; negative?: string; weight?: number; notes?: string; about?: string; base?: string | null; model?: string | null;
  folder?: string; preview?: boolean; size?: number; added?: number; title?: string; alias?: string; fits?: boolean; path?: string;
};
export type Shot = { key: string; name: string; at: number; day: string; video: boolean; fav?: boolean; width?: number; height?: number };

/** A picture a job works on: one on the PC, or one sent from this phone. */
export type Ref = { key: string } | { upload: string };
export type Source = { ref: Ref; width: number; height: number; /** Shown while it is on this phone only. */ uri?: string };
/** What a finger painted, in parts of the picture's width and height. */
export type Stroke = { w: number; points: number[]; color?: string; erase?: boolean };
