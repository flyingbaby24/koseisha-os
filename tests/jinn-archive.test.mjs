import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// Integrity of the generated Knowledge Archive under docs/archive/.
const root = fileURLToPath(new URL('../', import.meta.url));
const out = path.join(root, 'docs/archive');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const manifest = JSON.parse(read('archive/content/manifest.json'));
const ids = Object.keys(manifest.articles);
const config = JSON.parse(read('archive/config.json'));
const pagePath = id => path.join(out, 'articles', id, 'index.html');
const bodyOf = html => html.slice(html.indexOf('id="article-body">'), html.indexOf('</article>'));

test('every published article has exactly one page under its permanent ID', () => {
  assert.equal(new Set(ids).size, ids.length);
  for (const id of ids) assert.match(id, /^(?:n[0-9a-f]{6,20}|j[0-9a-f]{32})$/);
  const articleDir = path.join(out, 'articles');
  const dirs = fs.existsSync(articleDir) ? fs.readdirSync(articleDir).sort() : [];
  assert.deepEqual(dirs, [...ids].sort(), 'no page without a manifest entry, no entry without a page');
  const sources = path.join(root, 'archive/content/articles');
  const stored = fs.existsSync(sources) ? fs.readdirSync(sources).map(f => f.replace('.json', '')).sort() : [];
  assert.deepEqual(stored, [...ids].sort());
});

