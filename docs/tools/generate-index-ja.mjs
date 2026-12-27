import { writeEmbeddingWorker } from "./embedding-worker.mjs";
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { assertEntranceIntact, entranceFiles, auditDocs } from './entrance-guard.mjs';
import { renderPublications } from '../../site-redesign/activity/publications.mjs';
import { routes, sitePage } from './page-shell.mjs';

const docs = fileURLToPath(new URL('../', import.meta.url));
// The top page (Entrance) and its companion pages (Directory, Project Map) are owned by
// site-redesign/corporate and protected by docs/entrance.manifest.json. This script does not
// write them any more: it stops before touching anything if one of them has been changed.
const lock = path.join(docs,'../.entrance-generation.lock');
// Never steal locks. An interrupted workspace must be inspected before reuse.
const token = fs.openSync(lock,'wx');
try {
  fs.writeFileSync(token,JSON.stringify({pid:process.pid,started:new Date().toISOString()}));
  generate();
} finally {
  fs.closeSync(token);
  fs.unlinkSync(lock);
}
function generate() {
  auditDocs();
  assertEntranceIntact(docs);
  const protectedFiles = entranceFiles(docs);

  const research = JSON.parse(fs.readFileSync(new URL('../../site-redesign/activity/publications.json',import.meta.url)));
  const researchDir = path.join(docs,'research/publications');
  fs.mkdirSync(researchDir,{recursive:true});
  for (const [file, lang] of [['index.html','en'],['index-ja.html','ja']]) {
    fs.writeFileSync(path.join(researchDir,file),renderPublications(research,lang));
  }

  const entries = [];
  const pages = fs.readdirSync(docs,{recursive:true}).filter(f => f.endsWith('.html'))
    .map(f => f.split(path.sep).join('/')).sort();
  for (const file of pages) {
    const target = path.join(docs,file);
    const original = fs.readFileSync(target,'utf8');
    // Protected entrance pages carry their own navigation and metadata; the shared shell is not applied to them.
    const html = file.includes('/') && !protectedFiles.has(file) ? sitePage(file,original) : original;
    if (html !== original) fs.writeFileSync(target,html);
    // The formatted view shares its original article's canonical URL and alternates.
    if (/^archive\/articles\/(?:n[0-9a-f]+|j[0-9a-f]{32})\/formatted\/index\.html$/.test(file)) continue;
    if (file.includes('post-template') || /name="robots"[^>]*noindex/.test(html)) continue;
    const {url, alternates} = routes(file,html);
    if (!url.startsWith('https://www.jinn-project.com/')) continue; // canonical points off-site (e.g. an archive article whose primary copy is on note)
    const escape = s => s.replaceAll('&','&amp;');
    const links = alternates.map(a => `<xhtml:link rel="alternate" hreflang="${a.lang}" href="${escape(a.url)}"/>`);
    entries.push(`<url><loc>${escape(url)}</loc>${links.join('')}</url>`);
  }
  fs.writeFileSync(path.join(docs,'sitemap.xml'),`<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">
${entries.join('\n')}
</urlset>\n`);
  writeEmbeddingWorker(docs);
  assertEntranceIntact();
}
