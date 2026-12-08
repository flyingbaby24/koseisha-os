import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import test from 'node:test';

const out = path.resolve('docs/archive');
const read = (dir, file) => fs.readFileSync(path.join(dir, file), 'utf8');
const content = path.resolve('archive/content');
const manifest = JSON.parse(read(content, 'manifest.json')).articles;
const legacyIds = fs.existsSync(path.join(content, 'editions'))
  ? fs.readdirSync(path.join(content, 'editions')).map(file => path.basename(file, '.json')).sort() : [];
const progress = JSON.parse(read(out,'data/edition-progress.json'));
const ids = Object.keys(progress).filter(id=>['quality','machine','owner'].includes(progress[id].stages.english)).sort();

test('derivative URLs resolve only to matching published sources and identify their version', () => {
  const folders = fs.existsSync(path.join(out, 'en/articles')) ? fs.readdirSync(path.join(out,'en/articles')).sort() : [];
  assert.deepEqual(folders, ids);
  for (const id of legacyIds) {
    const d = JSON.parse(read(content, 'editions/'+id+'.json'));
    assert.equal(d.source_hash, manifest[id].source_hash, id);
    assert.equal(d.quality_gate.passed,true);
    assert.equal(d.quality_gate.independent.segments,d.segments.length);
    assert.ok(d.quality_gate.independent.model && d.quality_gate.independent.model !== d.model);
    assert.deepEqual(d.issues,[]);
    assert.equal(new Set(d.segments.map(s=>s.id)).size,d.segments.length);
    const src = read(out,'articles/'+id+'/index.html');
    const en = read(out,'en/articles/'+id+'/index.html');
    const ja = read(out,'articles/'+id+'/edited/index.html');
    assert.match(src, /workTranslation/);
    assert.match(en, /translationOfWork/);
    assert.match(en, /<html lang="en"/);
    assert.match(ja, /<html lang="ja"/);
    for (const doc of [src,en]) {
      assert.ok(doc.includes('hreflang="ja" href="https://www.jinn-project.com/archive/articles/'+id+'/'));
      assert.ok(doc.includes('hreflang="en" href="https://www.jinn-project.com/archive/en/articles/'+id+'/'));
    }
    for (const doc of [ja,en]) {
      assert.match(doc, /id="parallel"/);
      assert.ok(!doc.includes('127.0.0.1'));
      for (const segment of d.segments) assert.ok(doc.includes('id="'+segment.id+'"'));
    }
    assert.equal(d.en.length,d.ja.length);
  }
});

test('each independent edition follows its published status and formatted views preserve the original canonical', () => {
  const published = new Set(ids);
  for (const id of Object.keys(manifest)) {
    const original = read(out,'articles/'+id+'/index.html');
    const state=progress[id].stages;
    assert.equal(progress[id].hash,manifest[id].source_hash);
    assert.deepEqual(Object.keys(state).sort(),['concepts','english','layout','polish','relations','summary']);
    if(state.layout==='structure'){
      const layout=read(out,'articles/'+id+'/formatted/index.html');
      assert.match(layout,/aria-label="目次"/);
      assert.ok(layout.includes('rel="canonical" href="https://www.jinn-project.com/archive/articles/'+id+'/"'));
      assert.match(original,/href="formatted\/"/);
    }
    assert.equal(fs.existsSync(path.join(out,'articles',id,'edited','index.html')),['machine','quality','owner'].includes(state.polish),id);
    if (published.has(id)) continue;
    assert.ok(!original.includes('/en/articles/'+id+'/'),id);
    assert.ok(!fs.existsSync(path.join(out,'en','articles',id,'index.html')),id);
  }
});

test('English RSS, sitemap and search cover the same current editions', {skip:!ids.length}, () => {
  const meta = JSON.parse(read(out,'en/data/search/docs.json'));
  assert.deepEqual(meta.docs.map(d => d[0]).sort(), ids);
  assert.equal(fs.readdirSync(path.join(out,'en/data/search/idx')).length,meta.shards);
  const sitemap = read(out,'en/sitemap.xml');
  for (const id of ids) assert.ok(sitemap.includes('/en/articles/'+id+'/'));
  assert.match(read(out,'en/feed.xml'), /<language>en<\/language>/);
  const atlas = JSON.parse(read(out,'data/atlas.json'));
  assert.equal(atlas.topics.length,13);
  assert.ok(atlas.nodes.filter(n=>n.type==='concept').length >= 70);
  for (const e of JSON.parse(read(out,'data/edition-relations.json')).edges) {
    assert.equal(e.source_hash,manifest[e.source].source_hash);
    assert.equal(e.target_hash,manifest[e.target].source_hash);
    assert.ok(Number.isInteger(e.source_slot) && Number.isInteger(e.target_slot));
    assert.ok(atlas.edges.some(a=>a.type===e.type && a.source==='article:'+e.source && a.target==='article:'+e.target));
  }
});
