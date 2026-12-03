import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { render } from '../site-redesign/activity/render.mjs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const docs = path.join(root, 'docs');
const read = p => fs.readFileSync(path.join(docs, p), 'utf8');
const tops = ['index.html', 'index-ja.html'];
const walk = p => fs.readdirSync(p, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(p, e.name)) : [path.join(p, e.name)]);
const ids = html => new Set([...html.matchAll(/\sid="([^"]+)"/g)].map(m => m[1]));
const visibleText = html => html
  .replace(/<script[\s\S]*?<\/script>/g, ' ')
  .replace(/<style[\s\S]*?<\/style>/g, ' ')
  .replace(/<head>[\s\S]*?<\/head>/, ' ')
  .split(/<[^>]+>/).map(s => s.trim()).filter(Boolean);

const catalog = JSON.parse(fs.readFileSync(path.join(root,'site-redesign/activity/catalog.json'),'utf8'));

test('the bilingual landing pages match their generated output', () => {
  assert.equal(render(catalog,'ja'),read('index-ja.html'));
  assert.equal(render(catalog,'en'),read('index.html'));
});

test('every local link, asset and fragment on the top pages resolves', () => {
  const failures = [];
  for (const p of tops) {
    const html = read(p);
    const own = ids(html);
    for (const [, url] of html.matchAll(/(?:href|src|srcset)="([^"]+)"/g)) {
      for (const candidate of url.split(',').map(s => s.trim().split(/\s+/)[0])) {
        if (/^(https?:|mailto:|data:)/.test(candidate)) continue;
        const [rel, hash] = candidate.split('#');
        if (!rel) { if (hash && !own.has(hash)) failures.push(`${p}: #${hash}`); continue; }
        let target = path.resolve(docs, rel.split('?')[0].replace(/^\//, ''));
        if (!target.startsWith(docs) || !fs.existsSync(target)) { failures.push(`${p}: ${candidate}`); continue; }
        if (fs.statSync(target).isDirectory()) target = path.join(target, 'index.html');
        if (!fs.existsSync(target)) failures.push(`${p}: ${candidate}`);
        else if (hash && target.endsWith('.html') && !ids(fs.readFileSync(target, 'utf8')).has(hash)) failures.push(`${p}: ${candidate}`);
      }
    }
  }
  assert.deepEqual(failures, []);
});

test('anchors that other pages use to link into the top pages still exist', () => {
  const failures = [];
  for (const file of walk(docs).filter(f => f.endsWith('.html'))) {
    for (const [, top, hash] of fs.readFileSync(file, 'utf8').matchAll(/href="(?:\.\.\/)*(index(?:-ja)?\.html)#([^"]+)"/g)) {
      if (path.dirname(file) === docs && !tops.includes(path.basename(file))) continue;
      if (!ids(read(top)).has(hash)) failures.push(`${path.relative(docs, file)} → ${top}#${hash}`);
    }
  }
  assert.deepEqual([...new Set(failures)], []);
});

test('top pages expose one h1, landmarks, labelled images and safe external links', () => {
  for (const p of tops) {
    const html = read(p);
    assert.equal([...html.matchAll(/<h1[\s>]/g)].length, 1, p);
    for (const tag of ['<header', '<main id="main"', '<footer', 'class="skip-link" href="#main"']) assert.ok(html.includes(tag), p + ': ' + tag);
    for (const [img] of html.matchAll(/<img\b[^>]*>/g)) {
      assert.match(img, /\salt="[^"]*"/, p + ': ' + img);
      assert.match(img, /\swidth="\d+"[^>]*\sheight="\d+"/, p + ': ' + img);
    }
    for (const [a] of html.matchAll(/<a\b[^>]*target="_blank"[^>]*>/g)) assert.match(a, /rel="noopener noreferrer"/, p + ': ' + a);
    assert.doesNotMatch(html, /data-counter|class="reveal"/, p + ': content must not depend on JS to become visible');
  }
});

test('Japanese top page carries no untranslated English sentences', () => {
  // Proper names stay in their original form; music video titles are names too.
  const names = /\b(Jinn Sole Zero Flat Insole|Guardians of the Original|Trace of Choices|Wrapped Too Beautifully|Meaning Hollow|Million consumer|Infinite Archive|Jinn Project|Source of Thought|ThoughtMap|Stratagems Atlas|Grounding Sole|Mandalizm|JinnSP|Daidarabotchi|Thought|Body|Material|System|Cyber Shrine|Family|Card|Skill|Formation|Resonance|Hate System|Skill Generation|Web|Three\.js|OSS|PWA|Android|iOS|ORCID|GitHub|Patreon|Atlas|Issue|EN|English|AI|embedding)\b/g;
  const leftovers = visibleText(read('index-ja.html'))
    .map(t => t.replace(names, ''))
    .filter(t => /[A-Za-z]{2,}(?:\s+[A-Za-z]{2,}){2,}/.test(t));
  assert.deepEqual(leftovers, []);
  assert.match(read('index-ja.html'), /<html lang="ja">/);
});

test('top pages ship canonical, reciprocal hreflang, social cards and structured data', () => {
  const expected = { 'index.html': 'https://www.jinn-project.com/', 'index-ja.html': 'https://www.jinn-project.com/index-ja.html' };
  for (const p of tops) {
    const html = read(p);
    assert.ok(html.includes(`<link rel="canonical" href="${expected[p]}">`), p);
    assert.ok(html.includes('<link rel="alternate" hreflang="en" href="https://www.jinn-project.com/">'), p);
    assert.ok(html.includes('<link rel="alternate" hreflang="ja" href="https://www.jinn-project.com/index-ja.html">'), p);
    assert.ok(html.includes('<link rel="alternate" hreflang="x-default" href="https://www.jinn-project.com/">'), p);
    const image = html.match(/property="og:image" content="https:\/\/www\.jinn-project\.com\/([^"]+)"/);
    assert.ok(image && fs.existsSync(path.join(docs, image[1])), p + ': og:image file');
    const ld = JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
    const logo = ld['@graph'].find(n => n['@type'] === 'Organization').logo.replace('https://www.jinn-project.com/', '');
    assert.ok(fs.existsSync(path.join(docs, logo)), p + ': Organization.logo file');
    const description = html.match(/<meta name="description" content="([^"]+)"/)[1];
    assert.ok(description.length >= 50 && description.length <= 200, p + ': description length ' + description.length);
  }
  assert.match(read('robots.txt'), /Sitemap: https:\/\/www\.jinn-project\.com\/sitemap\.xml/);
  assert.ok(read('sitemap.xml').includes('<loc>https://www.jinn-project.com/</loc>'));
  assert.ok(fs.existsSync(path.join(docs, 'favicon.ico')));
});

