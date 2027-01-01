import { useColorScheme } from 'react-native';

import { prefs } from '@/lib/prefs';
import { TEMPER } from '@/lib/temper';

// A dark bench by night, ground steel by day, lit by the picture you're looking at. Straw or copper for what is on or can be pressed.
// What lies on the page is see-through, so that light reaches it; `plate` is for what floats above something else.

const night = {
  dark: true as boolean,
  bg: '#0b1116', plate: '#1a242c', low: '#04080b80', up: '#cbe1f017', up2: '#cbe1f02e', line: '#cbe1f024',
  ink: '#f1f5f7', mute: '#a9b7c2', act: '#f4cf7c', on: '#1d1409', rule: '#8396a4', bad: '#ff9d8c',
  mark: '#cbe1f029', sel: '#f4cf7c4d', shine: '#ffffff26', shade: '#00000033', veil: '#04080bb8', actPress: '#e3b95c',
  steel: ['#2a3640', '#1b252d'], trough: '#1f2a32',
};
export type Colors = typeof night;
const day: Colors = {
  dark: false,
  bg: '#e7ecef', plate: '#f8fafb', low: '#1a2b3917', up: '#ffffff9e', up2: '#ffffffeb', line: '#1a2b3926',
  ink: '#0f1a23', mute: '#425360', act: '#8a3b14', on: '#fff6e6', rule: '#687c8a', bad: '#a5301d',
  mark: '#ffffffd9', sel: '#d98a4a59', shine: '#ffffff', shade: '#0000001f', veil: '#0f1a2399', actPress: '#a34a1c',
  steel: ['#fbfcfd', '#dfe6ea'], trough: '#cfd8de',
};
export const LOOKS = { night, day };

/** Where each colour of heated steel stands on the scale. */
export const HEAT = ([0, 0.22, 0.44, 0.64, 0.82, 1] as const).map((o, k) => [o, TEMPER[k]!] as const);

export function useDark(): boolean {
  const look = prefs.useValue((p) => p.look);
  const phone = useColorScheme();
  return look === 'system' ? phone !== 'light' : look === 'dark';
}
export const useC = (): Colors => (useDark() ? night : day);

export const GUTTER = 20;

const f = (fontFamily: string, fontSize: number, lineHeight: number, letterSpacing = 0) => ({ fontFamily, fontSize, lineHeight, letterSpacing });
export const TYPE = {
  step: f('Archivo-Title', 64, 66, -3),
  title: f('Archivo-Title', 32, 37, -0.5),
  word: f('Archivo-Title', 23, 30, -0.2),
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
