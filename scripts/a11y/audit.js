// The accessibility audit behind the site's statement (2026-11-29). Serves a built site from disk and checks, at
// 320, 390 and 1440 wide, light and dark: axe-core's WCAG 2.0/2.1/2.2 A and AA rules (also with the phone filter
// tray and the program panel open), sideways scroll (1.4.10), target size with 2.5.8's spacing exception, focus never
// wholly under the sticky top bar (2.4.11), and the 1.4.12 text-spacing override (sideways scroll and clipped text).
// Usage: cd scripts/a11y && npm install && node audit.js <built site dir> [out.json]
// Needs Playwright with Chromium (pre-installed in the cloud environment; elsewhere `npm i playwright`).
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path');
const root = path.resolve(process.argv[2] || '../../site'), outFile = process.argv[3];
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'];
const firstDir = (pred) => fs.readdirSync(path.join(root, 'p')).filter((d) => fs.existsSync(path.join(root, 'p', d, 'index.html'))).find(pred);
const isTomb = (d) => fs.readFileSync(path.join(root, 'p', d, 'index.html'), 'utf8').includes('name="robots" content="noindex"');
const prog = firstDir((d) => !isTomb(d)), tomb = firstDir(isTomb);
const PAGES = [['index', ''], ['CA', 'ca/'], ['MD', 'md/'], ['DE', 'de/'], ['About', 'about/'], ['program', `p/${prog}/`]];
if (tomb) PAGES.push(['tombstone', `p/${tomb}/`]);
// a program the burden index coded (2026-12-01): its "What applying takes" section, every quote opened below
const coded = firstDir((d) => !isTomb(d) && fs.readFileSync(path.join(root, 'p', d, 'index.html'), 'utf8').includes('"burden":'));
if (coded && coded !== prog) PAGES.push(['coded program', `p/${coded}/`]);
if (fs.existsSync(path.join(root, 'accessibility'))) PAGES.push(['statement', 'accessibility/']);
const SPACING = '*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}';

async function axe(pg) {
  await pg.addScriptTag({ content: AXE });
  return pg.evaluate(async (tags) => (await axe.run(document, { runOnly: { type: 'tag', values: tags } })).violations
    .map((v) => `${v.id}:${v.nodes.length} ${v.nodes[0].target.join(' ')}`), TAGS);
}
// 2.5.8: under 24 by 24 fails unless a 24px circle on its centre touches no other target or another small target's circle
function smallTargets() {
  const T = [];
  document.querySelectorAll('a,button,select,input,summary,[tabindex="0"]').forEach((e) => {
    const r0 = e.getBoundingClientRect(), cs = getComputedStyle(e);
    if (!r0.width || !r0.height || cs.visibility === 'hidden' || e.closest('[hidden],[inert]')) return;
    if (e.tagName === 'A' && cs.display === 'inline' && e.closest('p,li,figcaption,.src,td,dd')) return;   // inline links in a sentence are excepted
    const t = e.tagName === 'INPUT' && e.closest('label') ? e.closest('label') : e;                        // a checkbox's target is its label
    T.push({ e, r: t.getBoundingClientRect() });
  });
  const bad = [];
  for (const u of T.filter((t) => t.r.width < 24 || t.r.height < 24)) {
    const cx = u.r.left + u.r.width / 2, cy = u.r.top + u.r.height / 2;
    const hit = T.some((o) => {
      if (o === u || o.r === u.r) return false;
      const dx = Math.max(o.r.left - cx, 0, cx - o.r.right), dy = Math.max(o.r.top - cy, 0, cy - o.r.bottom);
      if (Math.hypot(dx, dy) < 12) return true;
      return (o.r.width < 24 || o.r.height < 24) && Math.hypot(o.r.left + o.r.width / 2 - cx, o.r.top + o.r.height / 2 - cy) < 24;
    });
    if (hit) bad.push(`${u.e.tagName.toLowerCase()} ${Math.round(u.r.width)}x${Math.round(u.r.height)} "${u.e.textContent.trim().slice(0, 20)}"`);
  }
  return bad;
}
function clipped() {
  const out = [];
  document.querySelectorAll('body *').forEach((e) => {
    if (!e.offsetParent || !e.textContent.trim() || e.children.length > 3) return;
    const cs = getComputedStyle(e);
    if (cs.clip === 'rect(0px, 0px, 0px, 0px)' || (parseFloat(cs.width) <= 1 && cs.position === 'absolute')) return;   // visually hidden on purpose
    if ((cs.overflow === 'hidden' || cs.overflowX === 'hidden' || cs.textOverflow === 'ellipsis') && (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 1)) out.push(`${e.tagName.toLowerCase()}.${e.className} "${e.textContent.trim().slice(0, 24)}"`);
  });
  return [...new Set(out)];
}
async function obscured(pg) {
  let n = 0; const ex = [];
  for (const k of [...Array(120).fill('Tab'), ...Array(120).fill('Shift+Tab')]) {
    await pg.keyboard.press(k);
    const r = await pg.evaluate(() => {
      const a = document.activeElement, bar = document.querySelector('.topbar');
      if (!a || a === document.body || !bar || bar.contains(a)) return '';
      const r = a.getBoundingClientRect();
      const pts = [[r.left + 2, r.top + 2], [r.right - 2, r.top + 2], [r.left + 2, r.bottom - 2], [r.right - 2, r.bottom - 2], [(r.left + r.right) / 2, (r.top + r.bottom) / 2]]
        .filter(([x, y]) => y >= 0 && y < innerHeight && x >= 0 && x < innerWidth);
      return pts.length && pts.every(([x, y]) => { const e = document.elementFromPoint(x, y); return e && bar.contains(e); }) ? (a.id || a.className || a.tagName) + '' : '';
    });
    if (r) { n++; if (ex.length < 3) ex.push(r); }
  }
  return n ? [`${n} of 240 stops wholly under the top bar: ${ex.join(', ')}`] : [];
}

