// Interaction checks in a real browser: keyboard on the map, hash routing, language switch keeping the page and selection, cross-page links.
//   node tools/interaction.mjs http://127.0.0.1:8766 [playwright module path]   (serve the repository root first)
import fs from 'node:fs';
const { chromium } = await import(process.argv[3] || 'playwright');
const U = (process.argv[2] || 'http://127.0.0.1:8766') + '/site-redesign/entrance-2/dist/';
const b = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--no-sandbox'] });
const out = []; const ok = (n, c, d = '') => { out.push((c ? 'PASS ' : 'FAIL ') + n + (d ? ' — ' + d : '')); };
for (const [dev, vp] of [['desktop', { width: 1440, height: 900 }], ['tablet', { width: 820, height: 1180 }], ['mobile', { width: 390, height: 844 }]]) {
  const ctx = await b.newContext({ viewport: vp, isMobile: dev !== 'desktop', hasTouch: dev !== 'desktop' }), p = await ctx.newPage(); const errs = []; p.on('pageerror', e => errs.push(String(e)));
  await p.goto(U + 'project-map/index-ja.html'); await p.waitForTimeout(1300);
  // one tab stop inside the map
  ok(`${dev}: map is a single tab stop`, await p.evaluate(() => document.querySelectorAll('.map [tabindex="0"]').length) === 1);
  await p.evaluate(() => document.querySelector('.map [tabindex="0"]').focus());
  const seen = new Set();
  for (const k of ['ArrowDown', 'ArrowDown', 'ArrowRight', 'ArrowRight', 'ArrowDown', 'ArrowLeft', 'ArrowLeft', 'ArrowUp', 'ArrowDown', 'ArrowRight', 'ArrowUp', 'ArrowLeft', 'ArrowDown', 'ArrowDown', 'ArrowRight', 'ArrowUp', 'ArrowUp', 'ArrowLeft', 'ArrowDown', 'ArrowLeft', 'ArrowDown', 'ArrowRight', 'ArrowRight', 'ArrowUp', 'ArrowRight', 'ArrowDown', 'ArrowLeft', 'ArrowUp', 'ArrowUp', 'ArrowRight']) { await p.keyboard.press(k); seen.add(await p.evaluate(() => document.activeElement.dataset.select || document.activeElement.dataset.field)); }
  ok(`${dev}: arrow keys move focus between stars and fields`, seen.size >= 8, `${seen.size} different stops reached in 30 presses`);
  // every star reachable by arrows (graph search using the same key handler)
  const reach = await p.evaluate(async () => { const stops = [...document.querySelectorAll('.map .hub,.map .star')], seen = new Set(), q = [stops[0]]; seen.add(stops[0]); while (q.length) { const e = q.shift(); for (const key of ['ArrowRight', 'ArrowLeft', 'ArrowUp', 'ArrowDown']) { e.focus(); e.dispatchEvent(new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true })); const n = document.activeElement; if (!seen.has(n) && stops.includes(n)) { seen.add(n); q.push(n); } } } return seen.size + '/' + stops.length; });
  ok(`${dev}: every star and field reachable with arrow keys`, reach.split('/')[0] === reach.split('/')[1], reach);
  await p.evaluate(() => document.querySelector('.star[data-select="sott"]').focus()); await p.keyboard.press('Enter'); await p.waitForTimeout(200);
  ok(`${dev}: Enter selects, status announced, address updated`, await p.evaluate(() => !document.querySelector('[data-panel="sott"]').hidden && document.getElementById('map-status').textContent.includes('Source of Thought Tactics') && location.hash === '#p-sott'));
  // language switch keeps page and selection
  await p.click('.lang-switch a[lang="en"]'); await p.waitForTimeout(1200);
  ok(`${dev}: language switch keeps the page and the selection`, await p.evaluate(() => location.pathname.endsWith('/project-map/index.html') && location.hash === '#p-sott' && !document.querySelector('[data-panel="sott"]').hidden && document.documentElement.lang === 'en'));
  await p.keyboard.press('Escape'); await p.waitForTimeout(100);
  ok(`${dev}: Escape clears`, await p.evaluate(() => !document.querySelector('[data-panel="intro"]').hidden && location.hash === ''));
  // no visible label overlaps another visible label or a field tag
  const over = await p.evaluate(() => { const vis = [...document.querySelectorAll('.map .lbl.show, .map .hub')].map(e => [e, e.getBoundingClientRect()]); let n = 0; for (let i = 0; i < vis.length; i++) for (let j = i + 1; j < vis.length; j++) { const a = vis[i][1], c = vis[j][1]; if (Math.min(a.right, c.right) - Math.max(a.left, c.left) > 1 && Math.min(a.bottom, c.bottom) - Math.max(a.top, c.top) > 1) n++; } return n + ' overlaps among ' + vis.length + ' (' + document.querySelectorAll('.map .lbl.show').length + ' names shown)'; });
  ok(`${dev}: names and field tags do not overlap`, over.startsWith('0 '), over);
  for (const f of ['index.html', 'index-ja.html']) { // field tags never overlap each other, in either language
    await p.goto(U + 'project-map/' + f); await p.waitForTimeout(1200);
    const h = await p.evaluate(() => { const v = [...document.querySelectorAll('.map .hub')].map(e => e.getBoundingClientRect()); let n = 0; for (let i = 0; i < v.length; i++) for (let j = i + 1; j < v.length; j++) if (Math.min(v[i].right, v[j].right) - Math.max(v[i].left, v[j].left) > 1 && Math.min(v[i].bottom, v[j].bottom) - Math.max(v[i].top, v[j].top) > 1) n++; const m = document.getElementById('map').getBoundingClientRect(); return n + ' overlaps; ' + v.filter(r => r.left < m.left - 1 || r.right > m.right + 1).length + ' outside the map'; });
    ok(`${dev}: field tags separate and inside the map (${f})`, h === '0 overlaps; 0 outside the map', h);
  }
  // cross-page: Directory entry -> map with that star selected; map card -> Directory entry; Entrance chip -> Directory entry
  await p.goto(U + 'projects/index-ja.html'); await p.waitForTimeout(500);
  await p.evaluate(() => document.querySelector('#p-rights .to-map').click()); await p.waitForTimeout(1300);
  ok(`${dev}: Directory → Map opens with the project selected`, await p.evaluate(() => location.pathname.includes('/project-map/index-ja.html') && !document.querySelector('[data-panel="rights"]').hidden));
  await p.evaluate(() => document.querySelector('[data-panel="rights"] .card-links a[href*="projects/"]').click()); await p.waitForTimeout(900);
  ok(`${dev}: Map → Directory lands on the entry`, await p.evaluate(() => location.pathname.includes('/projects/index-ja.html') && location.hash === '#p-rights' && Math.abs(document.getElementById('p-rights').getBoundingClientRect().top) < innerHeight));
  await p.goto(U + 'index-ja.html'); await p.waitForTimeout(700);
  ok(`${dev}: page navigation visible in the first screen on the Entrance`, await p.evaluate(() => [...document.querySelectorAll('.page-nav a')].every(a => { const r = a.getBoundingClientRect(); return r.top >= 0 && r.bottom <= innerHeight && r.width > 0; })));
  await p.evaluate(() => document.querySelector('#area-game .chips a').click()); await p.waitForTimeout(900);
  ok(`${dev}: Entrance → Directory lands on the entry`, await p.evaluate(() => location.pathname.includes('/projects/index-ja.html') && location.hash.startsWith('#p-')));
  await p.evaluate(() => document.querySelector('.page-nav a:nth-child(3)').click()); await p.waitForTimeout(900);
  ok(`${dev}: Directory → Map through the common navigation`, await p.evaluate(() => location.pathname.includes('/project-map/')));
  ok(`${dev}: no script errors`, errs.length === 0, errs.slice(0, 2).join(' | '));
  await ctx.close();
}
await b.close(); console.log(out.join('\n'));
fs.writeFileSync(new URL('../review/interaction.json', import.meta.url), JSON.stringify({ checkedAt: new Date().toISOString(), passed: out.filter(o => o.startsWith('PASS')).length, failed: out.filter(o => o.startsWith('FAIL')).length, results: out }, null, 1));
process.exit(out.some(o => o.startsWith('FAIL')) ? 1 : 0);
