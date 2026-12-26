import { store } from './store';

export type Prefs = {
  look: 'system' | 'light' | 'dark';
  /** The live preview while a picture is made. */
  preview: boolean;
  /** Tag suggestions while typing. */
  suggest: boolean;
  /** Underscores in tags as spaces, as the desktop's tag completer has it. */
  spaces: boolean;
  /** The screen stays on while a picture is being made. */
  awake: boolean;
  seenWhatsNew: number;
};

export const prefs = store<Prefs>({ look: 'system', preview: true, suggest: true, spaces: false, awake: true, seenWhatsNew: 0 }, { name: 'prefs' });
