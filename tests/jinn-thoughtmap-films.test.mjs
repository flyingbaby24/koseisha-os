import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { PAGES, applySection, mediaUrl, renderSection } from '../docs/tools/build-thoughtmap-films.mjs';

const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../docs/research/thoughtmap');
const read = p => fs.readFileSync(path.join(dir, p), 'utf8');
const data = () => JSON.parse(read('films.json'));
const videos = html => [...html.matchAll(/<video\b[^>]*>/g)].map(m => m[0]);

test('both introductions are in sync with films.json', () => {
  for (const [lang, page] of Object.entries(PAGES)) {
    const html = read(page);
    assert.equal(html, applySection(html, renderSection(data(), lang)), `${page}: run node docs/tools/build-thoughtmap-films.mjs`);
  }
});

test('films wait for the visitor: no autoplay, no preload, lazy poster, sound on, inline on phones', () => {
  for (const page of Object.values(PAGES)) {
    const found = videos(read(page));
    assert.equal(found.length, data().films.filter(f => f.status === 'published').length);
    for (const v of found) {
      assert.match(v, / controls playsinline preload="none" width="\d+" height="\d+" style="--ar:\d+\/\d+" data-poster="/);
      assert.doesNotMatch(v, /autoplay|muted|loop| poster=/);
    }
  }
});

test('each page plays its own language version from the music-video bucket', () => {
  const { mediaBaseUrl, films } = data();
  for (const [lang, page] of Object.entries(PAGES)) {
    const html = read(page), other = lang === 'ja' ? 'en' : 'ja';
    for (const f of films.filter(x => x.status === 'published')) {
      assert.ok(html.includes(`<source src="${mediaUrl(mediaBaseUrl, f.media[lang].videoKey)}" type="video/mp4">`));
      assert.ok(html.includes(`data-poster="${f.media[lang].poster}"`));
      assert.ok(!html.includes(f.media[other].videoKey) && !html.includes(f.media[other].poster));
    }
  }
});

test('posters exist and stay light; no video file is committed beside the page', () => {
  for (const f of data().films) for (const m of Object.values(f.media)) {
    assert.ok(fs.statSync(path.join(dir, m.poster)).size <= 100 * 1024, m.poster);
  }
  assert.deepEqual(fs.readdirSync(dir, { recursive: true }).filter(p => /\.(mp4|mov|webm|mkv)$/i.test(p)), []);
});

test('another film is one more entry; drafts stay off the page', () => {
  const d = data();
  const next = { ...structuredClone(d.films[0]), slug: 'second-film', title: { ja: '二つ目 <仮>', en: 'Second & last' } };
  next.media.en.videoKey = 'films/second film #1.mp4';
  d.films.push(next, { ...structuredClone(next), slug: 'unfinished', status: 'draft' });
  const html = renderSection(d, 'en');
  assert.equal(videos(html).length, 2);
  assert.ok(html.includes('id="film-second-film"') && html.includes('Second &amp; last') && html.includes('二つ目 &lt;仮&gt;'));
  assert.ok(html.includes('/films/second%20film%20%231.mp4'));
  assert.ok(!html.includes('unfinished'));
  assert.equal(html.split('films.js').length, 2);
  assert.equal(renderSection({ ...d, films: [] }, 'en'), '');
});

test('an incomplete entry is refused by name', () => {
  for (const [change, message] of [
    [f => { delete f.title.en; }, /the-geography-of-thought: title\.en/],
    [f => { f.media.ja.videoKey = 'films/x.mov'; }, /media\.ja\.videoKey/],
    [f => { f.duration = '90'; }, /duration/],
    [f => { f.slug = 'Bad Slug'; }, /slug/],
  ]) {
    const d = data();
    change(d.films[0]);
    assert.throws(() => renderSection(d, 'ja'), message);
  }
});
