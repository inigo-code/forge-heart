import { router } from 'expo-router';

import { jobs } from './jobs';
import { make } from './make';

/** To Make, with its controls in view: the picture finished last would otherwise still be standing in front of them. */
export function goMake(page?: 'text' | 'image' | 'upscale') {
  if (page) make.set({ page });
  jobs.set({ shown: null, follow: false });
  router.dismissTo('/');
}
