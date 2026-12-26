import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';

import { useHints } from '@/lib/hints';
import type { Hint } from '@/lib/hints';
import { useShelf } from '@/lib/library';
import { useCore } from '@/lib/make';
import { complete, dropLora, pieces, setLora, weigh } from '@/lib/prompt';
import type { Tab } from '@/lib/types';
import { num, plain } from '@/lib/words';

import { B } from '~/ui/parts';
import { Pop } from '~/ui/pick';
import { Exact, Rule } from '~/ui/rule';

// The prompt as text to type in, with each LoRA shown by its name and weight. What the box holds is always a plain string: every edit
// is made on the string and drawn again, so what you see is what Forge gets.

const NIL = '\u200b'; // room for the cursor beside a LoRA
const clean = (s: string) => s.replaceAll(NIL, '');
const isChip = (n: Node): n is HTMLElement => n instanceof HTMLElement && n.dataset.raw !== undefined;

function draw(root: HTMLElement, text: string, known: Set<string> | null) {
  const out: Node[] = [];
  for (const p of pieces(text)) {
    if (!p.lora) { out.push(document.createTextNode(p.text)); continue; }
    if (!(out.at(-1) instanceof Text)) out.push(document.createTextNode(NIL));
    const s = document.createElement('span');
    s.className = `lora${known && !known.has(p.lora.name.toLowerCase()) ? ' gone' : ''}`;
    s.contentEditable = 'false';
    s.dataset.raw = p.text;
    s.dataset.name = p.lora.name;
    s.textContent = `${plain(p.lora.name)} ${num(p.lora.weight)}`;
    if (s.className.endsWith('gone')) s.title = 'This LoRA isn’t on your PC';
    out.push(s);
  }
  if (out.length && !(out.at(-1) instanceof Text)) out.push(document.createTextNode(NIL));
  if (text.endsWith('\n')) out.push(document.createElement('br')); // or the last, empty line wouldn't show
  root.replaceChildren(...out);
  root.classList.toggle('empty', !text);
}
const lengthOf = (n: Node): number => (isChip(n) ? n.dataset.raw!.length : n instanceof Text ? clean(n.data).length : n instanceof HTMLBRElement ? 0 : [...n.childNodes].reduce((a, c) => a + lengthOf(c), 0));
/** What the browser itself wrote, while a language that composes its letters is being typed. */
const readBack = (n: Node): string => (isChip(n) ? n.dataset.raw! : n instanceof Text ? clean(n.data) : [...n.childNodes].map(readBack).join(''));

function offsetOf(root: Node, node: Node, off: number): number {
  let n = 0, found = false;
  const walk = (x: Node) => {
    if (found) return;
    if (x === node) {
      n += x instanceof Text ? clean(x.data.slice(0, off)).length : [...x.childNodes].slice(0, off).reduce((a, c) => a + lengthOf(c), 0);
      found = true;
    } else if (isChip(x)) { n += x.dataset.raw!.length; if (x.contains(node)) found = true; }
    else if (x instanceof Text) n += clean(x.data).length;
    else x.childNodes.forEach(walk);
  };
  walk(root);
  return n;
}
function place(root: HTMLElement, at: number): [Node, number] {
  let left = at, last: [Node, number] = [root, 0];
  for (const c of root.childNodes) {
    if (c instanceof Text) {
      const len = clean(c.data).length;
      if (left <= len) {
        let raw = 0;
        for (let seen = 0; raw < c.data.length && (seen < left || c.data[raw] === NIL); raw++) if (c.data[raw] !== NIL) seen++;
        return [c, raw];
      }
      left -= len;
      last = [c, c.data.length];
    } else if (isChip(c)) left = Math.max(0, left - c.dataset.raw!.length);
  }
  return last;
}
function select(root: HTMLElement, start: number, end = start) {
  const s = getSelection()!, a = place(root, start), b = place(root, end);
  s.setBaseAndExtent(a[0], a[1], b[0], b[1]);
}
function selected(root: HTMLElement): { start: number; end: number } | null {
  const s = getSelection();
  if (!s?.rangeCount || !root.contains(s.anchorNode)) return null;
  const r = s.getRangeAt(0);
  return { start: offsetOf(root, r.startContainer, r.startOffset), end: offsetOf(root, r.endContainer, r.endOffset) };
}

