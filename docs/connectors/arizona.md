# Arizona's agency pages: survey (12.6j fallback, 2026-11-17)

Arizona has no public state index (`docs/surveys/state_portals.md`: the Grants Network is a login). Surveyed after
Tennessee was walled (`docs/connectors/tennessee.md`), read-only, the connectors' User-Agent, one `robots.txt` and at most
two pages a host, 3 s apart. The five walled hosts were then probed once each from the Actions runner (`probe-hosts` run
4, `AZ-*` keys in `scripts/probe_hosts.py`).

| Agency | Host | robots | Development proxy | Actions runner | Verdict |
|---|---|---|---|---|---|
| Department of Housing (CDBG) | `housing.az.gov` | not served (challenge) | Cloudflare challenge | Cloudflare challenge | **blocked** |
| Transportation (ADOT) | `azdot.gov` | not served (challenge) | Cloudflare challenge | Cloudflare challenge | **blocked** |
| Emergency and Military Affairs (DEMA) | `dema.az.gov` | not served (challenge) | Cloudflare challenge | Cloudflare challenge | **blocked** |
| Commerce Authority | `www.azcommerce.com` | not served (challenge) | Cloudflare challenge | Cloudflare challenge | **blocked** |
| Water Infrastructure Finance Authority (WIFA) | `www.azwifa.gov` | **`ClaudeBot: Disallow: /`** (Content-Signal `ai-train=no`); `User-agent: *` allowed | 200 (2026-11-17); **Cloudflare challenge (2026-12-01)** | not probed (`AZ-WIFA` added 2026-12-01) | ~~**not read**, the ADECA rule~~ **readable under the robots rule (2026-12-01), but walled from the development proxy**: not built (see "WIFA (2026-12-01)" below) |
| State Parks and Trails, WebGrants storefront | `www.azparkgrants.com` | not served (challenge) | Cloudflare challenge | Cloudflare challenge | **blocked** (would have been one line in `connectors/webgrants.py`) |
| State Parks and Trails, program pages | `azstateparks.com` | `User-agent: * / Disallow:` | 200 (nginx) | not probed | **readable** |

## What State Parks would give

The grants hub (`/grants`) links seven program pages: LWCF (`/lwcf-grants`), Competitive LWCF / ORLP
(`/competitive-LWCF-grants`), OHV (`/off-highway-vehicle-fund-grants`), the Route 66 Historic Revitalization Grant,
RTP (`/recreational-trails-program-grants`), SLIF (`/state-lake-improvement-fund-grants`) and the Heritage Fund. Each page
carries labelled lines: "Available Funds: $1,820,000", "Eligible Applicants: Federal, State, Local, County, and Tribal
Governments and Non-Profits are eligible to apply", "Eligible Projects: ...". **No page states a round**: the hub says
"Grant opportunities are available throughout the year. For timing, please register in Webgrants", and the WebGrants
storefront is walled. So every record would be `unknown` ("Status not confirmed"), as most of South Dakota's are.

## Scope (Saj, 2026-11-17: build State Parks), one record per program page

Surveyed: eight program pages. Built: five. **Left out while they state "Available Funds: $0 (Arizona State Parks and Trails
did not receive any additional FY27 ... funds ...)"**: SLIF and both Heritage Fund pages (the Missouri funds-exhausted rule;
commented lines in `PAGES`, restored when the FY28 pages name an amount). The eight: LWCF (`/lwcf-grants`), Competitive LWCF, ORLP/RARI
(`/competitive-LWCF-grants`; NPS's national competition, in as Missouri's ORLP is), OHV (`/off-highway-vehicle-fund-grants`),
RTP (`/recreational-trails-program-grants`), SLIF (`/state-lake-improvement-fund-grants`), the Heritage Fund
(`/heritage-fund-grants`), Historic Preservation Heritage Grants (`/heritage-fund-historic-preservation-grants`) and the
Route 66 Historic Revitalization Grant (`/route-66-historic-revitalization-grant`; nonprofits, local governments, tribes
and businesses: in, the tagger decides). Out: workshops, how to apply, awarded projects (no program).

## Field mapping

The agency-page table in `connectors/hand_list.py`, with a reader of this module's own (no other Arizona agency is read):

- **Text**: the `div.content.container .col-md-12` column; the grants submenu is a `nav` and is dropped. The read stops at
  the `h2` "Start Here Before You Apply" (an accordion of manuals, maps and tools, then the apply link). The FAQ and
  contact line ("Have questions about eligibility ...") is dropped.
