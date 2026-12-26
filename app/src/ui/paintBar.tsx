import { useState } from 'react';
import type { ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';

import type { Stroke } from '@/lib/types';

import type { Tool } from './canvas';
import { Colours } from './fields';
import { IconButton, Press, T } from './parts';
import { Rule } from './rule';
import { GUTTER, useC } from './theme';

/** Brush, eraser, undo, and how wide the brush is. */
export function PaintBar({ tool, setTool, brush, setBrush, strokes, onStrokes, color, setColor, children }: {
  tool: Tool; setTool: (t: Tool) => void; brush: number; setBrush: (n: number) => void; strokes: Stroke[]; onStrokes: (s: Stroke[]) => void; color: string | null; setColor: (c: string) => void; children?: ReactNode;
}) {
  const c = useC();
  const [colours, setColours] = useState(false);
  const [undone, setUndone] = useState<{ after: number; stroke: Stroke }[]>([]);
  const redo = undone.at(-1)?.after === strokes.length ? undone.at(-1)! : null;
  return (
    <>
      <View style={[s.bar, { borderBottomColor: c.line }]}>
        <IconButton icon="paint-brush" label="Brush" filled={tool === 'brush'} on={tool === 'brush'} color={tool === 'brush' ? c.act : c.ink} onPress={() => setTool('brush')} />
        <IconButton icon="eraser" label="Eraser" filled={tool === 'eraser'} on={tool === 'eraser'} color={tool === 'eraser' ? c.act : c.ink} onPress={() => setTool('eraser')} />
        {color !== null ? (
          <Press onPress={() => setColours(!colours)} accessibilityLabel="Brush colour" accessibilityState={{ expanded: colours }} style={s.dotBox}><View style={[s.dot, { backgroundColor: color, borderColor: colours ? c.act : c.ink }]} /></Press>
        ) : null}
        <IconButton icon="arrow-u-up-left" label="Undo" disabled={!strokes.length} onPress={() => { setUndone([...(redo ? undone : []), { after: strokes.length - 1, stroke: strokes.at(-1)! }]); onStrokes(strokes.slice(0, -1)); }} />
        <IconButton icon="arrow-u-up-right" label="Redo" disabled={!redo} onPress={() => { if (!redo) return; setUndone(undone.slice(0, -1)); onStrokes([...strokes, redo.stroke]); }} />
        {children}
      </View>
      {colours && color !== null ? <View style={{ marginHorizontal: GUTTER, paddingVertical: 14 }}><Colours value={color} onChange={setColor} /></View> : null}
      <View style={s.size}>
        <T v="label" style={{ width: 74 }}>Brush</T>
        <View style={{ flex: 1 }}><Rule label="Brush size" value={Math.round(brush * 100)} min={1} max={40} step={1} unit="%" onChange={(n) => setBrush(n / 100)} /></View>
      </View>
    </>
  );
}
const s = StyleSheet.create({
  bar: { flexDirection: 'row', alignItems: 'center', paddingHorizontal: 10, paddingVertical: 3, borderBottomWidth: 1 },
  dotBox: { width: 46, height: 46, alignItems: 'center', justifyContent: 'center' },
  dot: { width: 26, height: 26, borderRadius: 13, borderWidth: 2 },
  size: { flexDirection: 'row', alignItems: 'center', marginHorizontal: GUTTER, paddingTop: 12, paddingBottom: 14 },
});
