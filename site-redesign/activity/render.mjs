import records from './publications.json' with { type: 'json' };
import { paperCard, paperLink, paperSchema } from './publications.mjs';

const base = 'https://www.jinn-project.com/';
const github = 'https://github.com/flyingbaby24/koseisha-os';
const escape = value => String(value).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
const external = url => url.startsWith('https://') ? ' target="_blank" rel="noopener noreferrer"' : '';
const datePattern = /^\d{4}-\d{2}-\d{2}$/;

export function publicCatalog(catalog) {
  const projects = catalog.projects.filter(p => p.listed === true);
  const ids = new Set();
  const known = new Set(catalog.projects.map(p => p.id));
  for (const p of projects) {
    if (!/^[a-z0-9-]+$/.test(p.id) || ids.has(p.id)) throw Error(`Invalid or duplicate project ID ${p.id}`);
    ids.add(p.id);
    if (!catalog.areas.some(a => a.id === p.area) || !catalog.statuses[p.status]) throw Error(`Unknown classification on ${p.id}`);
    for (const lang of ['en','ja']) {
      if (!p.name[lang] || !p.description[lang] || (p.url && !p.url[lang])) throw Error(`Missing ${lang} fields on ${p.id}`);
    }
    for (const d of [p.publishedAt, p.updatedAt, p.checkedAt]) {
      if (d !== null && (!datePattern.test(d) || !Number.isFinite(Date.parse(d)))) throw Error(`Invalid date on ${p.id}`);
    }
    for (const edge of p.related) {
      if (!known.has(edge.id) || edge.id === p.id || !edge.evidence || !edge.reason.en || !edge.reason.ja) throw Error(`Invalid relationship on ${p.id}`);
    }
    const urls = [...Object.values(p.url || {}), ...Object.values(p.sources), ...p.links.flatMap(link => Object.values(link.url)), ...p.related.map(r => r.evidence)];
    for (const url of urls) {
      if (!url || url.startsWith('//') || new URL(url, base).protocol !== 'https:') throw Error(`Invalid public URL on ${p.id}`);
    }
  }
  return projects;
}

