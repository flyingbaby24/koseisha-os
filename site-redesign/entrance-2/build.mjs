// Builds the Phase 2.0 coexisting pages into dist/, laid out exactly as they would sit under the site root:
//   index.html, index-ja.html                 A · Entrance
//   projects/index.html, index-ja.html         B · Directory
//   project-map/index.html, index-ja.html      C · Project Map
//   assets/entrance/                           their styles, scripts and two small data files
//
//   node site-redesign/entrance-2/build.mjs                       preview (noindex; site assets read from ../../../docs/)
//   node site-redesign/entrance-2/build.mjs --production <outDir>  production paths, canonical URLs, analytics tag
// The production build writes only into <outDir> and refuses to write into docs/.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { model, motionScript, PAGES } from './src/shared.mjs';

const here = fileURLToPath(new URL('./', import.meta.url));
const args = process.argv.slice(2), production = args[0] === '--production';
if (production && !args[1]) throw Error('usage: build.mjs --production <outDir>');
const out = production ? path.resolve(args[1]) : path.join(here, 'dist');
if (production && (out + path.sep).startsWith(path.resolve(here, '../../docs') + path.sep)) throw Error('refusing to write into docs/: copy the reviewed output by hand after Owner approval');

const read = f => fs.readFileSync(path.join(here, 'src', f), 'utf8');
const assets = path.join(out, 'assets/entrance');
fs.mkdirSync(assets, { recursive: true });
const m = model({ preview: !production });
for (const id of ['a', 'b', 'c']) {
  const mod = await import(`./src/${id}.mjs`);
  const dir = path.join(out, PAGES[id].dir);
  fs.mkdirSync(dir, { recursive: true });
  for (const lang of ['en', 'ja']) fs.writeFileSync(path.join(dir, lang === 'ja' ? 'index-ja.html' : 'index.html'), mod.page(m.view(lang, id)));
  fs.writeFileSync(path.join(assets, `${id}.css`), read('base.css') + read(`${id}.css`) + read('header.css'));
  fs.writeFileSync(path.join(assets, `${id}.js`), motionScript + '\n' + read(`${id}.js`));
}
fs.writeFileSync(path.join(assets, 'points.json'), fs.readFileSync(path.join(here, 'data/points.json'), 'utf8'));
fs.writeFileSync(path.join(assets, 'genres.json'), JSON.stringify(JSON.parse(fs.readFileSync(path.join(here, 'data/genres.json'), 'utf8')).genres.map(g => [g.name, g.count])));
console.log(`built Phase 2.0 → ${path.relative(process.cwd(), out) || '.'}`);
