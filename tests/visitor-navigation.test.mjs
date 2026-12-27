import assert from 'node:assert/strict';
import { readFileSync, readdirSync } from 'node:fs';
import { test } from 'node:test';
const docs = new URL('../docs/', import.meta.url);
const load = name => readFileSync(new URL(name, docs), 'utf8');

// The companion browser test exercises these controls with Chrome and touch.
test('support, disclosure and archive navigation follow the page language', () => {
  for (const path of readdirSync(docs, {recursive: true})) {
    const file = path.replaceAll('\\','/');
    if (!file.endsWith('.html') || file.includes('post-template')) continue;
    const html = load(file);
    const en = /<html\b[^>]*\blang="en"/.test(html);
    const footer = html.match(/<footer\b[^>]*>[\s\S]*?<\/footer>/)?.[0] || '';
    const menus = [...html.matchAll(/<nav (?:lang="(?:en|ja)" )?class="company-links"[^>]*>[\s\S]*?<\/nav>/g)].map(m => m[0]);
    for (const region of [footer,...menus]) {
      const english = /^<nav\b[^>]*\blang="en"/.test(region) || en;
      for (const [,dest] of region.matchAll(/\bhref="(?:\.\.\/)*((?:legal|support)\/[^"]*)"/g)) {
        const expect = dest.startsWith('legal/') ? (english?'legal/index-en.html':'legal/') :
          (english?'support/':'support/index-ja.html');
        assert.equal(dest,expect,file);
      }
    }
    if (file.startsWith('archive/')) {
      assert.match(footer,/data-home-ja="(?:\.\.\/)+support\/index-ja.html"/,file);
      assert.match(footer,/data-home-en="(?:\.\.\/)+legal\/index-en.html"/,file);
    }
  }
  for (const [file, path] of [['index-ja.html','support/index-ja.html'],['index.html','support/']]) {
    for(const dir of ['','projects/','project-map/']){
      const footer=load(dir+file).split('<footer class="site-footer">')[1];
      assert.ok(footer.includes('href="'+(dir?'../':'')+path+'"'));
      assert.ok(footer.includes('href="'+(dir?'../':'')+(file==='index.html'?'legal/index-en.html':'legal/')+'"'));
    }
    assert.ok(load(path.endsWith('/')?path+'index.html':path).includes('id="support-title"'));
  }
});
