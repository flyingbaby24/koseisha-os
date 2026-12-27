import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import catalog from '../site-redesign/activity/catalog.json' with {type:'json'};
const docs = p => readFileSync(new URL('../docs/'+p,import.meta.url),'utf8');
const project=id=>catalog.projects.find(x=>x.id===id && x.listed);
for (const lang of ['ja','en']) {
 const ja=lang==='ja', f=ja?'index-ja.html':'index.html', tail=ja?f:'';
 test('All ten direct actions match the localized destinations · '+lang,()=>{
  for(const dir of ['','projects/','project-map/']){
   const base=new URL('https://www.jinn-project.com/'+dir+f);
   const blocks=docs(dir+f).match(/<nav class="direct".*?<\/nav>/gs);
   assert.equal(blocks.length,1);
   const anchors=[...blocks[0].matchAll(/<a\b[^>]*?href="([^"]+)"[^>]*>([^<]+)<\/a>/g)];
   const actual=anchors.map(a=>new URL(a[1].replaceAll('&amp;','&'),base).href);
   const expected=[project('rights').url[lang],project('rights').url[lang]+'use-cases/',
    ...['music-archive','archive','publications'].map(id=>project(id).url[lang]),
    ...['game','tool'].map(id=>'/projects/'+tail+'#area-'+id),
    catalog.destinations.find(x=>x.url).url[lang],project('map').url[lang],
    '/research/embedding/'+tail].map(u=>new URL(u,base.origin+'/').href);
   if(!ja && dir==='projects/') for(const i of [5,6]) expected[i]=expected[i].replace('/projects/#','/projects/index.html#');
   assert.deepEqual(actual,expected);
   assert.equal(new Set(actual).size,10);
   assert.match(anchors[1][0],/referrerpolicy="strict-origin"/);
   assert.ok(anchors.every(a=>a[2].trim()));
  }
 });
 test('Film credit, track and reciprocal map notices · '+lang,()=>{
  const evidence='research/thoughtmap/'+tail+'#films';
  const film=docs('research/thoughtmap/'+f).split('id="films"')[1].split('</section>')[0];
  assert.ok(film.includes('https://portfolio.jinn-project.com/music/#track?id=2775aab45c8a22a0b799'));
  const arc=docs('projects/'+f);
  const map=docs('project-map/'+f);
  const graph=JSON.parse(map.match(/id="uni-data">([^<]+)</)[1]);
  assert.equal(graph.edges.length,12);
  assert.equal(graph.edges.filter(([a,b])=>[a,b].sort().join('/')==='map/music-archive').length,1);
  const reason=project('map').related.find(e=>e.id==='music-archive').reason[lang];
  assert.ok(reason.includes(ja?'唯我有郷':'Only Where I Am'));
  for(const block of [arc,...['music-archive','map'].map(id=>map.split('data-panel="'+id+'"')[1].split('</article>')[0])]){
   assert.ok(block.includes(reason));
   assert.ok(block.includes('href="../'+evidence+'"'));
  }
  assert.ok(!graph.edges.some(([a,b])=>[a,b].sort().join('/')==='music-archive/rights'));
 });
}
