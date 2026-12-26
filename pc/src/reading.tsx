import { useEffect, useState } from 'react';

import { readInfo } from '@/lib/infotext';
import { applyInfo, setPictures, undoable } from '@/lib/make';
import { ask } from '@/lib/pc';
import type { Source } from '@/lib/types';
import { plain, took } from '@/lib/words';

import { copyText, useInfo } from './acts';
import { toMake, ui } from './state';
import { addPictures, sourceUrl } from './ui/files';
import { B, Wait } from './ui/parts';
import { Dialog, tell, tellProblem } from './ui/say';

/** Forge's PNG Info: what made this picture? */
export function Reading({ of }: { of: Source | true }) {
  const p = of === true ? null : of, [info, setInfo] = useState<string | null>(null), close = () => ui.set({ reading: null });
  useEffect(() => { if (!p) return; setInfo(null); ask<{ info: string | null }>('/fh/info', { json: p.ref, timeout: 60000 }).then((r) => setInfo(r.info ?? '')).catch((e) => { setInfo(''); tellProblem(e); }); }, [p]);
  const got = info ? readInfo(info) : null, v = got?.values ?? {};
  if (!p) return <Dialog title="Read a picture’s settings" onClose={close}><p>Forge writes the prompt and every setting into its pictures. Many apps strip them out when they send a picture on, so use the original file.</p><div className="q2"><B q onClick={close}>Cancel</B><B l icon="image" onClick={() => addPictures(([s]) => s && ui.set({ reading: s }), false)}>Choose a picture</B></div></Dialog>;
  return (
    <Dialog title={info === '' ? 'No settings in this one' : 'What made this picture'} onClose={close} wide={760}>
      <div style={{ display: 'grid', gridTemplateColumns: '250px 1fr', gap: 22, margin: '16px 0 20px' }}>
        <img src={sourceUrl(p)} alt="" style={{ width: 250, maxHeight: 360, objectFit: 'contain', objectPosition: 'top', borderRadius: 6 }} />
        <div className="scroll sel" style={{ maxHeight: 380 }}>{info === null ? <Wait /> : info === '' ? <p style={{ marginTop: 0 }}>Many apps strip the settings out when they send a picture on. You can still work from the picture itself.</p> : <><div style={{ overflowWrap: 'anywhere', lineHeight: 1.5 }}>{got!.prompt}</div><div className="kv">{([['Model', v.Model && plain(v.Model)], ['Settings', [v.Steps && `${v.Steps} steps`, v.Sampler, v['CFG scale'] && `CFG ${v['CFG scale']}`].filter(Boolean).join(', ')], ['Size', v.Size?.replace('x', ' × ')], ['Seed', v.Seed], ['Time taken', v['Time taken'] && took(parseFloat(v['Time taken']))], ['Negative', got!.negative]] as [string, string | undefined][]).flatMap(([a, b]) => (b ? [<span key={a}>{a}</span>, <span key={`${a}v`}>{b}</span>] : []))}</div></>}</div>
      </div>
      <div className="q2">{info ? <><B icon="copy" style={{ marginRight: 'auto' }} onClick={() => copyText(info, 'Settings copied')}>Copy it all</B><B q onClick={() => { const undo = undoable('img2img'); applyInfo(info, 'img2img'); setPictures([p]); ui.set({ paint: true }); close(); toMake('image'); tell('Its settings are on Make', 'Undo', undo); }}>Use on Image</B><B l onClick={() => { close(); void useInfo(info); }}>Use on Text</B></> : info === '' ? <B l onClick={() => { setPictures([p]); ui.set({ paint: true }); close(); toMake('image'); }}>Work from it on Image</B> : null}</div>
    </Dialog>
  );
}
