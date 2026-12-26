// Draws every icon from the approved mark (design/board.html): node tools/icons.mjs
import { createRequire } from 'node:module';
import { readFileSync, writeFileSync } from 'node:fs';
const root = new URL('../', import.meta.url);
const { Resvg } = createRequire(new URL('app/package.json', root))('@resvg/resvg-js');
const board = readFileSync(new URL('design/board.html', root), 'utf8');
const grads = board.slice(board.indexOf('<linearGradient id="g1"'), board.indexOf('<symbol id="mark"'));
const sym = /<symbol id="mark"[^>]*>([\s\S]*?)<\/symbol>/.exec(board)[1];
const back = /<rect[^>]*rx="28"[^>]*\/>/.exec(sym)[0], art = sym.replace(back, '');
const svg = (inner) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><defs>${grads}</defs>${inner}</svg>`;
const save = (name, inner, size) => writeFileSync(new URL(`app/assets/${name}.png`, root), new Resvg(svg(inner), { fitTo: { mode: 'width', value: size } }).render().asPng());
// The mark's own middle is (60, 64); an adaptive icon shows the middle 66 of 108.
const at = (s) => `<g transform="translate(60 60) scale(${s}) translate(-60 -64)">${art}</g>`;
const flat = art.replace(/fill="url\(#\w+\)"|fill="#8ea4b3" opacity=".55"/g, 'fill="#fff"').replace(/<path d="M47[^>]*\/>/, '').replace(/<path d="M12 65.500c9 .5 17-.5 25-3.500h66c2 0 3 1 3 3v1.500[^>]*\/>/, '');
save('icon', '<rect width="120" height="120" fill="url(#g1)"/>' + art, 1024);
save('android-icon-background', '<rect width="120" height="120" fill="url(#g1)"/>', 512);
save('android-icon-foreground', at(0.62), 1024);
save('android-icon-monochrome', `<g transform="translate(60 60) scale(.62) translate(-60 -64)">${flat}</g>`, 1024);
save('splash-icon', at(0.72), 1024);
save('favicon', back + art, 64);
save('mark', back + art, 264);