/** What a key takes away when the browser doesn't say: the letter, word or line on that side of the cursor. A LoRA goes whole. */
function reach(text: string, sel: { start: number; end: number } | null, how: string) {
  if (!sel || sel.start !== sel.end || !how.startsWith('delete') || how === 'deleteByCut') return sel;
  const at = sel.start, on = how.endsWith('Forward'), p = pieces(text).find((x) => x.lora && (on ? x.at === at : x.at + x.text.length === at));
  if (p) return { start: p.at, end: p.at + p.text.length };
  const side = on ? text.slice(at) : text.slice(0, at);
  let n = 0;
  if (/Line/.test(how)) n = on ? side.search(/\n|$/) : side.length - (side.lastIndexOf('\n') + 1);
  else if (/Word/.test(how)) n = (on ? /^\s*(?:[\p{L}\p{N}_]+|[^\p{L}\p{N}_\s]+)?/u : /(?:[\p{L}\p{N}_]+|[^\p{L}\p{N}_\s]+)?\s*$/u).exec(side)?.[0].length ?? 1;
  if (!n) { const all = [...new Intl.Segmenter().segment(side.slice(on ? 0 : -32, on ? 32 : undefined))]; n = (on ? all[0] : all.at(-1))?.segment.length ?? 0; }
  return on ? { start: at, end: at + n } : { start: at - n, end: at };
}

type Step = { text: string; at: number };
const steps: Record<string, { past: Step[]; next: Step[]; time: number }> = {};

