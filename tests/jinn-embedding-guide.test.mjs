import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createHash } from 'node:crypto';

const docs = new URL('../docs/', import.meta.url);
const base = 'https://www.jinn-project.com/';
const directory = 'research/embedding/';
const read = (file) => fs.readFileSync(new URL(file, docs), 'utf8');

for (const [lang, file, suffix] of [
  ['en', 'index.html', ''],
  ['ja', 'index-ja.html', 'index-ja.html'],
]) {
  test(`Embedding Guide · ${lang} discovery, attribution and reciprocal links`, () => {
    const home = read(file);
    const page = read(directory + file);
    const route = directory + suffix;
    const dir=read('projects/'+file),map=read('project-map/'+file);
    assert.ok(home.split('id="research"')[1].split('</section>')[0].includes('href="projects/'+suffix+'#p-embedding"'));
    assert.ok(dir.includes('id="node-embedding"') && dir.includes('href="#p-embedding"'));
    const action='href="../'+route+'"';
    assert.ok(dir.split('id="p-embedding"')[1].split('</li>')[0].includes(action));
    assert.ok(map.split('data-panel="embedding"')[1].split('</article>')[0].includes(action));
    assert.ok(map.split('id="d-embedding"')[1].split('</li>')[0].includes(action));
    assert.ok(read('research/thoughtmap/' + file).includes(`href="../embedding/${suffix}"`));
    assert.ok(page.includes(`<html lang="${lang}">`));
    assert.ok(page.includes(`href="../thoughtmap/${suffix}"`));
    assert.ok(page.includes(`name="jinn-path" content="/${route}"`));
    assert.equal(page.match(/src=".*?jinn-events\.js"/g)?.length, 1);
    assert.equal(page.match(/rel="canonical"/g)?.length, 1);
    for (const [locale, name] of [['ja', 'index-ja.html'], ['en', ''], ['x-default', '']]) {
      assert.ok(page.includes(`hreflang="${locale}" href="${base + directory + name}"`));
    }
    assert.ok(page.includes(`property="og:url" content="${base + route}"`));
    assert.equal(page.match(/property="og:image"/g)?.length, 1);
    assert.ok(page.includes(`property="og:image" content="${base + directory}assets/og-${lang}.jpg"`));
    assert.ok(fs.existsSync(new URL(directory + 'assets/og-' + lang + '.jpg', docs)));
    assert.ok(page.includes(`rel="canonical" href="${base + route}"`));
    assert.ok(read('sitemap.xml').includes(`<loc>${base + route}</loc>`));
    assert.ok(read(directory + 'main.js').includes("'https://thoughtmap.jinn-project.com/?lang=' + lang"));
    for (const [, href] of page.matchAll(/(?:href|src)="([^"]+)"/g)) {
      if (/^(https:|#)/.test(href)) continue;
      const url = new URL(href, new URL(directory + file, docs));
      assert.ok(url.href.startsWith(docs.href) && fs.existsSync(url), href);
      if (url.hash && url.pathname.endsWith('html')) {
        const html = fs.readFileSync(url, 'utf8');
        assert.ok(html.includes(`id="${url.hash.slice(1)}"`), href);
      }
    }
  });
}

test('Offline manifest covers both locales and all data and follows the static release', () => {
  const sw = read(directory + 'sw.js');
  const files = JSON.parse(sw.match(/const files = (\[[\s\S]*?\])/)[1]);
  const hash = createHash('sha256');
  for (const name of [
    'works.json',
    'examples.json',
    'index.html',
    'index-ja.html',
    'learn.js',
    'hero.js',
    'maps.js',
    'main.js',
  ]) {
    assert.ok(files.includes(name));
  }
  for (const name of files) {
    const url = new URL(directory + name, docs);
    assert.ok(url.href.startsWith(docs.href));
    hash.update(name).update(fs.readFileSync(url));
  }
  const revision = hash.update(read('tools/embedding-sw.template.txt')).digest('hex').slice(0, 16);
  assert.ok(sw.includes(revision), 'Refresh with node docs/tools/generate-index-ja.mjs');
  assert.equal(JSON.parse(read(directory + 'works.json')).length, 2999);
  const examples = JSON.parse(read(directory + 'examples.json'));
  for (const lang of ['ja', 'en']) {
    assert.equal(examples[lang].items.length, 40);
    assert.ok(examples[lang].items.every((x) => x.v.length === 384 && x.v.every(Number.isFinite)));
  }
});
