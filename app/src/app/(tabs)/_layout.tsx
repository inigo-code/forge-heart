import { Tabs } from 'expo-router/js-tabs';
import { Pressable, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { Temper } from '@/ui/glow';
import { Icon, T } from '@/ui/parts';
import type { IconName } from '@/ui/parts';
import { useC } from '@/ui/theme';

const TABS: Record<string, [string, IconName]> = { index: ['Make', 'hammer'], pictures: ['Pictures', 'images'], models: ['Models', 'cube'], forge: ['Forge', 'desktop-tower'] };

type BarProps = { state: { index: number; routes: { name: string; key: string }[] }; navigateToTab: (key: string) => void };

function Bar({ state, navigateToTab }: BarProps) {
  const c = useC();
  const insets = useSafeAreaInsets();
  return (
    <View accessibilityRole="tablist" style={{ flexDirection: 'row', backgroundColor: c.bg, borderTopWidth: 1, borderTopColor: c.line, paddingHorizontal: 8, paddingBottom: insets.bottom }}>
      {state.routes.map((r, k) => {
        const tab = TABS[r.name];
        if (!tab) return null;
        const on = k === state.index;
        return (
          <Pressable key={r.key} accessibilityRole="tab" accessibilityLabel={tab[0]} accessibilityState={{ selected: on }} onPress={() => !on && navigateToTab(r.key)}
            style={({ pressed }) => ({ flex: 1, minHeight: 58, alignItems: 'center', justifyContent: 'center', gap: 3, opacity: pressed && !on ? 0.6 : 1 })}>
            {on ? <View style={{ position: 'absolute', top: -1, width: 44, height: 3, borderBottomLeftRadius: 3, borderBottomRightRadius: 3, overflow: 'hidden' }}><Temper /></View> : null}
            <Icon name={tab[1]} filled={on} color={on ? c.act : c.mute} />
            <T v="tab" numberOfLines={1} maxFontSizeMultiplier={1.15} color={on ? c.ink : c.mute} style={on && { fontFamily: 'Archivo-Semi' }}>{tab[0]}</T>
          </Pressable>
        );
      })}
    </View>
  );
}

export default function TabsLayout() {
  const c = useC();
  return (
    <Tabs tabBar={(p) => <Bar {...(p as unknown as BarProps)} />} screenOptions={{ headerShown: false, sceneStyle: { backgroundColor: c.bg }, tabBarHideOnKeyboard: true, freezeOnBlur: true }}>
      <Tabs.Screen name="index" />
      <Tabs.Screen name="pictures" />
      <Tabs.Screen name="models" />
      <Tabs.Screen name="forge" />
    </Tabs>
  );
}
