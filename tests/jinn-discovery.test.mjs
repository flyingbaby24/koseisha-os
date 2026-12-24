import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import catalog from '../site-redesign/activity/catalog.json' with {type:'json'};
for (const lang of ['en','ja']) test('Rights pilot and 16 same-language concerns · '+lang,()=>{
  const html=readFileSync(new URL('../docs/'+(lang==='en'?'index.html':'index-ja.html'),import.meta.url),'utf8');
  const p=catalog.projects.find(p=>p.id==='rights');
  assert.equal(p.status,'pilot');
  const section=html.split('<div class="rights-guides">')[1].split('</div>')[0];
  assert.equal(p.guides.length,16);
  for(const g of p.guides) assert.ok(section.includes('href="'+p.url[lang]+'use-cases/'+g.slug+'/" referrerpolicy="strict-origin"'));
  const index = 'href="'+p.url[lang]+'use-cases/" referrerpolicy="strict-origin"';
  const card = html.split('<div class="rights-entry">')[1].split('</div>')[0];
  assert.ok(card.includes('href="'+p.url[lang]+'" id="p-rights"'));
  assert.ok(card.includes('</a><a class="primary-action" '+index+'>'));
  assert.match(card,lang==='ja' ? /ユースケース一覧を見る/ : /View all 16 use cases/);
  const films = 'href="'+p.url[lang]+'use-cases/#films" referrerpolicy="strict-origin"';
  assert.ok(card.includes('</a><a class="secondary-action" '+films+'>'+(lang==='ja' ? '映像シリーズを見る' : 'Watch the film series')+'</a>'));
  assert.ok(html.split('id="node-rights"')[1].split('</article>')[0].includes(films));
  assert.equal(html.split('use-cases/#films').length-1,2);
  assert.ok(!card.includes('<details'));
  assert.ok(html.indexOf(card) < html.indexOf('class="paper-card"', html.indexOf('id="area-rights"')));
  for(const marker of ['id="site-nav"', 'class="doors wrap"', 'class="footer-nav"', 'id="node-rights"']) {
    const region = html.split(marker)[1].split(marker.includes('node') ? '</article>' : '</nav>')[0];
    assert.ok(region.includes(index),marker);
    if(marker !== 'id="site-nav"') assert.ok(region.includes('href="'+p.url[lang]+'"'),marker);
    assert.match(region,lang==='ja' ? /ユースケース一覧/ : /use cases/i);
  }
  assert.match(html,/jinn-rights-white-paper/);
});
