import { go } from './go';

/** Opens the real desktop page, on the tab with this name. */
export const openDesktop = (tab?: string) => go({ pathname: '/desktop', params: tab ? { tab } : {} });