test('the top page loads only self-hosted fonts and a single stylesheet', () => {
  for (const p of tops) {
    const html = read(p);
    assert.doesNotMatch(html, /fonts\.googleapis|fonts\.gstatic/, p);
    assert.equal([...html.matchAll(/rel="stylesheet"/g)].length, 1, p);
  }
  const css = read('assets/site.css');
  assert.doesNotMatch(css, /@import/);
  for (const [, font] of css.matchAll(/url\((fonts\/[^)]+)\)/g)) assert.ok(fs.existsSync(path.join(docs, 'assets', font)), font);
});

test('directory, connections, filters and structured data match the public register in both languages', () => {
  const projects = catalog.projects.filter(p => p.listed);
  for (const [file,lang] of [['index.html','en'],['index-ja.html','ja']]) {
    const html = read(file);
    const ld = JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
    const index = ld['@graph'].find(o => o['@type'] === 'CollectionPage').mainEntity;
    assert.equal(index.numberOfItems,projects.length);
    assert.deepEqual(index.itemListElement.map(x => x.item.name),projects.map(p => p.name[lang]));
    assert.deepEqual([...html.matchAll(/data-node="([^"]+)"/g)].map(m=>m[1]).sort(),projects.map(p=>p.id).sort());
    for (const p of projects) {
      assert.equal([...html.matchAll(new RegExp(`id="p-${p.id}"`,'g'))].length,1);
      assert.ok(html.includes(`data-filter="${p.area}"`));
      assert.ok(html.includes(`data-panel="${p.id}"`));
      for (const edge of p.related) assert.ok(html.includes(`data-pair="${p.id} ${edge.id}"`));
    }
    assert.ok(html.includes(`data-template="${lang==='en'?'Showing {n} of {total} projects':'{total}件中{n}件を表示'}"`));
    assert.doesNotMatch(html,/32,695|64,000/);
  }
});

test('new public records propagate without markup edits and withheld records stay out of the website', () => {
  const testData = structuredClone(catalog);
  const sample = {...testData.projects[0],id:'new-work',name:{en:'New work',ja:'新しい作品'},related:[]};
  testData.projects.push(sample);
  for (const lang of ['en','ja']) {
    sample.listed = true;
    assert.ok(render(testData,lang).includes('data-node="new-work"'));
    sample.listed = false;
    assert.equal(render(testData,lang),render(catalog,lang));
  }
});

test('business, music and product entries preserve their release stage and localized destinations', () => {
  for (const [file,lang] of [['index.html','en'],['index-ja.html','ja']]) {
    const html = read(file);
    const right = html.match(/<li class="work-item" data-kind="rights">([\s\S]*?)<\/li>/)?.[1];
    assert.ok(right?.includes('id="p-rights"'));
    assert.ok(right.includes(lang==='ja'?'研究開発・実証段階':'R&amp;D and pilot testing'));
    assert.ok(right.includes(lang==='ja'?'href="https://rights.jinn-project.com/"':'href="https://rights.jinn-project.com/en/"'));
    const doors = html.match(/<nav class="doors wrap"[\s\S]*?<\/nav>/)[0];
    assert.equal([...doors.matchAll(/<li>/g)].length,7);
    const music = `href="https://portfolio.jinn-project.com/music/?lang=${lang}"`;
    assert.ok(doors.includes(music));
    assert.ok(html.includes(`${music} id="p-music-archive"`));
    assert.match(html, /data-catalog="https:\/\/portfolio\.jinn-project\.com\/music\/catalog\.json"/);
    assert.doesNotMatch(html, /data-metric="(?:tracks|lyrics|genres|subgenres)">\d/);
    const product = html.match(/id="zero-flat" data-store-product="https:\/\/store\.jinn-project\.com\/api\/products\/insole"[\s\S]*?<\/section>/)?.[0];
    assert.ok(product?.includes('data-store-price') && product.includes('data-store-buy'));
    assert.doesNotMatch(product, /[¥￥]\s?\d/);
    const storeLinks = [...html.matchAll(/href="(https:\/\/store\.jinn-project\.com[^"]*)"/g)].map(m=>new URL(m[1].replaceAll('&amp;','&')));
    assert.ok(storeLinks.some(u=>u.hash==='#research'));
    for (const u of storeLinks) {
      assert.equal(u.searchParams.get('lang'),lang);
      assert.equal(u.searchParams.get('utm_source'),'jinn-project');
      assert.ok(u.searchParams.get('utm_content'));
    }
    const prototype = html.match(/<article class="project-card project-sole"[\s\S]*?<\/article>/)[0];
    assert.match(prototype,/state-development/);
    assert.doesNotMatch(prototype,/<a\b/);
  }
});

test('both research indexes preserve registered credits, types and version DOIs', () => {
  const records = JSON.parse(fs.readFileSync(path.join(root, 'site-redesign/activity/publications.json')));
  const dois = records.map(record => 'https://doi.org/' + record.doi);
  assert.equal(new Set(dois).size, records.length);
  for (const file of ['research/publications/index.html', 'research/publications/index-ja.html']) {
    const html = read(file);
    const graph = JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]+?)<\/script>/)[1])['@graph'];
    const person = graph.find(item => item['@type'] === 'Person');
    const list = graph.find(item => item['@type'] === 'CollectionPage').mainEntity;
    assert.deepEqual(person.sameAs, ['https://orcid.org/0009-0008-6292-2429']);
    assert.equal(list.numberOfItems, records.length);
    assert.deepEqual(list.itemListElement.map(entry => entry.item['@id']), dois);
    for (const [i, record] of records.entries()) {
      const item = list.itemListElement[i].item;
      assert.equal(item.name, record.title);
      assert.equal(item.datePublished, record.date);
      assert.equal(item.author.name, record.author);
      assert.equal(item.author.sameAs, record.orcid && 'https://orcid.org/' + record.orcid);
      if (record.kind === 'dataset') assert.equal(item['@type'], 'Dataset');
      assert.ok(html.includes('href="' + dois[i] + '"'));
    }
    assert.ok(read('sitemap.xml').includes('<loc>' + graph.find(n => n['@type'] === 'CollectionPage').url + '</loc>'));
  }
  assert.doesNotMatch(read('research/stratagems/index.html'), /https:\/\/editor\.note\.com/);
});
