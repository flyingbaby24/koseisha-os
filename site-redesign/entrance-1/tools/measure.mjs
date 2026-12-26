// Measures the three candidates and the current top page under the same conditions.
//   node tools/measure.mjs http://127.0.0.1:8765 [playwright module path]
// Serve the repository root first (python3 -m http.server 8765). Writes review/metrics.json.
// Conditions: Chromium headless, CPU-only raster. Network emulated at 1.6 Mbit/s down, 150 ms RTT.
// Mobile runs use a 390×844 viewport, DPR 2 and 4× CPU slowdown.
import fs from 'node:fs';
import zlib from 'node:zlib';
const origin = process.argv[2] || 'http://127.0.0.1:8765';
const { chromium } = await import(process.argv[3] || 'playwright');
const pages = {
  current: '/docs/index.html',
  a: '/site-redesign/entrance-1/dist/a/index.html',
  b: '/site-redesign/entrance-1/dist/b/index.html',
  c: '/site-redesign/entrance-1/dist/c/index.html',
};
const profiles = {
  desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, cpu: 1 },
  mobile: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, cpu: 4 },
};
const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--no-sandbox'] });
const out = {};

const inPage = {
  vitals: () => new Promise(res => {
    const v = {};
    new PerformanceObserver(l => { for (const e of l.getEntries()) if (e.name === 'first-contentful-paint') v.fcp = Math.round(e.startTime); }).observe({ type: 'paint', buffered: true });
    new PerformanceObserver(l => { const e = l.getEntries().at(-1); v.lcp = Math.round(e.startTime); }).observe({ type: 'largest-contentful-paint', buffered: true });
    let cls = 0; new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) cls += e.value; v.cls = +cls.toFixed(4); }).observe({ type: 'layout-shift', buffered: true });
    setTimeout(() => { const n = performance.getEntriesByType('navigation')[0]; v.domContentLoaded = Math.round(n.domContentLoadedEventEnd); v.load = Math.round(n.loadEventEnd); v.cls = v.cls || 0; res(v); }, 2500);
  }),
  frames: ms => new Promise(res => {
    const t = []; let start;
    const tick = now => { if (start === undefined) start = now; t.push(now); if (now - start < ms) requestAnimationFrame(tick); else {
      const d = t.slice(1).map((x, i) => x - t[i]);
      res({ frames: d.length, avgMs: +(d.reduce((a, b) => a + b, 0) / d.length).toFixed(1), over33: d.filter(x => x > 33.4).length, worstMs: Math.round(Math.max(...d)) });
    } };
    requestAnimationFrame(tick);
  }),
  structure: () => {
    const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && e.checkVisibility({ visibilityProperty: true, contentVisibilityAuto: true }) && !(e.closest('details:not([open])') && !e.closest('summary')); };
    const lum = c => { const [r, g, b] = c.map(v => { v /= 255; return v <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; }); return .2126 * r + .7152 * g + .0722 * b; };
    const parse = s => { const m = s.match(/[\d.]+/g).map(Number); return { rgb: m.slice(0, 3), a: m[3] === undefined ? 1 : m[3] }; };
    const bgOf = el => { let stack = []; for (let e = el; e; e = e.parentElement) { const c = parse(getComputedStyle(e).backgroundColor); if (c.a > 0) { stack.push(c); if (c.a >= 1) break; } }
      let base = stack.length && stack.at(-1).a >= 1 ? stack.pop().rgb : parse(getComputedStyle(document.body).backgroundColor).rgb;
      for (const c of stack.reverse()) base = base.map((v, i) => v * (1 - c.a) + c.rgb[i] * c.a); return base; };
    let lowContrast = 0, textEls = 0, minRatio = 99, minFont = 99; const worst = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    const seen = new Set();
    for (let n; (n = walker.nextNode());) { const el = n.parentElement; if (!n.nodeValue.trim() || seen.has(el) || !vis(el) || el.closest('[hidden],script,style,.sr-only,.skip')) continue; seen.add(el);
      const s = getComputedStyle(el), fg = parse(s.color), bg = bgOf(el), col = fg.rgb.map((v, i) => v * fg.a + bg[i] * (1 - fg.a));
      const a = lum(col), b = lum(bg), ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), size = parseFloat(s.fontSize), large = size >= 24 || (size >= 18.66 && +s.fontWeight >= 700);
      textEls++; minFont = Math.min(minFont, size); if (ratio < minRatio) minRatio = ratio;
      if (ratio < (large ? 3 : 4.5)) { lowContrast++; if (worst.length < 5) worst.push(`${el.tagName}.${el.className} "${el.textContent.trim().slice(0, 24)}" ${ratio.toFixed(2)}`); } }
    const interactive = [...document.querySelectorAll('a[href],button,summary')].filter(vis);
    const small = interactive.filter(e => { const r = e.getBoundingClientRect(); return r.width < 24 || r.height < 24; }).length;
    const unnamed = interactive.filter(e => !(e.textContent.trim() || e.getAttribute('aria-label') || e.querySelector('img[alt]:not([alt=""])'))).length;
    const heads = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6')].filter(vis).map(h => +h.tagName[1]);
    return {
      scrollHeight: document.documentElement.scrollHeight, viewports: +(document.documentElement.scrollHeight / innerHeight).toFixed(1),
      horizontalOverflow: document.documentElement.scrollWidth > innerWidth,
      h1: document.querySelectorAll('h1').length, headingSkips: heads.filter((h, i) => i && h - heads[i - 1] > 1).length,
      landmarks: ['header', 'main', 'footer', 'nav'].map(t => `${t}:${document.querySelectorAll(t).length}`).join(' '),
      imagesWithoutAlt: [...document.images].filter(i => !i.hasAttribute('alt')).length,
      interactive: interactive.length, targetsUnder24px: small, smallTargets: interactive.filter(e => { const r = e.getBoundingClientRect(); return r.width < 24 || r.height < 24; }).slice(0, 6).map(e => `${e.tagName}.${e.className} ${Math.round(e.getBoundingClientRect().width)}x${Math.round(e.getBoundingClientRect().height)}`), unnamedControls: unnamed,
      textElements: textEls, belowContrast: lowContrast, minContrast: +minRatio.toFixed(2), worstContrast: worst, minFontPx: minFont,
      mediaElements: document.querySelectorAll('audio,video').length, lang: document.documentElement.lang,
      jsonLd: document.querySelectorAll('script[type="application/ld+json"]').length, domNodes: document.querySelectorAll('*').length,
    };
  },
  // How far each project's main destination is from the first screen.
  reach: () => {
    const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && e.checkVisibility({ visibilityProperty: true }) && !(e.closest('details:not([open])') && !e.closest('summary')); };
    const inMenu = [...document.querySelectorAll('details a[href], [data-select]')].length;
    const items = JSON.parse(document.querySelector('script[type="application/ld+json"]').textContent)['@graph'].find(g => g.mainEntity).mainEntity.itemListElement.map(i => i.item.url);
    const res = items.map(u => { const path = u.replace('https://www.jinn-project.com/', ''); const hit = [...document.querySelectorAll('a[href]')].filter(vis).filter(a => a.href === u || (path && !/^https?:/.test(a.getAttribute('href')) && a.href.replace(/^.*\/docs\//, '') === path)); if (!hit.length) return null; return Math.min(...hit.map(a => (a.getBoundingClientRect().top + scrollY) / innerHeight)); });
    const found = res.filter(v => v !== null).sort((a, b) => a - b);
    return { destinations: items.length, menuOrIndexEntries: inMenu, linked: found.length, inFirstScreen: found.filter(v => v < 1).length, medianScreensDown: +found[Math.floor(found.length / 2)].toFixed(1), maxScreensDown: +found.at(-1).toFixed(1) };
  },
};

for (const [name, path] of Object.entries(pages)) {
  if (process.env.MEASURE_ONLY && !process.env.MEASURE_ONLY.split(',').includes(name)) continue;
  out[name] = {};
  for (const [pname, prof] of Object.entries(profiles)) {
    const { cpu, ...ctxOpts } = prof;
    const ctx = await browser.newContext(ctxOpts), page = await ctx.newPage(), cdp = await ctx.newCDPSession(page);
    await cdp.send('Network.enable'); await cdp.send('Performance.enable');
    await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 150, downloadThroughput: 1.6e6 / 8, uploadThroughput: 7.5e5 / 8 });
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpu });
    const reqs = []; const errors = [];
    page.on('response', async r => { try { const b = await r.body(); const text = /html|css|javascript|json|svg/.test(r.headers()['content-type'] || ''); reqs.push({ url: r.url(), status: r.status(), bytes: b.length, gzip: text ? zlib.gzipSync(b).length : b.length }); } catch { } });
    page.on('pageerror', e => errors.push(String(e))); page.on('console', m => m.type() === 'error' && errors.push(m.text()));
    await page.goto(origin + path, { waitUntil: 'load' });
    const vitals = await page.evaluate(inPage.vitals);
    const first = { requests: reqs.length, bytes: reqs.reduce((a, r) => a + r.bytes, 0), gzipBytes: reqs.reduce((a, r) => a + r.gzip, 0), thirdParty: reqs.filter(r => !r.url.startsWith(origin)).length, failed: reqs.filter(r => r.status >= 400).length };
    await cdp.send('Network.emulateNetworkConditions', { offline: false, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
    const busy = async ms => { const m = async () => Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(x => [x.name, x.value])); const a = await m(); const fr = await page.evaluate(inPage.frames, ms); const b = await m(); return { ...fr, mainThreadBusyPct: +(((b.TaskDuration - a.TaskDuration) / (ms / 1000)) * 100).toFixed(1), scriptPct: +(((b.ScriptDuration - a.ScriptDuration) / (ms / 1000)) * 100).toFixed(1) }; };
    const idle = await busy(4000);
    const scrollP = page.evaluate(async () => { const H = document.documentElement.scrollHeight - innerHeight, t0 = performance.now(); await new Promise(r => { const step = now => { const k = Math.min(1, (now - t0) / 4000); scrollTo(0, H * k); k < 1 ? requestAnimationFrame(step) : r(); }; requestAnimationFrame(step); }); scrollTo(0, 0); });
    const scrolling = await busy(4000); await scrollP;
    const structure = await page.evaluate(inPage.structure);
    const reach = await page.evaluate(inPage.reach);
    const heap = (await cdp.send('Performance.getMetrics')).metrics.find(x => x.name === 'JSHeapUsedSize').value;
    // Reduced motion: the system setting must stop the animation loop.
    const rctx = await browser.newContext({ ...ctxOpts, reducedMotion: 'reduce' }), rpage = await rctx.newPage(), rcdp = await rctx.newCDPSession(rpage);
    await rcdp.send('Performance.enable'); await rpage.goto(origin + path, { waitUntil: 'load' }); await rpage.waitForTimeout(1500);
    const m0 = (await rcdp.send('Performance.getMetrics')).metrics.find(x => x.name === 'TaskDuration').value; await rpage.waitForTimeout(3000);
    const m1 = (await rcdp.send('Performance.getMetrics')).metrics.find(x => x.name === 'TaskDuration').value;
    const reduced = { mainThreadBusyPct: +(((m1 - m0) / 3) * 100).toFixed(1), runningAnimations: await rpage.evaluate(() => document.getAnimations().filter(a => a.playState === 'running').length), motionAttr: await rpage.evaluate(() => document.documentElement.dataset.motion || null) };
    await rctx.close();
    out[name][pname] = { ...vitals, ...first, heapMB: +(heap / 1048576).toFixed(1), idle, scrolling, reducedMotion: reduced, ...structure, reach, errors };
    await ctx.close();
    console.log(name, pname, vitals.fcp, vitals.lcp, first.bytes, idle.mainThreadBusyPct, scrolling.avgMs, structure.viewports);
  }
}
await browser.close();
fs.mkdirSync(new URL('../review/', import.meta.url), { recursive: true });
fs.writeFileSync(new URL('../review/' + (process.env.MEASURE_OUT || 'metrics.json'), import.meta.url), JSON.stringify({ measuredAt: new Date().toISOString(), conditions: 'Chromium headless, CPU raster, 2 cores; network 1.6 Mbit/s + 150 ms RTT for load metrics; mobile = 390x844 DPR2 with 4x CPU slowdown', results: out }, null, 1));
