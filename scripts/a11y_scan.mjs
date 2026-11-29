// Accessibility scan of the built site (2026-11-29). Serves a directory written by `cli.py export` on a local
// port, opens the index, one state page, About and one program page at phone and desktop width in light and
// dark, runs axe-core on each, and exits 1 on any serious or critical finding.
//
//   node scripts/a11y_scan.mjs --site site [--state md] [--port 4173] [--chromium /path/to/chrome]
//
// It needs `playwright` and `axe-core` resolvable from the working directory (CI installs both without saving
// them: the project stays Python-only). It only loads pages. Any request that is not to the local server is
// aborted, which also checks the site's own rule that its pages ask nothing of anyone else.
//
// An automated scan finds a minority of real barriers (contrast, missing names, bad ARIA). It cannot judge
// reading order, keyboard traps or whether a label makes sense. The About page's statement says the same.

import { createServer } from "node:http";
import { readFile, readdir, stat } from "node:fs/promises";
import { createRequire } from "node:module";
import path from "node:path";

const require = createRequire(path.join(process.cwd(), "package.json"));
const { chromium } = require("playwright");
const AXE_PATH = require.resolve("axe-core/axe.min.js");

function arg(name, fallback) {
  const i = process.argv.indexOf(`--${name}`);
  return i > 0 && process.argv[i + 1] ? process.argv[i + 1] : fallback;
}
const site = path.resolve(arg("site", "site"));
const state = arg("state", "md");
const port = Number(arg("port", "4173"));
const executablePath = arg("chromium", undefined);

const TYPES = { ".html": "text/html; charset=utf-8", ".css": "text/css", ".js": "text/javascript", ".json": "application/json",
  ".xml": "application/xml", ".png": "image/png", ".woff2": "font/woff2", ".ics": "text/calendar" };

const server = createServer(async (req, res) => {
  try {
    let file = path.join(site, decodeURIComponent(new URL(req.url, "http://x").pathname));
    if (!file.startsWith(site)) throw new Error("outside the site");
    if ((await stat(file)).isDirectory()) file = path.join(file, "index.html");
    res.writeHead(200, { "content-type": TYPES[path.extname(file)] || "application/octet-stream" });
    res.end(await readFile(file));
  } catch {
    res.writeHead(404).end("not found");
  }
});
await new Promise((ok) => server.listen(port, "127.0.0.1", ok));

// one program page: the first in p/ by name, so the scan is the same from run to run on the same build
const programs = (await readdir(path.join(site, "p"), { withFileTypes: true })).filter((d) => d.isDirectory()).map((d) => d.name).sort();
const PAGES = ["/", `/${state}/`, "/about/"].concat(programs.length ? [`/p/${programs[0]}/`] : []);
const VIEWS = [{ name: "phone", width: 390, height: 844 }, { name: "desktop", width: 1440, height: 900 }];
const BLOCKING = new Set(["serious", "critical"]);
const base = `http://127.0.0.1:${port}`;

const browser = await chromium.launch(executablePath ? { executablePath } : {});
let blocking = 0, lesser = 0, outside = 0;
try {
  for (const view of VIEWS) for (const scheme of ["light", "dark"]) {
    const context = await browser.newContext({ viewport: { width: view.width, height: view.height }, colorScheme: scheme });
    await context.route("**/*", (route) => {
      if (route.request().url().startsWith(base)) return route.continue();
      outside += 1;
      console.log(`  request outside the site, aborted: ${route.request().url()}`);
      return route.abort();
    });
    for (const p of PAGES) {
      const page = await context.newPage();
      const response = await page.goto(base + p, { waitUntil: "networkidle" });
      if (!response || response.status() !== 200) { console.log(`FAIL ${p}: HTTP ${response && response.status()}`); blocking += 1; continue; }
      await page.addScriptTag({ path: AXE_PATH });
      const result = await page.evaluate(() => window.axe.run(document, { runOnly: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] }));
      const bad = result.violations.filter((v) => BLOCKING.has(v.impact));
      lesser += result.violations.length - bad.length;
      console.log(`${bad.length ? "FAIL" : "ok  "} ${view.name} ${scheme} ${p} (${result.violations.length} findings, ${bad.length} serious or critical)`);
      for (const v of result.violations) {
        console.log(`  [${v.impact}] ${v.id}: ${v.help} (${v.nodes.length} elements)`);
        for (const n of v.nodes.slice(0, 3)) console.log(`      ${n.target.join(" ")}  ${(n.failureSummary || "").split("\n").slice(1, 2).join(" ").trim()}`);
      }
      blocking += bad.length;
      await page.close();
    }
    await context.close();
  }
} finally {
  await browser.close();
  server.close();
}
console.log(`\n${PAGES.length} pages x ${VIEWS.length} widths x 2 schemes: ${blocking} serious or critical, ${lesser} lesser, ${outside} requests outside the site`);
process.exit(blocking || outside ? 1 : 0);
