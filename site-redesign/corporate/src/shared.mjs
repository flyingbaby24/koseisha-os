// Shared content model and HTML partials for the Phase 2.0 coexisting pages:
// A Entrance (/), B Directory (/projects/), C Project Map (/project-map/).
// This file is the single source for names, statuses, descriptions, links and relationships on all three.
// Every business fact comes from the public register (site-redesign/activity/catalog.json),
// docs/assets/music-stats.json or the page the register already renders. Nothing is written by hand here
// except interface labels.
import fs from 'node:fs';
import { publicCatalog, render } from '../../activity/render.mjs';

const root = new URL('../../../', import.meta.url);
const json = p => JSON.parse(fs.readFileSync(new URL(p, root)));

export const esc = v => String(v).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');

// Copy that the current top page already publishes (docs/index.html, docs/index-ja.html).
const copy = {
  kicker: { en: 'Jinn Project LLC', ja: '合同会社Jinn Project' },
  h1: { en: 'Making hidden <em>structure</em> visible.', ja: '見えない<em>構造</em>を、見えるかたちに。' },
  lede: {
    en: 'Independent research and creation across cognition, play, culture, rights, technology and the body.',
    ja: '認知の研究から、ゲーム、音楽と映像、権利の仕組み、身体に触れる製品まで。合同会社Jinn Projectの活動を紹介します。',
  },
  about: {
    en: 'Thought, Body, Material and System are the four lenses through which we study how ideas take form.',
    ja: '理念を支えるのは、思考・身体・素材・システムという四つの視点です。作品や研究のなかで、それぞれがどのように形になるかを探っています。',
  },
  h2: {
    map: { en: 'How the work <em>connects.</em>', ja: '活動の<em>つながり。</em>' },
    projects: { en: 'Fields of <em>activity.</em>', ja: '活動の<em>領域。</em>' },
    culture: { en: 'Sound and <em>moving image.</em>', ja: '音と、<em>映像。</em>' },
    about: { en: 'Jinn Project <em>LLC.</em>', ja: '合同会社 <em>Jinn Project</em>' },
    journal: { en: 'Project <em>notes.</em>', ja: '活動の<em>記録。</em>' },
    contact: { en: 'Get in <em>touch.</em>', ja: 'ご相談・<em>お問い合わせ。</em>' },
  },
  mapLead: {
    en: 'Select a project to see its status and the documented relationships behind each connecting line.',
    ja: null, // filled from the rendered Japanese page
  },
  lenses: [
    { en: ['Thought', 'Meaning, cognition and philosophy.'], ja: ['思考', '意味・認知・哲学。'] },
    { en: ['Body', 'Rhythm, movement and perception.'], ja: ['身体', 'リズム・動き・知覚。'] },
    { en: ['Material', 'Land, objects and physical design.'], ja: ['素材', '大地・物質・製品設計。'] },
    { en: ['System', 'Software, rules and social infrastructure.'], ja: ['システム', 'ソフトウェア・ルール・社会基盤。'] },
  ],
};

