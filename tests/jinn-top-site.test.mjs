import test from 'node:test';
import {outputs} from '../site-redesign/corporate/build.mjs';
import {assertEntranceIntact} from '../docs/tools/entrance-guard.mjs';
import approved from '../site-redesign/entrance-2/data/relations-approved.json' with {type:'json'};
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { render } from '../site-redesign/activity/render.mjs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const docs = path.join(root, 'docs');
const read = p => fs.readFileSync(path.join(docs, p), 'utf8');
const tops = ['index.html', 'index-ja.html'];
const pages = ['', 'projects/', 'project-map/'].flatMap(d=>tops.map(f=>d+f));
const walk = p => fs.readdirSync(p, { withFileTypes: true }).flatMap(e => e.isDirectory() ? walk(path.join(p, e.name)) : [path.join(p, e.name)]);
const ids = html => new Set([...html.matchAll(/\sid="([^"]+)"/g)].map(m => m[1]));
const visibleText = html => html
  .replace(/<script[\s\S]*?<\/script>/g, ' ')
  .replace(/<style[\s\S]*?<\/style>/g, ' ')
  .replace(/<head>[\s\S]*?<\/head>/, ' ')
  .split(/<[^>]+>/).map(s => s.trim()).filter(Boolean);

const catalog = JSON.parse(fs.readFileSync(path.join(root,'site-redesign/activity/catalog.json'),'utf8'));

test('the bilingual landing pages match their generated output', () => {
  const generated=outputs();
  assert.equal(Object.keys(generated).length,14);
  for(const [p,bytes] of Object.entries(generated))assert.equal(bytes,read(p),p);
  assertEntranceIntact();
});

test('every local link, asset and fragment on the top pages resolves', () => {
  const failures = [];
  for (const p of pages) {
    const html = read(p);
    const own = ids(html);
    assert.equal(own.size,[...html.matchAll(/\sid="([^"]+)"/g)].length,p+' duplicate id');
    assert.equal(html.match(/assets\/jinn-events\.js/g)?.length,1);
    assert.doesNotMatch(html,/company-links/);
    for (const [, url] of html.matchAll(/(?:href|src|srcset)="([^"]+)"/g)) {
      for (const candidate of url.split(',').map(s => s.trim().split(/\s+/)[0])) {
        if (/^(https?:|mailto:|data:)/.test(candidate)) continue;
        const [rel, hash] = candidate.split('#');
        if (!rel) { if (hash && !own.has(hash)) failures.push(`${p}: #${hash}`); continue; }
        let target = path.resolve(docs, rel.startsWith('/')?'':path.dirname(p), rel.split('?')[0].replace(/^\//, ''));
        if ((target!==docs&&!target.startsWith(docs+path.sep)) || !fs.existsSync(target)) { failures.push(`${p}: ${candidate}`); continue; }
        if (fs.statSync(target).isDirectory()) target = path.join(target, 'index.html');
        if (!fs.existsSync(target)) failures.push(`${p}: ${candidate}`);
        else if (hash && target.endsWith('.html')) {
          const destination=fs.readFileSync(target,'utf8');
          // Chapter 5 is mounted by the Embedding Guide module. Bind this exact
          // target to the script and its section. Browser CI verifies the live ID.
          if (path.dirname(target)===path.join(docs,'research/embedding') && hash==='ch5'){
            assert.ok(destination.includes('<script type="module" src="main.js"></script>'));
            assert.match(read('research/embedding/main.js'),/<section id="ch5">/);
          } else if(!ids(destination).has(hash))failures.push(`${p}: ${candidate}`);
        }
      }
    }
  }
  assert.deepEqual(failures, []);
});

test('anchors that other pages use to link into the top pages still exist', () => {
  const failures = [];
  // Preserve both tracked backlinks and the remaining legacy deep links.
  const legacy='site-nav main top hero-title project-map field-caption node-index node-music-archive node-archive node-rights node-map node-embedding node-atlas node-kodomo-atlas node-publications node-knowledge-archive node-sot node-sott node-kunizukuri node-mandalizm node-jinnsp node-ai-session node-zero-flat node-sole node-koseisha projects work-title filter-status area-research p-map p-embedding p-atlas p-kodomo-atlas p-publications p-knowledge-archive p-koseisha area-game source-of-thought p-sot sot-title p-sott p-kunizukuri p-mandalizm area-art p-music-archive p-archive area-rights p-rights rights-title area-tool p-jinnsp p-ai-session area-body p-zero-flat p-sole culture music-archive infinite-archive archive-title research research-title publications public-apps zero-flat zero-flat-title about about-title development log-title contact contact-title'.split(' ');
  for(const p of tops)for(const id of legacy)assert.ok(ids(read(p)).has(id),p+'#'+id);
  for (const file of walk(docs).filter(f => f.endsWith('.html'))) {
    for (const [, top, hash] of fs.readFileSync(file, 'utf8').matchAll(/href="(?:\.\.\/)*(index(?:-ja)?\.html)#([^"]+)"/g)) {
      if (path.dirname(file) === docs && !tops.includes(path.basename(file))) continue;
      if (!ids(read(top)).has(hash)) failures.push(`${path.relative(docs, file)} → ${top}#${hash}`);
    }
  }
  assert.deepEqual([...new Set(failures)], []);
});

test('top pages expose one h1, landmarks, labelled images and safe external links', () => {
  for (const p of pages) {
    const html = read(p);
    assert.equal([...html.matchAll(/<h1[\s>]/g)].length, 1, p);
    for (const tag of ['<header', '<main id="main"', '<footer', 'class="skip" href="#main"']) assert.ok(html.includes(tag), p + ': ' + tag);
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
  const leftovers = pages.filter(p=>p.endsWith('index-ja.html')).flatMap(p=>visibleText(read(p)))
    .map(t => t.replace(names, ''))
    .filter(t => /[A-Za-z]{2,}(?:\s+[A-Za-z]{2,}){2,}/.test(t));
  assert.deepEqual(leftovers, []);
  for(const p of pages.filter(p=>p.endsWith('index-ja.html')))assert.match(read(p), /<html lang="ja" data-motion="on">/);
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
  for (const p of pages) {
    const html = read(p);
    assert.doesNotMatch(html, /fonts\.googleapis|fonts\.gstatic/, p);
    assert.equal([...html.matchAll(/rel="stylesheet"/g)].length, 1, p);
    const asset=html.match(/rel="stylesheet" href="([^"]+)"/)[1];
    assert.match(asset,/assets\/entrance\/[abc]\.css$/);
    assert.doesNotMatch(read(path.join(path.dirname(p),asset)),/@import|https?:/);
    for(const [,font] of html.matchAll(/url\(([^)]+\.woff2)\)/g))assert.ok(fs.existsSync(path.resolve(docs,path.dirname(p),font)),font);
  }
  const css = read('assets/site.css');
  assert.doesNotMatch(css, /@import/);
  for (const [, font] of css.matchAll(/url\((fonts\/[^)]+)\)/g)) assert.ok(fs.existsSync(path.join(docs, 'assets', font)), font);
});