- `name`: the column's first `h2` (the page has two `h1`s, the first the site logo).
- `status`: `unknown` on every page today; no page states a round ("For timing, please register in Webgrants").
- `eligibility_text` and applicants: the "Eligible Applicants:" item of the labelled list.
- `funding_source`: the shared `funding_source_for` (RTP names FHWA, LWCF the federal fund; SLIF, OHV and Heritage are
  state funds).
- "Available Funds: $1,820,000" is not parsed: the amount parser stays deferred until its third case (roadmap); the line
  stays in the stored text.

## Sample of the raw data (RTP, 2026-11-17)

```
h2  Recreational Trails Program (RTP) Grants
p   The Recreational Trails Program (RTP) is a federal-aid assistance program ... returned to the states through the
    Federal Highway Administration (FHWA) to provide grants for a wide variety of trail projects. ...
li  <b>Available Funds:</b> $1,820,000
li  <b>Eligible Applicants:</b> Federal, State, Local, County, and Tribal Governments and Non-Profits are eligible to apply
li  <b>Eligible Projects:</b> Trail construction/maintenance, trail facilities (trailheads, restrooms, parking), and trail education.
p   Have questions about eligibility or the application process? Consult this helpful FAQ document ...   (dropped)
h2  Start Here Before You Apply   (the read stops)
```

## Implemented (2026-11-17)

