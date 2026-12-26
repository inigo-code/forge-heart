import type { Addon } from '../types';

import { InPrompt, OnMake } from './onMake';
import { Prompter } from './screen';
import { SCRIPT, scenes, sending } from './state';

export const inigo: Addon = { script: SCRIPT, InPrompt, OnMake, Screen: Prompter, sending, shared: scenes };