export function render(catalog, lang) {
  const projects = publicCatalog(catalog);
  const papers = records.filter(r => r.kind === 'whitepaper' && projects.some(p => p.id === r.project));
  const forProject = p => papers.filter(r => r.project === p.id);
  const t = (en, ja) => lang === 'ja' ? ja : en;
  const tx = obj => escape(obj[lang]);
  const get = id => projects.find(p => p.id === id);
  const areas = catalog.areas.filter(a => projects.some(p => p.area === a.id));
  const areaName = id => tx(areas.find(a => a.id === id).name);
  const link = (url, label, cls='') => {
    const guide = /^https:\/\/rights\.jinn-project\.com\/(en\/)?use-cases\//.test(url);
    const attrs = guide ? ' referrerpolicy="strict-origin"' : external(url);
    return `<a${cls ? ` class="${cls}"` : ''} href="${escape(url)}"${attrs}>${label}</a>`;
  };
  const action = (p, cls='text-link') => p.url ? link(p.url[lang], tx(p.action), cls) : '';
  const list = items => items.join('\n');
  // update.source documents the change. Visitors follow the published work.
  function journalUrl(p) {
    const href = (p.update.url ?? p.url)?.[lang];
    if (!href || href.startsWith('//')) throw Error(`Missing public ${lang} journal URL for ${p.id}`);
    const target = new URL(href, base);
    if (target.protocol !== 'https:' || /(^|\.)github\.com$/i.test(target.hostname)) {
      throw Error(`Expected a public work for ${p.id} (${lang})`);
    }
    if (p.id === 'zero-flat') {
      target.searchParams.set('utm_content', 'journal');
      return target.href;
    }
    return href;
  }
  const journal = list(projects.filter(p => p.updatedAt && p.update)
    .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
    .map(p => `<li><time datetime="${p.updatedAt}">${p.updatedAt.replaceAll('-','.')}</time>${link(journalUrl(p),tx(p.update.label))}<span>${tx(p.name)}</span></li>`));
  const status = p => `<span class="state state-${p.status}"${p.status === 'store' ? ' data-sale-state' : ''}>${tx(catalog.statuses[p.status])}</span>`;
  const tagged = (label) => `<p class="kicker"><i aria-hidden="true"></i>${label}</p>`;
  const art = (p, lazy=true) => p.thumbnail ? `<img src="${escape(p.thumbnail)}" width="${p.id === 'music-archive' ? 480 : 640}" height="${p.id === 'music-archive' ? 480 : 360}" ${lazy ? 'loading="lazy"' : 'fetchpriority="high"'} decoding="async" alt="">` : `<span class="ink-symbol symbol-${p.id}" aria-hidden="true">${({atlas:'三十六計',map:'Ψ',publications:'Aa',koseisha:'K',sole:'◒'})[p.id] || '·'}</span>`;
  const edges = projects.flatMap(p => p.related.filter(r => get(r.id)).map(r => ({...r,from:p.id})));
  const neighbors = p => edges.filter(r => r.from === p.id || r.id === p.id).map(r => ({...r,other:get(r.from === p.id ? r.id : r.from)}));
  const plates = catalog.plates.map(get).filter(p => p && p.thumbnail);
  const rights = get('rights');
  const useCases = rights?.guides?.length ? rights.url[lang]+'use-cases/' : null;
  const indexLink = useCases && rights.links.find(item => item.url[lang] === useCases);
  if (useCases && !indexLink) throw Error('Missing Rights use case index for '+lang);
  const filmsLink = useCases && rights.links.find(item => item.url[lang] === useCases+'#films');
  const useCasesLabel = t('Jinn Rights use cases','Jinn Rights ユースケース一覧');
  const actions = catalog.destinations.flatMap(d => {
    const p = get(d.project);
    if (p === rights && useCases) return [
      {label:t('Jinn Rights overview','Jinn Rights 事業紹介'),url:p.url[lang],id:p.id},
      {label:useCasesLabel,url:useCases,id:'rights-use-cases'}
    ];
    if (d.project) return p?.url ? [{label:tx(p.name),url:p.url[lang],id:p.id}] : [];
    if (d.area && !areas.some(a => a.id === d.area)) return [];
    return [{label:tx(d.label),url:d.area ? `#${d.publicOnly ? 'public-apps' : 'area-'+d.area}` : d.url[lang],id:d.area || 'store'}];
  });
  const title = t('Jinn Project LLC — Research, culture, games and products','合同会社Jinn Project — 研究・文化・ゲーム・製品');
  const description = t('Explore Jinn Project LLC’s research, games, music and moving-image archives, rights infrastructure, public apps and physical products through one bilingual project directory.','合同会社Jinn Projectの公式サイト。研究・論文、ゲーム、音楽・映像アーカイブ、著作権・利用許諾基盤、公開アプリ、身体と素材のプロダクトを、公開状況とプロジェクト間のつながりから探索できます。');
  const url = base + t('', 'index-ja.html');
  const organization = {'@id':base+'#organization'};
  const ld = {'@context':'https://schema.org','@graph':[
    {'@type':'Organization',...organization,name:'Jinn Project LLC',alternateName:'合同会社Jinn Project',url:base,logo:base+'assets/img/icon-512.png',sameAs:['https://linktr.ee/Jinn_project']},
    {'@type':'WebSite','@id':base+'#website',url:base,name:'Jinn Project',publisher:organization,inLanguage:['en','ja']},
    {'@type':'CollectionPage','@id':url+'#webpage',url,name:title,description,inLanguage:lang,isPartOf:{'@id':base+'#website'},mainEntity:{'@type':'ItemList',numberOfItems:projects.length,itemListElement:projects.map((p,i)=>({'@type':'ListItem',position:i+1,item:{'@type':'CreativeWork','@id':url+'#p-'+p.id,name:p.name[lang],description:p.description[lang],url:p.url ? new URL(p.url[lang],base).href : url+'#p-'+p.id,creativeWorkStatus:catalog.statuses[p.status][lang],...(forProject(p).length ? {subjectOf:forProject(p).map(r=>paperSchema(r,lang))}:{}),...(p.thumbnail ? {thumbnailUrl:new URL(p.thumbnail,base).href}:{}),...(p.updatedAt ? {dateModified:p.updatedAt}:{})}}))}}
  ]};
  const head = `<meta name="jinn-path" content="${lang === 'ja' ? '/index-ja.html' : '/'}"><script defer src="assets/jinn-events.js"></script><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escape(title)}</title><meta name="description" content="${escape(description)}">
<meta name="theme-color" content="#0c1011"><meta name="color-scheme" content="dark">
<link rel="icon" href="favicon.ico"><link rel="apple-touch-icon" href="assets/img/apple-touch-icon.png">
<link rel="preload" href="assets/fonts/instrument-serif-latin.woff2" as="font" type="font/woff2" crossorigin>
${lang === 'en' ? '<link rel="preload" href="assets/fonts/inter-var-latin.woff2" as="font" type="font/woff2" crossorigin>' : ''}
<link rel="stylesheet" href="assets/site.css">
<link rel="canonical" href="${url}">
<link rel="alternate" hreflang="en" href="${base}">
<link rel="alternate" hreflang="ja" href="${base}index-ja.html">
<link rel="alternate" hreflang="x-default" href="${base}">
<meta property="og:type" content="website"><meta property="og:site_name" content="Jinn Project LLC">
<meta property="og:locale" content="${t('en_US','ja_JP')}"><meta property="og:locale:alternate" content="${t('ja_JP','en_US')}">
<meta property="og:title" content="${escape(title)}"><meta property="og:description" content="${escape(description)}"><meta property="og:url" content="${url}">
<meta property="og:image" content="${base}assets/img/og-jinn-project.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:image:alt" content="Jinn Project — Making hidden structure visible.">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="${escape(title)}"><meta name="twitter:description" content="${escape(description)}"><meta name="twitter:image" content="${base}assets/img/og-jinn-project.jpg">
<script type="application/ld+json">${JSON.stringify(ld).replaceAll('<','\\u003c')}</script>`;
  const brand = `<a class="brand" href="#top"><img src="assets/img/jinn-mark-96.webp" width="44" height="44" alt=""><span>Jinn Project</span></a>`;
  const navItems = [['projects',t('Projects','活動一覧')],['research',t('Research','研究')],['about',t('Company','法人概要')],['development',t('Journal','開発ログ')],['contact',t('Contact','お問い合わせ')]];
  const langSwitch = `<nav class="lang-switch" aria-label="${t('Language','言語')}"><a href="index.html" lang="en" hreflang="en"${t(' aria-current="page"','')}>EN</a><span>/</span><a href="index-ja.html" lang="ja" hreflang="ja"${t('',' aria-current="page"')}>日本語</a></nav>`;
  const nav = `<header class="site-header" data-header><div class="header-inner">${brand}<nav class="site-nav" id="site-nav" aria-label="${t('Main','メイン')}"><ul>${list(navItems.map(([id,label])=>`<li>${link('#'+id,label)}</li>`))}${useCases ? `<li>${link(useCases,useCasesLabel,'use-cases-link')}</li>` : ''}<li>${link(get('map').url[lang],'ThoughtMap')}</li></ul></nav><div class="header-tools">${langSwitch}<button type="button" hidden class="nav-toggle" aria-controls="site-nav" aria-expanded="false"><span aria-hidden="true">☰</span><span class="sr-only">${t('Menu','メニュー')}</span></button></div></div></header>`;
  const hero = `<section class="cover wrap" id="top" aria-labelledby="hero-title"><div class="cover-copy">
${tagged(t('Jinn Project LLC · Activity index','合同会社Jinn Project · 活動案内'))}
<h1 id="hero-title">${t('Making hidden<br><em>structure</em> visible.','見えない<em>構造</em>を、<br>見えるかたちに。')}</h1>
<p class="intro">${t('Independent research and creation across cognition, play, culture, rights, technology and the body.','認知の研究から、ゲーム、音楽と映像、権利の仕組み、身体に触れる製品まで。合同会社Jinn Projectの活動を紹介します。')}</p>
<div class="cover-actions">${link('#projects',t('Explore projects','プロジェクトを探す'),'primary-action')}${link('#project-map',t('Project connections','相関図を見る'),'secondary-action')}</div></div>
${plates.length ? `<div class="plates" aria-label="${t('Selected works','作品紹介')}">${list(plates.map((p,i)=>`<figure class="plate plate-${p.id}" data-plate${i?' hidden':''}><a class="plate-window" href="#p-${p.id}" aria-label="${tx(p.name)}">${art(p,i!==0)}</a><figcaption><div><span class="art-area">${areaName(p.area)}</span><strong>${tx(p.name)}</strong></div><span class="plate-counter">${String(i+1).padStart(2,'0')} / ${String(plates.length).padStart(2,'0')}</span></figcaption></figure>`))}<div class="plate-controls" hidden>${list(plates.map((p,i)=>`<button type="button" aria-label="${tx(p.name)}" aria-pressed="${i===0}" data-plate-select="${i}"></button>`))}</div></div>`:''}</section>`;
  const doors = `<nav class="doors wrap" aria-label="${t('Direct access','主要な活動への入口')}"><span>${t('Direct access','直接アクセス')}</span><ul>${list(actions.map(a=>`<li>${link(a.url,a.label)}</li>`))}</ul><span class="guide-doors">${link(get('map').url[lang],'ThoughtMap','text-link')}${get('embedding') ? link(get('embedding').url[lang],t('What is embedding?','Embeddingとは？'),'text-link') : ''}</span></nav>`;
  const filterNames = [[ 'all',t('All areas','全領域')],...areas.map(a=>[a.id,tx(a.name)])];
  const filters = `<div class="filters" hidden role="group" aria-label="${t('Filter by activity','活動領域で絞り込む')}">${list(filterNames.map(([id,name])=>`<button type="button" data-filter="${id}" aria-pressed="${id==='all'}">${name}</button>`))}</div>`;
  function discovery(p) {
    if (p.id !== 'rights' || !p.guides?.length) return '';
    const ids = new Set();
    const rows = p.guides.map(g => {
      if (!/^[a-z0-9-]+$/.test(g.slug) || ids.has(g.slug) || !g.title[lang]) throw Error('Invalid Rights guide');
      ids.add(g.slug);
      return link(useCases+g.slug+'/', `<small>${escape(g.id)}</small><span>${tx(g.title)}</span>`);
    });
    return `<div class="rights-guides"><details><summary>${t('Find your question', '作品と権利の悩みから探す')} <small>${rows.length} ${t('guides','テーマ')}</small></summary><nav aria-label="${t('Jinn Rights guides','Jinn Rightsの解説')}">${rows.join('')}</nav></details></div>`;
  }
  function card(p) {
    const primary = p.url ? `<a class="project-card project-${p.id}" href="${escape(p.url[lang])}" id="p-${p.id}"${external(p.url[lang])}>` : `<article class="project-card project-${p.id}" id="p-${p.id}">`;
    const legacy = p.id === 'sot' ? ' id="source-of-thought"' : '';
    const projectCard = `${primary}<span class="card-image">${art(p)}</span>
<span class="card-content">${status(p)}<strong class="card-name"${p.id==='rights'?' id="rights-title"':p.id==='sot'?' id="sot-title"':''}>${tx(p.name)}</strong><span class="card-copy">${tx(p.description)}</span>${p.url ? `<span class="card-action">${tx(p.action)}</span>`:''}</span>${p.url?'</a>':'</article>'}`;
    // Sibling links keep the overview and guide index independently tappable before the paper.
    const entry = p === rights && useCases
      ? `<div class="rights-entry">${projectCard}${link(useCases,tx(indexLink.label),'primary-action')}${filmsLink ? link(filmsLink.url[lang],tx(filmsLink.label),'secondary-action') : ''}</div>`
      : projectCard;
    return `<li class="work-item" data-kind="${p.area}"${legacy}>${entry}${forProject(p).map(r=>paperCard(r,lang)).join('')}${discovery(p)}</li>`;
  }
  const directory = `<section class="chapter wrap" id="projects">${tagged(t('Directory','プロジェクト一覧'))}<div class="chapter-head"><h2 id="work-title">${t('Fields of <em>activity.</em>','活動の<em>領域。</em>')}</h2><p>${t('Explore ','掲載する')}${projects.length}${t(' projects and research records across ','件のプロジェクトと研究記録を、')}${areas.length}${t(' fields.','つの活動領域から探せます。')}</p></div>
${filters}<p class="sr-only" role="status" id="filter-status" data-template="${t('Showing {n} of {total} projects','{total}件中{n}件を表示')}"></p>
${list(areas.map(area=>`<section class="area-group" data-area="${area.id}" id="area-${area.id}"><h3>${tx(area.name)} <span>${String(projects.filter(p=>p.area===area.id).length).padStart(2,'0')}</span></h3><ul class="work-grid">${list(projects.filter(p=>p.area===area.id).map(card))}</ul></section>`))}</section>`;
  function detail(p) {
    const adjacent = neighbors(p);
    return `<article data-panel="${p.id}" id="node-${p.id}" tabindex="-1"><span class="art-area">${areaName(p.area)}</span><h3>${tx(p.name)}</h3>${status(p)}<p>${tx(p.description)}</p><div class="resource-links">${action(p)}${forProject(p).map(r=>paperLink(r,lang)).join('')}${p.links.map(l=>link(l.url[lang],tx(l.label),'text-link')).join('')}</div>
${adjacent.length ? `<h4>${t('Connected projects','関連プロジェクト')}</h4><ul class="branches">${list(adjacent.map(r=>`<li data-pair="${r.from} ${r.id}">${link('#node-'+r.other.id,tx(r.other.name),'node-link')}<span>${tx(r.reason)}</span></li>`))}</ul>` : `<p class="empty-relation">${t('No documented project connections.','公開資料で確認した関連プロジェクトはありません。')}</p>`}</article>`;
  }
  const graph = `<section class="chapter wrap" id="project-map">${tagged(t('Project atlas','プロジェクト相関図'))}<div class="chapter-head"><h2>${t('How the work <em>connects.</em>','活動の<em>つながり。</em>')}</h2><p id="field-caption">${t('Select a project to see its status and the documented relationships behind each connecting line.','項目を選ぶと概要と公開状況が表示されます。線をたどると、公開資料で確認できる関係を読めます。')}</p></div>
<div class="atlas"><div class="node-index" id="node-index">${list(areas.map(a=>`<div><h3>${tx(a.name)}</h3><ul>${list(projects.filter(p=>p.area===a.id).map(p=>`<li><a class="node-link" data-node="${p.id}" href="#node-${p.id}">${tx(p.name)}</a></li>`))}</ul></div>`))}</div><div class="node-panels">${projects.map(detail).join('\n')}<a class="return-nodes" href="#node-index">${t('Choose another project','ほかの項目を選ぶ')}</a></div></div></section>`;
  const music = get('music-archive'), archive = get('archive');
  const culture = `<section class="chapter wrap" id="culture">${tagged(t('Art & culture','芸術・文化'))}<div class="chapter-head"><h2>${t('Sound and <em>moving image.</em>','音と、<em>映像。</em>')}</h2></div>
${music ? `<div class="culture-feature" id="music-archive"><figure>${art(music)}</figure><div><h3>${tx(music.name)}</h3><p>${tx(music.description)}</p>
<dl class="music-numbers" data-music-stats data-catalog="${escape(music.sources.catalog)}" data-lyrics="${escape(music.sources.lyrics)}" data-snapshot="assets/music-stats.json">${[['tracks',t('Recordings','収録録音')],['lyrics',t('With lyrics','歌詞収録曲')],['genres',t('Genres','基本ジャンル')],['subgenres',t('Subgenres','サブジャンル')]].map(([id,n])=>`<div><dt>${n}</dt><dd data-metric="${id}">—</dd></div>`).join('')}<div class="checked"><dt>${t('Catalog checked','集計日')}</dt><dd data-metric="checked">—</dd></div></dl>
${action(music,'primary-action')} ${link(music.sources.catalog,t('Public catalog data','集計元データ'),'text-link')}</div></div>`:''}
${archive ? `<div class="museum" id="infinite-archive"><div><h3 id="archive-title">${tx(archive.name)}</h3><p>${tx(archive.description)}</p>${action(archive)} · ${link(archive.links[0].url[lang],tx(archive.links[0].label),'text-link')}</div><a class="museum-shot" href="${escape(archive.url[lang])}">${art(archive)}<span class="sr-only">${tx(archive.name)}</span></a></div><h4 class="small-heading">${t('Selected music videos','収蔵ミュージックビデオより')}</h4><ul class="reel">${list(archive.works.map(w=>`<li><a href="${escape(archive.url[lang]+'#'+w.id)}"${external(archive.url[lang])}><img src="${escape(w.image)}" width="240" height="240" loading="lazy" alt=""><strong>${escape(w.name)}</strong><small>${escape(w.duration)}</small></a></li>`))}</ul>`:''}</section>`;
  function resource(p) {
    return `<article><h3>${tx(p.name)}</h3><p>${tx(p.description)}</p><div class="resource-links">${action(p)}${forProject(p).map(r=>paperLink(r,lang)).join('')}${p.links.map(l=>link(l.url[lang],tx(l.label),'text-link')).join('')}</div></article>`;
  }
  const research = `<section class="chapter wrap" id="research">${tagged(t('Research & production','研究開発・制作技術'))}<div class="chapter-head"><h2 id="research-title">${t('Inside the <em>work.</em>','研究と<em>制作の現場。</em>')}</h2></div><div class="resources"><div id="publications"><h3 class="group-label">${t('Papers & open research','論文・公開研究')}</h3>${projects.filter(p=>p.id==='publications'||p.id==='map'||p.id==='embedding'||p.id==='koseisha').map(resource).join('')}</div><div><div id="public-apps"><h3 class="group-label">${t('Public apps','公開アプリ')}</h3>${projects.filter(p=>p.area==='tool'&&p.status==='public'||p.id==='kodomo-atlas').map(resource).join('')}</div><h3 class="group-label">${t('Internal production research','内部制作基盤・実証')}</h3>${projects.filter(p=>p.status==='internal').map(resource).join('')}</div></div></section>`;
  const product = get('zero-flat');
  const storeBlock = product ? `<section class="chapter wrap" id="zero-flat" data-store-product="${escape(product.sources.product)}" data-label-onsale="${t('On sale','販売中')}" data-label-soon="${t('Sales not yet open','販売準備中')}" data-label-soldout="${t('Sold out','受付終了')}" data-label-tax="${t('tax incl.','税込')}" data-label-tba="${t('See store','ストアで確認')}" data-label-buy="${t('Buy from the store','公式ストアで購入')}" data-label-view="${t('View the product','商品ページを見る')}">
${tagged(t('Body & material · Official store','身体・素材 · 公式ストア'))}<div class="product-feature"><div><h2 id="zero-flat-title">${tx(product.name)}</h2><p>${tx(product.description)}</p><span class="state" data-store-status>${tx(catalog.statuses.store)}</span><dl class="product-facts"><div><dt>${t('Price','価格')}</dt><dd data-store-price>${t('See store','ストアで確認')}</dd></div><div><dt>${t('Sizes','サイズ')}</dt><dd data-store-sizes>${t('See store','ストアで確認')}</dd></div></dl><div class="resource-links"><a class="primary-action" data-store-buy href="${escape(product.url[lang])}">${tx(product.action)}</a>${link(product.url[lang].replace('card-buy','card-research')+'#research',t('Research and test data','研究・試験データ'),'text-link')}</div></div><figure>${art(product)}</figure></div></section>`:'';
  const notes = get('sot');
  const info = `<section class="chapter wrap" id="about">${tagged(t('Company','法人概要'))}<div class="chapter-head"><h2 id="about-title">${t('Jinn Project <em>LLC.</em>','合同会社<em>Jinn Project</em>')}</h2><p>${t('Thought, Body, Material and System are the four lenses through which we study how ideas take form.','理念を支えるのは、思考・身体・素材・システムという四つの視点です。作品や研究のなかで、それぞれがどのように形になるかを探っています。')}</p></div><ul class="lenses">${[['Thought','思考','Meaning, cognition and philosophy.','意味・認知・哲学。'],['Body','身体','Rhythm, movement and perception.','リズム・動き・知覚。'],['Material','素材','Land, objects and physical design.','大地・物質・製品設計。'],['System','システム','Software, rules and social infrastructure.','ソフトウェア・ルール・社会基盤。']].map(([a,b,c,d])=>`<li><strong>${t(a,b)}</strong><span>${t(c,d)}</span></li>`).join('')}</ul></section>
<section class="chapter wrap" id="development">${tagged(t('Journal','開発ログ'))}<div class="chapter-head"><h2 id="log-title">${t('Project <em>notes.</em>','活動の<em>記録。</em>')}</h2></div><ol class="journal">${journal}</ol>${notes ? `<div class="resource-links">${notes.links.slice(1).map(l=>link(l.url[lang],tx(l.label),'text-link')).join('')}</div>`:''}</section>
<section class="chapter wrap contact-block" id="contact">${tagged(t('Contact','お問い合わせ'))}<h2 id="contact-title">${t('Get in <em>touch.</em>','ご相談・<em>お問い合わせ。</em>')}</h2><a class="email" href="mailto:contact@jinn-project.com">contact@jinn-project.com</a><div class="resource-links">${link('https://linktr.ee/Jinn_project',t('Social accounts & links','公式リンク集'),'text-link')}${link(t('support/','support/index-ja.html'),t('Support the work','活動を支援する'),'text-link')}${link(github,'GitHub','text-link')}${link('https://note.com/flying_baby',t('Essays on note','noteの論考'),'text-link')}${link('https://suno.com/@flyingbaby',t('Music on Suno','Sunoの楽曲'),'text-link')}${link('https://www.patreon.com/cw/JinnProject','Patreon','text-link')}</div></section>`;
  const footer = `<footer><div class="wrap"><div class="footer-row">${brand}<nav class="footer-nav" aria-label="${t('Footer','フッター')}">${actions.map(a=>link(a.url,a.label)).join('')}${link(get('map').url[lang],'ThoughtMap')}${link(t('legal/index-en.html','legal/'),t('Commercial disclosure','特定商取引法に基づく表記'))}${link(t('support/','support/index-ja.html'),t('Support / Tips','任意の支援（Tips）'))}</nav></div><div class="footer-line"><span>© 2026 Jinn Project LLC</span>${link('#top',t('Back to top','ページの先頭へ'))}</div></div></footer>`;
  return `<!doctype html>\n<html lang="${lang}">\n<head>\n${head}\n</head>\n<body class="corporate"><a class="skip-link" href="#main">${t('Skip to content','本文へ移動')}</a>\n${nav}\n<main id="main">\n${[hero,doors,graph,directory,culture,research,storeBlock,info].join('\n')}\n</main>\n${footer}
<script src="assets/site.js" defer></script><script type="module" src="assets/music-stats.mjs"></script>
<script defer src="https://static.cloudflareinsights.com/beacon.min.js" data-cf-beacon='{"token":"7da53f8ef3544cf0967279ebd140ff89"}'></script></body></html>\n`;
}