export function Editor({ tab, name, label, placeholder, className = '', autoFocus }: { tab: Tab; name: 'prompt' | 'negative_prompt'; label: string; placeholder: string; className?: string; autoFocus?: boolean }) {
  const { value, set } = useCore(tab, name), text = String(value ?? '');
  const box = useRef<HTMLDivElement>(null), shown = useRef<string | null>(null), composing = useRef(false);
  const [at, setAt] = useState(-1), [quiet, setQuiet] = useState(false), [pick, setPick] = useState(-1), [chip, setChip] = useState<{ name: string; from: DOMRect } | null>(null);
  const loras = useShelf('loras'), embeddings = useShelf('embeddings'), wildcards = useShelf('wildcards');
  const known = useRef<Set<string> | null>(null);
  known.current = loras?.length ? new Set(loras.flatMap((l) => [l.name.toLowerCase(), (l.alias ?? l.name).toLowerCase()])) : null;
  const { hints, span } = useHints(text, quiet || at < 0 ? 0 : at, loras, embeddings, wildcards);
  const past = (steps[`${tab}${name}`] ??= { past: [], next: [], time: 0 });

  // Drawn again when it changes from outside: a LoRA added on Models, a picture's settings used again.
  useLayoutEffect(() => {
    const root = box.current!;
    if (shown.current === text) return;
    if (shown.current !== null) { past.past.push({ text: shown.current, at: shown.current.length }); past.next = []; past.time = 0; }
    const sel = document.activeElement === root ? selected(root) : null;
    shown.current = text;
    draw(root, text, known.current);
    if (sel) select(root, Math.min(sel.end, text.length));
  }, [text, past]);
  useLayoutEffect(() => { const sel = document.activeElement === box.current ? selected(box.current!) : null; draw(box.current!, shown.current ?? '', known.current); if (sel) select(box.current!, sel.start, sel.end); }, [loras]);
  useEffect(() => { if (autoFocus) { box.current!.focus(); select(box.current!, text.length); } }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const put = useCallback((to: string, start: number, end = start, own = false) => {
    const now = Date.now(), old = shown.current ?? '';
    if (to !== old) {
      // Quick typing is one step for Undo; a pause, or anything else, starts a new one.
      if (own || now - past.time > 900) past.past.push({ text: old, at: selected(box.current!)?.end ?? old.length });
      if (past.past.length > 100) past.past.shift();
      past.time = own ? 0 : now;
      past.next = [];
    }
    shown.current = to;
    draw(box.current!, to, known.current);
    select(box.current!, start, end);
    set(to);
    setAt(start === end ? end : -1);
    setPick(-1);
  }, [past, set]);
  const undo = (from: Step[], to: Step[]) => {
    const s = from.pop();
    if (!s) return;
    to.push({ text: shown.current ?? '', at: selected(box.current!)?.end ?? 0 });
    past.time = 0;
    shown.current = s.text;
    draw(box.current!, s.text, known.current);
    select(box.current!, Math.min(s.at, s.text.length));
    set(s.text);
    setAt(-1);
  };

  useEffect(() => {
    const root = box.current!;
    const edit = (e: InputEvent) => {
      if (composing.current || e.inputType === 'insertCompositionText') return;
      e.preventDefault();
      if (e.inputType === 'historyUndo') return undo(past.past, past.next);
      if (e.inputType === 'historyRedo') return undo(past.next, past.past);
      const now = shown.current ?? '', r = e.getTargetRanges()[0], sel = r ? { start: offsetOf(root, r.startContainer, r.startOffset), end: offsetOf(root, r.endContainer, r.endOffset) } : reach(now, selected(root), e.inputType);
      if (!sel) return;
      let { start, end } = sel;
      const word = /insertParagraph|insertLineBreak/.test(e.inputType) ? '\n' : e.inputType.startsWith('insert') ? (e.data ?? e.dataTransfer?.getData('text/plain') ?? '').replace(/\r\n?/g, '\n') : '';
      if (e.inputType.startsWith('delete') && start === end) {
        // The room beside a LoRA is nothing by itself, so the LoRA goes instead.
        const p = pieces(now).find((x) => x.lora && (/Forward/.test(e.inputType) ? x.at === start : x.at + x.text.length === start));
        if (!p) return;
        start = p.at;
        end = p.at + p.text.length;
      }
      setQuiet(!word || word.length > 1);
      put(now.slice(0, start) + word + now.slice(end), start + word.length, undefined, word.length > 1 || (!word && end - start > 1));
    };
    // Something wrote into the box without asking first.
    const wrote = () => { if (!composing.current) put(readBack(root), selected(root)?.end ?? 0); };
    root.addEventListener('beforeinput', edit);
    root.addEventListener('input', wrote);
    return () => { root.removeEventListener('beforeinput', edit); root.removeEventListener('input', wrote); };
  }); // the newest values, each time

  const take = (h: Hint) => { const r = complete(shown.current ?? '', span, h.put); setQuiet(true); put(r.text, r.at, r.at, true); };
  const list = hints.slice(0, 8), open = list.length > 0 && document.activeElement === box.current && at >= 0;
  const key = (e: React.KeyboardEvent) => {
    const root = box.current!, mod = e.ctrlKey || e.metaKey;
    if (open && !mod) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); return setPick((p) => (e.key === 'ArrowDown' ? (p + 1) % list.length : p <= 0 ? list.length - 1 : p - 1)); }
      if (e.key === 'Tab' || (e.key === 'Enter' && pick >= 0)) { e.preventDefault(); return take(list[Math.max(0, pick)]!); }
      if (e.key === 'Escape') { e.stopPropagation(); return setQuiet(true); }
    }
    if (mod && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
      e.preventDefault();
      const sel = selected(root), r = sel && weigh(shown.current ?? '', sel, e.key === 'ArrowUp' ? 0.1 : -0.1);
      if (r) { setQuiet(true); put(r.text, r.start, r.end, true); }
    } else if (mod && e.key.toLowerCase() === 'z') { e.preventDefault(); if (e.shiftKey) undo(past.next, past.past); else undo(past.past, past.next); }
    else if (mod && e.key.toLowerCase() === 'y') { e.preventDefault(); undo(past.next, past.past); }
    else if ((e.key === 'ArrowLeft' || e.key === 'ArrowRight') && !mod && !e.altKey && !e.shiftKey) {
      const sel = selected(root), on = e.key === 'ArrowRight';
      const p = sel && sel.start === sel.end && pieces(shown.current ?? '').find((x) => x.lora && (on ? x.at === sel.end : x.at + x.text.length === sel.end));
      if (p) { e.preventDefault(); select(root, on ? p.at + p.text.length : p.at); }
    }
  };
  const copy = (e: React.ClipboardEvent, cut: boolean) => {
    const sel = selected(box.current!);
    if (!sel || sel.start === sel.end) return;
    e.preventDefault();
    e.clipboardData.setData('text/plain', (shown.current ?? '').slice(sel.start, sel.end));
    if (cut) put(shown.current!.slice(0, sel.start) + shown.current!.slice(sel.end), sel.start, sel.start, true);
  };
  useEffect(() => {
    const moved = () => { const root = box.current; if (!root || document.activeElement !== root) return; const s = selected(root); if (s) setAt(s.start === s.end ? s.end : -1); };
    document.addEventListener('selectionchange', moved);
    return () => document.removeEventListener('selectionchange', moved);
  }, []);
  const where = open ? caret(box.current!, span.start) : null, lora = chip && pieces(text).find((p) => p.lora?.name === chip.name)?.lora;
  return (
    <>
      <div ref={box} className={`pr scroll ${className}`} contentEditable="plaintext-only" suppressContentEditableWarning role="textbox" aria-multiline aria-label={label} data-empty={placeholder} spellCheck={false}
        onKeyDown={key} onCopy={(e) => copy(e, false)} onCut={(e) => copy(e, true)} onBlur={() => setAt(-1)} onPointerDown={() => setQuiet(true)}
        onCompositionStart={() => (composing.current = true)} onCompositionEnd={() => { composing.current = false; const root = box.current!, sel = selected(root); put(readBack(root), sel?.end ?? 0); }}
        onClick={(e) => { const c = (e.target as HTMLElement).closest<HTMLElement>('.lora'); if (c) setChip({ name: c.dataset.name!, from: c.getBoundingClientRect() }); }} />
      {where ? (
        <div className="sug" role="listbox" aria-label="Suggestions" style={{ left: Math.min(where.left, innerWidth - 364), ...(where.bottom + list.length * 38 + 10 > innerHeight ? { bottom: innerHeight - where.top + 6 } : { top: where.bottom + 6 }) }}>
          {list.map((h, n) => <button type="button" key={h.show + h.side} role="option" aria-selected={n === Math.max(0, pick)} tabIndex={-1} className={n === Math.max(0, pick) ? 'now' : ''} onPointerMove={() => n !== pick && setPick(n)} onPointerDown={(e) => { e.preventDefault(); take(h); }}><span className="cut"><Marked text={h.show} word={text.slice(span.start, span.end)} /></span><small>{h.side}</small></button>)}
        </div>
      ) : null}
      {chip && lora ? (
        <Pop from={chip.from} onClose={() => setChip(null)} width={330} label={plain(lora.name)}>
          <div style={{ padding: '14px 16px 12px' }}>
            <div className="row" style={{ marginBottom: 10 }}><b className="grow cut" title={plain(lora.name)}>{plain(lora.name)}</b><Exact label="Weight" value={lora.weight} min={-4} max={4} set={(w) => set(setLora(text, lora.name, w))} /></div>
            <Rule label="Weight" value={lora.weight} min={Math.min(0, lora.weight)} max={Math.max(2, lora.weight)} step={0.05} set={(w) => set(setLora(text, lora.name, w))} />
            <B q className="wide" style={{ marginTop: 12 }} onClick={() => { const words = loras?.find((l) => l.name === lora.name)?.words; setChip(null); set(dropLora(text, lora.name, words)); }}>Take out of the prompt</B>
          </div>
        </Pop>
      ) : null}
    </>
  );
}
function caret(root: HTMLElement, at: number): DOMRect {
  const [n, o] = place(root, at), r = document.createRange();
  r.setStart(n, o);
  const hit = r.getClientRects()[0];
  return hit ?? (n instanceof HTMLElement ? n : root).getBoundingClientRect();
}
function Marked({ text, word }: { text: string; word: string }) {
  const w = word.trim().toLowerCase().replace(/ /g, '_').replace(/^<(lora:?)?|^__/, ''), n = w ? text.toLowerCase().indexOf(w) : -1;
  return n < 0 ? text : <>{text.slice(0, n)}<b>{text.slice(n, n + w.length)}</b>{text.slice(n + w.length)}</>;
}
