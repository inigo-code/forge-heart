import type { ComponentType } from 'react';

import type { Tab } from '@/lib/types';

/** Screens made for one extension, in place of the ones every extension gets by itself. */
export type Addon = {
  /** The extension's own name in Forge. */
  script: string;
  title: string;
  /** Inside the prompt box, under your own words. */
  InPrompt?: ComponentType<{ tab: Tab }>;
  /** Right under the prompt, while it's on. */
  Under?: ComponentType<{ tab: Tab }>;
  /** Its line in the list of extensions. */
  useLine: (tab: Tab) => { on: boolean; text: string; set: (on: boolean) => void } | null;
  Panel: ComponentType<{ tab: Tab; page?: string }>;
  /** A last word on what is sent to Forge. */
  sending?: (tab: Tab, body: Record<string, unknown>) => Record<string, unknown>;
  /** What it keeps beside Make's own settings, the same on the phone and the PC. */
  shared?: { get: () => object; set: (v: Record<string, unknown>) => void; on: (f: () => void) => () => void };
};
