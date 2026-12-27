// Compares continuous animation (?rest=0) with stop-at-rest (default) for candidates A and C.
//   node tools/measure-rest.mjs http://127.0.0.1:8766 [playwright module path]
// Windows: "active" = 4 s right after load; "rest" = 4 s starting 10 s after the last input;
// "offscreen" = 4 s with the page scrolled to the bottom (C's star map is out of view; A's stage is fixed).
import fs from 'node:fs';
const origin = process.argv[2] || 'http://127.0.0.1:8766';
const { chromium } = await import(process.argv[3] || 'playwright');
const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--no-sandbox'] });
const profiles = { desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, cpu: 1 }, mobile: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, cpu: 4 } };
const out = {};
for (const id of ['a', 'c']) for (const [pname, { cpu, ...opts }] of Object.entries(profiles)) for (const mode of ['continuous', 'rest']) {
  const ctx = await browser.newContext(opts), page = await ctx.newPage(), cdp = await ctx.newCDPSession(page);
  await cdp.send('Performance.enable'); await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpu });
  await page.goto(`${origin}/site-redesign/entrance-1/dist/${id}/index.html${mode === 'continuous' ? '?rest=0' : ''}`, { waitUntil: 'load' });
  const task = async () => (await cdp.send('Performance.getMetrics')).metrics.find(m => m.name === 'TaskDuration').value;
  const busy = async ms => { const a = await task(); await page.waitForTimeout(ms); return +(((await task()) - a) / (ms / 1000) * 100).toFixed(1); };
  await page.waitForTimeout(800);
  const active = await busy(4000);
  await page.waitForTimeout(6000);
  const rest = await busy(4000);
  await page.evaluate(() => scrollTo(0, document.documentElement.scrollHeight)); await page.waitForTimeout(mode === 'rest' ? 9000 : 1500);
  const offscreen = await busy(4000);
  // Waking: one scroll step must restart drawing.
  await page.evaluate(() => scrollTo(0, 0)); await page.mouse.move(200, 300); const woke = await busy(1500);
  (out[id] ??= {})[`${pname}-${mode}`] = { activePct: active, restPct: rest, bottomOfPagePct: offscreen, afterWakePct: woke };
  console.log(id, pname, mode, active, rest, offscreen, woke);
  await ctx.close();
}
await browser.close();
fs.writeFileSync(new URL('../review/metrics-rest.json', import.meta.url), JSON.stringify({ measuredAt: new Date().toISOString(), note: 'main-thread busy %, same conditions as metrics.json', results: out }, null, 1));
