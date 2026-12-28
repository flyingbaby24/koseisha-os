// Page A — Entrance (/). Company, philosophy and world view. One field of ink particles that re-forms, scene by scene,
// into Jinn Project's own material: the cherub mark, the ThoughtMap, the music catalog,
// the Kunizukuri landscape, the JinnSP interface, the insole. Text stays ordinary HTML.
import * as S from './shared.mjs';
const { esc, ui, link } = S;

export const meta = { id: 'a', name: 'A · Entrance', themeColor: '#080a0d', preload: ['instrument-serif-latin.woff2', 'inter-var-latin.woff2'], data: ['points', 'genres'] };

const forms = { research: 'cloud', game: 'land', art: 'spectrum', rights: 'seal', tool: 'player', body: 'sole' };
const captions = {
  cloud: { en: '2,999 works at their ThoughtMap coordinates', ja: 'ThoughtMapの座標に置いた2,999作品' },
  land: { en: 'Ink from the Kunizukuri landscape', ja: '「国創」の水墨の風景から' },
  spectrum: { en: 'Recordings per genre in the Music Archive catalog', ja: 'Music Archive目録のジャンル別録音数' },
  seal: { en: 'A seal with one mark for each of the 16 use cases', ja: '16のユースケースを刻んだ印' },
  player: { en: 'The JinnSP player screen', ja: 'JinnSPの再生画面から' },
  sole: { en: 'The outline of the Zero Flat Insole', ja: 'ゼロフラットインソールの輪郭' },
  mark: { en: 'The Jinn Project mark', ja: 'Jinn Projectの印' },
};

// The Entrance names the six fields and what belongs to each; the full records live in the Directory.
export function page(v) {
  const base = v.docBase;
  const anchors = { research: ['research','publications','source-of-thought','sot-title','research-title','project-map','field-caption','node-index','work-title','filter-status'],
    tool:['public-apps'], art:['culture','music-archive','infinite-archive','archive-title'], rights:['rights-title'], body:['zero-flat','zero-flat-title'] };
  const scenes = v.areas.map((a, i) => {
    const items = v.projects.filter(p => p.area === a.id);
    return `<section class="scene" id="area-${a.id}" data-form="${forms[a.id]}" aria-labelledby="h-${a.id}">${(anchors[a.id] || []).concat(items.map(p => 'node-'+p.id)).map(id => `<span id="${id}" class="anchor"></span>`).join('')}<div class="scene-text"><p class="mono scene-no">${String(i + 1).padStart(2, '0')} / ${String(v.areas.length).padStart(2, '0')}</p><h2 id="h-${a.id}">${v.t(a.name)}</h2><ul class="chips">${items.map(p => `<li><a id="p-${p.id}" href="${p.id === 'fiction-archive' ? v.href(v.t(p.url)) : v.pageUrl('b', '#p-' + p.id)}">${esc(v.t(p.name))}</a></li>`).join('')}</ul><p class="scene-links"><a class="action" href="${v.pageUrl('b', '#area-' + a.id)}">${v.t(ui.inDirectory)}<span aria-hidden="true"> →</span></a><a class="sub" href="${v.pageUrl('c', '#area-' + a.id)}">${v.t(ui.onMap)}</a></p><p class="scene-caption mono">${v.t(captions[forms[a.id]])}</p></div></section>`;
  }).join('');
  return `${S.head(v, { cand: 'a', themeColor: meta.themeColor, preload: meta.preload })}
<body class="cand-a" data-base="${base}" data-own="${v.own('')}">
<a class="skip" href="#main">${v.t(ui.skip)}</a>
<canvas id="stage" aria-hidden="true"></canvas>
${v.preview ? S.candidateBanner(v, meta.name) : ''}
${S.siteHeader(v)}
<nav class="scene-nav" aria-label="${v.t(ui.projects)}"><ol>${v.areas.map((a, i) => `<li><a href="#area-${a.id}"><span>${String(i + 1).padStart(2, '0')}</span><b>${v.t(a.name)}</b></a></li>`).join('')}</ol></nav>
<main id="main">
<section class="scene hero" id="top" data-form="mark"><div class="scene-text"><p class="mono kicker">${v.t(v.copy.kicker)}</p><h1 id="hero-title">${v.h1}</h1><p class="lede">${v.t(v.copy.lede)}</p><p class="cta"><a class="button" href="${v.pageUrl('b')}">${v.t(ui.openDirectory)}<span aria-hidden="true"> →</span></a><a class="button ghost" href="${v.pageUrl('c')}">${v.t(ui.openMap)}<span aria-hidden="true"> →</span></a></p>${S.directAccess(v)}</div></section>
<div id="projects">${scenes}</div>
<section class="scene outro" data-form="mark">
<div class="outro-block" id="about"><p class="mono">${v.t(ui.company)}</p><h2 id="about-title">${v.t(v.copy.h2.about)}</h2><p class="lede">${v.t(v.copy.about)}</p>${S.lenses(v)}<p class="scene-links" id="development"><a class="sub" id="log-title" href="${v.pageUrl('b', '#development')}">${v.t(ui.journal)}</a></p></div>
<div class="outro-block" id="contact"><p class="mono">${v.t(ui.contact)}</p><h2 id="contact-title">${v.t(v.copy.h2.contact)}</h2>${S.contact(v)}</div>
</section>
</main>
${S.footer(v)}
<script src="${v.own('a.js')}" defer></script>
</body></html>
`;
}
