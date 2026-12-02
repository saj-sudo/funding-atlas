# funding-atlas

A jurisdiction-indexed registry of public funding programs with change detection, and a navigator site on top.
What it is and the record model: [docs/SPEC.md](docs/SPEC.md). Plan and decisions: [docs/ROADMAP.md](docs/ROADMAP.md).
How to work in the repo: [CLAUDE.md](CLAUDE.md).

**Live site:** https://saj-sudo.github.io/funding-atlas/ (one page per state; Maryland is the one with state sources).

```
uv sync
uv run python cli.py init-db
uv run python cli.py run grants_gov --limit 25
uv run python cli.py run sam_assistance_listings --limit 25   # full run: ~2,900 listings, 15 to 30 min cold, ~3 requests warm
uv run python cli.py run md_dhcd                              # Maryland DHCD: ~200 page fetches, about 2 minutes
uv run python cli.py run md_commerce                          # Maryland Commerce: ~40 pages, under a minute
uv run python cli.py run md_mht                               # Maryland Historical Trust: ~35 pages, under a minute
uv run python cli.py run md_mea                               # Maryland Energy Administration: 5 indexes + ~35 pages, under a minute
uv run python cli.py run md_dnr                               # Maryland DNR: 1 index + ~22 pages, under a minute
uv run python cli.py run md_mdem                              # Maryland Department of Emergency Management: the grant roster + 4 pages, seconds
uv run python cli.py run md_mdot                              # Maryland MDOT: three hand-listed pages (Bikeways, Urban Tree, TOD Fund), seconds
uv run python cli.py run md_mde                               # Maryland MDE: MWIFA's index + 6 program pages, seconds
uv run python cli.py run pa_grants                            # Pennsylvania pa.gov grants index: 4 search pages + ~377 detail pages, about 10 minutes
uv run python cli.py run wv_grants                            # West Virginia grants.wv.gov: one JSON request, ~124 items, seconds
uv run python cli.py run ca_grants                            # California Grants Portal: one CSV from data.ca.gov, ~2,025 rows, seconds
uv run python cli.py run il_csfa                              # Illinois CSFA opportunity list: 1 list + ~70 native pages + ~88 AmpliFund pages, about 90 seconds
uv run python cli.py run webgrants                            # WebGrants storefronts (Iowa, Montana Agriculture, Montana FWP): 3 lists + ~40 detail pages, under a minute
uv run python cli.py run nj_dca_sage                          # New Jersey DCA SAGE: one page, ~10 RFPs, seconds
uv run python cli.py run tx_egrants                           # Texas Governor eGrants: Funding Sources + Active page + 6 archive pages, ~147 rounds, seconds
uv run python cli.py run va_dcjs                              # Virginia DCJS: 1 view + ~58 program pages, under a minute
uv run python cli.py run va_dhcd                              # Virginia DHCD: a crawl of 3 sections, ~90 pages, under a minute
uv run python cli.py run va_dcr                               # Virginia DCR: six recreation and land conservation grant pages, seconds
uv run python cli.py run va_vdot                              # Virginia VDOT Local Assistance: 1 index + 6 program pages, seconds
uv run python cli.py run de_dnrec                             # Delaware DNREC Environmental Finance: 12 program pages, seconds
uv run python cli.py run de_dema                              # Delaware DEMA: one grants page and its preparedness tab, seconds
uv run python cli.py run de_deldot                            # Delaware DelDOT: TAP and Safe Routes to School, seconds
uv run python cli.py run de_dsha                              # Delaware State Housing Authority: six Build & Develop pages, seconds
uv run python cli.py run ma_onestop                           # Massachusetts Community One Stop for Growth: 1 index + 9 program pages + MassDevelopment's, seconds
uv run python cli.py run or_biz                               # Business Oregon: 1 index + about 100 program pages, under a minute
uv run python cli.py run nc_grants                            # North Carolina seed list: nc.gov's grant table, one page, ~75 programs, seconds
uv run python cli.py run wa_fund_directory                    # Washington seed list: the Treasurer's Fund Directory, 1 landing + 6 topic pages, ~128 programs, seconds
uv run python cli.py run ny_sfs                               # New York SFS Grant Opportunity Portal: 1 search + 2 posts per open row + the closed search, ~260 rounds, under a minute
uv run python cli.py diff
uv run python cli.py aln 97.106                               # one listing + the opportunities that cite it
uv run python cli.py export                                   # site/: the navigator (index + 51 state pages)
python -m http.server --directory site                        # then open http://localhost:8000/md/
sqlite3 atlas.db "SELECT * FROM v_aln_coverage;"              # how many opportunities resolve to a listing
sqlite3 atlas.db "SELECT * FROM v_navigator_program;"         # every state page as data
```

