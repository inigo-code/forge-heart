import { useLocalSearchParams } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';
import { BackHandler, View } from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { WebView } from 'react-native-webview';

import { ask, onPc } from '@/lib/pc';
import { say } from '@/lib/words';
import { Empty, IconButton, Page, Top, Wait } from '@/ui/parts';
import { useC } from '@/ui/theme';

/** Turns to the tab with this name as soon as the page has drawn it. */
const turnTo = (tab: string) => `(function(){var n=0,t=setInterval(function(){
  var a=window.gradioApp?gradioApp():document,b=[].slice.call(a.querySelectorAll('#tabs > .tab-nav button, #tabs button[role=tab]')).find(function(x){return x.textContent.trim()===${JSON.stringify(tab)}});
  if(b){clearInterval(t);b.click();window.ReactNativeWebView.postMessage('there')}else if(++n>240){clearInterval(t);window.ReactNativeWebView.postMessage('there')}
},250)})();true;`;

/** Forge's own page. The phone is let in with a ticket that works once, so its key never enters the page. */
export default function Desktop() {
  const c = useC();
  const insets = useSafeAreaInsets();
  const { tab } = useLocalSearchParams<{ tab?: string }>();
  const web = useRef<WebView<object>>(null);
  const [uri, setUri] = useState<string | null>(null);
  const [problem, setProblem] = useState('');
  const [there, setThere] = useState(false);
  const back = useRef(false);
  const open = useCallback(() => {
    setProblem('');
    setThere(false);
    ask<{ path: string }>('/fh/desktop', { method: 'POST' }).then((r) => setUri(onPc(r.path).uri)).catch((e) => setProblem(say(e)));
  }, []);
  useEffect(() => {
    void Promise.resolve().then(open);
    const b = BackHandler.addEventListener('hardwareBackPress', () => (back.current ? (web.current?.goBack(), true) : false));
    return () => b.remove();
  }, [open]);
  const home = uri ? new URL(uri).origin : '';
  return (
    <Page style={{ paddingBottom: insets.bottom }}>
      <Top title={tab ?? 'Your Forge'} right={<IconButton icon="arrows-clockwise" label="Load it again" onPress={open} />} />
      {problem ? <Empty title="The page didn’t open" text={problem} action="Try again" onAction={open} /> : (
        <View style={{ flex: 1, backgroundColor: c.low }}>
          {uri ? (
            <WebView<object> ref={web} key={uri} source={{ uri }} style={{ flex: 1, backgroundColor: '#0b0f19' }} originWhitelist={['http://*', 'https://*']} injectedJavaScript={tab ? turnTo(tab) : 'window.ReactNativeWebView.postMessage("there");true;'}
              onMessage={() => setThere(true)} onError={() => setProblem('No connection. Check your internet and try again.')} onNavigationStateChange={(s) => { back.current = s.canGoBack && !s.url.endsWith('__theme=dark'); }}
              onShouldStartLoadWithRequest={(r) => { if (r.url.startsWith(home) || !/^https?:/.test(r.url)) return true; void import('expo-linking').then((l) => l.openURL(r.url)); return false; }}
              setSupportMultipleWindows={false} thirdPartyCookiesEnabled={false} domStorageEnabled allowsBackForwardNavigationGestures />
          ) : null}
          {there ? null : <View style={{ position: 'absolute', inset: 0, backgroundColor: c.bg }}><Wait text="This is Forge’s whole page, so it can take half a minute." /></View>}
        </View>
      )}
    </Page>
  );
}
