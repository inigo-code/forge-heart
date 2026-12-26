import { registerHooks } from 'node:module';
import { existsSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';

// Runs the app's own logic in Node: '@/' is src, and anything that needs a phone is an empty stand-in.
const src = new URL('../src/', import.meta.url);
const STAND_IN: Record<string, string> = {
  'expo-router': 'export const router={dismissTo(){},push(){},back(){}}',
  'expo-sqlite/kv-store': 'const m=new Map();export default {getItemSync:k=>m.get(k)??null,setItemSync:(k,v)=>void m.set(k,v),removeItemSync:k=>void m.delete(k)}',
  'react-native': 'export const AppState={currentState:"active",addEventListener:()=>({remove(){}})},Platform={OS:"android",select:o=>o.android}',
  react: 'export const useMemo=f=>f(),useSyncExternalStore=(_s,g)=>g(),useEffect=()=>{},useState=v=>[v,()=>{}],useRef=v=>({current:v}),useCallback=f=>f;',
};
const find = (url: URL) => ['.ts', '/index.ts'].map((x) => new URL(url.href + x)).find((u) => existsSync(fileURLToPath(u)));
registerHooks({
  resolve(name, context, next) {
    if (name in STAND_IN) return { url: `data:text/javascript,${encodeURIComponent(STAND_IN[name]!)}`, shortCircuit: true };
    if (name === '@/addons/list') return { url: new URL('./addons.mts', import.meta.url).href, shortCircuit: true };
    const base = name.startsWith('@/') ? new URL(name.slice(2), src) : name.startsWith('.') && context.parentURL?.startsWith('file:') ? new URL(name, context.parentURL) : null;
    const at = base && !/\.\w+$/.test(name) ? find(base) : null;
    if (at) return { url: pathToFileURL(fileURLToPath(at)).href, shortCircuit: true };
    if (!name.startsWith('.') && !name.startsWith('@/') && !name.startsWith('node:') && !name.startsWith('file:')) return { url: `data:text/javascript,${encodeURIComponent('export default new Proxy(()=>{}, {get:()=>()=>{}})')}`, shortCircuit: true };
    return next(name, context);
  },
});
