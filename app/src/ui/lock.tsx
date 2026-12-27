import { useEffect } from 'react';
import { Image, Modal, View } from 'react-native';

import { lock, unlock } from '@/lib/lock';

import { Button, T } from './parts';
import { useC } from './theme';

/** Over everything, sheets too, until the phone's owner opens it. */
export function Lock() {
  const c = useC();
  const is = lock.useValue((l) => l.is), shut = is === 'shut';
  useEffect(() => {
    if (shut) void unlock();
  }, [shut]);
  return (
    <Modal visible={is !== 'open'} animationType="none" onRequestClose={() => {}} statusBarTranslucent navigationBarTranslucent>
      <View style={{ flex: 1, backgroundColor: c.bg, alignItems: 'center', justifyContent: 'center', paddingHorizontal: 40 }}>
        <Image source={require('../../assets/mark.png')} style={{ width: 88, height: 88 }} accessible={false} />
        {shut ? (
          <>
            <T v="head" accessibilityRole="header" style={{ marginTop: 20, textAlign: 'center' }}>Forge Heart is locked</T>
            <Button label="Unlock" icon="lock-open" onPress={() => void unlock()} style={{ marginTop: 24, alignSelf: 'stretch' }} />
          </>
        ) : null}
      </View>
    </Modal>
  );
}
