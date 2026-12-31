import { ui } from './state';
import { B } from './ui/parts';
import { Dialog } from './ui/say';

const KEYS: [string, [string, string][]][] = [
  ['Anywhere', [['Ctrl K', 'Find anything'], ['Ctrl 1 to 4', 'Make, Pictures, Models, Forge'], ['Esc', 'Go back'], ['?', 'These keys']]],
  ['Make', [['Ctrl Enter', 'Generate, or add to the queue'], ['Ctrl ↑ ↓', 'Weight of the words you’re on'], ['[ ]', 'Smaller or larger brush'], ['Space', 'Hold to move the picture'], ['Scroll', 'Zoom']]],
  ['Pictures', [['← → ↑ ↓', 'Go from one to the next'], ['Enter', 'Fill the window'], ['Space', 'Choose several'], ['Ctrl A', 'Choose all'], ['Delete', 'Delete it']]],
];
/** Every key that does something, in one place. */
export function Keys() {
  const on = ui.useValue((u) => u.keys), close = () => ui.set({ keys: false });
  if (!on) return null;
  return (
    <Dialog title="Keyboard shortcuts" onClose={close} wide={860}>
      <div className="keys">{KEYS.map(([name, list]) => <section key={name}><h3>{name}</h3><dl>{list.map(([k, what]) => <div key={k}><dt><kbd>{k}</kbd></dt><dd>{what}</dd></div>)}</dl></section>)}</div>
      <div className="q2"><B q onClick={close}>Close</B></div>
    </Dialog>
  );
}