// Interface labels (new, not business facts).
export const ui = {
  skip: { en: 'Skip to content', ja: '本文へ移動' },
  projects: { en: 'Projects', ja: '活動一覧' },
  relations: { en: 'Connections', ja: 'つながり' },
  company: { en: 'Company', ja: '法人概要' },
  journal: { en: 'Journal', ja: '開発ログ' },
  contact: { en: 'Contact', ja: 'お問い合わせ' },
  direct: { en: 'Direct access', ja: '直接アクセス' },
  motionOn: { en: 'Motion on', ja: '動きあり' },
  motionOff: { en: 'Motion off', ja: '動きなし' },
  motionLabel: { en: 'Animation', ja: 'アニメーション' },
  index: { en: 'Index', ja: '索引' },
  allProjects: { en: 'All projects', ja: 'すべてのプロジェクト' },
  connected: { en: 'Connected projects', ja: 'つながるプロジェクト' },
  evidence: { en: 'Source', ja: '根拠' },
  noUrl: { en: 'No public page yet', ja: '公開ページはまだありません' },
  all: { en: 'All fields', ja: '全領域' },
  field: { en: 'Field', ja: '領域' },
  status: { en: 'Status', ja: '状態' },
  recordings: { en: 'Recordings', ja: '録音' },
  withLyrics: { en: 'With lyrics', ja: '歌詞収録' },
  genres: { en: 'Genres', ja: '基本ジャンル' },
  subgenres: { en: 'Subgenres', ja: 'サブジャンル' },
  checked: { en: 'Catalog checked', ja: '目録確認日' },
  works: { en: 'Selected music videos', ja: '収蔵作品から' },
  guides: { en: 'Find your question', ja: '知りたいことから探す' },
  top: { en: 'Back to top', ja: 'ページの先頭へ' },
  legal: { en: 'Commercial disclosure', ja: '特定商取引法に基づく表記' },
  tips: { en: 'Support / Tips', ja: '任意の支援（Tips）' },
  candidate: { en: 'Phase 2.0 candidate — not published', ja: 'Phase 2.0 候補版 — 未公開' },
  pages: { a: { en: 'Entrance', ja: 'エントランス' }, b: { en: 'Directory', ja: '目録' }, c: { en: 'Project Map', ja: 'プロジェクトマップ' } },
  siteNav: { en: 'Site', ja: 'サイト内' },
  inDirectory: { en: 'Full record in the Directory', ja: '目録で詳しく見る' },
  onMap: { en: 'See on the Project Map', ja: 'マップで見る' },
  openDirectory: { en: 'Open the Directory', ja: '目録を開く' },
  openMap: { en: 'Open the Project Map', ja: 'プロジェクトマップを開く' },
};

// Where each page lives, relative to the site root.
export const PAGES = { a: { dir: '', root: '' }, b: { dir: 'projects/', root: '../' }, c: { dir: 'project-map/', root: '../' } };
const pageMeta = {
  b: { title: { en: 'Directory — Jinn Project', ja: '活動目録 | Jinn Project' }, h1: { en: 'Directory of <em>activity.</em>', ja: '活動の<em>目録。</em>' } },
  c: { title: { en: 'Project Map — Jinn Project', ja: 'プロジェクトマップ | Jinn Project' }, h1: { en: 'Project <em>Map.</em>', ja: 'プロジェクト<em>マップ。</em>' } },
};

