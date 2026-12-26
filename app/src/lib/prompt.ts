// What a prompt is made of: words, tags, emphasis in brackets, and <lora:name:weight>.

export type Piece = { text: string; lora?: { name: string; weight: number }; at: number };

const LORA = /<(?:lora|lyco):([^:>]+)(?::([^>]*))?>/g;

export function pieces(prompt: string): Piece[] {
  const out: Piece[] = [];
  let from = 0;
  for (const m of prompt.matchAll(LORA)) {
    if (m.index > from) out.push({ text: prompt.slice(from, m.index), at: from });
    const weight = parseFloat(m[2] ?? '1');
    out.push({ text: m[0], lora: { name: m[1]!, weight: Number.isFinite(weight) ? weight : 1 }, at: m.index });
    from = m.index + m[0].length;
  }
  if (from < prompt.length) out.push({ text: prompt.slice(from), at: from });
  return out;
}

export const loras = (prompt: string) => pieces(prompt).flatMap((p) => (p.lora ? [p.lora] : []));
const norm = (n: number) => String(Number(n.toFixed(2)));
const tidy = (s: string) => s.replace(/[ \t]{2,}/g, ' ').replace(/(,\s*){2,}/g, ', ').replace(/^[\s,]+/, '').replace(/[ ,]+$/, '');
const same = (a: string, b: string) => a.trim().toLowerCase() === b.trim().toLowerCase();

/** Adds words at the end, leaving out those already there. */
export function join(prompt: string, words: string): string {
  const have = prompt.split(',').map((w) => w.trim().toLowerCase());
  const add = words.split(',').map((w) => w.trim()).filter((w) => w && !have.includes(w.toLowerCase()));
  const head = prompt.replace(/[\s,]+$/, '');
  return add.length ? (head ? `${head}, ` : '') + add.join(', ') : prompt;
}

/** Puts a LoRA in with its weight, or changes its weight if it's there. Its trigger words come along the first time. */
export function setLora(prompt: string, name: string, weight: number, words = ''): string {
  const tag = `<lora:${name}:${norm(weight)}>`;
  let found = false;
  const changed = prompt.replace(LORA, (all, n: string) => (same(n, name) ? ((found = true), tag) : all));
  if (found) return changed;
  const head = prompt.replace(/[\s,]+$/, '');
  return join((head ? `${head}, ` : '') + tag, words);
}

/** Takes a LoRA out, and the trigger words that came with it. */
export function dropLora(prompt: string, name: string, words = ''): string {
  let out = prompt.replace(LORA, (all, n: string) => (same(n, name) ? '' : all));
  const gone = words.split(',').map((w) => w.trim().toLowerCase()).filter(Boolean);
  if (gone.length) out = out.split(',').filter((w) => !gone.includes(w.trim().toLowerCase())).join(',');
  return tidy(out);
}

type Span = { start: number; end: number };

/** The word being typed at the cursor, for suggestions: from the last comma, bracket or line. */
export function typing(text: string, at: number): Span & { word: string } {
  let start = at;
  while (start > 0 && !/[,\n()<>|{}[\]:]/.test(text[start - 1]!)) start--;
  while (start < at && /\s/.test(text[start]!)) start++;
  return { start, end: at, word: text.slice(start, at) };
}

/** Where an edit ended: what follows it is the same before and after. */
export function editedTo(from: string, to: string): number {
  let same = 0;
  while (same < Math.min(from.length, to.length) && from[from.length - 1 - same] === to[to.length - 1 - same]) same++;
  return to.length - same;
}

/** Swaps the word being typed for the one chosen, with a comma and a space after it. */
export function complete(text: string, span: Span, word: string): { text: string; at: number } {
  const rest = text.slice(span.end).replace(/^[ ]+/, '');
  const tail = /^[,)\]:|}]/.test(rest) ? '' : ', ';
  return { text: text.slice(0, span.start) + word + tail + rest, at: span.start + word.length + tail.length };
}

/** Raises or lowers how much a word counts, as Ctrl+Up does on the desktop: (word:1.1). */
export function weigh(text: string, sel: Span, by: number): { text: string; start: number; end: number; weight: number } | null {
  // Inside "(words:1.2)" already?
  for (const m of text.matchAll(/<(lora|lyco):([^:>]+):([\d.]+)>|\(([^()]*):([\d.]+)\)/g)) {
    const end = m.index + m[0].length;
    if (sel.start < m.index || sel.end > end) continue;
    const step = m[1] ? by / 2 : by;
    const now = Math.min(m[1] ? 4 : 2, Math.max(0, Math.round((parseFloat(m[1] ? m[3]! : m[5]!) + step) * 100) / 100));
    const next = m[1] ? `<${m[1]}:${m[2]}:${norm(now)}>` : now === 1 ? m[4]! : `(${m[4]}:${norm(now)})`;
    return { text: text.slice(0, m.index) + next + text.slice(end), start: m.index, end: m.index + next.length, weight: now };
  }
  let { start, end } = sel;
  if (start === end) {
    while (start > 0 && !/[,\n()]/.test(text[start - 1]!)) start--;
    while (end < text.length && !/[,\n()]/.test(text[end]!)) end++;
  }
  while (start < end && /\s/.test(text[start]!)) start++;
  while (end > start && /\s/.test(text[end - 1]!)) end--;
  if (start === end) return null;
  const now = Math.round((1 + by) * 100) / 100;
  const next = `(${text.slice(start, end)}:${norm(now)})`;
  return { text: text.slice(0, start) + next + text.slice(end), start, end: start + next.length, weight: now };
}

export function weightAt(text: string, at: number): number {
  for (const m of text.matchAll(/<(?:lora|lyco):[^:>]+:([\d.]+)>|\([^()]*:([\d.]+)\)/g))
    if (at >= m.index && at <= m.index + m[0].length) return parseFloat(m[1] ?? m[2]!);
  return 1;
}

/** Tags with their brackets escaped, as Forge needs: fox_(animal) is fox_\(animal\). */
export const escape = (tag: string, spaces: boolean) => (spaces && tag.length > 3 ? tag.replace(/_/g, ' ') : tag).replace(/([()])/g, '\\$1');
