import { useLocalSearchParams } from 'expo-router';

import { settings, titleOf } from '@/lib/settings';
import { Page, Top, Wait } from '@/ui/parts';
import { SettingList } from '@/ui/settingList';

export default function SettingsSection() {
  const { section = '' } = useLocalSearchParams<{ section: string }>();
  const fields = settings.useValue((s) => s.list?.find((x) => x.title === section)?.fields);
  return <Page><Top title={titleOf(section)} />{fields ? <SettingList items={fields} /> : <Wait />}</Page>;
}