(async () => {
  const srv = await require('./serve.js')(root), U = (u) => `http://localhost:${srv.port}/${u}`;
  const b = await chromium.launch(), report = [];
  const add = (where, check, found) => { report.push({ where, check, found }); if (found.length) console.log(`FAIL ${where} ${check}: ${found.slice(0, 4).join(' | ')}`); };
  for (const [scheme, w] of [['light', 320], ['light', 390], ['dark', 390], ['light', 1440], ['dark', 1440]]) {
    const ctx = await b.newContext({ viewport: { width: w, height: 844 }, colorScheme: scheme }), pg = await ctx.newPage();
    const errs = []; pg.on('pageerror', (e) => errs.push(e.message));
    for (const [name, u] of PAGES) {
      const where = `${name} ${w} ${scheme}`;
      await pg.goto(U(u)); await pg.waitForTimeout(250);
      await pg.evaluate(() => document.querySelectorAll('details').forEach((d) => { d.open = true; }));
      await pg.waitForTimeout(100);
      add(where, 'axe', await axe(pg));
      add(where, '1.4.10 reflow', (await pg.evaluate(() => document.documentElement.scrollWidth > innerWidth)) ? ['page scrolls sideways'] : []);
      add(where, '2.5.8 target size', await pg.evaluate(smallTargets));
      if (u.length === 3) {   // a state page: the tray (phones) or the panel open
        await pg.goto(U(u)); await pg.waitForTimeout(250);
        if (w < 900) { await pg.click('#filters-toggle'); await pg.waitForTimeout(100); add(where + ' tray open', 'axe', await axe(pg)); await pg.keyboard.press('Escape'); }
        await pg.click('.card h3 button'); await pg.waitForTimeout(150); add(where + ' panel open', 'axe', await axe(pg));
      }
      if (scheme === 'light' && w !== 1440 || w === 1440 && scheme === 'dark') {
        await pg.goto(U(u)); await pg.waitForTimeout(250);
        add(where, '2.4.11 focus not obscured', await obscured(pg));
        await pg.goto(U(u)); await pg.waitForTimeout(250);
        await pg.addStyleTag({ content: SPACING }); await pg.waitForTimeout(200);
        add(where, '1.4.12 text spacing', [...(await pg.evaluate(() => document.documentElement.scrollWidth > innerWidth) ? ['page scrolls sideways'] : []), ...await pg.evaluate(clipped)]);
      }
    }
    add(`${w} ${scheme}`, 'script errors', [...new Set(errs)]);
    await ctx.close();
  }
  await b.close(); srv.close();
  const fails = report.filter((r) => r.found.length);
  console.log(`${report.length} checks, ${fails.length} with findings`);
  if (outFile) fs.writeFileSync(outFile, JSON.stringify({ site: root, at: new Date().toISOString(), report }, null, 1));
})();
