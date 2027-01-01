import { pieces } from '@/lib/prompt';
import { num, plain } from '@/lib/words';

/** A saved prompt to read: its LoRAs look as they do in the prompt box. Copied, they are the codes Forge knows. */
export function Said({ text }: { text: string }) {
  const copy = (e: React.ClipboardEvent) => {
    const s = getSelection();
    if (!s?.rangeCount) return;
    const part = s.getRangeAt(0).cloneContents();
    part.querySelectorAll<HTMLElement>('[data-raw]').forEach((x) => x.replaceWith(x.dataset.raw!));
    e.clipboardData.setData('text/plain', part.textContent ?? '');
    e.preventDefault();
  };
  return <p className="sel told" onCopy={copy}><Told text={text} /></p>;
}
/** The same words where they can't be copied, such as inside a button. */
export const Told = ({ text }: { text: string }) => pieces(text).map((p) => (p.lora ? <span key={p.at} className="lora" data-raw={p.text}>{plain(p.lora.name)} {num(p.lora.weight)}</span> : p.text));
