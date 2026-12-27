// Candidate A — Immersive Art. One field of ink particles that re-forms, scene by scene,
// into Jinn Project's own material: the cherub mark, the ThoughtMap, the music catalog,
// the Kunizukuri landscape, the JinnSP interface, the insole. Text stays ordinary HTML.
import * as S from './shared.mjs';
const { esc, ui, link } = S;

export const meta = { id: 'a', name: 'A · Immersive Art', themeColor: '#080a0d', preload: ['instrument-serif-latin.woff2', 'inter-var-latin.woff2'], data: ['points', 'genres'] };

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
const explore = { en: 'Explore projects', ja: 'プロジェクトを探す' };

function entry(v, p, base) {
  const thumb = p.thumbnail ? `<img src="${base}${p.thumbnail}" alt="" loading="lazy" width="64" height="64">` : '';
  const extra = S.extraLinks(v, p) + (p.id === 'rights' && v.whitePaper ? link(v, v.whitePaper.url, v.whitePaper.label, 'sub') : '');
  return `<li class="entry${thumb ? ' has-thumb' : ''}" id="p-${p.id}">${thumb}<div><h3>${esc(v.t(p.name))}</h3>${S.status(v, p)}<p>${esc(v.t(p.description))}</p><p class="entry-links">${S.action(v, p)}${extra}</p></div></li>`;
}

export function page(v, { base, preview }) {
  const anchors = { research: ['research', 'publications', 'node-publications'], tool: ['public-apps'], art: ['culture'] };
  const scenes = v.areas.map((a, i) => {
    const items = v.projects.filter(p => p.area === a.id);
    const more = a.id === 'art' ? `<div class="scene-extra">${S.musicStats(v)}<h4 class="mono">${v.t(ui.works)}</h4>${S.worksStrip(v, base)}</div>`
      : a.id === 'rights' ? `<details class="scene-extra guides-box"><summary><span>${v.t(ui.guides)}</span><span class="mono">${v.byId.rights.guides.length}</span></summary>${S.guides(v)}</details>` : '';
    return `<section class="scene" id="area-${a.id}" data-form="${forms[a.id]}" aria-labelledby="h-${a.id}">${(anchors[a.id] || []).map(id => `<span id="${id}" class="anchor"></span>`).join('')}<div class="scene-text"><p class="mono scene-no">${String(i + 1).padStart(2, '0')} / ${String(v.areas.length).padStart(2, '0')}</p><h2 id="h-${a.id}">${v.t(a.name)}</h2><ol class="entries">${items.map(p => entry(v, p, base)).join('')}</ol>${more}<p class="scene-caption mono">${v.t(captions[forms[a.id]])}</p></div></section>`;
  }).join('');
  const index = v.areas.map(a => `<div><h3 class="mono">${v.t(a.name)}</h3><ul>${v.projects.filter(p => p.area === a.id).map(p => `<li>${p.url ? link(v, v.t(p.url), esc(v.t(p.name))) : `<a href="#p-${p.id}">${esc(v.t(p.name))}</a>`}</li>`).join('')}</ul></div>`).join('');
  return `${S.head(v, { cand: 'a', base, preview, themeColor: meta.themeColor, preload: meta.preload })}
<body class="cand-a" data-base="${base}">
<a class="skip" href="#main">${v.t(ui.skip)}</a>
<canvas id="stage" aria-hidden="true"></canvas>
${preview ? S.candidateBanner(v, meta.name) : ''}
<header class="site-header"><div class="wrap header-row">${S.brand(v, base)}<details class="index-menu"><summary>${v.t(ui.index)}</summary><div class="index-panel"><div class="index-grid">${index}</div>${S.directAccess(v)}</div></details><div class="header-tools">${S.langSwitch(v)}${S.motionToggle(v)}</div></div></header>
<nav class="scene-nav" aria-label="${v.t(ui.projects)}"><ol>${v.areas.map((a, i) => `<li><a href="#area-${a.id}"><span>${String(i + 1).padStart(2, '0')}</span><b>${v.t(a.name)}</b></a></li>`).join('')}</ol></nav>
<main id="main">
<section class="scene hero" id="top" data-form="mark"><div class="scene-text"><p class="mono kicker">${v.t(v.copy.kicker)}</p><h1>${v.t(v.copy.h1)}</h1><p class="lede">${v.t(v.copy.lede)}</p><p class="cta"><a class="button" href="#projects">${v.t(explore)}<span aria-hidden="true"> ↓</span></a><button class="button ghost" type="button" data-open-index>${v.t(ui.index)} — ${v.t(ui.allProjects)}</button></p>${S.directAccess(v)}</div></section>
<div id="projects">${scenes}</div>
<section class="scene outro" data-form="mark">
<div class="outro-block" id="about"><p class="mono">${v.t(ui.company)}</p><h2>${v.t(v.copy.h2.about)}</h2><p class="lede">${v.t(v.copy.about)}</p>${S.lenses(v)}</div>
<div class="outro-block" id="development"><p class="mono">${v.t(ui.journal)}</p><h2>${v.t(v.copy.h2.journal)}</h2>${S.journal(v)}</div>
<div class="outro-block" id="contact"><p class="mono">${v.t(ui.contact)}</p><h2>${v.t(v.copy.h2.contact)}</h2>${S.contact(v)}</div>
</section>
</main>
${S.footer(v, base)}
<script src="a.js" defer></script>
</body></html>
`;
}