test('article pages keep the stored text, carry metadata and contain no active content', () => {
  for (const id of ids) {
    const record = JSON.parse(read(`archive/content/articles/${id}.json`));
    const html = fs.readFileSync(pagePath(id), 'utf8');
    const body = bodyOf(html);
    assert.ok(body.includes(record.html.replaceAll('src="archive-media:', 'src="../../media/').replaceAll('href="archive-media:', 'href="../../media/')), `${id}: body differs from the stored text`);
    assert.doesNotMatch(body, /<script|<iframe|<style|<object|<embed|<form|\son[a-z]+\s*=|javascript:|\sstyle=/i, id);
    assert.ok(!record.title.includes('�') && !record.html.includes('�'), `${id}: replacement character`);
    assert.ok(html.includes(`<link rel="canonical" href="${config.canonical === 'note' ? record.source_url : `https://www.jinn-project.com/archive/articles/${id}/`}">`), id);
    assert.ok(html.includes(`href="${record.source_url}"`), `${id}: link to the original`);
    assert.match(html, /"@type":"Article"/);
    assert.match(html, /property="og:type" content="article"/);
    assert.match(html, /data-copy="#cite-text"/);
    assert.match(html, /<!-- company:start -->/, 'shared company navigation is applied');
  }
});

test('every image and internal link in the archive resolves', () => {
  const media = new Set(fs.readdirSync(path.join(out, 'media')));
  const used = new Set();
  const pages = fs.readdirSync(out, { recursive: true }).filter(f => f.endsWith('.html'));
  for (const file of pages) {
    const html = fs.readFileSync(path.join(out, file), 'utf8');
    for (const [, ref] of html.matchAll(/(?:href|src)="([^"#?]+)[^"]*"/g)) {
      if (/^(https?:|mailto:|\/\/)/.test(ref)) continue;
      const target = path.resolve(path.join(out, path.dirname(file)), ref);
      const resolved = fs.existsSync(target) && fs.statSync(target).isDirectory() ? path.join(target, 'index.html') : target;
      assert.ok(fs.existsSync(resolved), `${file}: ${ref} does not resolve`);
      if (ref.includes('media/')) used.add(path.basename(ref));
    }
  }
  assert.deepEqual([...media].sort(), [...used].sort(), 'media holds exactly the images public articles use');
});

test('classification is separate metadata and covers every article', () => {
  const taxonomy = JSON.parse(read('archive/meta/taxonomy.json'));
  const classified = JSON.parse(read('archive/meta/classification.json')).articles;
  assert.equal(taxonomy.topics.length, 13);
  assert.deepEqual(Object.keys(classified).sort(), [...ids].sort());
  const topicIds = new Set(taxonomy.topics.map(t => t.id));
  for (const entry of Object.values(classified)) for (const t of entry.topics) assert.ok(topicIds.has(t.id));
  for (const id of ids) {
    const stored = JSON.parse(read(`archive/content/articles/${id}.json`));
    assert.ok(!('topics' in stored) && !('concepts' in stored), 'source records carry no classification');
  }
});

test('the search index is sharded and finds Japanese and English terms', () => {
  const meta = JSON.parse(fs.readFileSync(path.join(out, 'data/search/docs.json'), 'utf8'));
  assert.equal(meta.docs.length, ids.length);
  assert.deepEqual(meta.docs.map(row => row[0]).sort(), [...ids].sort());
  for (const [id, title, date, topics, concepts] of meta.docs) {
    const record = JSON.parse(read(`archive/content/articles/${id}.json`));
    assert.equal(title, record.title);
    assert.equal(date, Number(record.published_local.slice(0, 10).replaceAll('-', '')));
    for (const n of topics) assert.ok(meta.topics[n]);
    for (const n of concepts) assert.ok(meta.concepts[n]);
  }
  const shards = fs.readdirSync(path.join(out, 'data/search/idx'));
  assert.equal(shards.length, meta.shards);
  const shardOf = term => { let h = 0x811c9dc5; for (const ch of Array.from(term).slice(0, 2)) h = Math.imul(h ^ ch.codePointAt(0), 0x01000193) >>> 0; return h % meta.shards; };
  const lookup = term => {
    const data = JSON.parse(fs.readFileSync(path.join(out, 'data/search/idx', `${String(shardOf(term)).padStart(3, '0')}.json`), 'utf8'));
    let n = 0; return (data[term] || []).map(d => (n += d));
  };
  for (const [term, needle] of [['構造', '構造'], ['資本', '資本'], ['ai', 'ai'], ['chatgpt', 'chatgpt']]) {
    const found = lookup(term);
    if (!found.length && !ids.some(id => {
      const record = JSON.parse(read(`archive/content/articles/${id}.json`));
      return (record.title + ' ' + record.html.replace(/<[^>]*>/g, ' ')).normalize('NFKC').toLowerCase().match(
        /^[a-z]+$/.test(term) ? new RegExp(`\\b${term}\\b`) : new RegExp(term)
      );
    })) continue;
    assert.ok(found.length > 0, `${term} is indexed`);
    const id = meta.docs[found[0]][0];
    const record = JSON.parse(read(`archive/content/articles/${id}.json`));
    const labels = JSON.stringify([meta.docs[found[0]][3].map(i => meta.topics[i]), meta.docs[found[0]][4].map(i => meta.concepts[i])]);
    assert.ok((record.title + record.html + labels).normalize('NFKC').toLowerCase().includes(needle), `${term} really occurs in ${id}`);
  }
  const indexed = new Set();
  for (const file of shards) {
    const shard = path.join(out, 'data/search/idx', file);
    assert.ok(fs.statSync(shard).size < 400_000, 'no shard is large enough to be a whole-archive download');
    for (const [term, postings] of Object.entries(JSON.parse(fs.readFileSync(shard, 'utf8')))) {
      assert.equal(file, `${String(shardOf(term)).padStart(3, '0')}.json`);
      assert.ok(postings.length);
      let n = 0;
      for (const [index, delta] of postings.entries()) {
        assert.ok(Number.isSafeInteger(delta) && delta >= (index === 0 ? 0 : 1));
        n += delta;
        assert.ok(n < meta.docs.length);
        indexed.add(meta.docs[n][0]);
      }
    }
  }
  assert.equal(indexed.size, ids.length);
  assert.ok(!fs.readFileSync(path.join(out, 'search/index.html'), 'utf8').includes('article-body'), 'the search page ships no article text');
});

test('every archive page uses the shared Jinn Analytics tracker exactly once', () => {
  for (const file of fs.readdirSync(out, { recursive: true }).filter(f => f.endsWith('.html'))) {
    const html = fs.readFileSync(path.join(out, file), 'utf8');
    const route = '/archive/' + file.split(path.sep).join('/').replace(/index\.html$/, '');
    assert.equal((html.match(/<script\b[^>]*src="[^"]*\/jinn-events\.js"/g) || []).length, 1, file);
    assert.ok(html.includes(`<meta name="jinn-path" content="${route}">`), file);
    assert.doesNotMatch(html, /<script\b[^>]*(?:cloudflareinsights\.com|data-cf-beacon)/i, file);
  }
});

test('feed, sitemap, atlas and entry points are published', () => {
  const feed = fs.readFileSync(path.join(out, 'feed.xml'), 'utf8');
  assert.match(feed, /^<\?xml version="1.0" encoding="UTF-8"\?>\n<rss version="2.0"/);
  assert.equal((feed.match(/<item>/g) || []).length, Math.min(ids.length, config.feed_items));
  const sitemap = read('docs/sitemap.xml');
  for (const page of ['archive/', 'archive/search/', 'archive/topics/', 'archive/timeline/', 'archive/map/']) assert.ok(sitemap.includes(`<loc>https://www.jinn-project.com/${page}</loc>`), page);
  if (config.canonical === 'archive') for (const id of ids) assert.ok(sitemap.includes(`archive/articles/${id}/</loc>`), id);
  assert.ok(!sitemap.includes('note.com'));
  const atlas = JSON.parse(fs.readFileSync(path.join(out, 'data/atlas.json'), 'utf8'));
  const nodeIds = new Set(atlas.nodes.map(n => n.id));
  assert.deepEqual(atlas.nodes.filter(n => n.type === 'article').map(n => n.id).sort(), ids.map(id => 'article:' + id).sort());
  for (const edge of atlas.edges) { assert.ok(nodeIds.has(edge.source) && nodeIds.has(edge.target)); assert.ok(edge.evidence !== undefined, 'every relation states its basis'); }
  for (const [file,slug] of [['index.html','en/'],['index-ja.html','']]) {
    const tail=slug?'':file;
    assert.ok(read('docs/'+file).includes('href="projects/'+tail+'#p-knowledge-archive"'));
    for (const dir of ['projects','project-map']) {
      const html=read('docs/'+dir+'/'+file);
      const part=html.split(dir==='projects'?'id="p-knowledge-archive"':'data-panel="knowledge-archive"')[1];
      for (const to of ['', 'map/', 'search/']) assert.ok(part.split(dir==='projects'?'</li>':'</article>')[0].includes('href="../archive/'+slug+to+'"'),file+to);
    }
  }
  assert.ok(!/ranking|ランキング順|いいね/.test(fs.readFileSync(path.join(out, 'topics/index.html'), 'utf8')));
});

test('nothing private is tracked or published', () => {
  const ignore = read('.gitignore');
  assert.match(ignore, /^\/imports\/$/m);
  assert.match(ignore, /^_archive_private\/$/m);
  const names = fs.readdirSync(out, { recursive: true }).map(String);
  const publicXml = new Set(['feed.xml', 'en/feed.xml', 'en/sitemap.xml']);
  assert.ok(!names.some(n => /\.(xml|zip)$/i.test(n) && !publicXml.has(n.split(path.sep).join('/'))), 'only the public feeds and English sitemap may be XML');
  assert.ok(!names.some(n => /draft|quarantine|_archive_private/.test(n)));
  for (const entry of Object.values(manifest.articles)) assert.match(entry.access_basis, /^(verified_on_note|approved_by_owner|assumed_public)$/);
});
