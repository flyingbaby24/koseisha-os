import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const read = path => readFileSync(new URL('../docs/'+path, import.meta.url), 'utf8');
function items(html) {
  const graph = JSON.parse(html.match(/<script type="application\/ld\+json">([\s\S]+?)<\/script>/)[1])['@graph'];
  return graph.find(n => n['@type'] === 'CollectionPage').mainEntity.itemListElement.map(x => x.item);
}

for (const lang of ['en','ja']) {
  test(`Jinn Rights links to the deposited v1.0 from both project locations (${lang})`, () => {
    const file = lang === 'en' ? 'index.html' : 'index-ja.html';
    const home = read(file);
    const index = read('research/publications/'+file);
    const doi = '10.5281/zenodo.24879821';
    const [paper] = items(index).filter(x => x.identifier === doi);
    assert.deepEqual(items(home).find(x=>x.name==='Jinn Rights').subjectOf.find(x=>x.identifier===doi), paper);
    assert.equal(paper['@type'], 'TechArticle');
    assert.equal(paper.genre, 'Technical White Paper');
    assert.equal(paper.author.name, 'Hitoshi Akimoto');
    assert.equal(paper.author.affiliation.name, 'Jinn Project LLC');
    assert.equal(paper.datePublished, '2026-12-06');
    assert.equal(paper.version, '1.0');
    assert.deepEqual(paper.inLanguage, ['ja','en']);
    assert.equal(paper.sameAs, 'https://zenodo.org/records/24879821');
    assert.equal(paper['@id'], 'https://doi.org/'+doi);
    const body = index.split('id="jinn-rights-white-paper">')[1].split('</li>')[0];
    for (const value of [paper.headline,paper.creditText,paper.sameAs,paper['@id'],'TEST']) assert.ok(body.includes(value));
    assert.doesNotMatch(body,/Hithoshi|\.zip|\.pdf|INTERNAL/i);
    const link = 'href="research/publications/'+(lang==='ja'?file:'')+'#jinn-rights-white-paper"';
    for (const [id,end] of [['area-rights','</section>'],['node-rights','</article>']]) {
      assert.ok(home.split('id="'+id+'"')[1].split(end)[0].includes(link));
    }
  });
}
