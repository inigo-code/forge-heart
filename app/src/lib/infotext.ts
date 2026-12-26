// Forge writes a picture's settings into it as text. This reads them back.

export type Info = { prompt: string; negative: string; values: Record<string, string> };

const PARAM = /\s*(\w[\w \-/]+):\s*("(?:\\.|[^\\"])+"|[^,]*)(?:,|$)/g;

export function readInfo(text: string): Info {
  const lines = text.trim().split('\n');
  const last = lines[lines.length - 1] ?? '';
  const values: Record<string, string> = {};
  const has = [...last.matchAll(PARAM)].length >= 3;
  if (has) {
    lines.pop();
    for (const m of last.matchAll(PARAM)) {
      let v = m[2]!.trim();
      if (v.startsWith('"') && v.endsWith('"')) {
        try {
          v = JSON.parse(v) as string;
        } catch {
          v = v.slice(1, -1);
        }
      }
      values[m[1]!] = v;
    }
  }
  const prompt: string[] = [], negative: string[] = [];
  let neg = false;
  for (const l of lines) {
    if (!neg && l.trimStart().startsWith('Negative prompt:')) {
      neg = true;
      negative.push(l.trimStart().slice(16).trim());
    } else (neg ? negative : prompt).push(l);
  }
  return { prompt: prompt.join('\n').trim(), negative: negative.join('\n').trim(), values };
}
