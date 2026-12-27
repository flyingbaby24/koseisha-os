// Builds the three entrance candidates into dist/{a,b,c}/ in English and Japanese.
//   node site-redesign/entrance-1/build.mjs            preview build (noindex, assets read from ../../../../docs/)
//   node site-redesign/entrance-1/build.mjs --production <a|b|c> <outDir>
//       production build of one candidate: canonical URLs, analytics tag, assets relative to docs/.
//       It writes only into <outDir>; it never touches docs/.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { model, motionScript } from './src/shared.mjs';

const here = fileURLToPath(new URL('./', import.meta.url));
const args = process.argv.slice(2);
const production = args[0] === '--production';
const only = production ? args[1] : null;
const outRoot = production ? path.resolve(args[2] || '') : path.join(here, 'dist');
if (production && (!only || !args[2])) throw Error('usage: build.mjs --production <a|b|c> <outDir>');
if (production && path.resolve(outRoot).startsWith(path.resolve(here, '../../docs'))) throw Error('refusing to write into docs/: copy the reviewed output by hand after Owner approval');

const base = production ? '' : '../../../../docs/';
const read = f => fs.readFileSync(path.join(here, 'src', f), 'utf8');
const baseCss = read('base.css');
const data = {
  points: fs.readFileSync(path.join(here, 'data/points.json'), 'utf8'),
  genres: JSON.stringify(JSON.parse(fs.readFileSync(path.join(here, 'data/genres.json'), 'utf8')).genres.map(g => [g.name, g.count])),
};

for (const id of ['a', 'b', 'c']) {
  if ((only && only !== id) || (process.env.ONLY && !process.env.ONLY.includes(id))) continue;
  const mod = await import(`./src/${id}.mjs`);
  const out = production ? outRoot : path.join(outRoot, id);
  fs.mkdirSync(out, { recursive: true });
  const m = model({ base });
  for (const lang of ['en', 'ja']) {
    const v = m.view(lang);
    fs.writeFileSync(path.join(out, v.self), mod.page(v, { base, preview: !production }));
  }
  fs.writeFileSync(path.join(out, `${id}.css`), baseCss + read(`${id}.css`));
  fs.writeFileSync(path.join(out, `${id}.js`), motionScript + '\n' + read(`${id}.js`));
  if (mod.meta.data) for (const name of mod.meta.data) fs.writeFileSync(path.join(out, `${name}.json`), data[name]);
  console.log(`built ${id} → ${path.relative(process.cwd(), out)}`);
}

if (!production) { const { hub } = await import('./src/hub.mjs'); fs.writeFileSync(path.join(outRoot, 'index.html'), hub); }
