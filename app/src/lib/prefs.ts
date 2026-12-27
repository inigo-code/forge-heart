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
  /** Say when the queue is done while the app is closed. Offered once, with the first picture sent. */
  tell: boolean;
  offered: boolean;
  /** Ask who it is before showing anything. */
  lock: boolean;
  seenWhatsNew: number;
  /** The newer version that was already mentioned. */
  heardOf: string;
};

export const prefs = store<Prefs>({ look: 'system', preview: true, suggest: true, spaces: false, awake: true, tell: false, offered: false, lock: false, seenWhatsNew: 0, heardOf: '' }, { name: 'prefs' });
