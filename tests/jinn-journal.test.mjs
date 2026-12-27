import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import catalog from '../site-redesign/activity/catalog.json' with { type: 'json' };
import { render } from '../site-redesign/activity/render.mjs';

const section = html => html.match(/<section [^>]*id="development">([\s\S]*?)<\/section>/)[1];
const anchors = html => [...html.matchAll(/<a\b[^>]*href="([^"]+)"([^>]*)>([^<]+)<\/a>/g)]
  .map(([, href, attrs, label]) => ({ href: href.replaceAll('&amp;', '&'), attrs, label }));

for (const lang of ['ja', 'en']) {
  test(`${lang} journal entries lead to their published work in the right language`, () => {
    const ja = lang === 'ja';
    const file = ja ? 'index-ja.html' : 'index.html';
    const html = section(readFileSync(new URL('../docs/projects/' + file, import.meta.url), 'utf8'));
    const records = catalog.projects.filter(p => p.listed && p.update && p.updatedAt);
    const entries = anchors(html.match(/<ol class="journal">([\s\S]*?)<\/ol>/)[1]);
    assert.equal(entries.length, records.length);
    const byProject = new Map(records.map(p => {
      const matches = entries.filter(a => a.label === p.update.label[lang]);
      assert.equal(matches.length, 1, p.id);
      assert.notEqual(matches[0].href, p.update.source);
      return [p.id, matches[0].href];
    }));
    const index = 'https://rights.jinn-project.com/' + (ja ? '' : 'en/') + 'use-cases/';
    assert.equal(byProject.get('rights'), index);
    assert.match(entries.find(a => a.href === index).label, ja ? /ユースケース一覧/ : /use cases/i);
    assert.ok(html.includes('datetime="2026-12-19">2026.12.19</time><a href="' + index + '"'));
    assert.equal(byProject.get('music-archive'), 'https://portfolio.jinn-project.com/music/?lang=' + lang);
    assert.equal(byProject.get('archive'), 'https://portfolio.jinn-project.com/' + (ja ? 'ja/' : ''));
    assert.equal(byProject.get('sott'), '../sott/' + (ja ? 'index-ja.html' : ''));
    assert.equal(byProject.get('kodomo-atlas'), '../kodomo-atlas/');
    if (!ja) assert.match(entries.find(a => a.href === '../kodomo-atlas/').label, /Japanese/);
    const item = new URL(byProject.get('zero-flat'));
    assert.equal(item.origin + item.pathname, 'https://store.jinn-project.com/products/insole');
    assert.equal(item.searchParams.get('lang'), lang);
    assert.equal(item.searchParams.get('utm_content'), 'journal');
    const suffix = ja ? '-ja.html' : '.html';
    const related = anchors(html.split('</ol>')[1]).map(a => a.href);
    assert.deepEqual(related, ['gallery' + suffix, 'roadmap' + suffix, 'devblog/' + (ja ? 'index-ja.html' : '')]
      .map(path => '../research/source-of-thought/' + path));
    for (const { href, attrs } of anchors(html)) {
      assert.doesNotMatch(href, /github\.com|\/commit\/|\/pull\//i);
      if (href === index) assert.match(attrs, /referrerpolicy="strict-origin"/);
      else if (href.startsWith('https://')) assert.match(attrs, /rel="noopener noreferrer"/);
    }
  });
}

test('a journal entry can name a specific public work without falling back to its source', () => {
  const data = structuredClone(catalog);
  const project = data.projects.find(p => p.id === 'rights');
  project.update.url = { ja: 'research/publications/index-ja.html#jinn-rights-white-paper' };
  assert.ok(anchors(section(render(data, 'ja'))).some(a => a.href === project.update.url.ja));
  assert.throws(() => render(data, 'en'), /journal URL/);
  project.update.url.en = project.update.source;
  assert.throws(() => render(data, 'en'), /public work/);
  delete project.update.url;
  project.url = null;
  assert.throws(() => render(data, 'en'), /journal URL/);
});
