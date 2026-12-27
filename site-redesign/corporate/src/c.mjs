// Page C — Project Map (/project-map/). Based on candidate C revision 2. The register drawn as a navigable constellation
// over the real ThoughtMap coordinates; every star is also a plain link in the index.
import * as S from './shared.mjs';
const { esc, ui, link } = S;

export const meta = { id: 'c', name: 'C · Project Map', themeColor: '#07090c', preload: ['instrument-serif-latin.woff2', 'inter-var-latin.woff2'], data: ['points'] };

const hint = { en: 'Each coloured star is a project. Choose a star or a field name to read what it is and how it connects.', ja: '色のついた星がプロジェクトです。星か領域名を選ぶと、概要とつながりを読めます。' };
const callout = { en: 'Choose a star', ja: '星を選んでください' };
const legendStar = { en: 'projects — selectable', ja: '件のプロジェクト（選べます）' };
const legendLine = { en: 'documented connections', ja: '本の公開資料で確認できる関係' };
const legendDust = { en: 'Background: 2,999 works at their ThoughtMap coordinates — not selectable', ja: '背景：ThoughtMapの座標に置いた2,999作品（選べません）' };
const clear = { en: 'Clear selection', ja: '選択を解除' };
const mapName = { en: 'Project star map', ja: 'プロジェクトの星図' };
const keys = { en: 'Keyboard: arrow keys move between stars and fields, Enter or Space selects, Escape clears.', ja: 'キーボード：矢印キーで星と領域を移動、Enterまたはスペースで選択、Escで解除。' };
const inField = { en: 'projects in this field', ja: '件のプロジェクト' };

function panel(v, p) {
  const near = v.neighbours(p.id);
  const extra = S.extraLinks(v, p) + (p.id === 'rights' && v.whitePaper ? link(v, v.whitePaper.url, v.whitePaper.label, 'sub') : '');
  return `<article class="card" data-panel="${p.id}" hidden><button class="card-clear" type="button" data-clear>${v.t(clear)}</button><p class="mono area-${p.area}">${v.t(v.areas.find(a => a.id === p.area).name)}</p><h2>${esc(v.t(p.name))}</h2>${S.status(v, p)}<p class="card-text">${esc(v.t(p.description))}</p><p class="card-actions">${S.action(v, p)}</p><p class="card-links"><a class="sub" href="${v.pageUrl('b', '#p-' + p.id)}">${v.t(ui.inDirectory)}</a></p>${extra ? `<p class="card-links">${extra}</p>` : ''}${near.length ? `<h3 class="mono">${v.t(ui.connected)}</h3><ul class="near">${near.map(n => `<li><button type="button" data-select="${n.id}">${esc(v.t(v.byId[n.id].name))}</button><span>${esc(v.t(n.reason))} ${link(v, n.evidence, v.t(ui.evidence), 'source')}</span></li>`).join('')}</ul>` : ''}</article>`;
}

