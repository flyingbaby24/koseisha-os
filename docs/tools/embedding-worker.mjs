// Generate the cache revision after sitePage() has written the localized shells.
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';

export function writeEmbeddingWorker(docs) {
  const root = path.join(docs, 'research/embedding');
  const files = [
    'index.html',
    'index-ja.html',
    'guide.css',
    'main.js',
    'hero.js',
    'maps.js',
    'learn.js',
    'works.json',
    'examples.json',
    'assets/icons.svg',
    'assets/mark.svg',
    'assets/jp.woff2',
    'assets/inter.woff2',
    '../../assets/company-links.css',
    '../../assets/jinn-events.js',
    '../../assets/img/jinn-mark-96.webp',
    '../../assets/fonts/instrument-serif-latin.woff2',
  ];
  const hash = createHash('sha256');
  for (const file of files) hash.update(file).update(fs.readFileSync(path.join(root, file)));
  const template = fs.readFileSync(new URL('embedding-sw.template.txt', import.meta.url), 'utf8');
  const source = template
    .replace('/*CACHE_KEY*/', JSON.stringify(hash.update(template).digest('hex').slice(0, 16)))
    .replace('/*FILES*/', JSON.stringify(files, null, 2));
  fs.writeFileSync(path.join(root, 'sw.js'), source);
}
