import { useState } from 'react';
import { View } from 'react-native';

import { ask, check, link } from '@/lib/pc';
import { took } from '@/lib/words';

import { Button, Strike, T } from './parts';
import { confirm, tellProblem } from './say';
import { useC } from './theme';

export async function setPower(action: 'start' | 'stop') {
  try {
    await ask(`/fh/forge/${action}`, { method: 'POST', timeout: 40000 });
    await check();
  } catch (e) {
    tellProblem(e);
  }
}
export const askToStop = () => confirm({ title: 'Stop Forge?', text: 'The one being made stops. What’s waiting goes on once Forge is started again, which takes about a minute.', yes: 'Stop Forge', danger: true, onYes: () => void setPower('stop') });

/** What to press while there's nothing to make pictures with yet. Nothing when Forge is on. */
export function PowerButton() {
  const c = useC();
  const state = link.useValue((l) => l.state), forge = link.useValue((l) => l.status?.forge);
  const [asked, setAsked] = useState(false);
  const go = async (what: () => Promise<unknown>) => {
    setAsked(true);
    await what();
    setAsked(false);
  };
  if (state === 'looking') return <Button label="Finding your PC" busy onPress={() => {}} />;
  if (state === 'off')
    return (
      <View style={{ gap: 10 }}>
        <T v="text" color={c.mute} style={{ textAlign: 'center' }}>No connection. Check your internet and try again.</T>
        <Button quiet label="Try again" icon="arrows-clockwise" busy={asked} onPress={() => void go(check)} />
      </View>
    );
  if (!forge || forge.state === 'on') return null;
  if (forge.state === 'off')
    return (
      <View style={{ gap: 10 }}>
        {forge.failed ? <T v="text" color={c.bad} style={{ textAlign: 'center' }}>Forge closed while it was starting. Try again, or look at its window on your PC.</T> : null}
        <Strike label="Start Forge" icon="power" busy={asked} onPress={() => void go(() => setPower('start'))} />
      </View>
    );
  return <Button busy label={forge.state === 'stopping' ? 'Stopping Forge' : `Starting Forge${forge.seconds && forge.seconds > 3 ? `, ${took(forge.seconds)} so far` : ''}`} onPress={() => {}} />;
}
