import Constants from 'expo-constants';
import { useFonts } from 'expo-font';
import { activateKeepAwakeAsync, deactivateKeepAwake } from 'expo-keep-awake';
import { NavigationBar } from 'expo-navigation-bar';
import { Stack, router } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import * as SystemUI from 'expo-system-ui';
import { useEffect } from 'react';
import { Platform, View } from 'react-native';
import { GestureHandlerRootView } from 'react-native-gesture-handler';
import { useReducedMotion } from 'react-native-reanimated';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { arrived, useBringing } from '@/lib/civitai';
import { tidy } from '@/lib/files';
import { search } from '@/lib/find';
import { jobs, useJobs, wentWrong } from '@/lib/jobs';
import { lock, useLock } from '@/lib/lock';
import { readSchemas } from '@/lib/make';
import { forgeOn, link, useWatch } from '@/lib/pc';
import { prefs } from '@/lib/prefs';
import { useSync } from '@/lib/sync';
import { useTelling } from '@/lib/telling';
import { newer } from '@/lib/update';
import { JOB } from '@/lib/words';
import { Lock } from '@/ui/lock';
import { Pairing } from '@/ui/pairing';
import { PictureSheet } from '@/ui/pictureSheet';
import { Notes, Questions, tell } from '@/ui/say';
import { useC } from '@/ui/theme';
import { WhatsNew } from '@/ui/whatsNew';

SplashScreen.preventAutoHideAsync().catch(() => {});
SplashScreen.setOptions({ duration: 220, fade: true });

export const unstable_settings = { anchor: '(tabs)' };

// On Android the fonts are built into the app (app.json). The preview in a browser loads them here.
const FONTS: Record<string, number> =
  Platform.OS === 'web'
    ? {
        'Archivo-Text': require('../../assets/fonts/Archivo-Text.ttf'), 'Archivo-Medium': require('../../assets/fonts/Archivo-Medium.ttf'), 'Archivo-Semi': require('../../assets/fonts/Archivo-Semi.ttf'),
        'Archivo-Head': require('../../assets/fonts/Archivo-Head.ttf'), 'Archivo-Title': require('../../assets/fonts/Archivo-Title.ttf'), ForgeIcons: require('../../assets/fonts/ForgeIcons.ttf'),
      }
    : {};

/** The screen stays on while a picture is made, if you asked for that. */
function Awake() {
  useEffect(() => {
    const lit = activateKeepAwakeAsync('making').catch(() => {});
    return () => void lit.then(() => deactivateKeepAwake('making')).catch(() => {});
  }, []);
  return null;
}

/** Keeps the PC's state, the queue and Forge's controls up to date behind every page. */
function Keeper() {
  useWatch(search);
  useJobs();
  useTelling();
  useLock();
  useBringing();
  useEffect(() => {
    arrived.say = (name) => tell(`${name} is ready to use`);
    // One that went wrong while the next is already on screen would otherwise pass by unseen.
    wentWrong.say = (j) => {
      if (jobs.get().shown !== j.id) tell(JOB[j.problem ?? 'unknown'][0], 'See why', () => { jobs.set({ shown: j.id, follow: false }); router.dismissTo('/'); });
    };
  }, []);
  useSync();
  const out = link.useValue((l) => (newer(l.status?.latest, Constants.expoConfig?.version) ? l.status!.latest! : ''));
  useEffect(() => {
    if (!out || prefs.get().heardOf === out) return;
    prefs.set({ heardOf: out });
    tell(`Forge Heart ${out} is out`, 'See it', () => router.navigate('/about'));
  }, [out]);
  const on = link.useValue(forgeOn), boot = link.useValue((l) => l.status?.boot ?? -1);
  useEffect(() => {
    if (on) void readSchemas();
  }, [on, boot]);
  const making = jobs.useValue((j) => !!j.now), keep = prefs.useValue((p) => p.awake);
  return making && keep ? <Awake /> : null;
}

export default function Root() {
  const [loaded, failed] = useFonts(FONTS);
  const c = useC();
  const reduced = useReducedMotion();
  const paired = link.useValue((l) => l.paired), lock_ = lock.useValue((l) => l.is !== 'open');
  const ready = loaded || !!failed;
  useEffect(() => {
    if (ready) requestAnimationFrame(() => SplashScreen.hideAsync().catch(() => {}));
  }, [ready]);
  useEffect(() => {
    if (Platform.OS === 'web') return;
    const t = setTimeout(tidy, 5000);
    return () => clearTimeout(t);
  }, []);
  useEffect(() => {
    void SystemUI.setBackgroundColorAsync(c.bg).catch(() => {});
  }, [c.bg]);
  if (!ready) return null;
  return (
    <GestureHandlerRootView style={{ flex: 1, backgroundColor: c.bg }}>
      <SafeAreaProvider>
        <StatusBar style={c.dark ? 'light' : 'dark'} />
        {Platform.OS === 'android' ? <NavigationBar style={c.dark ? 'light' : 'dark'} /> : null}
        <Keeper />
        <View style={{ flex: 1 }}>
          <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: c.bg }, animation: reduced ? 'fade' : 'ios_from_right', freezeOnBlur: true }}>
            <Stack.Screen name="(tabs)" />
            <Stack.Screen name="choose" options={{ animation: reduced ? 'fade' : 'slide_from_bottom' }} />
            <Stack.Screen name="prompt" options={{ animation: reduced ? 'fade' : 'fade_from_bottom' }} />
            <Stack.Screen name="paint" options={{ animation: 'fade', gestureEnabled: false }} />
            <Stack.Screen name="picture" options={{ animation: 'fade' }} />
          </Stack>
          {paired ? null : <View style={{ position: 'absolute', inset: 0 }}><Pairing /></View>}
        </View>
        <PictureSheet />
        {lock_ ? null : <WhatsNew />}
        <Questions />
        <Notes />
        <Lock />
      </SafeAreaProvider>
    </GestureHandlerRootView>
  );
}
