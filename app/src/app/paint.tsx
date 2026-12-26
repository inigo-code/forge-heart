import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

import { painting } from '@/lib/getPicture';
import { Canvas } from '@/ui/canvas';
import type { Tool } from '@/ui/canvas';
import { PaintBar } from '@/ui/paintBar';
import { IconButton, Page, Top } from '@/ui/parts';
import { confirm } from '@/ui/say';

/** The whole screen for painting, for the small parts. */
export default function Paint() {
  const insets = useSafeAreaInsets();
  const [now] = useState(painting.get().now);
  const [strokes, setStrokes] = useState(now?.strokes ?? []);
  const [tool, setTool] = useState<Tool>('brush');
  const [brush, setBrush] = useState(now?.brush ?? 0.06);
  const [color, setColor] = useState('#ffffff');
  const [box, setBox] = useState<{ width: number; height: number } | null>(null);
  if (!now) return <Page><Top title="Paint" close /></Page>;
  const done = () => { now.onDone(strokes); router.back(); };
  return (
    <Page style={{ paddingBottom: insets.bottom }}>
      <Top title={now.sketch ? 'Sketch' : 'Mark the part'} onBack={done} close right={
        <>
          <IconButton icon="trash" label="Clear everything painted" disabled={!strokes.length} onPress={() => confirm({ title: 'Clear everything painted?', yes: 'Clear', danger: true, onYes: () => setStrokes([]) })} />
          <IconButton icon="check" label="Done" onPress={done} />
        </>
      } />
      <View style={{ flex: 1 }} onLayout={(e) => setBox({ width: e.nativeEvent.layout.width, height: e.nativeEvent.layout.height })}>
        {box ? <Canvas source={now.source} strokes={strokes} onStrokes={setStrokes} tool={tool} brush={brush} color={now.sketch ? color : null} {...box} /> : null}
      </View>
      <PaintBar tool={tool} setTool={setTool} brush={brush} setBrush={setBrush} strokes={strokes} onStrokes={setStrokes} color={now.sketch ? color : null} setColor={setColor} />
    </Page>
  );
}
