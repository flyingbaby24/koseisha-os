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
  assert.ok(section.includes('href="'+p.url[lang]+'use-cases/"'));
  assert.match(html,/jinn-rights-white-paper/);
});