export function page(v) {
  const preview = v.preview;
  const data = {
    areas: v.areas.map(a => ({ id: a.id, name: v.t(a.name) })),
    nodes: v.projects.map(p => ({ id: p.id, area: p.area, name: v.t(p.name) })),
    edges: v.edges.map(e => [e.a, e.b]),
  };
  const rail = v.areas.map(a => `<div class="rail-group"><h2 class="mono area-${a.id}"><button type="button" data-field="${a.id}" aria-pressed="false">${v.t(a.name)}</button></h2><ul>${v.projects.filter(p => p.area === a.id).map(p => `<li><button type="button" data-select="${p.id}" aria-pressed="false">${esc(v.t(p.name))}</button></li>`).join('')}</ul></div>`).join('');
  const directory = v.areas.map(a => `<section class="dir-area" id="d-area-${a.id}"><h3 class="area-${a.id}">${v.t(a.name)}</h3><ul>${v.projects.filter(p => p.area === a.id).map(p => `<li id="d-${p.id}"><div><strong>${esc(v.t(p.name))}</strong>${S.status(v, p)}</div>${S.action(v, p)}</li>`).join('')}</ul></section>`).join('');
  return `${S.head(v, { cand: 'c', themeColor: meta.themeColor, preload: meta.preload })}
<body class="cand-c" data-own="${v.own('')}">
<a class="skip" href="#main">${v.t(ui.skip)}</a>
${preview ? S.candidateBanner(v, meta.name) : ''}
${S.siteHeader(v)}
<main id="main">
<section class="universe" id="top">
<div class="stage" id="project-map">
<div class="uni-copy"><p class="mono">${v.t(v.copy.kicker)}</p><h1>${v.h1}</h1><p class="lede">${v.mapLead}</p></div>
<div class="map" id="map">
<canvas id="uni-dust" aria-hidden="true"></canvas><canvas id="uni" aria-hidden="true"></canvas>
<p class="sr-only" id="map-status" role="status" aria-live="polite" aria-atomic="true"></p><p class="sr-only" id="map-help">${v.t(keys)}</p>
<div class="stars" role="group" aria-label="${v.t(mapName)}" aria-describedby="map-help">${v.areas.map(a => `<button aria-controls="panel" class="hub area-${a.id}" id="area-${a.id}" type="button" data-field="${a.id}" aria-pressed="false">${v.t(a.name)}</button>`).join('')}${v.projects.map((p, i) => `<button class="star area-${p.area}" id="p-${p.id}" type="button" data-select="${p.id}" aria-pressed="false" aria-controls="panel" aria-label="${esc(v.t(p.name))}" style="--d:${(i * 0.37 % 2.6).toFixed(2)}s"><span class="dot"></span></button>`).join('')}${v.projects.map(p => `<span class="lbl area-${p.area}" data-select="${p.id}" aria-hidden="true">${esc(v.t(p.name))}</span>`).join('')}</div>
<p class="callout" aria-hidden="true"><span class="tap"></span>${v.t(callout)}</p>
<ul class="legend"><li><span class="key key-star"></span>${v.projects.length} ${v.t(legendStar)}</li><li><span class="key key-line"></span>${v.edges.length} ${v.t(legendLine)}</li><li><span class="key key-dust"></span>${v.t(legendDust)}</li><li class="legend-keys">${v.t(keys)}</li></ul>
</div>
<aside class="panel" id="panel" aria-label="${v.t(ui.projects)}">
<article class="card" data-panel="intro"><p class="mono">${v.t(ui.relations)}</p><p class="card-text">${v.t(hint)}</p>${S.directAccess(v)}</article>
${v.projects.map(p => panel(v, p)).join('')}
${v.areas.map(a => { const items = v.projects.filter(p => p.area === a.id); return `<article class="card" data-panel="field-${a.id}" hidden><button class="card-clear" type="button" data-clear>${v.t(clear)}</button><p class="mono area-${a.id}">${v.t(ui.field)}</p><h2>${v.t(a.name)}</h2><p class="card-text">${items.length} ${v.t(inField)}</p><p class="card-links"><a class="sub" href="${v.pageUrl('b', '#area-' + a.id)}">${v.t(ui.inDirectory)}</a></p><ul class="near field-list">${items.map(p => `<li><button type="button" data-select="${p.id}">${esc(v.t(p.name))}</button>${S.status(v, p)}</li>`).join('')}</ul></article>`; }).join('')}
</aside>
<nav class="rail" aria-label="${v.t(ui.allProjects)}">${rail}</nav>
</div>
</section>
<section class="chapter wrap" id="projects"><header class="chapter-head"><p class="mono">${v.t(ui.projects)}</p><h2>${v.t(v.copy.h2.projects)}</h2><p class="chapter-lead"><a class="sub" href="${v.pageUrl('b')}">${v.t(ui.openDirectory)}</a></p></header><div class="directory">${directory}</div></section>
</main>
${S.footer(v)}
<script type="application/json" id="uni-data">${JSON.stringify(data).replaceAll('<', '\\u003c')}</script>
<script src="${v.own('c.js')}" defer></script>
</body></html>
`;
}