export function model({ preview = false, catalog = json('site-redesign/activity/catalog.json') } = {}) {
  const genres = json('site-redesign/corporate/data/genres.json');
  const approved = json('site-redesign/entrance-2/data/relations-approved.json').relations;
  const projects = publicCatalog(catalog);
  const byId = Object.fromEntries(projects.map(p => [p.id, p]));
  const ext = u => (/^https:/.test(u) ? ' target="_blank" rel="noopener noreferrer" referrerpolicy="strict-origin"' : '');

  // Undirected, documented relationships. Each keeps the reason and evidence recorded in the register.
  const edges = [];
  for (const p of projects) for (const r of p.related) {
    if (!byId[r.id]) continue;
    if (!edges.some(e => (e.a === p.id && e.b === r.id) || (e.a === r.id && e.b === p.id))) edges.push({ a: p.id, b: r.id, reason: r.reason, evidence: r.evidence });
  }
  for (const r of approved) if (byId[r.a] && byId[r.b] && !edges.some(e => (e.a === r.a && e.b === r.b) || (e.a === r.b && e.b === r.a))) edges.push({ ...r, approved: true });
  const journal = projects.filter(p => p.update && p.updatedAt).sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));

  const view = (lang, pageId) => {
    const root = PAGES[pageId].root, docBase = root + (preview ? '../../../docs/' : '');
    const href = value => {
      const u = lang==='ja' ? value.replace(/^(research\/(?:publications|embedding|source-of-thought|thoughtmap)\/)(?=#|$)|^(sott\/)(?=#|$)/, s=>s+'index-ja.html') : value;
      return (/^(https?:|mailto:|#)/.test(u) || u.startsWith('../') ? u : docBase + u.replace(/^\//, ''));
    };
    const own = f => root + 'assets/entrance/' + f;
    // Address of one of the three pages from the current one. English uses the directory URL in production.
    const pageUrl = (target, hash = '', l = lang) => { const u = root + PAGES[target].dir + (l === 'ja' ? 'index-ja.html' : preview ? 'index.html' : ''); return (u || './') + hash; };
    const t = o => (o == null ? '' : typeof o === 'string' ? o : o[lang]);
    const page = render(catalog, lang); // the page the register renders today: reuse its metadata verbatim
    const pick = re => (page.match(re) || [])[1] || '';
    const destinations = catalog.destinations.map(d => {
      if (d.project) return { label: t(byId[d.project].name), url: t(byId[d.project].url) };
      if (d.area) return { label: t(d.label), url: pageId === 'b' ? '#area-' + d.area : pageUrl('b', '#area-' + d.area), internal: true };
      return { label: t(d.label), url: t(d.url) };
    });
    // Keep the same ten actions on all three pages. URLs belong to the public register.
    const cases = byId.rights.links.find(l => l.url.en === byId.rights.url.en + 'use-cases/');
    const i = catalog.destinations.findIndex(d => d.project === 'rights');
    if (i < 0 || !cases || cases.url.ja !== byId.rights.url.ja + 'use-cases/') throw Error('Rights use cases');
    destinations.splice(i+1,0,{label:t({en:'Rights use cases',ja:'Rights事例一覧'}),url:t(cases.url)});
    destinations.push({ label: t(byId.map.name), url: t(byId.map.url) },
      {label:t({en:'Embedding guide',ja:'Embeddingガイド'}),url:t(byId.embedding.url)});
    if (destinations.length !== 10 || new Set(destinations.map(d=>d.url)).size !== 10) throw Error('Direct access');
    return {
      lang, t, href, ext, own, pageUrl, pageId, root, docBase, preview, projects, byId, edges, journal, genres, destinations,
      areas: catalog.areas, statuses: catalog.statuses, copy,
      siteTitle: pick(/<title>([^<]*)<\/title>/),
      siteDescription: pick(/<meta name="description" content="([^"]*)"/),
      whitePaper: (() => { const m = page.match(/<a[^>]*href="(research\/publications\/[^"]*#jinn-rights-white-paper)"[^>]*>([^<]*)<\/a>/); return m ? { url: m[1], label: m[2] } : null; })(),
      projectsLead: pick(/id="projects"[\s\S]*?<p[^>]*>([^<]*[0-9]+[^<]*)<\/p>/),
      mapLead: pick(/id="project-map"[\s\S]*?<p[^>]*>([^<]*)<\/p>/),
      jsonLd: pick(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/),
      self: lang === 'ja' ? 'index-ja.html' : 'index.html',
      other: lang === 'ja' ? 'index.html' : 'index-ja.html',
      neighbours: id => edges.filter(e => e.a === id || e.b === id).map(e => ({ id: e.a === id ? e.b : e.a, reason: e.reason, evidence: e.evidence })),
    };
  };
  const wrap = (lang, pageId) => { const v = view(lang, pageId); v.title = pageId === 'a' ? v.siteTitle : v.t(pageMeta[pageId].title); v.description = pageId === 'a' ? v.siteDescription : pageId === 'b' ? v.projectsLead : v.mapLead; v.h1 = pageId === 'a' ? v.t(copy.h1) : v.t(pageMeta[pageId].h1); v.jsonLd = structured(v); return v; };
  return { view: wrap };
}

// Structured data without duplication: organisation and site on the Entrance, the list of 18 on the Directory only,
// a plain page record on the Project Map. Built from the data the register already publishes.
function structured(v) {
  const site = 'https://www.jinn-project.com/', graph = JSON.parse(v.jsonLd)['@graph'];
  const org = graph.find(n => n['@type'] === 'Organization'), web = graph.find(n => n['@type'] === 'WebSite'), col = graph.find(n => n.mainEntity);
  const url = site + PAGES[v.pageId].dir + (v.lang === 'ja' ? 'index-ja.html' : '');
  const pageNode = { '@id': url + '#webpage', url, name: v.title, description: v.description, inLanguage: v.lang, isPartOf: { '@id': web['@id'] } };
  const out = v.pageId === 'a' ? [org, web, { '@type': 'WebPage', ...pageNode, about: { '@id': org['@id'] } }]
    : v.pageId === 'b' ? [{ '@type': 'CollectionPage', ...pageNode, mainEntity: col.mainEntity }]
    : [{ '@type': 'WebPage', ...pageNode, mainEntity: { '@id': site + PAGES.b.dir + (v.lang === 'ja' ? 'index-ja.html' : '') + '#webpage' } }];
  return JSON.stringify({ '@context': 'https://schema.org', '@graph': out }).replaceAll('<', '\\u003c');
}

const link = (v, url, label, cls = '', internal = false) => `<a${cls ? ` class="${cls}"` : ''} href="${esc(internal ? url : v.href(url))}"${v.ext(url)}>${label}</a>`;
export { link };

export function head(v, { cand, themeColor, preload = [] }) {
  const site = 'https://www.jinn-project.com/', base = v.docBase, dir = PAGES[v.pageId].dir;
  const canon = l => site + dir + (l === 'ja' ? 'index-ja.html' : '');
  const seo = v.preview
    ? `<meta name="robots" content="noindex,nofollow">`
    : `<link rel="canonical" href="${canon(v.lang)}"><link rel="alternate" hreflang="en" href="${canon('en')}"><link rel="alternate" hreflang="ja" href="${canon('ja')}"><link rel="alternate" hreflang="x-default" href="${canon('en')}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Jinn Project"><meta property="og:title" content="${v.title}"><meta property="og:description" content="${v.description}"><meta property="og:url" content="${canon(v.lang)}"><meta property="og:image" content="${site}assets/img/og-jinn-project.jpg"><meta name="twitter:card" content="summary_large_image">
<meta name="jinn-path" content="/${dir}${v.lang === 'ja' ? 'index-ja.html' : ''}"><script defer src="${base}assets/jinn-events.js"></script>`;
  return `<!doctype html>
<html lang="${v.lang}" data-motion="on">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${v.title}</title><meta name="description" content="${v.description}">
${seo}
<meta name="theme-color" content="${themeColor}">
<link rel="icon" href="${base}favicon.ico" sizes="any"><link rel="apple-touch-icon" href="${base}assets/img/apple-touch-icon.png">
${preload.map(f => `<link rel="preload" href="${base}assets/fonts/${f}" as="font" type="font/woff2" crossorigin>`).join('')}
<style>${fontFaces(base)}</style>
<link rel="stylesheet" href="${v.own(cand + '.css')}">
<script>(function(){var m;try{m=localStorage.getItem('jinn-motion')}catch(e){}if(!/^(on|off)$/.test(m))m=matchMedia('(prefers-reduced-motion: reduce)').matches?'off':'on';document.documentElement.dataset.motion=m})()</script>
<script type="application/ld+json">${v.jsonLd}</script>
</head>`;
}

// The same header on all three pages: brand, the three pages, language, motion. No page is "first".
export const siteHeader = v => `<header class="site-header"><div class="wrap header-row"><a class="brand" href="${v.pageId === 'a' ? '#top' : v.pageUrl('a')}"><img src="${v.docBase}assets/img/jinn-mark-96.webp" width="36" height="36" alt=""><span>Jinn Project</span></a><nav id="site-nav" class="page-nav" aria-label="${v.t(ui.siteNav)}">${['a', 'b', 'c'].map(p => `<a href="${p === v.pageId ? '#top' : v.pageUrl(p)}"${p === v.pageId ? ' aria-current="page"' : ''}>${v.t(ui.pages[p])}</a>`).join('')}</nav><div class="header-tools">${langSwitch(v)}${motionToggle(v)}</div></div></header>`;

const range = 'U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD';
const fontFaces = base => [
  ['Instrument Serif', 'instrument-serif-latin.woff2', '400', 'normal'],
  ['Instrument Serif', 'instrument-serif-latin-italic.woff2', '400', 'italic'],
  ['Inter var', 'inter-var-latin.woff2', '100 900', 'normal'],
  ['Plex Mono', 'ibm-plex-mono-latin-500.woff2', '500', 'normal'],
].map(([f, file, w, s]) => `@font-face{font-family:"${f}";src:url(${base}assets/fonts/${file}) format("woff2");font-weight:${w};font-style:${s};font-display:swap;unicode-range:${range}}`).join('');

export const motionToggle = v => `<button class="motion-toggle" type="button" data-motion-toggle aria-pressed="true" data-on="${v.t(ui.motionOn)}" data-off="${v.t(ui.motionOff)}" aria-label="${v.t(ui.motionLabel)}"><span aria-hidden="true" class="motion-dot"></span><span data-motion-text>${v.t(ui.motionOn)}</span></button>`;

export const langSwitch = v => `<nav class="lang-switch" aria-label="${v.lang === 'ja' ? '言語' : 'Language'}"><a href="${v.pageUrl(v.pageId, '', 'en')}" lang="en" hreflang="en" data-keep-hash${v.lang === 'en' ? ' aria-current="page"' : ''}>EN</a><span aria-hidden="true">/</span><a href="${v.pageUrl(v.pageId, '', 'ja')}" lang="ja" hreflang="ja" data-keep-hash${v.lang === 'ja' ? ' aria-current="page"' : ''}>日本語</a></nav>`;

export const status = (v, p) => `<span class="status status-${p.status}">${esc(v.t(v.statuses[p.status]))}</span>`;

export const action = (v, p, cls = 'action') => (p.url ? link(v, v.t(p.url), `${esc(v.t(p.action))}<span aria-hidden="true"> →</span>`, cls) : `<span class="${cls} is-none">${v.t(ui.noUrl)}</span>`);

export const extraLinks = (v, p) => p.links.map(l => link(v, v.t(l.url), esc(v.t(l.label)), 'sub')).join('');

export const directAccess = v => `<nav class="direct" aria-label="${v.t(ui.direct)}"><span class="direct-label">${v.t(ui.direct)}</span><ul>${v.destinations.map(d => `<li>${link(v, d.url, esc(d.label), '', d.internal)}</li>`).join('')}</ul></nav>`;

export const journal = v => `<ol class="journal">${v.journal.map(p => `<li><time datetime="${p.updatedAt}">${p.updatedAt.replaceAll('-', '.')}</time>${link(v, p.id==='zero-flat' ? v.t(p.update.url || p.url).replace('utm_content=card-buy','utm_content=journal') : v.t(p.update.url || p.url), esc(v.t(p.update.label)))}<span class="journal-project">${esc(v.t(p.name))}</span></li>`).join('')}</ol>`;

export const lenses = v => `<ul class="lenses">${v.copy.lenses.map(l => `<li><strong>${l[v.lang][0]}</strong><span>${l[v.lang][1]}</span></li>`).join('')}</ul>`;

export const contact = v => `<a class="email" href="mailto:contact@jinn-project.com">contact@jinn-project.com</a>
<ul class="contact-links">${[
  ['https://linktr.ee/Jinn_project', { en: 'Social accounts & links', ja: '公式リンク集' }],
  [v.lang === 'ja' ? 'support/index-ja.html' : 'support/', { en: 'Support the work', ja: '活動を支援する' }],
  ['https://github.com/flyingbaby24/koseisha-os', 'GitHub'],
  ['https://note.com/flying_baby', { en: 'Essays on note', ja: 'noteの論考' }],
  ['https://suno.com/@flyingbaby', { en: 'Music on Suno', ja: 'Sunoの楽曲' }],
  ['https://www.patreon.com/cw/JinnProject', 'Patreon'],
].map(([u, l]) => `<li>${link(v, u, v.t(l))}</li>`).join('')}</ul>`;

export const footer = v => `<footer class="site-footer"><div class="wrap footer-row"><a class="brand" href="${v.pageId === 'a' ? '#top' : v.pageUrl('a')}"><img src="${v.docBase}assets/img/jinn-mark-96.webp" width="36" height="36" alt=""><span>Jinn Project</span></a><nav aria-label="${v.lang === 'ja' ? 'フッター' : 'Footer'}"><ul class="footer-pages">${['a', 'b', 'c'].map(p => `<li><a href="${p === v.pageId ? '#top' : v.pageUrl(p)}"${p === v.pageId ? ' aria-current="page"' : ''}>${v.t(ui.pages[p])}</a></li>`).join('')}<li><a href="${v.pageId === 'a' ? '#about' : v.pageUrl('a', '#about')}">${v.t(ui.company)}</a></li><li><a href="${v.pageId === 'a' ? '#contact' : v.pageUrl('a', '#contact')}">${v.t(ui.contact)}</a></li></ul><ul>${v.destinations.map(d => `<li>${link(v, d.url, esc(d.label), '', d.internal)}</li>`).join('')}<li>${link(v, v.lang === 'ja' ? 'legal/' : 'legal/index-en.html', v.t(ui.legal))}</li><li>${link(v, v.lang === 'ja' ? 'support/index-ja.html' : 'support/', v.t(ui.tips))}</li></ul></nav></div><div class="wrap footer-line"><span>© 2026 Jinn Project LLC</span><a href="#top">${v.t(ui.top)}</a></div></footer>`;

export const musicStats = v => `<dl class="stats" data-catalog="${esc(v.byId['music-archive'].sources.catalog)}">${['tracks','lyrics','genres','subgenres','checked'].map((key,i)=>`<div><dt>${v.t(ui[['recordings','withLyrics','genres','subgenres','checked'][i]])}</dt><dd data-metric="${key}">—</dd></div>`).join('')}</dl>`;

export const worksStrip = v => { const base = v.docBase; const a = v.byId.archive; return `<ul class="works">${a.works.map(w => `<li><a href="${esc(v.t(a.url))}#${w.id}"${v.ext(v.t(a.url))}><img src="${base}${w.image}" alt="" loading="lazy" width="120" height="213"><span>${esc(w.name)}</span><small>${w.duration}</small></a></li>`).join('')}</ul>`; };

export const guides = v => { const r = v.byId.rights; const baseUrl = v.t(r.links.find(l => /use-cases\/$/.test(l.url.en)).url); return `<ol class="guides">${r.guides.map(g => `<li><a href="${baseUrl}${esc(g.slug)}/"${v.ext(baseUrl)}><span class="guide-id">${g.id}</span>${esc(v.t(g.title))}</a></li>`).join('')}</ol>`; };

export const candidateBanner = (v, name) => `<p class="candidate-banner" role="note">${v.t(ui.candidate)} · ${name}</p>`;

// Small script shared by all three: the motion switch. Stored per browser; falls back silently.
export const motionScript = `(function(){var d=document.documentElement,b=document.querySelector('[data-motion-toggle]');function paint(){var on=d.dataset.motion!=='off';if(b){b.setAttribute('aria-pressed',on);b.querySelector('[data-motion-text]').textContent=on?b.dataset.on:b.dataset.off}}paint();
var preference=matchMedia('(prefers-reduced-motion: reduce)'),manual=false;
function sync(ev){if(ev.type==='storage'&&ev.key!=='jinn-motion')return;
var saved;try{saved=localStorage.getItem('jinn-motion')}catch(e){}
if(manual&&ev.type!=='storage')return;
d.dataset.motion=/^(on|off)$/.test(saved)?saved:preference.matches?'off':'on';paint();document.dispatchEvent(new CustomEvent('jinn-motion'))}
if(preference.addEventListener)preference.addEventListener('change',sync);else preference.addListener(sync);
addEventListener('storage',function(e){manual=false;sync(e)});
if(b)b.addEventListener('click',function(){manual=true;var on=d.dataset.motion!=='off';d.dataset.motion=on?'off':'on';try{localStorage.setItem('jinn-motion',d.dataset.motion)}catch(e){}paint();document.dispatchEvent(new CustomEvent('jinn-motion'))});document.querySelectorAll('[data-keep-hash]').forEach(function(a){a.addEventListener('click',function(){a.href=a.href.split('#')[0]+location.hash})})})();`;
