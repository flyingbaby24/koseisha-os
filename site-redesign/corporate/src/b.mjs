// Page B — Directory (/projects/). The full record of every project, with the evidence behind each connection. A catalogue on paper: type, hairlines, one arc diagram.
import * as S from './shared.mjs';
import records from '../../activity/publications.json' with {type:'json'};
const paper = records.find(r => r.id==='jinn-rights-white-paper');
const { esc, ui, link } = S;

export const meta = { id: 'b', name: 'B · Directory', themeColor: '#f3f0e8', preload: ['instrument-serif-latin.woff2', 'inter-var-latin.woff2'] };

const ROW = 34;
function store(v,p) {
  if(p.id!=='zero-flat') return '';
  const t=(en,ja)=>v.lang==='ja'?ja:en;
  const research=v.t(p.url).replace('card-buy','card-research')+'#research';
  return `<details id="zero-flat" data-store-product="${esc(p.sources.product)}"><summary>${t('Price, sizes and test data','価格・サイズ・試験データ')}</summary>
  <p><span data-store-status>${esc(v.t(v.statuses.store))}</span> · <span data-store-price>${t('See store','ストアで確認')}</span></p>
  <p data-store-sizes>${t('See store for sizes','サイズはストアで確認')}</p>
  <p class="entry-links"><a class="sub" data-store-buy href="${esc(v.t(p.url))}"${v.ext(v.t(p.url))}>${esc(v.t(p.action))}</a>
  ${link(v,research,t('Research and test data','研究・試験データ'),'sub')}</p></details>`;
}

function arc(v) {
  // Rows: an area heading, then its projects. Arcs join the rows of documented relationships.
  const rows = [];
  for (const a of v.areas) {
    rows.push({ area: a });
    for (const p of v.projects.filter(p => p.area === a.id)) rows.push({ p });
  }
  const y = id => rows.findIndex(r => r.p?.id === id) * ROW + ROW / 2;
  const height = rows.length * ROW;
  const paths = v.edges.map((e, i) => {
    const [a, b] = [y(e.a), y(e.b)].sort((m, n) => m - n);
    const reach = Math.min(96, 18 + (b - a) / ROW * 9);
    return `<path data-edge="${i}" data-a="${e.a}" data-b="${e.b}" d="M0 ${a} C${reach} ${a} ${reach} ${b} 0 ${b}" vector-effect="non-scaling-stroke"/>`;
  }).join('');
  const list = rows.map(r => r.area
    ? `<li class="arc-area mono">${v.t(r.area.name)}</li>`
    : `<li class="arc-node" id="node-${r.p.id}" data-node="${r.p.id}"><a href="#p-${r.p.id}">${esc(v.t(r.p.name))}</a>${v.neighbours(r.p.id).length ? `<span class="arc-count" aria-hidden="true">${v.neighbours(r.p.id).length}</span>` : ''}</li>`).join('');
  const reasons = v.edges.map((e, i) => `<li data-edge="${i}" data-a="${e.a}" data-b="${e.b}"><p class="pair"><a href="#p-${e.a}">${esc(v.t(v.byId[e.a].name))}</a><span aria-hidden="true"> ↔ </span><a href="#p-${e.b}">${esc(v.t(v.byId[e.b].name))}</a></p><p>${esc(v.t(e.reason))} ${link(v, e.evidence, v.t(ui.evidence), 'source')}</p></li>`).join('');
  return `<div class="arc-layout"><div class="arc" style="--rows:${rows.length}"><ol class="arc-list">${list}</ol><svg class="arc-lines" viewBox="0 0 100 ${height}" preserveAspectRatio="none" aria-hidden="true" focusable="false">${paths}</svg></div><ol class="reasons">${reasons}</ol></div>`;
}

function row(v, p, n, base) {
  const thumb = p.thumbnail
    ? `<img src="${base}${p.thumbnail}" alt="" loading="lazy" width="112" height="72">`
    : `<span class="mono-plate" aria-hidden="true">${esc(v.t(p.name)).slice(0, 2)}</span>`;
  const extra = S.extraLinks(v, p) + (p.id === 'rights' && v.whitePaper ? link(v, v.whitePaper.url, v.whitePaper.label, 'sub') + link(v, 'https://doi.org/'+paper.doi, 'DOI '+esc(paper.doi), 'sub') : '');
  return `<li class="entry" id="p-${p.id}"><span class="entry-no mono">${String(n).padStart(2, '0')}</span><span class="entry-thumb">${thumb}</span><div class="entry-body"><h4>${esc(v.t(p.name))}</h4><p>${esc(v.t(p.description))}</p>${extra ? `<p class="entry-links">${extra}</p>` : ''}${store(v,p)}</div><div class="entry-meta">${S.status(v, p)}${S.action(v, p)}<a class="sub to-map" href="${v.pageUrl('c', '#p-' + p.id)}">${v.t(ui.onMap)}</a></div></li>`;
}

