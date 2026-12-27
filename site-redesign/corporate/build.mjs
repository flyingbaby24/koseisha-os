// Corporate Entrance 2.0.0-rc.2. Only emits into a NEW staging directory, never docs.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {model,motionScript,PAGES} from './src/shared.mjs';
import * as a from './src/a.mjs';
import * as b from './src/b.mjs';
import * as c from './src/c.mjs';
const home = fileURLToPath(new URL('./',import.meta.url));
const text = f => fs.readFileSync(path.join(home,f),'utf8');
const json = f => JSON.parse(text(f));
export function outputs(catalog=json('../activity/catalog.json')) {
  const m=model({catalog}), files={};
  const ids=new Set();
  for(const p of catalog.projects.filter(p=>p.listed)){
    if(!/^[a-z0-9-]+$/.test(p.id)||ids.has(p.id)||!catalog.areas.some(a=>a.id===p.area)) throw Error('invalid project '+p.id);
    ids.add(p.id);
  }
  for(const [id,template] of Object.entries({a,b,c})){
    for(const lang of ['en','ja']){
      const output=template.page(m.view(lang,id));
      if (/<(?:a|img)\b[^>]*(?:src|href)="\s*(?:javascript:|data:|\/\/)/i.test(output) ||
          output.includes('href="undefined"') || output.includes('class="company-links"') ||
          (output.match(/assets\/jinn-events\.js/g)||[]).length!==1) throw Error('page contract '+id+lang);
      files[PAGES[id].dir+(lang==='ja'?'index-ja.html':'index.html')]=output;
    }
    files['assets/entrance/'+id+'.css']=text('src/base.css')+text('src/'+id+'.css')+text('src/header.css');
    files['assets/entrance/'+id+'.js']=motionScript+'\n'+text('src/'+id+'.js');
  }
  const points=json('data/points.json'), genres=json('data/genres.json');
  if(!points.count||points.points.length!==4*points.count||!points.points.every(Number.isFinite)||
    !genres.genres.length||!genres.genres.every(x=>typeof x.name==='string'&&Number.isSafeInteger(x.count)&&x.count>0)) throw Error('invalid projection');
  files['assets/entrance/points.json']=text('data/points.json');
  files['assets/entrance/genres.json']=JSON.stringify(genres.genres.map(g=>[g.name,g.count]));
  return files;
}
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  if(!process.argv[2]) throw Error('Supply a new staging path outside the checkout');
  const dir=path.resolve(process.argv[2]);
  const parent=fs.realpathSync(path.dirname(dir));
  const rel=path.relative(fs.realpathSync(path.join(home,'../..')),parent);
  if(!path.isAbsolute(rel)&&!rel.startsWith('..'+path.sep)&&rel!=='..') throw Error('Forbidden checkout destination');
  const files=outputs();
  fs.mkdirSync(dir);
  for(const [name,html] of Object.entries(files)){
    fs.mkdirSync(path.dirname(path.join(dir,name)),{recursive:true});
    fs.writeFileSync(path.join(dir,name),html,{flag:'wx'});
  }
}
