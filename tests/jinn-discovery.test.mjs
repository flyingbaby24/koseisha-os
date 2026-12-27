import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import catalog from '../site-redesign/activity/catalog.json' with {type:'json'};
for (const lang of ['en','ja']) test('Rights pilot and 16 same-language concerns · '+lang,()=>{
  const get=dir=>readFileSync(new URL('../docs/'+dir+(lang==='en'?'index.html':'index-ja.html'),import.meta.url),'utf8');
  const p=catalog.projects.find(p=>p.id==='rights');
  assert.equal(p.status,'pilot');
  const html=get('projects/'),map=get('project-map/'),base=p.url[lang],index=base+'use-cases/';
  const links=(part,href)=>[...part.matchAll(/<a\b[^>]*>/g)].map(m=>m[0]).filter(a=>a.includes('href="'+href+'"'));
  const check=(part,href)=>{
    const tags=links(part,href); assert.ok(tags.length,href);
    for(const tag of tags)assert.match(tag,/referrerpolicy="strict-origin"/);
  };
  const section=html.split('<ol class="guides">')[1].split('</ol>')[0];
  assert.equal(p.guides.length,16);
  assert.equal(section.match(/<li>/g).length,16);
  for(const g of p.guides) check(section,index+g.slug+'/');
  const entry=html.split('id="p-rights"')[1].split('</li>')[0];
  const panel=map.split('data-panel="rights"')[1].split('</article>')[0];
  for(const part of [entry,panel]){
    for(const href of [base,index,index+'#films'])check(part,href);
    assert.equal(links(part,index+'#films').length,1);
    assert.match(part,lang==='ja'?/ユースケース一覧を見る/:/View all 16 use cases/);
    assert.match(part,lang==='ja'?/映像シリーズを見る/:/Watch the film series/);
    assert.match(part,/jinn-rights-white-paper/);
    assert.doesNotMatch(part,/<details/);
  }
  assert.ok(entry.indexOf(index)<entry.indexOf('#jinn-rights-white-paper'));
  for(const page of [get(''),html,map]){
    check(page.split('class="direct"')[1].split('</nav>')[0],base);
    check(page.split('<footer')[1],base);
    assert.ok(page.includes('class="page-nav"'));
  }
  check(html.split('id="development"')[1],index);
  assert.ok(get('').includes('href="projects/'+(lang==='ja'?'index-ja.html':'')+'#p-rights"'));
});
