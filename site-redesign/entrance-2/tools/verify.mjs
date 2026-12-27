// Static checks on the built Phase 2.0 pages. No browser needed.
//   node site-redesign/entrance-2/tools/verify.mjs
// Exits 1 if any check fails. Writes review/verify.json.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
const here = fileURLToPath(new URL('../', import.meta.url)), dist = path.join(here, 'dist'), repo = path.resolve(here, '../..');
const catalog = JSON.parse(fs.readFileSync(path.join(repo, 'site-redesign/activity/catalog.json'), 'utf8'));
const approved = JSON.parse(fs.readFileSync(path.join(here, 'data/relations-approved.json'), 'utf8')).relations;
const listed = catalog.projects.filter(p => p.listed);
const pages = { a: '', b: 'projects/', c: 'project-map/' }, langs = { en: 'index.html', ja: 'index-ja.html' };
const results = [], fail = [];
const check = (name, ok, detail = '') => { results.push({ name, ok, detail }); if (!ok) fail.push(`${name}: ${detail}`); };
const html = {}, ids = {};
for (const [p, dir] of Object.entries(pages)) for (const [l, f] of Object.entries(langs)) { const file = path.join(dist, dir, f); html[p + l] = fs.readFileSync(file, 'utf8'); ids[p + l] = new Set([...html[p + l].matchAll(/\sid="([^"]+)"/g)].map(m => m[1])); }
const strip = s => s.replace(/<[^>]+>/g, '').replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').trim();
const t = (o, l) => (typeof o === 'string' ? o : o[l]);

// 1. Every link and asset resolves; every fragment exists on its target page.
let refs = 0; const broken = [];
for (const [key, s] of Object.entries(html)) {
  const file = path.join(dist, pages[key[0]], langs[key.slice(1)]);
  for (const m of s.matchAll(/(?:href|src)="([^"]+)"/g)) {
    const h = m[1].replace(/&amp;/g, '&'); refs++;
    if (/^(https?:|mailto:|data:)/.test(h)) continue;
    const [p, frag] = h.split('#'); const clean = p.split('?')[0];
    let target = clean ? path.normalize(path.join(path.dirname(file), clean)) : file;
    if (fs.existsSync(target) && fs.statSync(target).isDirectory()) target = path.join(target, 'index.html');
    if (!fs.existsSync(target)) { broken.push(`${key}: ${h}`); continue; }
    if (frag && target.startsWith(dist) && target.endsWith('.html')) {
      const tid = new Set([...fs.readFileSync(target, 'utf8').matchAll(/\sid="([^"]+)"/g)].map(x => x[1]));
      if (!tid.has(frag)) broken.push(`${key}: ${h} (no #${frag})`);
    }
  }
}
check('links and assets resolve', broken.length === 0, `${refs} references; ${broken.slice(0, 6).join(' | ')}`);

// 2. Anchors other pages of the site already link to stay on the top page.
const kept = ['top', 'projects', 'research', 'publications', 'culture', 'node-publications', 'about', 'contact'];
for (const l of ['en', 'ja']) check(`existing anchors kept on Entrance (${l})`, kept.every(k => ids['a' + l].has(k)), kept.filter(k => !ids['a' + l].has(k)).join(','));

// 3. Navigation: each page links to the other two and to its own other language; no forced order.
for (const [key, s] of Object.entries(html)) {
  const nav = (s.match(/<nav class="page-nav"[\s\S]*?<\/nav>/) || [''])[0];
  check(`common navigation on ${key}`, (nav.match(/<a /g) || []).length === 3 && (nav.match(/aria-current="page"/g) || []).length === 1);
  const sw = (s.match(/<nav class="lang-switch"[\s\S]*?<\/nav>/) || [''])[0];
  check(`language switch stays on the page (${key})`, (sw.match(/data-keep-hash/g) || []).length === 2 && new RegExp(`href="[^"]*${pages[key[0]] ? '' : ''}index(-ja)?\\.html"`).test(sw));
}

// 4. One source: names, statuses and main links shown on each page equal the register, in both languages.
const mismatches = [];
for (const l of ['en', 'ja']) for (const p of listed) {
  const name = t(p.name, l), status = t(catalog.statuses[p.status], l), url = p.url ? t(p.url, l) : null;
  for (const k of ['b', 'c']) {
    const s = html[k + l];
    if (!strip(s).includes(name)) mismatches.push(`${k}${l} name ${p.id}`);
    if (!s.includes(`>${status.replace(/&/g, '&amp;')}</span>`)) mismatches.push(`${k}${l} status ${p.id}`);
    if (url && !s.includes(url.replace(/&/g, '&amp;'))) mismatches.push(`${k}${l} url ${p.id}`);
    if (!s.includes(t(p.description, l).replace(/&/g, '&amp;').replace(/"/g, '&quot;'))) mismatches.push(`${k}${l} description ${p.id}`);
  }
  if (!strip(html['a' + l]).includes(name)) mismatches.push(`a${l} name ${p.id}`);
}
check('names, statuses, descriptions and main links match the register on every page', mismatches.length === 0, mismatches.slice(0, 8).join(' | '));

// 5. Relationships: the register's plus the two approved ones, the same set on the Directory and the Map.
const reg = new Set(); for (const p of listed) for (const r of p.related || []) if (listed.some(x => x.id === r.id)) reg.add([p.id, r.id].sort().join('~'));
for (const r of approved) reg.add([r.a, r.b].sort().join('~'));
for (const l of ['en', 'ja']) {
  const b = new Set([...html['b' + l].matchAll(/<li data-edge="\d+" data-a="([^"]+)" data-b="([^"]+)"/g)].map(m => [m[1], m[2]].sort().join('~')));
  const c = new Set(JSON.parse(html['c' + l].match(/id="uni-data">([\s\S]*?)<\/script>/)[1]).edges.map(e => e.slice().sort().join('~')));
  check(`relationships identical on Directory and Map (${l})`, b.size === reg.size && c.size === reg.size && [...reg].every(e => b.has(e) && c.has(e)), `register+approved ${reg.size}, directory ${b.size}, map ${c.size}`);
}

// 6. Page basics.
for (const [key, s] of Object.entries(html)) {
  check(`one h1, lang, title, description (${key})`, (s.match(/<h1/g) || []).length === 1 && s.includes(`<html lang="${key.slice(1)}"`) && /<title>[^<]+<\/title>/.test(s) && /<meta name="description" content="[^"]+"/.test(s));
  check(`no duplicate ids (${key})`, [...s.matchAll(/\sid="([^"]+)"/g)].length === ids[key].size);
  check(`preview is noindex, no analytics tag (${key})`, s.includes('noindex') && !s.includes('jinn-events.js'));
  check(`no audio or video elements (${key})`, !/<(audio|video)\b/.test(s));
  JSON.parse(s.match(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/)[1]);
}
check('the list of 18 is published as structured data on the Directory only', html.ben.includes('"itemListElement"') && !html.aen.includes('"itemListElement"') && !html.cen.includes('"itemListElement"'));

// 7. Nothing that should stay private: no credentials, tokens, private repository names or local paths in the candidate.
const secret = /(ghp_[A-Za-z0-9]{20,}|github_pat_|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|xox[baprs]-|password\s*[:=]|api[_-]?key\s*[:=]\s*['"][^'"]+|C:\\Users\\|\/Users\/[a-z]|\/home\/[a-z])/i;
const hits = [];
const walk = d => { for (const e of fs.readdirSync(d, { withFileTypes: true })) { const f = path.join(d, e.name); if (e.isDirectory()) walk(f); else if (/\.(html|css|js|mjs|json|md|patch|yml)$/.test(e.name) && e.name !== 'verify.mjs') { const m = fs.readFileSync(f, 'utf8').match(secret); if (m) hits.push(`${path.relative(here, f)}: ${m[0].slice(0, 24)}`); } } };
walk(here);
check('no credentials, tokens or local paths in the candidate', hits.length === 0, hits.slice(0, 5).join(' | '));

// 8. The existing site is untouched: this directory is the only place the candidate writes.
check('candidate lives outside docs/', !dist.startsWith(path.join(repo, 'docs')));

fs.mkdirSync(path.join(here, 'review'), { recursive: true });
fs.writeFileSync(path.join(here, 'review/verify.json'), JSON.stringify({ checkedAt: new Date().toISOString(), passed: results.filter(r => r.ok).length, failed: fail.length, results }, null, 1));
console.log(`${results.filter(r => r.ok).length} passed, ${fail.length} failed`); fail.forEach(f => console.log('FAIL ' + f));
process.exit(fail.length ? 1 : 0);
