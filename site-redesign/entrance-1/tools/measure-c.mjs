// Candidate C before/after and background-density variants. Main-thread busy %, same conditions as metrics.json.
//   node tools/measure-c.mjs http://127.0.0.1:8766 [playwright module path]
// "moving" = 4 s with the animation kept running (?rest=0), measured 10 s after load so the three opening pulses of the stars are over; "rest" = 4 s starting 10 s after the last input (default behaviour).
import fs from 'node:fs';
const origin = process.argv[2] || 'http://127.0.0.1:8766';
const { chromium } = await import(process.argv[3] || 'playwright');
const browser = await chromium.launch({ executablePath: process.env.CHROME || undefined, args: ['--no-sandbox'] });
const variants = { 'before (v1)': ['c-v1', ''], 'after, 2,999 points': ['c', ''], 'after, 1,500 points': ['c', 'dust=0.5'], 'after, 750 points': ['c', 'dust=0.25'] };
const profiles = { desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, cpu: 1 }, mobile: { viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, cpu: 4 } };
const out = {};
for (const [name, [dir, extra]] of Object.entries(variants)) for (const [pname, { cpu, ...opts }] of Object.entries(profiles)) {
  const run = async (query, wait) => {
    const ctx = await browser.newContext(opts), page = await ctx.newPage(), cdp = await ctx.newCDPSession(page);
    await cdp.send('Performance.enable'); await cdp.send('Emulation.setCPUThrottlingRate', { rate: cpu });
    await page.goto(`${origin}/site-redesign/entrance-1/dist/${dir}/index-ja.html${query ? '?' + query : ''}`, { waitUntil: 'load' });
    await page.waitForTimeout(wait);
    const task = async () => (await cdp.send('Performance.getMetrics')).metrics.find(m => m.name === 'TaskDuration').value;
    const a = await task(); await page.waitForTimeout(4000); const v = +(((await task()) - a) / 4 * 100).toFixed(1);
    const dom = await page.evaluate(() => document.querySelectorAll('*').length); await ctx.close(); return [v, dom];
  };
  const [moving, dom] = await run(['rest=0', extra].filter(Boolean).join('&'), 10000), [rest] = await run(extra, 10000);
  (out[name] ??= {})[pname] = { movingPct: moving, restPct: rest, domNodes: dom };
  console.log(name, pname, moving, rest, dom);
}
await browser.close();
fs.writeFileSync(new URL('../review/metrics-c.json', import.meta.url), JSON.stringify({ measuredAt: new Date().toISOString(), results: out }, null, 1));
