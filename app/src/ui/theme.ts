import { useColorScheme } from 'react-native';

import { prefs } from '@/lib/prefs';

// Blued steel by night, ground steel by day (design/board.css). One pale straw for what is on or can be pressed.

const night = {
  dark: true as boolean,
  bg: '#1c2833', low: '#16202a', up: '#273644', up2: '#324453', line: '#3a4d5d',
  ink: '#eef2f4', mute: '#a9b8c4', act: '#f3dd9d', on: '#1b2530', rule: '#7f93a3', bad: '#ff9d8c',
  mark: '#16202a', sel: '#f3dd9d55', shine: '#ffffff1f', shade: '#00000033', veil: '#0b1117b8', actPress: '#e3c878',
};
export type Colors = typeof night;
const day: Colors = {
  dark: false,
  bg: '#e4e9ec', low: '#d6dde2', up: '#f6f8f9', up2: '#ffffff', line: '#bcc8d0',
  ink: '#15212c', mute: '#4b5d6b', act: '#20394f', on: '#f7e6b4', rule: '#6b7f8e', bad: '#a5301d',
  mark: '#d9e2e8', sel: '#20394f3d', shine: '#ffffff', shade: '#0000001f', veil: '#15212c99', actPress: '#33536e',
};
export const LOOKS = { night, day };

/** The colours steel turns as it is heated, pale straw to blue: the bar on Make while a picture forms, and nothing else. */
export const HEAT = [['0', '#f6e7b4'], ['0.22', '#edc774'], ['0.44', '#cf8d50'], ['0.64', '#a4607a'], ['0.82', '#5f6fb0'], ['1', '#6fb0d6']] as const;

export function useDark(): boolean {
  const look = prefs.useValue((p) => p.look);
  const phone = useColorScheme();
  return look === 'system' ? phone !== 'light' : look === 'dark';
}
export const useC = (): Colors => (useDark() ? night : day);

export const GUTTER = 20;

const f = (fontFamily: string, fontSize: number, lineHeight: number, letterSpacing = 0) => ({ fontFamily, fontSize, lineHeight, letterSpacing });
export const TYPE = {
  title: f('Archivo-Title', 30, 35, -0.3),
  head: f('Archivo-Head', 21, 27),
  model: f('Archivo-Head', 18, 23),
  button: f('Archivo-Head', 18, 24),
  value: f('Archivo-Semi', 18, 24),
  strong: f('Archivo-Semi', 16, 21),
  label: f('Archivo-Medium', 15, 20),
  body: f('Archivo-Text', 16, 24),
  edit: f('Archivo-Text', 18, 28),
  text: f('Archivo-Text', 15, 22),
  small: f('Archivo-Text', 13.5, 18),
  tab: f('Archivo-Medium', 13, 17),
} as const;
export type Role = keyof typeof TYPE;
