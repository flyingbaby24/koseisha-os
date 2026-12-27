// Fail closed. No generator, CI job or restoration path creates approvals.
import fs from 'node:fs';
import {execFileSync} from 'node:child_process';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {outputs} from '../../site-redesign/corporate/build.mjs';
const repo=path.resolve(fileURLToPath(new URL('../../',import.meta.url)));
const docs=path.join(repo,'docs'), source='site-redesign/corporate/';
const own=['projects','project-map','assets/entrance'];
const digest=s=>createHash('sha256').update(s).digest('hex');
const ordered=o=>Object.fromEntries(Object.entries(o).sort(([a],[b])=>a<b?-1:a>b?1:0));
function read(rel){
  let p=repo;
  for(const part of rel.split('/')){
    p=path.join(p,part);
    if(fs.lstatSync(p).isSymbolicLink()) throw Error('link '+rel);
  }
  const stat=fs.lstatSync(p);
  if(!stat.isFile()||stat.nlink!==1) throw Error('not independent '+rel);
  return fs.readFileSync(p);
}
function filesBelow(rel){
  const base=path.join(repo,rel);
  if(fs.lstatSync(base).isSymbolicLink())throw Error('link '+rel);
  return fs.readdirSync(base,{withFileTypes:true}).flatMap(e=>{
    if(e.isSymbolicLink())throw Error('link '+e.name);
    const name=rel+'/'+e.name;
    return e.isDirectory()?filesBelow(name):[name];
  }).sort();
}
const inputs=['site-redesign/activity/catalog.json','site-redesign/activity/publications.json',
 source+'data/points.json',source+'data/genres.json','site-redesign/entrance-2/data/relations-approved.json'];
const structure=['site-redesign/activity/render.mjs','site-redesign/activity/publications.mjs',
 'docs/tools/generate-index-ja.mjs','docs/tools/entrance-guard.mjs','docs/tools/page-shell.mjs',
 'docs/tools/embedding-worker.mjs',source+'build.mjs',...filesBelow(source+'src')];
const hashFiles=list=>ordered(Object.fromEntries(list.map(p=>[p,digest(read(p))])));
export function proposal(){
  const staticFiles=hashFiles(structure), data=hashFiles(inputs), built=outputs();
  const sha256=ordered(Object.fromEntries(Object.entries(built).map(([p,s])=>[p,digest(s)])));
  return {schema:1,owner:'site-redesign/corporate',authority:'external Owner review of exact Git tree',structure:staticFiles,data,sha256};
}
export function entranceFiles(){return new Set(Object.keys(outputs()));}
export function assertEntranceIntact(){
  // Bind even a freshly re-hashed manifest to a committed candidate.
  // CI/release control supplies the independently reviewed commit as the authority.
  const revision=process.env.ENTRANCE_REVIEWED_COMMIT || 'HEAD';
  if(revision!=='HEAD'&&!/^[a-f0-9]{40}$/.test(revision))throw Error('invalid review revision');
  const recorded=execFileSync('git',['show',revision+':docs/entrance.manifest.json'],{cwd:repo});
  const bytes=read('docs/entrance.manifest.json');
  if(!bytes.equals(recorded))throw Error('uncommitted or unreviewed entrance manifest');
  const manifest=JSON.parse(bytes);
  const expected=proposal();
  for(const key of ['schema','owner','authority','structure','data','sha256']){
    if(!equal(expected[key],manifest[key]))throw Error('Entrance '+key+' mismatch. Stage and request Owner review.');
  }
  if(!equal(expected,manifest))throw Error('invalid ledger');
  const paths=Object.keys(expected.sha256);
  if(paths.length!==14||!equal(own.flatMap(d=>filesBelow('docs/'+d)).sort(),paths.filter(p=>p.includes('/')).map(p=>'docs/'+p).sort()))throw Error('unexpected protected paths');
  for(const p of paths)if(digest(read('docs/'+p))!==expected.sha256[p])throw Error('protected file changed: '+p);
  const stats=JSON.parse(read('docs/assets/music-stats.json'));
  if(!['tracks','lyrics','genres','subgenres'].every(k=>Number.isSafeInteger(stats[k])&&stats[k]>=0)||
    !stats.tracks||stats.lyrics>stats.tracks||!Number.isFinite(Date.parse(stats.checked))||
    stats.sources?.catalog!=='https://portfolio.jinn-project.com/music/catalog.json'||
    stats.sources?.lyrics!=='https://portfolio.jinn-project.com/music/lyrics/manifest.json')throw Error('invalid music snapshot');
  return expected;
}
export function auditDocs(){
  // A second HTML name or a junction is not an escape from the protected namespace.
  const seen=new Set();
  for(const p of filesBelow('docs')){
    const key=p.toLowerCase();
    if(seen.has(key))throw Error('ambiguous path '+p);
    seen.add(key);
    if(fs.lstatSync(path.join(repo,p)).nlink!==1)throw Error('linked file '+p);
  }
}
if(process.argv[1] && path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  if(process.argv[2]==='--proposal')console.log(JSON.stringify(proposal(),null,2));
  else {auditDocs();assertEntranceIntact();console.log('Verified templates, data, 6 pages and 8 dedicated assets');}
}
