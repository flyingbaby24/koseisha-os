import assert from 'node:assert/strict';
import { test } from 'node:test';
import { summarizeMusic } from '../docs/assets/music-stats.mjs';

test('counts recordings with lyrics and distinct genre labels in the public catalogue', () => {
  const catalog = { tracks: [
    { id: 'one', tags: { genre: ['Jazz', 'Folk'], subgenre: ['Swing'] } },
    { id: 'two', tags: { genre: ['Jazz'], subgenre: ['Swing'] } },
    { id: 'three', tags: {} },
  ] };
  const manifest = { tracks: { one: 'one.json', two: '', removed: 'removed.json' } };
  assert.deepEqual(summarizeMusic(catalog, manifest), { tracks: 3, lyrics: 1, genres: 2, subgenres: 1 });
});

test('a broken upstream payload cannot replace the last checked snapshot', () => {
  const track = { id: 'one', tags: { genre: ['Jazz'] } };
  const manifest = { tracks: {} };
  assert.throws(() => summarizeMusic({ tracks: [] }, manifest));
  assert.throws(() => summarizeMusic({ tracks: [track, track] }, manifest));
  assert.throws(() => summarizeMusic({ tracks: [track] }, { tracks: [] }));
  assert.throws(() => summarizeMusic({ tracks: [{ ...track, tags: { genre: 'Jazz' } }] }, manifest));
});
