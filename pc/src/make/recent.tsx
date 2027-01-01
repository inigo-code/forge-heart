import { useEffect, useState } from 'react';

import { setCore, undoable } from '@/lib/make';
import { forgetPrompts, readRecent, recent } from '@/lib/recent';
import type { Said } from '@/lib/recent';
import type { Tab } from '@/lib/types';
import { ago } from '@/lib/words';

import { B, Find, IB, Miss, Wait } from '~/ui/parts';
import { Told } from '~/ui/said';
import { Dialog, say, tell, tellProblem } from '~/ui/say';

/** The prompts used last, here and on the phone. */
export function Recent({ tab, onClose }: { tab: Tab; onClose: () => void }) {
  const { list, problem } = recent.useValue((r) => r), [q, setQ] = useState(''), [sure, setSure] = useState(false);
  useEffect(() => void readRecent(), []);
  const words = q.toLowerCase().split(/\s+/).filter(Boolean);
  const shown = (list ?? []).filter((p) => { const t = `${p.prompt} ${p.negative}`.toLowerCase(); return words.every((w) => t.includes(w)); });
  const use = (p: Said) => {
    const undo = undoable(tab);
    setCore(tab, { prompt: p.prompt, negative_prompt: p.negative });
    onClose();
    tell('That prompt is on Make', 'Undo', undo);
  };
  const clear = () => (sure ? void forgetPrompts('all').then(() => setSure(false)).catch(tellProblem) : setSure(true));
  return (
    <Dialog title="Recent prompts" wide={760} onClose={onClose}>
      {(list?.length ?? 0) > 6 ? <Find autoFocus value={q} set={setQ} placeholder="Search these prompts" style={{ marginTop: 16 }} /> : null}
      <div className="scroll said">
        {!list ? (problem ? <Miss title="The list didn’t load" text={say(problem)}><B q onClick={() => void readRecent()}>Try again</B></Miss> : <Wait />)
          : !shown.length ? <Miss title={words.length ? 'No prompts with those words' : 'No prompts yet'} text={words.length ? 'Try fewer letters, or another word.' : 'Each prompt you make a picture with is kept here, so you can use it again.'} />
            : shown.map((p) => (
              <div key={p.id}>
                <button type="button" onClick={() => use(p)} title="Put it on Make"><span className="three-lines told"><Told text={p.prompt} /></span><small className="cut">{p.negative ? `${ago(p.at)}. Negative: ${p.negative.replace(/\s+/g, ' ')}` : ago(p.at)}</small></button>
                <IB icon="x" size={16} label="Take out of this list" onClick={() => void forgetPrompts(p.id).catch(tellProblem)} />
              </div>))}
      </div>
      <div className="q2" style={{ marginTop: 18 }}>{list?.length ? <B danger={sure} style={{ marginRight: 'auto', marginLeft: -14 }} onClick={clear} onBlur={() => setSure(false)}>{sure ? 'Clear all of them' : 'Clear the list'}</B> : null}<B q onClick={onClose}>Close</B></div>
    </Dialog>
  );
}
