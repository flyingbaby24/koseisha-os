// Candidate C — Living Knowledge Universe. The register drawn as a navigable constellation
// over the real ThoughtMap coordinates; every star is also a plain link in the index.
import * as S from './shared.mjs';
const { esc, ui, link } = S;

export const meta = { id: 'c', name: 'C · Living Knowledge Universe', themeColor: '#07090c', preload: ['instrument-serif-latin.woff2', 'inter-var-latin.woff2'], data: ['points'] };

const hint = { en: 'Each coloured star is a project. Choose a star or a field name to read what it is and how it connects.', ja: '色のついた星がプロジェクトです。星か領域名を選ぶと、概要とつながりを読めます。' };
const callout = { en: 'Choose a star', ja: '星を選んでください' };
const legendStar = { en: 'projects — selectable', ja: '件のプロジェクト（選べます）' };
const legendLine = { en: 'documented connections', ja: '本の公開資料で確認できる関係' };
const legendDust = { en: 'Background: 2,999 works at their ThoughtMap coordinates — not selectable', ja: '背景：ThoughtMapの座標に置いた2,999作品（選べません）' };
const clear = { en: 'Clear selection', ja: '選択を解除' };
const mapName = { en: 'Project star map', ja: 'プロジェクトの星図' };
const inField = { en: 'projects in this field', ja: '件のプロジェクト' };

function panel(v, p) {
  const near = v.neighbours(p.id);
  const extra = S.extraLinks(v, p) + (p.id === 'rights' && v.whitePaper ? link(v, v.whitePaper.url, v.whitePaper.label, 'sub') : '');
  return `<article class="card" data-panel="${p.id}" hidden><button class="card-clear" type="button" data-clear>${v.t(clear)}</button><p class="mono area-${p.area}">${v.t(v.areas.find(a => a.id === p.area).name)}</p><h2>${esc(v.t(p.name))}</h2>${S.status(v, p)}<p class="card-text">${esc(v.t(p.description))}</p><p class="card-actions">${S.action(v, p)}</p>${extra ? `<p class="card-links">${extra}</p>` : ''}${near.length ? `<h3 class="mono">${v.t(ui.connected)}</h3><ul class="near">${near.map(n => `<li><button type="button" data-select="${n.id}">${esc(v.t(v.byId[n.id].name))}</button><span>${esc(v.t(n.reason))} ${link(v, n.evidence, v.t(ui.evidence), 'source')}</span></li>`).join('')}</ul>` : ''}</article>`;
}

