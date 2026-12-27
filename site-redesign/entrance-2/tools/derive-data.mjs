// Derives the two small data files the candidates draw from public sources.
//   node tools/derive-data.mjs [path/to/music/catalog.json]
// points.json : the 2,999 works of the Embedding Interactive Guide (docs/research/embedding/works.json),
//               reduced to quantised 3D coordinates and cluster index. No titles or authors are copied.
// genres.json : track counts per basic genre from the public Music Archive catalog
//               (https://portfolio.jinn-project.com/music/catalog.json). Only rewritten when a catalog path is given.
import fs from 'node:fs';
const here = new URL('../', import.meta.url);
const works = JSON.parse(fs.readFileSync(new URL('../../docs/research/embedding/works.json', here)));
const axis = i => works.map(w => w.p[i]);
const span = [0, 1, 2].map(i => { const v = axis(i); return [Math.min(...v), Math.max(...v)]; });
const q = (v, [lo, hi]) => Math.round(((v - lo) / (hi - lo) * 2 - 1) * 1000);
const flat = [];
for (const w of works) flat.push(q(w.p[0], span[0]), q(w.p[1], span[1]), q(w.p[2], span[2]), w.c);
fs.writeFileSync(new URL('data/points.json', here), JSON.stringify({
  source: 'docs/research/embedding/works.json', count: works.length, scale: 1000, fields: ['x', 'y', 'z', 'cluster'], points: flat,
}));
const catalogPath = process.argv[2];
if (catalogPath) {
  const tracks = JSON.parse(fs.readFileSync(catalogPath)).tracks;
  const counts = new Map();
  for (const t of tracks) for (const g of t.tags?.genre ?? []) counts.set(g, (counts.get(g) ?? 0) + 1);
  fs.writeFileSync(new URL('data/genres.json', here), JSON.stringify({
    source: 'https://portfolio.jinn-project.com/music/catalog.json', tracks: tracks.length,
    genres: [...counts].sort((a, b) => b[1] - a[1]).map(([name, count]) => ({ name, count })),
  }, null, 1));
}