`connectors/az_parks.py`, the reader of its own (title from the page's last `h1`, since two pages open with a question as
their first `h2`; the read also stops at Route 66's "Frequently Asked Questions"). `scripts/probe_arizona.py` saved the
fixtures. First live run on a copy of the restored database: **5 added, 0 errors**; second run **0 changed**.

| Record | Status on 2026-11-17 | Applicants tagged | Source |
|---|---|---|---|
| LWCF Grants | unknown (no round stated) | municipality, county, tribe | pass_through (the hub's sentence) |
| Competitive LWCF Grants (ORLP/RARI) | unknown: "typically in June and closing in October" (kept, no year) | municipality, county, tribe, state, special district | pass_through (NPS) |
| Off Highway Vehicle Fund Grants | unknown | municipality, county, state, nonprofit | direct (the state OHV fund) |
| Recreational Trails Program (RTP) Grants | unknown | municipality, county, state, tribe, nonprofit | pass_through (FHWA) |
| Route 66 Historic Revitalization Grant | unknown: "Pre-Application due Friday, November 6, 2026" (past; final applications due 2026-11-23, but only after a pre-application) | municipality, county, tribe, nonprofit, business | pass_through (NPS's Paul Bruhn grant) |

The Arizona page: 0 open, 4 under "Status not confirmed", Route 66 under "Closed recently". No script errors, no sideways
scroll at 390px, light and dark.

**Shared rule** (`connectors/text.py`): "Local" inside a list that ends in "Governments" tags municipality and county (RTP's
"Federal, State, Local, County, and Tribal Governments"). Measured: 17 tag moves of 7,796 stored records, all closed
California CDFA rounds that say "local, state, and federal government entities" (correct readings), 0 other hash moves; 1 of
212 fixture records (RTP). Kept at Saj's word.

### Gaps and follow-ups

- SLIF and both Heritage Fund pages: restore their `PAGES` lines when the FY28 pages name an amount.
- Round dates live in the WebGrants storefront (walled): a page that never dates its round stays `unknown`.
- Housing (CDBG), ADOT (TA, safety), DEMA (mitigation) and Commerce are Arizona's municipal core and are all walled; WIFA
  disallows `ClaudeBot`. Reopen only if a runner probe gets through or the state gives permission. (WIFA: the `ClaudeBot`
  reason is superseded 2026-12-01 by the robots rule; it is now walled by Cloudflare instead, see below.)

# WIFA (2026-12-01): reopened by the robots rule, walled by Cloudflare

Reopened by the robots rule of 2026-12-01 (Start here, decisions log): the registry's reader (`funding-atlas/0.1
(+https://github.com/saj-sudo/funding-atlas)`) is bound by `User-agent: *` and by groups that name it, not by a group for an
AI-training crawler. The 2026-11-17 verdict above ("not read, the ADECA rule") is superseded. Wanted: the Clean Water and
Drinking Water SRF loans, the technical assistance grants and any other financing a city, town, county or district applies to.

**robots.txt, re-read 2026-12-01** (200, served by Cloudflare, `cf-mitigated: challenge` in its headers but the file in the
body). Cloudflare's managed file, the same as ARDOT's (`docs/connectors/arkansas.md`). In substance:

```
User-agent: *
Content-Signal: search=yes,ai-train=no,use=reference
Allow: /

# Training crawlers
User-agent: Amazonbot / Applebot-Extended / Bytespider / CCBot / ClaudeBot / Diffbot / Google-Extended / GPTBot /
            anthropic-ai / Claude-Web / cohere-ai / meta-externalagent / ... / CitibotSiteCrawler
Disallow: /                      (31 groups, 32 agents: the two Awario agents share one)
```

No group names `funding-atlas`; the `*` group allows everything, and `scripts/robots_audit.py`'s `refused()` allows the home
page, the sitemap and a program path. The `ClaudeBot`, `anthropic-ai` and `Claude-Web` groups are training crawlers' and do
not bind the reader. **The `Content-Signal` line does not bind it either**: `ai-train=no` reserves training or fine-tuning
AI models, and the registry trains nothing; it builds an index of program pages that links back to each (`search=yes`).
`ai-input` is not set (the file's own clause (c): neither granted nor restricted). No `Crawl-delay`.

**The pages: a Cloudflare challenge.** Every page request answered `403` with `cf-mitigated: challenge` and "Just a
moment..." (a script challenge), with the connectors' User-Agent through httpx, 3 s apart: `https://www.azwifa.gov/` (four
times, once with curl), `/sitemap.xml`, `/wp-sitemap.xml` and `https://azwifa.gov/`. Nine requests in all, `robots.txt` twice. On
2026-11-17 the same home page answered 200 through the same proxy, so the challenge is new (or address-dependent); no page
of the site was saved then. The CMS is unknown: no page body was served.

**Verdict: not built.** No page text was read, so there is no sample of the raw data and no field mapping; nothing is
invented. The CLAUDE.md rule applies: a source that walls the reader is recorded and the session stops; no headless browser.
`scripts/probe_hosts.py` now lists the home page as `AZ-WIFA`, so the next `probe-hosts` run from the Actions runner
(`states: AZ-WIFA`, which saves the bodies) shows whether the runner gets through, as ARDOT's Cloudflare front lets it.

**If the runner gets a 200**: a build session surveys the program pages from the saved bodies (the keep rule of 12.11: a page
is built only when it names a local applicant), writes the field mapping here, and builds `az_wifa` on `AgencyPageConnector`
(SRF loans as `loan`; status only from what a page says; dates only with a year). Fixtures would have to be saved through the
runner too (`scripts/probe_arizona.py` cannot reach the site from here). **If the runner is challenged as well**: WIFA joins
Housing, ADOT, DEMA and Commerce as walled for good (the GOCPP rule), unless the authority allows the reader.

## State Parks walled from the runner (2026-12-02)

The first daily run with fallback counts (migration 0017; 2026-12-02 07:18 UTC, run 46828045340) served all five
`az_parks` records from stored copies: `lwcf`, `competitive-lwcf`, `ohv`, `rtp` and `route-66` each answered 403.

- **From the cloud container** (2026-12-02): `robots.txt` (`User-agent: *` / `Disallow:`) and the pages answer 200,
  `server: nginx`.
- **From the Actions runner** (`probe-hosts` run 46901940164, `AZ-PARKSPAGES`, added for this; the older `AZ-PARKS`
  entry is the WebGrants storefront): `robots.txt` and both pages tried answer **403 from `server: CloudFront`**, an
  HTML error page before the site is reached. The block sits in the CDN in front of the site and refuses the runner's
  network, not our agent: the same User-Agent gets the site from another network.

Read the same way as Tennessee (Saj, 2026-12-02: probe, then decide): the records stay, served from their stored
copies and counted as such on every run; watch `run.fallback_count` for a week; still 403 on or after 2026-12-09 means
walled for good under the 12.6j rule, put to Saj (drop the reader, keep the records, or ask Arizona State Parks).


## A week of fallback counts: kept (2026-12-09)

Daily runs 2026-12-02 to 12-08, from `run.fallback_count` (migration 0017): `az_parks` answered 403 from CloudFront on all 5 pages on 6 runs and read cleanly on 12-06. The block is intermittent and
depends on the runner's network, so the reader stays (Saj, 2026-12-09): its records refresh on the days a runner gets
through and are counted as stored copies on the others. The 12.6j rule is amended in the decisions log: a reader is
walled only after a full week with no clean read.