export function page(v, { base, preview }) {
  const data = {
    areas: v.areas.map(a => ({ id: a.id, name: v.t(a.name) })),
    nodes: v.projects.map(p => ({ id: p.id, area: p.area, name: v.t(p.name) })),
    edges: v.edges.map(e => [e.a, e.b]),
  };
  const anchors = { research: ['research', 'publications', 'node-publications'], tool: ['public-apps'] };
  const rail = v.areas.map(a => `<div class="rail-group"><h2 class="mono area-${a.id}"><button type="button" data-field="${a.id}" aria-pressed="false">${v.t(a.name)}</button></h2><ul>${v.projects.filter(p => p.area === a.id).map(p => `<li><button type="button" data-select="${p.id}" aria-pressed="false">${esc(v.t(p.name))}</button></li>`).join('')}</ul></div>`).join('');
  const directory = v.areas.map(a => `<section class="dir-area" id="area-${a.id}">${(anchors[a.id] || []).map(id => `<span id="${id}" class="anchor"></span>`).join('')}<h3 class="area-${a.id}">${v.t(a.name)}</h3><ul>${v.projects.filter(p => p.area === a.id).map(p => `<li id="p-${p.id}"><div><strong>${esc(v.t(p.name))}</strong>${S.status(v, p)}</div>${S.action(v, p)}</li>`).join('')}</ul></section>`).join('');
  const music = v.byId['music-archive'], archive = v.byId.archive;
  return `${S.head(v, { cand: 'c', base, preview, themeColor: meta.themeColor, preload: meta.preload })}
<body class="cand-c">
<a class="skip" href="#main">${v.t(ui.skip)}</a>
${preview ? S.candidateBanner(v, meta.name) : ''}
<header class="site-header"><div class="wrap header-row">${S.brand(v, base)}<nav class="site-nav" aria-label="${v.lang === 'ja' ? '主要' : 'Primary'}"><a href="#projects">${v.t(ui.projects)}</a><a href="#about">${v.t(ui.company)}</a><a href="#development">${v.t(ui.journal)}</a><a href="#contact">${v.t(ui.contact)}</a></nav><div class="header-tools">${S.langSwitch(v)}${S.motionToggle(v)}</div></div></header>
<main id="main">
<section class="universe" id="top">
<div class="stage" id="project-map">
<div class="uni-copy"><p class="mono">${v.t(v.copy.kicker)}</p><h1>${v.t(v.copy.h1)}</h1><p class="lede">${v.t(v.copy.lede)}</p></div>
<div class="map" id="map">
<canvas id="uni-dust" aria-hidden="true"></canvas><canvas id="uni" aria-hidden="true"></canvas>
<div class="stars" role="group" aria-label="${v.t(mapName)}">${v.areas.map(a => `<button class="hub area-${a.id}" type="button" data-field="${a.id}" aria-pressed="false">${v.t(a.name)}</button>`).join('')}${v.projects.map((p, i) => `<button class="star area-${p.area}" type="button" data-select="${p.id}" aria-pressed="false" aria-label="${esc(v.t(p.name))}" style="--d:${(i * 0.37 % 2.6).toFixed(2)}s"><span class="dot"></span></button>`).join('')}${v.projects.map(p => `<span class="lbl area-${p.area}" data-select="${p.id}" aria-hidden="true">${esc(v.t(p.name))}</span>`).join('')}</div>
<p class="callout" aria-hidden="true"><span class="tap"></span>${v.t(callout)}</p>
<ul class="legend"><li><span class="key key-star"></span>${v.projects.length} ${v.t(legendStar)}</li><li><span class="key key-line"></span>${v.edges.length} ${v.t(legendLine)}</li><li><span class="key key-dust"></span>${v.t(legendDust)}</li></ul>
</div>
<nav class="rail" aria-label="${v.t(ui.allProjects)}">${rail}</nav>
<aside class="panel" id="panel" aria-live="polite">
<article class="card" data-panel="intro"><p class="mono">${v.t(ui.relations)}</p><p class="card-text">${v.t(hint)}</p>${S.directAccess(v)}</article>
${v.projects.map(p => panel(v, p)).join('')}
${v.areas.map(a => { const items = v.projects.filter(p => p.area === a.id); return `<article class="card" data-panel="field-${a.id}" hidden><button class="card-clear" type="button" data-clear>${v.t(clear)}</button><p class="mono area-${a.id}">${v.t(ui.field)}</p><h2>${v.t(a.name)}</h2><p class="card-text">${items.length} ${v.t(inField)}</p><ul class="near field-list">${items.map(p => `<li><button type="button" data-select="${p.id}">${esc(v.t(p.name))}</button>${S.status(v, p)}</li>`).join('')}</ul></article>`; }).join('')}
</aside>
</div>
</section>
<section class="chapter wrap" id="projects"><header class="chapter-head"><p class="mono">${v.t(ui.projects)}</p><h2>${v.t(v.copy.h2.projects)}</h2><p class="chapter-lead">${v.projectsLead}</p></header><div class="directory">${directory}</div></section>
<section class="chapter wrap" id="culture"><header class="chapter-head"><p class="mono">${v.t(v.areas.find(a => a.id === 'art').name)}</p><h2>${v.t(v.copy.h2.culture)}</h2></header>
<div class="culture"><div><h3>${esc(v.t(music.name))}</h3>${S.musicStats(v)}<p class="plate-links">${S.action(v, music)}</p></div><div><h3>${esc(v.t(archive.name))}</h3>${S.worksStrip(v, base)}<p class="plate-links">${S.action(v, archive)}${S.extraLinks(v, archive)}</p></div></div></section>
<section class="chapter wrap" id="about"><header class="chapter-head"><p class="mono">${v.t(ui.company)}</p><h2>${v.t(v.copy.h2.about)}</h2><p class="chapter-lead">${v.t(v.copy.about)}</p></header>${S.lenses(v)}</section>
<section class="chapter wrap" id="development"><header class="chapter-head"><p class="mono">${v.t(ui.journal)}</p><h2>${v.t(v.copy.h2.journal)}</h2></header>${S.journal(v)}</section>
<section class="chapter wrap" id="contact"><header class="chapter-head"><p class="mono">${v.t(ui.contact)}</p><h2>${v.t(v.copy.h2.contact)}</h2></header>${S.contact(v)}</section>
</main>
${S.footer(v, base)}
<script type="application/json" id="uni-data">${JSON.stringify(data).replaceAll('<', '\\u003c')}</script>
<script src="c.js" defer></script>
</body></html>
`;
}
