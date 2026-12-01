// The page usability scan's browser step (roadmap 14.2, docs/usability/method.md). Reads OUT/queue.json (written by
// scripts/usability_scan.py robots), loads each page robots.txt allows once in Chromium with the registry's
// User-Agent, at least 3 s between pages of one host, images, media and fonts not fetched (axe reads the DOM and the
// styles, not pictures), 1280 by 900, light. Runs axe-core's WCAG 2.0/2.1/2.2 A and AA rules (the tags audit.js uses)
// and saves OUT/<n>.html (the DOM after load) and OUT/<n>.axe.json. A 403, 429 or 503, or a bot-check page, is
// recorded as blocked and left there; nothing is retried around. Reruns skip pages already saved.
// Usage: cd scripts/a11y && npm ci && node pages.js OUT
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const out = path.resolve(process.argv[2]);
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const AXE_VERSION = require('axe-core/package.json').version;
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const HOST_GAP_MS = 3000, WORKERS = 4;
const CHALLENGE = /just a moment|attention required|access denied|request rejected|are you a robot|captcha|security check/i;
const { user_agent: UA, pages } = JSON.parse(fs.readFileSync(path.join(out, 'queue.json'), 'utf8'));
const todo = pages.filter((p) => p.allowed && !fs.existsSync(path.join(out, `${String(p.n).padStart(3, '0')}.axe.json`)));
const busy = new Set(), lastHit = new Map();
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function next() {   // the first page whose host is idle and was last hit 3 s ago or more
  for (;;) {
    if (!todo.length) return null;
    const now = Date.now();
    const i = todo.findIndex((p) => !busy.has(p.host) && now - (lastHit.get(p.host) || 0) >= HOST_GAP_MS);
    if (i >= 0) { const p = todo.splice(i, 1)[0]; busy.add(p.host); return p; }
    await sleep(200);
  }
}

async function scan(ctx, p) {
  const pg = await ctx.newPage();
  let requests = 0;
  pg.on('requestfinished', () => { requests++; });
  await pg.route('**/*', (route) => (['image', 'media', 'font'].includes(route.request().resourceType()) ? route.abort() : route.continue()));
  const res = { n: p.n, url: p.url, axe: AXE_VERSION, at: new Date().toISOString() };
  try {
    const resp = await pg.goto(p.url, { waitUntil: 'domcontentloaded', timeout: 45000 });
    await pg.waitForLoadState('load', { timeout: 15000 }).catch(() => {});
    await sleep(1000);
    res.status = resp ? resp.status() : null;
    res.final = pg.url();
    const title = await pg.title();
    if ([403, 429, 503].includes(res.status) || CHALLENGE.test(title)) {
      Object.assign(res, { outcome: 'blocked', note: `${res.status} ${title}`.trim().slice(0, 120) });
    } else if (res.status >= 400) {
      Object.assign(res, { outcome: 'http_error', note: `${res.status} ${title}`.trim().slice(0, 120) });
    } else {
      await pg.addScriptTag({ content: AXE });
      res.violations = await pg.evaluate(async (tags) => (await axe.run(document, { runOnly: { type: 'tag', values: tags }, resultTypes: ['violations'] }))
        .violations.map((v) => ({ id: v.id, impact: v.impact, tags: v.tags, nodes: v.nodes.length })), TAGS);
      res.outcome = 'scanned';
      fs.writeFileSync(path.join(out, `${String(p.n).padStart(3, '0')}.html`), await pg.content());
    }
  } catch (e) {
    Object.assign(res, { outcome: 'error', note: String(e.message || e).split('\n')[0].slice(0, 160) });
  }
  res.requests = requests;
  await pg.close();
  return res;
}

(async () => {
  const proxy = process.env.HTTPS_PROXY ? { server: process.env.HTTPS_PROXY } : undefined;
  const b = await chromium.launch({ proxy });
  const ctx = await b.newContext({ userAgent: UA, viewport: { width: 1280, height: 900 }, colorScheme: 'light' });
  let done = 0;
  const worker = async () => {
    for (let p = await next(); p; p = await next()) {
      const res = await scan(ctx, p);
      lastHit.set(p.host, Date.now()); busy.delete(p.host);
      fs.writeFileSync(path.join(out, `${String(p.n).padStart(3, '0')}.axe.json`), JSON.stringify(res));
      console.log(`${++done} ${res.outcome} ${res.status ?? ''} ${(res.violations || []).length} ${p.url}`);
    }
  };
  await Promise.all(Array.from({ length: WORKERS }, worker));
  await b.close();
})();
