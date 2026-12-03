// Run from any directory: node docs/tools/refresh-music.mjs
// With a configured HTTP proxy on Node >=24, pass --use-env-proxy to node.
import { readFile, rename, rm, writeFile } from 'node:fs/promises';
import { randomUUID } from 'node:crypto';
import { fetchMusicStats } from '../assets/music-stats.mjs';

const catalogPath = new URL('../../site-redesign/activity/catalog.json', import.meta.url);
const catalog = JSON.parse(await readFile(catalogPath, 'utf8'));
const sources = catalog.projects.find(project => project.id === 'music-archive')?.sources;
if (!sources?.catalog || !sources.lyrics) throw new Error('Music Archive sources are missing from the project catalogue');

const stats = await fetchMusicStats({ catalog: sources.catalog, lyrics: sources.lyrics });
const target = new URL('../assets/music-stats.json', import.meta.url);
const temporary = new URL(target.href + '.' + randomUUID() + '.tmp');
try {
  await writeFile(temporary, JSON.stringify(stats, null, 2) + '\n', { flag: 'wx' });
  await rename(temporary, target);
} finally {
  await rm(temporary, { force: true });
}
console.log('Updated the music snapshot from ' + stats.tracks + ' public recordings.');
