import { CameraView, scanFromURLAsync, useCameraPermissions } from 'expo-camera';
import Constants from 'expo-constants';
import { Image } from 'expo-image';
import * as ImagePicker from 'expo-image-picker';
import * as Linking from 'expo-linking';
import { useCallback, useEffect, useRef, useState } from 'react';
import { ActivityIndicator, BackHandler, StyleSheet, View, useWindowDimensions } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { done, tick } from '@/lib/feel';
import { addressFrom, fromSquare, mayLookAround, search } from '@/lib/find';
import { link, pair } from '@/lib/pc';
import { prefs } from '@/lib/prefs';
import type { Address } from '@/lib/types';
import { say } from '@/lib/words';

import { Button, Icon, IconButton, Input, Page, Press, Scroll, T } from './parts';
import { GUTTER, useC } from './theme';
import { NEWS } from './whatsNew';

const KEYS = ['1', '2', '3', '4', '5', '6', '7', '8', '9', '', '0', '<'];

/** Once per phone: the square or the eight numbers the PC shows. */
export function Pairing() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const { height, fontScale } = useWindowDimensions();
  const removed = link.useValue((l) => l.removed);
  const [code, setCode] = useState('');
  const [problem, setProblem] = useState('');
  const [busy, setBusy] = useState(false);
  const [scan, setScan] = useState(false);
  const [where, setWhere] = useState<string | null>(null);
  const looking = useRef<Promise<Address[]> | null>(null);
  const url = Linking.useLinkingURL();

  const go = useCallback(async (digits: string, addresses: Address[]) => {
    setBusy(true);
    setProblem('');
    try {
      await pair(digits, addresses, Constants.deviceName ?? 'Phone');
      if (!prefs.get().seenWhatsNew) prefs.set({ seenWhatsNew: NEWS.id });
      done(true);
    } catch (e) {
      done(false);
      setProblem(say(e));
      setCode('');
      setBusy(false);
    }
  }, []);

  const read = useCallback(async (text: string) => {
    const got = fromSquare(text);
    if (!got) return setProblem('That isn’t the square Forge Heart shows. Open Forge Heart on your PC and scan the one there.');
    setCode(got.code);
    if (await mayLookAround()) void go(got.code, got.addresses);
    else setProblem('Android needs your permission before this app can reach your PC. Allow it, then scan again.');
  }, [go]);

  useEffect(() => {
    if (url && fromSquare(url)) void Promise.resolve().then(() => read(url));
  }, [url, read]);

  const press = async (k: string) => {
    tick();
    setProblem('');
    if (k === '<') return setCode((d) => d.slice(0, -1));
    const next = (code + k).slice(0, 8);
    setCode(next);
    // Looks for the PC while the numbers are typed, so nothing is left to wait for at the end.
    looking.current ??= mayLookAround().then((ok) => (ok ? search() : []));
    if (next.length < 8) return;
    setBusy(true);
    const typed = where ? addressFrom(where) : null;
    const found = typed ? [typed] : await looking.current;
    looking.current = null;
    if (found.length) return go(next, found);
    setBusy(false);
    setCode('');
    setWhere((w) => w ?? '');
    setProblem('Your PC wasn’t found on this Wi-Fi. Type the address shown under the numbers on your PC, then the numbers again.');
  };

  if (scan) return <Scanner onText={(t) => { setScan(false); void read(t); }} onClose={() => setScan(false)} />;
  const small = height < 760 || fontScale > 1.15;
  return (
    <Page>
      <Scroll foot={16} contentContainerStyle={{ paddingTop: insets.top + (small ? 20 : 40), paddingHorizontal: GUTTER }}>
        <Image source={require('../../assets/mark.png')} style={{ width: small ? 64 : 88, height: small ? 64 : 88 }} accessible={false} />
        <T v="title" accessibilityRole="header" style={{ marginTop: 20 }}>{removed ? 'Pair again' : 'Pair with your PC'}</T>
        <T v="body" color={c.mute} style={{ marginTop: 8 }}>
          {removed ? 'This phone was removed on your PC. Open Forge Heart there and scan the square, or type its eight numbers.' : 'On the PC, open Forge Heart from the Start menu. Scan the square it shows, or type its eight numbers.'}
        </T>
        <Button icon="qr-code" label="Scan the square" onPress={() => setScan(true)} disabled={busy} style={{ marginTop: 22 }} />
        <View accessible accessibilityLabel={code ? `${code.split('').join(' ')}` : 'Eight numbers from your PC'} style={s.boxes}>
          {Array.from({ length: 8 }, (_, k) => (
            <View key={k} style={[s.box, { backgroundColor: c.up, borderColor: k === code.length && !busy ? c.act : 'transparent' }]}>
              <T v="value" allowFontScaling={false} style={{ fontSize: 24, lineHeight: 30 }}>{code[k] ?? ''}</T>
            </View>
          ))}
        </View>
        {where !== null ? <Input value={where} onChangeText={setWhere} placeholder="192.168.1.20" accessibilityLabel="Your PC’s address" keyboardType="url" autoCapitalize="none" autoCorrect={false} box={{ marginTop: 14 }} /> : null}
        <View style={{ minHeight: 44, marginTop: 14 }} accessibilityLiveRegion="polite">
          {busy ? (
            <View style={{ flexDirection: 'row', gap: 10, alignItems: 'center' }}><ActivityIndicator color={c.act} /><T v="text" color={c.mute}>Finding your PC</T></View>
          ) : problem ? <T v="text" color={c.bad}>{problem}</T> : null}
        </View>
      </Scroll>
      <View style={[s.pad, { backgroundColor: c.low, paddingBottom: insets.bottom + 14 }]}>
        {KEYS.map((k, n) =>
          k ? (
            <Press key={k} onPress={() => void press(k)} disabled={busy} accessibilityLabel={k === '<' ? 'Delete' : k} style={[s.key, small && { height: 46 }, k !== '<' && { backgroundColor: c.up }]}>
              {k === '<' ? <Icon name="backspace" /> : <T v="value" maxFontSizeMultiplier={1.2} style={{ fontSize: 23, lineHeight: 29, fontFamily: 'Archivo-Medium' }}>{k}</T>}
            </Press>
          ) : <View key={`e${n}`} style={s.key} />,
        )}
      </View>
    </Page>
  );
}