test('directory, connections, filters and structured data match the public register in both languages', () => {
  const projects = catalog.projects.filter(p => p.listed);
  for (const [file,lang] of [['index.html','en'],['index-ja.html','ja']]) {
    const html = read('projects/'+file), map=read('project-map/'+file);
    const ld = JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
    const index = ld['@graph'].find(o => o['@type'] === 'CollectionPage').mainEntity;
    assert.equal(index.numberOfItems,projects.length);
    assert.deepEqual(index.itemListElement.map(x => x.item.name),projects.map(p => p.name[lang]));
    assert.deepEqual([...html.matchAll(/data-node="([^"]+)"/g)].map(m=>m[1]).sort(),projects.map(p=>p.id).sort());
    const pairs=new Set();
    const edge=(a,b)=>[a,b].sort().join('/');
    for(const p of projects){
      for(const page of [read(file),html,map])assert.equal(page.split(`id="p-${p.id}"`).length-1,1,p.id);
      assert.ok(html.includes(`data-filter="${p.area}"`));
      assert.ok(map.includes(`data-panel="${p.id}"`));
      for(const r of p.related)pairs.add(edge(p.id,r.id));
    }
    for(const r of approved.relations)pairs.add(edge(r.a,r.b));
    const data=JSON.parse(map.match(/id="uni-data">([^<]+)</)[1]);
    assert.deepEqual(data.edges.map(([a,b])=>edge(a,b)).sort(),[...pairs].sort());
    for(const pattern of [/<li data-edge="\d+" data-a="([^"]+)" data-b="([^"]+)"/g,/<path data-edge="\d+" data-a="([^"]+)" data-b="([^"]+)"/g])
      assert.deepEqual([...html.matchAll(pattern)].map(([,a,b])=>edge(a,b)).sort(),[...pairs].sort());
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
    for(const [file,output] of Object.entries(outputs(testData)))if(file.endsWith('.html'))assert.ok(output.includes('id="p-new-work"'));
    sample.listed = false;
    assert.deepEqual(outputs(testData),outputs(catalog));
    assert.equal(render(testData,lang),render(catalog,lang));
  }
});

test('business, music and product entries preserve their release stage and localized destinations', () => {
  for (const [file,lang] of [['index.html','en'],['index-ja.html','ja']]) {
    const html=read('projects/'+file);
    const right=html.split('id="area-rights"')[1].split('id="p-rights"')[1].split('</li>')[0];
    assert.ok(right.includes(lang==='ja'?'研究開発・実証段階':'R&amp;D and pilot testing'));
    assert.ok(right.includes(lang==='ja'?'href="https://rights.jinn-project.com/"':'href="https://rights.jinn-project.com/en/"'));
    const doors = html.match(/<nav class="direct"[\s\S]*?<\/nav>/)[0];
    assert.equal([...doors.matchAll(/<li>/g)].length,10);
    const music = `href="https://portfolio.jinn-project.com/music/?lang=${lang}"`;
    assert.ok(doors.includes(music));
    assert.ok(html.split('id="p-music-archive"')[1].split('</li>')[0].includes(music));
    for(const page of [read(file),read('project-map/'+file)])assert.ok(page.split('class="direct"')[1].split('</nav>')[0].includes(music));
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
    const prototype = html.split('id="p-sole"')[1].split('</li>')[0];
    assert.match(prototype,/status-development/);
    const anchors=[...prototype.matchAll(/<a\b[^>]+>/g)].map(x=>x[0]);
    assert.equal(anchors.length,1);
    assert.ok(anchors[0].includes('href="../project-map/'+(lang==='ja'?file:'')+'#p-sole"'));
    assert.doesNotMatch(prototype,/https?:|data-store-buy/);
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