export function page(v) {
  const base = v.docBase, preview = v.preview;
  const texts = (v.t(v.byId.map.description).match(/[\d,]{5,}/) || [''])[0];
  const glance = [
    [v.projects.length, { en: 'projects and research records', ja: '件のプロジェクト・研究記録' }],
    [v.areas.length, { en: 'fields of activity', ja: 'つの活動領域' }],
    [v.edges.length, { en: 'documented connections', ja: '件の公開資料で確認できる関係' }],
    [texts, { en: 'texts mapped in ThoughtMap', ja: '件の文章（ThoughtMap）' }],
    ['<span data-metric="tracks">—</span>', { en: 'recordings in the Music Archive', ja: '件の録音（Music Archive）' }],
    [v.byId.rights.guides.length, { en: 'Jinn Rights use-case guides', ja: '件のユースケース（Jinn Rights）' }],
  ];
  let n = 0;
  const anchors = { research: 'research', tool: 'public-apps' };
  const groups = v.areas.map(a => {
    const items = v.projects.filter(p => p.area === a.id);
    return `<section class="area" id="area-${a.id}" data-area="${a.id}">${anchors[a.id] ? `<span id="${anchors[a.id]}" class="anchor"></span>` : ''}${a.id === 'research' ? '<span id="publications" class="anchor"></span>' : ''}<h3><span>${v.t(a.name)}</span><span class="mono">${String(items.length).padStart(2, '0')}</span></h3><ol class="entries">${items.map(p => row(v, p, ++n, base)).join('')}</ol></section>`;
  }).join('');
  const max = v.genres.genres[0].count;
  const bars = v.genres.genres.slice(0, 12).map(g => `<li><span>${esc(g.name)}</span><span class="bar"><i style="width:${(g.count / max * 100).toFixed(1)}%"></i></span><span class="mono">${g.count}</span></li>`).join('');
  const music = v.byId['music-archive'], archive = v.byId.archive, rights = v.byId.rights;
  return `${S.head(v, { cand: 'b', themeColor: meta.themeColor, preload: meta.preload })}
<body class="cand-b">
<a class="skip" href="#main">${v.t(ui.skip)}</a>
${preview ? S.candidateBanner(v, meta.name) : ''}
${S.siteHeader(v)}
<main id="main">
<section class="masthead wrap" id="top">
<div class="mast-text"><p class="mono">${v.t(v.copy.kicker)}</p><h1>${v.h1}</h1><p class="lede">${v.projectsLead}</p><p class="mast-links"><a class="action" href="${v.pageUrl('c')}">${v.t(ui.openMap)}<span aria-hidden="true"> →</span></a></p></div>
<dl class="glance">${glance.map(([num, label]) => `<div><dt>${num}</dt><dd>${v.t(label)}</dd></div>`).join('')}</dl>
</section>
<div class="wrap">${S.directAccess(v)}</div>
<section class="chapter wrap" id="project-map"><header class="chapter-head"><p class="mono">01 · ${v.t(ui.relations)}</p><h2>${v.t(v.copy.h2.map)}</h2><p class="chapter-lead">${v.mapLead}</p></header>${arc(v)}</section>
<section class="chapter wrap" id="projects"><header class="chapter-head"><p class="mono">02 · ${v.t(ui.projects)}</p><h2>${v.t(v.copy.h2.projects)}</h2></header>
<div class="filter" role="group" aria-label="${v.t(ui.field)}"><button type="button" data-filter="all" aria-pressed="true">${v.t(ui.all)}</button>${v.areas.map(a => `<button type="button" data-filter="${a.id}" aria-pressed="false">${v.t(a.name)}</button>`).join('')}</div>
<span class="sr-only" id="filter-status" role="status" aria-atomic="true" data-template="${v.lang==='en'?'Showing {n} of {total} projects':'{total}件中{n}件を表示'}"></span>${groups}</section>
<section class="chapter wrap" id="culture"><header class="chapter-head"><p class="mono">03 · ${v.t(v.areas.find(a => a.id === 'art').name)}</p><h2>${v.t(v.copy.h2.culture)}</h2></header>
<div class="culture">
<article class="plate"><img src="${base}${music.thumbnail}" alt="${esc(v.t(music.plate))}" loading="lazy" width="360" height="360"><div><h3>${esc(v.t(music.name))}</h3>${S.musicStats(v)}<ol class="genre-bars" aria-label="${v.t(ui.genres)}">${bars}</ol><p class="plate-links">${S.action(v, music)}${link(v, music.sources.catalog, 'catalog.json', 'sub')}</p></div></article>
<article class="plate"><img src="${base}assets/img/archive-corridor-960.webp" alt="${esc(v.t(archive.plate))}" loading="lazy" width="960" height="540"><div><h3>${esc(v.t(archive.name))}</h3><p>${esc(v.t(archive.description))}</p><h4 class="mono">${v.t(ui.works)}</h4>${S.worksStrip(v)}<p class="plate-links">${S.action(v, archive)}${S.extraLinks(v, archive)}</p></div></article>
</div>
<details class="guides-box"><summary><span>${esc(v.t(rights.name))} — ${v.t(ui.guides)}</span><span class="mono">${rights.guides.length}</span></summary>${S.guides(v)}</details>
</section>
<section class="chapter wrap" id="development"><header class="chapter-head"><p class="mono">04 · ${v.t(ui.journal)}</p><h2>${v.t(v.copy.h2.journal)}</h2></header>${S.journal(v)}<p class="entry-links">${v.byId.sot.links.filter(l=>/gallery|roadmap|devblog/.test(v.t(l.url))).map(l=>link(v,v.t(l.url),esc(v.t(l.label)),'sub')).join('')}</p></section>
</main>
${S.footer(v)}
<script src="${v.own('b.js')}" defer></script>
</body></html>
`;
}