function Scanner({ onText, onClose }: { onText: (t: string) => void; onClose: () => void }) {
  const c = useC();
  const insets = useSafeAreaInsets();
  const [allowed, request] = useCameraPermissions();
  const [note, setNote] = useState('');
  const got = useRef(false);
  const { width } = useWindowDimensions();
  useEffect(() => {
    if (allowed && !allowed.granted && allowed.canAskAgain) void request();
  }, [allowed, request]);
  useEffect(() => {
    const b = BackHandler.addEventListener('hardwareBackPress', () => (onClose(), true));
    return () => b.remove();
  }, [onClose]);
  const fromPhoto = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'] });
    if (r.canceled) return;
    const codes = await scanFromURLAsync(r.assets[0]!.uri, ['qr']).catch(() => []);
    if (codes[0]) onText(codes[0].data);
    else setNote('There’s no square in that picture.');
  };
  const side = Math.min(width - 96, 300);
  return (
    <View style={{ flex: 1, backgroundColor: '#0b1117' }}>
      {allowed?.granted ? (
        <CameraView style={StyleSheet.absoluteFill} facing="back" barcodeScannerSettings={{ barcodeTypes: ['qr'] }}
          onBarcodeScanned={({ data }) => { if (!got.current) { got.current = true; onText(data); } }} />
      ) : null}
      <View style={{ paddingTop: insets.top + 4, paddingHorizontal: 8 }}><View style={{ width: 46, borderRadius: 23, backgroundColor: '#0b1117aa' }}><IconButton icon="x" label="Close" onPress={onClose} color="#fff" /></View></View>
      <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', gap: 22 }}>
        {allowed?.granted ? <View style={{ width: side, height: side, borderWidth: 3, borderColor: '#f3dd9d', borderRadius: 20 }} /> : null}
        <T v="body" color="#fff" style={{ textAlign: 'center', marginHorizontal: 40, backgroundColor: '#0b1117aa', paddingHorizontal: 14, paddingVertical: 8, borderRadius: 10, overflow: 'hidden' }}>
          {note || (allowed && !allowed.granted ? 'The camera isn’t allowed for this app. Choose a photo of the square, or go back and type the eight numbers.' : 'Point at the square on your PC')}
        </T>
      </View>
      <View style={{ paddingHorizontal: GUTTER, paddingBottom: insets.bottom + 20 }}><Button quiet icon="image" label="Choose a photo of it" onPress={() => void fromPhoto()} style={{ backgroundColor: c.up }} /></View>
    </View>
  );
}

const s = StyleSheet.create({
  boxes: { flexDirection: 'row', gap: 7, marginTop: 20 },
  box: { flex: 1, height: 56, borderRadius: 9, borderWidth: 2, alignItems: 'center', justifyContent: 'center' },
  pad: { flexDirection: 'row', flexWrap: 'wrap', paddingHorizontal: 8, paddingTop: 10, rowGap: 8 },
  key: { width: '32%', marginHorizontal: '0.66%', height: 54, borderRadius: 9, alignItems: 'center', justifyContent: 'center' },
});
