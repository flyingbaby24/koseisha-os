// Candidate B — Digital Research Institute. A catalogue on paper: type, hairlines, one arc diagram.
import * as S from './shared.mjs';
const { esc, ui, link } = S;

export const meta = { id: 'b', name: 'B · Digital Research Institute', themeColor: '#f3f0e8', preload: ['instrument-serif-latin.woff2', 'inter-var-latin.woff2'] };

const ROW = 34;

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
  const extra = S.extraLinks(v, p) + (p.id === 'rights' && v.whitePaper ? link(v, v.whitePaper.url, v.whitePaper.label, 'sub') : '');
  return `<li class="entry" id="p-${p.id}"><span class="entry-no mono">${String(n).padStart(2, '0')}</span><span class="entry-thumb">${thumb}</span><div class="entry-body"><h4>${esc(v.t(p.name))}</h4><p>${esc(v.t(p.description))}</p>${extra ? `<p class="entry-links">${extra}</p>` : ''}</div><div class="entry-meta">${S.status(v, p)}${S.action(v, p)}</div></li>`;
}

export function page(v, { base, preview }) {
  const texts = (v.t(v.byId.map.description).match(/[\d,]{5,}/) || [''])[0];
  const glance = [
    [v.projects.length, { en: 'projects and research records', ja: '件のプロジェクト・研究記録' }],
    [v.areas.length, { en: 'fields of activity', ja: 'つの活動領域' }],
    [v.edges.length, { en: 'documented connections', ja: '件の公開資料で確認できる関係' }],
    [texts, { en: 'texts mapped in ThoughtMap', ja: '件の文章（ThoughtMap）' }],
    [v.stats.tracks.toLocaleString('en'), { en: 'recordings in the Music Archive', ja: '件の録音（Music Archive）' }],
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
  return `${S.head(v, { cand: 'b', base, preview, themeColor: meta.themeColor, preload: meta.preload })}
<body class="cand-b">
<a class="skip" href="#main">${v.t(ui.skip)}</a>
${preview ? S.candidateBanner(v, meta.name) : ''}
<header class="site-header"><div class="wrap header-row">${S.brand(v, base)}<nav class="site-nav" aria-label="${v.lang === 'ja' ? '主要' : 'Primary'}"><a href="#projects">${v.t(ui.projects)}</a><a href="#project-map">${v.t(ui.relations)}</a><a href="#about">${v.t(ui.company)}</a><a href="#development">${v.t(ui.journal)}</a><a href="#contact">${v.t(ui.contact)}</a></nav><div class="header-tools">${S.langSwitch(v)}${S.motionToggle(v)}</div></div></header>
<main id="main">
<section class="masthead wrap" id="top">
<div class="mast-text"><p class="mono">${v.t(v.copy.kicker)}</p><h1>${v.t(v.copy.h1)}</h1><p class="lede">${v.t(v.copy.lede)}</p></div>
<dl class="glance">${glance.map(([num, label]) => `<div><dt>${num}</dt><dd>${v.t(label)}</dd></div>`).join('')}</dl>
</section>
<div class="wrap">${S.directAccess(v)}</div>
<section class="chapter wrap" id="project-map"><header class="chapter-head"><p class="mono">01 · ${v.t(ui.relations)}</p><h2>${v.t(v.copy.h2.map)}</h2><p class="chapter-lead">${v.mapLead}</p></header>${arc(v)}</section>
<section class="chapter wrap" id="projects"><header class="chapter-head"><p class="mono">02 · ${v.t(ui.projects)}</p><h2>${v.t(v.copy.h2.projects)}</h2><p class="chapter-lead">${v.projectsLead}</p></header>
<div class="filter" role="group" aria-label="${v.t(ui.field)}"><button type="button" data-filter="all" aria-pressed="true">${v.t(ui.all)}</button>${v.areas.map(a => `<button type="button" data-filter="${a.id}" aria-pressed="false">${v.t(a.name)}</button>`).join('')}</div>
${groups}</section>
<section class="chapter wrap" id="culture"><header class="chapter-head"><p class="mono">03 · ${v.t(v.areas.find(a => a.id === 'art').name)}</p><h2>${v.t(v.copy.h2.culture)}</h2></header>
<div class="culture">
<article class="plate"><img src="${base}${music.thumbnail}" alt="${esc(v.t(music.plate))}" loading="lazy" width="360" height="360"><div><h3>${esc(v.t(music.name))}</h3>${S.musicStats(v)}<ol class="genre-bars" aria-label="${v.t(ui.genres)}">${bars}</ol><p class="plate-links">${S.action(v, music)}${link(v, music.sources.catalog, 'catalog.json', 'sub')}</p></div></article>
<article class="plate"><img src="${base}assets/img/archive-corridor-960.webp" alt="${esc(v.t(archive.plate))}" loading="lazy" width="960" height="540"><div><h3>${esc(v.t(archive.name))}</h3><p>${esc(v.t(archive.description))}</p><h4 class="mono">${v.t(ui.works)}</h4>${S.worksStrip(v, base)}<p class="plate-links">${S.action(v, archive)}${S.extraLinks(v, archive)}</p></div></article>
</div>
<details class="guides-box"><summary><span>${esc(v.t(rights.name))} — ${v.t(ui.guides)}</span><span class="mono">${rights.guides.length}</span></summary>${S.guides(v)}</details>
</section>
<section class="chapter wrap" id="about"><header class="chapter-head"><p class="mono">04 · ${v.t(ui.company)}</p><h2>${v.t(v.copy.h2.about)}</h2><p class="chapter-lead">${v.t(v.copy.about)}</p></header>${S.lenses(v)}</section>
<section class="chapter wrap" id="development"><header class="chapter-head"><p class="mono">05 · ${v.t(ui.journal)}</p><h2>${v.t(v.copy.h2.journal)}</h2></header>${S.journal(v)}</section>
<section class="chapter wrap" id="contact"><header class="chapter-head"><p class="mono">06 · ${v.t(ui.contact)}</p><h2>${v.t(v.copy.h2.contact)}</h2></header>${S.contact(v)}</section>
</main>
${S.footer(v, base)}
<script src="b.js" defer></script>
</body></html>
`;
}
