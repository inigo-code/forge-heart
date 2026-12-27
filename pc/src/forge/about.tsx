import { HEART_APPS, MADE_BY, THANKS, WHAT } from '@/lib/about';
import { link } from '@/lib/pc';
import { GET, newer } from '@/lib/update';

import { Block } from '../ui/fields';
import { B, IB, Sw } from '../ui/parts';
import type { Mine } from './forge';

/** What this is, who made it, and whose work it stands on. */
export function About({ m, change }: { m: Mine | null; change: (v: Partial<Mine>) => void }) {
  const version = link.useValue((l) => l.status?.version), latest = link.useValue((l) => l.status?.latest), out = newer(latest, version);
  return (
    <div className="pane"><div className="hdr"><h2>About</h2></div><div className="sheet scroll"><div className="w1">
      <div className="row" style={{ gap: 24, paddingBottom: 26 }}>
        <img src="/fh/page/mark.png" alt="" width={112} height={112} />
        <div className="grow"><h1>Forge Heart</h1><p className="mute" style={{ marginTop: 4 }}>{WHAT}</p><p style={{ marginTop: 12 }}><b className="lit">{MADE_BY}</b></p></div>
      </div>
      {out ? <Block wide end first label={`Forge Heart ${latest} is out`} info="Your browser downloads it. Open the file to install it over this one, and what you have stays. The phone tells you about its own."><B l icon="download-simple" onClick={() => void window.open(GET.pc, '_blank', 'noreferrer')}>{`Get ${latest}`}</B></Block> : null}
      <Block wide end first={!out} label="Version" info="Keep the phone on the same one, so everything works together"><span className="sel">{version}</span></Block>
      {m ? <Block wide end label="Say when a new version is out" info="Asks GitHub for its number, twice a day at most. Nothing about you or this PC goes along"><Sw label="Say when a new version is out" on={m.news} set={(v) => change({ news: v })} /></Block> : null}
      <h3>Made with</h3>
      {THANKS.map((t, k) => <Site key={t.name} first={!k} {...t} />)}
      <h3>From the same maker</h3>
      <Site first {...HEART_APPS} />
    </div></div></div>
  );
}
const Site = ({ name, about, url, first }: { name: string; about: string; url: string; first?: boolean }) => <Block wide end first={first} label={name} info={about}><IB icon="arrow-square-out" label={`Open the ${name} page`} onClick={() => void window.open(url, '_blank', 'noreferrer')} /></Block>;
