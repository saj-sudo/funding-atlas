// Draws each program's link-preview image (2026-11-29). The export writes og/manifest.json (one card per image name)
// and the site image under every name; this replaces each with web/og.html drawn for its card, 1200 by 630.
// An image already drawn on the last build (the previous gh-pages og/, passed as the cache) is copied, not redrawn,
// since its name is a hash of what it shows. A card that fails keeps the site image: a page never loses its picture.
// Usage: node scripts/og/render.js <built site dir> [cache dir: the last build's og/]
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), crypto = require('crypto');
const site = path.resolve(process.argv[2] || 'site'), cache = process.argv[3] ? path.resolve(process.argv[3]) : null;
const og = path.join(site, 'og'), template = path.resolve(__dirname, '../../web/og.html');
const sha = (f) => crypto.createHash('sha256').update(fs.readFileSync(f)).digest('hex');
const placeholder = sha(path.resolve(__dirname, '../../web/share.png'));

(async () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(og, 'manifest.json'), 'utf8'));
  const keys = Object.keys(manifest), todo = [];
  let copied = 0, drawn = 0, failed = 0;
  for (const k of keys) {
    const c = cache && path.join(cache, `${k}.png`);
    if (c && fs.existsSync(c) && sha(c) !== placeholder) { fs.copyFileSync(c, path.join(og, `${k}.png`)); copied++; } else todo.push(k);
  }
  if (todo.length) {
    const browser = await chromium.launch();
    const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
    await page.goto('file://' + template);
    await page.evaluate(() => document.fonts.ready);
    for (const k of todo) {
      try {
        await page.evaluate((card) => window.draw(card), manifest[k]);
        await page.screenshot({ path: path.join(og, `${k}.png`), clip: { x: 0, y: 0, width: 1200, height: 630 } });
        drawn++;
      } catch (e) { failed++; console.error(`${k}: ${e.message}`); }
    }
    await browser.close();
  }
  console.log(`link previews: ${keys.length} cards, ${copied} kept from the last build, ${drawn} drawn, ${failed} left as the site image`);
})().catch((e) => { console.error(e); process.exit(1); });