Connectors: `grants_gov` (federal notices), `sam_assistance_listings` (the program catalog underneath them,
joined by ALN through `v_opportunity_listing`), three Maryland agencies on the state's Drupal platform (`md_dhcd`,
`md_commerce`, `md_mht`, sharing `connectors/maryland_drupal.py`: sitemap enumeration, lastmod refetch gate, page
parsing, applicant tagging) and four on its SharePoint theme (`md_mea`, `md_dnr`, `md_mdem`, `md_mde`, sharing
`connectors/maryland_sharepoint.py`: index-page enumeration, text-hash change signal, block-level page reading), `md_mdot`
(three hand-listed MDOT pages), and
`pa_grants`, the first state outside Maryland: Pennsylvania's pa.gov grants index (a Coveo search index plus one JSON
record per grant page, 377 grants from 17 agencies with a labelled status), and `wv_grants`, West Virginia's grants portal
read through its JSON API (one request, 124 items, status from the page's own date rule), and `ca_grants`, the California Grants Portal's
daily open-data CSV (one file, about 2,025 grants with a labelled status), and `il_csfa`, Illinois's Catalog of State Financial Assistance (the list of
rounds posted now, about 125 rows; the native ones read with their program's eligibility, the GMS ones with their AmpliFund page), and `webgrants`, the one vendor platform with a public
listing in two states: the WebGrants storefronts of Iowa and Montana's agency hosts (the state is configuration; about 40 rounds), and
`tx_egrants`, the Texas Governor's eGrants announcements (the Active page plus the archive, about 147 rounds, each stating who may apply), and
`nj_dca_sage`, New Jersey DCA's public SAGE list (one page, about 10 RFPs), and `ny_sfs`, New York's SFS Grant Opportunity Portal
(PeopleSoft, read through its own form posts: about 30 open rows with an abstract each, plus the closed grid), and Virginia's and
Delaware's municipal agencies (`va_dcjs`, `va_dhcd`, `va_dcr`, `va_vdot`; `de_dnrec`, `de_dema`, `de_deldot`, `de_dsha`; the hand-listed
ones on `connectors/hand_list.py`), and `ma_onestop`, Massachusetts's Community One Stop for Growth (fourteen capital grant programs
under one application and one round, read from the One Stop page and each program's page), and `or_biz`, Business Oregon's
Programs page (about a hundred programs, each read from its own page; most are `unknown` with the cycle sentence kept). Each
connector keeps only its own status rules. Docs per connector and per shared base are in `docs/connectors/`; GOCPP is
surveyed there too, and stopped on its robots.txt.

## The site

`cli.py export` builds `site/` (gitignored) from four views in migrations 0005 and 0006: `v_navigator_program` (every open or
forecasted program a local government can apply to, any state), `v_navigator_between` (its collapsed appendix: closed or
past-deadline state programs within 15 months of their last deadline, for the next round), `v_navigator_change` (the
change log) and `v_navigator_coverage` (what was read per state). Each page embeds its own data as JSON and
shares `app.css`, `app.js` and, on state pages, `federal.js`, all written beside the pages and loaded from the same origin: no
external requests. A saved copy of the whole `site/` folder still works offline; a single page on its own no longer does.
Every listed program also has a page of its own at `p/<slug>/` (beside its Atom feed, `p/<slug>.xml`), and `sitemap.xml` lists every page.
The page markup, stylesheet and script live in `web/`; `scripts/build_site.py` only queries SQL and fills them in.

Hosting is GitHub Pages from the `gh-pages` branch. `.github/workflows/site.yml` runs daily: it restores `atlas.db`
from `gh-pages`, runs every connector (a failing source is logged, not fatal), rebuilds the site, and force-pushes
`site/` plus a vacuumed, gzipped copy of the database as a single orphan commit. A push to `main` rebuilds from the stored
database without touching the sources. Nothing generated is committed to `main`. One-time setup: in the repository's
Settings, Pages, set the source to "Deploy from a branch", branch `gh-pages`, folder `/ (root)`.

Every page has its change log as a feed beside it: `/md/feed.xml` (Atom, for a feed reader, Outlook or Slack's RSS app)
and `/md/changes.json` for each state, `/feed.xml` and `/changes.json` for every source. An entry is one logged change
(added, changed, no longer listed) on a program a local government could apply to, with the same wording as the
page's Changes tab; entry ids are permanent, so a reader never re-announces one.

Each state also has `/md/summary.json`: how many programs are open, by category, and the nearest stated deadlines,
for another site to read without parsing the page (`docs/summary_json.md`).

The database behind the live site is downloadable at `/atlas.db.gz` on the site (SQLite; about 84 MB unpacked today, most of it the raw payloads that let warm runs skip unchanged records).

An assistant can read the same database through a small read-only MCP server that runs on your machine:
`uv run --group mcp python cli.py mcp` (four tools: find programs, one program, recent changes, coverage; setup in
`docs/mcp.md`).

## Licenses

Code: MIT ([LICENSE](LICENSE)). Records and exports: Open Database License ([LICENSE-DATA](LICENSE-DATA)).
