import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const docs = path.join(root, 'docs');
const authority = 'https://thoughtmap.jinn-project.com/?lang=';
const read = p => fs.readFileSync(path.join(docs, p), 'utf8');
const pages = ['index.html', 'index-ja.html', 'kunizukuri/index.html', 'kunizukuri/index-en.html', 'research/thoughtmap/index.html', 'research/thoughtmap/index-ja.html'];

test('all existing ThoughtMap primary links use the verified HTTPS authority', () => {
  for (const p of pages) {
    const html = read(p);
    assert.ok(!html.includes('thoughtmap.streamlit.app'), p);
    const lang = html.match(/<html lang="(ja|en)"/)?.[1];
    assert.ok(['en','ja'].includes(lang),p);
    assert.ok(html.includes(authority+lang), p);
    assert.doesNotMatch(html,/koseisha-os\.onrender\.com|legacy edition|従来版|ThoughtMap preview|ThoughtMap 先行版/i);
    for (const a of html.matchAll(/<a\b[^>]*href="https:\/\/thoughtmap\.jinn-project\.com\/\?lang=(ja|en)(?:#research)?"[^>]*>/g)) {
      assert.match(a[0], /target="_blank"/);
      assert.match(a[0], /rel="noopener noreferrer"/);
    }
  }
});

test('both top pages preserve one existing project card and link to the localized introduction', () => {
  for (const [p, intro] of [['index.html', 'research/thoughtmap/'], ['index-ja.html', 'research/thoughtmap/index-ja.html']]) {
    const html=read('projects/'+p),lang=p==='index.html'?'en':'ja';
    assert.equal(html.split('id="p-map"').length-1,1);
    const row=html.split('id="p-map"')[1].split('</li>')[0];
    assert.ok(row.includes('href="../'+intro+'"'));
    assert.ok(row.includes('href="'+authority+lang+'"'));
    assert.ok(read(p).includes('href="projects/'+(lang==='en'?'':p)+'#p-map"'));
  }
});

test('introductions have bilingual routes, three unified launch actions and the shared site components', () => {
  for (const [p, lang] of [['research/thoughtmap/index.html', 'en'], ['research/thoughtmap/index-ja.html', 'ja']]) {
    const html = read(p);
    assert.ok(html.includes('<html lang="' + lang + '">'));
    assert.equal([...html.matchAll(/class="button primary" href="https:\/\/thoughtmap\.jinn-project\.com\/\?lang=(ja|en)(?:#research)?"/g)].length, 3);
    assert.match(html, /href="\.\.\/\.\.\/style.css"/);
    assert.match(html, /href="\.\.\/\.\.\/i18n\/language-switch.css"/);
    assert.match(html, /class="site-header"/);
    assert.match(html, /class="feature-list"/);
    assert.match(html, /hreflang="ja" href="index-ja.html"/);
    assert.match(html, /hreflang="en" href="\.\/"/);
  }
});

test('all local introduction links and assets resolve within the existing site', () => {
  for (const p of ['research/thoughtmap/index.html', 'research/thoughtmap/index-ja.html']) {
    for (const [, url] of read(p).matchAll(/(?:href|src)="([^"]+)"/g)) {
      if (/^(https:|#)/.test(url)) continue;
      const target = path.resolve(docs, path.dirname(p), url.split(/[?#]/, 1)[0]);
      assert.ok(target.startsWith(docs), url);
      assert.ok(fs.existsSync(target), p + ': ' + url);
      if (fs.statSync(target).isDirectory()) assert.ok(fs.existsSync(path.join(target, 'index.html')), url);
    }
  }
});

test('the sitemap includes both introduction routes and has no duplicate URL entries', () => {
  const xml = read('sitemap.xml');
  const urls = [...xml.matchAll(/<loc>([^<]+)<\/loc>/g)].map(m => m[1]);
  assert.equal(urls.length, new Set(urls).size);
  assert.ok(urls.includes('https://www.jinn-project.com/research/thoughtmap/'));
  assert.ok(urls.includes('https://www.jinn-project.com/research/thoughtmap/index-ja.html'));
});

test('the project registry preserves the localized ThoughtMap introduction', () => {
  const registry = JSON.parse(fs.readFileSync(path.join(root,'site-redesign/activity/catalog.json')));
  const map = registry.projects.find(p => p.id === 'map');
  assert.deepEqual(map.url,{en:authority+'en',ja:authority+'ja'});
  assert.deepEqual(map.links[0].label,{ en:'About ThoughtMap',ja:'ThoughtMapについて' });
  assert.equal(map.links[0].url.ja,'research/thoughtmap/index-ja.html');
});

test('all top-level discovery surfaces launch the localized app directly',()=>{
  for (const [file,lang] of [['index-ja.html','ja'],['index.html','en']]){
    const map=read('project-map/'+file);
    for (const html of [read(file),read('projects/'+file),map]){
      for (const selector of [/<nav class="direct".*?<\/nav>/s,/<footer .*?<\/footer>/s]){
        assert.ok(html.match(selector)?.[0].includes('href="'+authority+lang+'"'),file+' '+selector);
      }
    }
    for(const part of [map.split('data-panel="map"')[1].split('</article>')[0],map.split('id="d-map"')[1].split('</li>')[0],read('projects/'+file).split('id="p-map"')[1].split('</li>')[0]])
      assert.ok(part.includes('href="'+authority+lang+'"'));
  }
});
