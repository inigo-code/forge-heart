/** Asks something of the Windows window this page is in. In a browser nobody listens. */
type Ask = { bar?: string; ink?: string; night?: boolean; height?: number; do?: 'open' | 'close' };
export const shell = (m: Ask) => (window as unknown as { chrome?: { webview?: { postMessage(m: unknown): void } } }).chrome?.webview?.postMessage({ fh: m });
