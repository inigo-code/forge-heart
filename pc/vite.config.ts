import { fileURLToPath } from 'node:url';
import { defineConfig } from 'vite';

const at = (p: string) => fileURLToPath(new URL(p, import.meta.url));
const lib = at('../app/src/lib/').replace(/\\/g, '/');

// The window shares the phone's own logic (app/src/lib). The few parts that speak to Android are swapped for ones that speak to this PC.
export default defineConfig({
  base: '/fh/page/app/',
  resolve: {
    extensions: ['.web.ts', '.web.tsx', '.ts', '.tsx', '.mjs', '.js', '.json'],
    dedupe: ['react', 'react-dom'],
    alias: [
      { find: '@/addons/list', replacement: at(process.env.FORGE_HEART_EDITION === 'public' ? './src/addons/none.ts' : './src/addons/list.ts') },
      { find: /^@\//, replacement: at('../app/src/') },
      { find: /^~\//, replacement: at('./src/') },
      { find: /^(react-native|expo-network|expo-haptics|expo-router)$/, replacement: at('./src/stubs.ts') },
      { find: /^react$/, replacement: at('./node_modules/react/index.js') },
    ],
  },
  plugins: [{ name: 'this-pc', enforce: 'pre', resolveId: (id, from) => (id === './secret' && from?.replace(/\\/g, '/').startsWith(lib) ? at('./src/secret.ts') : null) },
    // The window's browser reads the smallest kind of font file, so the others stay out.
    { name: 'one-font-kind', generateBundle(_, all) { for (const f of Object.keys(all)) if (/\.(svg|ttf|woff)$/.test(f)) delete all[f]; } }],
  build: { outDir: '../helper/forge_heart/page/app', emptyOutDir: true, target: 'chrome120', assetsInlineLimit: 0, chunkSizeWarningLimit: 900 },
});
