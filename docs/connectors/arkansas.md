# Arkansas's agency pages: survey, scope and field mapping

Milestone 12.6h, the seventh agency state in the 12.6 cost ranking (after Vermont, Connecticut, North Dakota, Kentucky,
Missouri and Nebraska). Written 2026-11-14 from a read-only survey of the candidate agencies' hosts and pages, before any
parser. Arkansas has no state index (`docs/surveys/state_portals.md`: "none found"), so this is an agency state. Agencies
are built one at a time, each its own commit; this doc grows with them.

## Survey (2026-11-14, the connectors' own User-Agent, one GET per page, the robots file's delay where it sets one)

| Agency | Host | CMS | robots | Verdict |
|---|---|---|---|---|
| Agriculture, Natural Resources Division (the former ANRC: water and wastewater financing, dam safety, Section 319) | `agriculture.arkansas.gov` | the state's WordPress (Elementor, Yoast; shared post types `alert-banner`, `dashboard-info-panel`) | `User-agent: *`, only `/wp-content/uploads/` disallowed | **build** |
| Emergency Management (ADEM, a division of Public Safety) | `dps.arkansas.gov/emergency-management/adem/grants-funding/` | the same state WordPress | `User-agent: *` open, **`Crawl-delay: 10`** | **build**, ten seconds between GETs |
| Office of Outdoor Recreation (Parks, Heritage and Tourism) | `adpht.arkansas.gov/office-of-outdoor-recreation/arkansas-outdoor-grants/` | the same state WordPress (its body is a Dynamic Content for Elementor widget, not the theme's post-content widget) | `User-agent: *` open, **`Crawl-delay: 10`** | **build**, ten seconds between GETs |
| Economic Development Commission (AEDC: CDBG, Rural Services, Site Development) | `www.arkansasedc.com` | Sitefinity 15.2 (bare `div`s for paragraphs inside `.page-content`) | `User-agent: *`; disallows one loan page and `/_self` | **build**, its own reader (no second Sitefinity agency) |
| Transportation (ARDOT: TAP, RTP, Safe Routes) | `ardot.gov` | the same state WordPress (Hello Elementor, the child theme `hello-theme-child-master`, the theme's post-content widget; seen 2026-12-01) | **`ClaudeBot: Disallow: /`** (with a list of AI crawlers); `User-agent: *` allowed, a trailing `Crawl-delay: 10` | ~~**not read**, the ADECA rule (decision 2026-10-18), as Nebraska's Game and Parks and NIFA~~ **readable under the robots rule (2026-12-01)**, built: `ar_ardot` (see "ARDOT (2026-12-01)" below) |
| Energy and Environment (ADEQ) | `adeq.state.ar.us`; `energy.arkansas.gov` redirects to the `portal.arkansas.gov` home page | | open | **defer**: the home page links one fund, the petroleum storage tank trust fund (tank owners, not local governments); no grants page found |
| Heritage (historic preservation, county courthouse restoration grants) | `www.arkansasheritage.com` | not surveyed further | no robots file | **follow-up**: county courthouse grants name counties; a session of its own if a reader asks |

Three of the four built agencies run one WordPress platform, so Arkansas gets a base: `connectors/arkansas_wordpress.py`
(the third-case rule: three agencies on one platform force it). The page's `h1` on Agriculture's pages is the division
("Natural Resources") and ADEM's pages have none, so the title is the `<title>` tag with its " - site name" cut.

## Candidate programs and scope calls (each one line in a module's `PAGES`)

**Agriculture** (`ar_anrd`, three records)

- **Water and Wastewater Funding**, one record, `loan`. One page covers five funds (CWSRF, DWSRF, the Water Development
  Fund, the Water, Sewer and Solid Waste Fund, the General Obligation Bond Program) with one applicant list, one
  application process and one status line; its `h3` sections are rate tables, not programs, so it is not split. Status from
  the page's own "Application Status" paragraph: "Applications for Arkansas Department of Agriculture funding are currently
  closed." The Project Priority List table ("Noon, November 16, 2026") is a list-ranking deadline in a table, not an
  application deadline, and table cells are not read. `direct`: the page says "state and federal programs" without naming
  the federal funder (the Missouri and Nebraska CWSRF rule).
- **High Hazard Potential Dam Grant**, `pass_through` (FEMA, named). No round: "funding timelines are determined
  annually", so `unknown`. Applicants are a paragraph under "Eligible Applicants" (State, County and Municipal governments,
  special purpose districts, 501(c)(3) nonprofits).
- **Section 319 Nonpoint Source grants**, from the Nonpoint Source Management page, `pass_through` ("federal funding
  through the Environmental Protection Agency"). The annual timeline names months with no year: `unknown`.
- Out: the department's `/resources/grants/` page (specialty crops, farmers, food systems: producers and processors, all
  closed); the Agricultural Water Quality Loan Program (farmers); tax credits.

**Emergency Management** (`ar_adem`, four records)

- **Hazard Mitigation Grant Program** (its own page), `pass_through`.
- The **Hazard Mitigation Grants** page holds three things under `h2`s: the **State of Arkansas Hazard Mitigation Grant
  Program** (state money, 75/25, Notices of Intent "May 26, 2026 through June 15, 2026" for FY2027) and **BRIC**, one record
  each through `SPLITS`; the Shelter Rebate section ("ended in 2016") and its HMGP section (the same program as the HMGP
  page) are tails that belong to no record. The state program keeps the page's own `source_id`.
- **Homeland Security Grant Program**, `pass_through`, `closed` ("not accepting additional applications").
- Out: EMPG (the page is a list of quarterly forms, no program text), NEHRP and EHP (links to FEMA), the Non-Profit
  Security Grant (nonprofits), FY26 SBSRF (two links and "CLOSED", no applicant named), Pre-Disaster Mitigation (FEMA
  replaced PDM with BRIC; the page describes the retired program), the DPS Public Safety Equipment Grant ("will not be
  funded for Fiscal Year 2026"; reopen if it is funded).

**Outdoor Recreation** (`ar_ooo`, three records)

- **Outdoor Recreation Matching Grants**, **FUN Park Grants**, **Trails for Life** (the Great Strides grant): one page
  each, each opening with "Opens: May 1, 2026 Due: August 28, 2026" (Trails: March 9 to June 30, 2026), then a list whose
  first item is "Eligible applicants: ...". All three windows have passed: `unknown`, the window kept. `direct`.
- Not read: the index page (it repeats the three programs' lists), the FAQ page.

**AEDC** (`ar_aedc`, five records)

- **Community Development Block Grant** (ACEDP), one record, `pass_through` (HUD). Applicants from "Who is eligible?";
  deadlines sit in the guidelines PDF, so `unknown`. The page's CAPER notice at the top, the plan and report lists, the
  CDBG-DR history (ADFA runs DR now) and the quarterly report lists are not program text: the CAPER lines are dropped and
  the read stops at "Administrative Procedures Manual".
- **Arkansas Site Development Program**: cities, towns and counties, economic development organizations, chambers of
  commerce; "Applications Close: November 6, 2026, 5pm CT" has passed: `unknown`, the date kept.
- Rural Services: **Rural Community Grant** (towns under 3,000, 50/50 match; "Fiscal Year 2027 Deadlines are: Cycle I -
  August 13, 2026 Cycle II - March 11, 2027"), **Rural Services Block Grant** (towns under 3,000, 51% LMI; deadline October
  16, 2026), **Wildlife Education Grant** (K-12 schools and conservation districts; deadline November 12th, 2026). Their
  pages have no `h1`; names are set in the module.
- Out: the EDA Statewide Planning Grant (a one-time ARPA consultant study, sites not money), Arkansas Rural Connect (the
  2020 broadband program; the State Broadband Office runs broadband now), CDBG-DR (ADFA's).

## Field mapping (the agency-page table in `connectors/hand_list.py`)

| Program field | From |
|---|---|
| `name` | `<title>` with " - Arkansas Department of ..." cut (WordPress), the `h1` (AEDC), or the module's `NAMES` |
| `summary` | the first paragraph that is not a status, deadline or metadata line |
| `status`, `opens_at`, `closes_at`, `closes_at_text` | `round_for`: a deadline still ahead, then closed wording, then a past deadline (`unknown`), then undated open wording |
| `eligibility_text`, `applicant_types` | list items under an eligibility label, applicant sentences anywhere, and (Arkansas base) each sentence of a paragraph under an eligibility heading, the DWEE rule |
| `funding_source` | the module's `FUNDING_SOURCES` where the page names the federal funder in words the shared regex does not know (EPA), else the shared rule |
| `funding_type` | the name's keyword, else `grant`; Water and Wastewater Funding is `loan` |

## Sample of the raw data

Agriculture's Water and Wastewater Funding page (`div.elementor-widget-theme-post-content`):

```
p   The Arkansas Department of Agriculture offers financial assistance through multiple state and federal programs. ...
p   <strong>Eligible Applicants:</strong>
li  Cities, towns, and counties
li  Rural development authorities and improvement districts
...
h3  Application Status
p   Applications for Arkansas Department of Agriculture funding are currently closed.
```

Outdoor Recreation's Matching Grants page (`div.elementor-widget-dyncontel-content`):

```
p   Opens: May 1, 2026 Due: August 28, 2026
li  Eligible applicants: All municipalities and counties in Arkansas
li  Maximum award: No maximum limit* ...
```

AEDC's Site Development page (`.page-content`, Sitefinity):

```
h3  Who can apply?
div   <p>Eligible applicants:</p>
ul    <li>Cities, towns, and counties in Arkansas</li> ...
h3  What sites are eligible for consideration?
div   Greenfield industrial sites
div   Minimum of 30 acres contiguous land
```

## Implemented (2026-11-14)

`connectors/arkansas_wordpress.py` (the base: `ArAgency`, the content widgets, `<title>` as the title, inline tags unwrapped
inside list items so a bold "Eligible applicants:" stays with its item, a paragraph under an eligibility heading read sentence
by sentence, a line a second widget repeats read once, footnote paragraphs starting with `*` dropped) and four modules:
`ar_anrd`, `ar_adem`, `ar_ooo` (both `DELAY_S = 10`, the robots files' `Crawl-delay`), `ar_aedc` (its own Sitefinity
reader: the first `.page-content`, a `div` with no block inside read as a paragraph, a list whose every item is one link
dropped, the CAPER notice dropped, the read stopped at "CONTACT US", "Administrative Procedures Manual" and "For Questions
Contact:"). First live runs on a copy of the restored database: **15 added, 0 errors**; second runs **0 changed**.
`scripts/probe_arkansas.py` saved the fixtures.

| Record | Status on 2026-11-14 | Applicants tagged | Source |
|---|---|---|---|
| Water and Wastewater Funding (`loan`) | closed: "Applications ... are currently closed." | municipality, county, special district | direct |
| High Hazard Potential Dam Grant Program | unknown | state, county, municipality, special district, nonprofit | pass_through |
| Section 319 Nonpoint Source Grant Program | unknown (timeline months, no year) | municipality, county, nonprofit | pass_through |
| Hazard Mitigation Grant Program | unknown | municipality, county | pass_through |
| State of Arkansas Hazard Mitigation Grant Program | unknown: NOI window 2026-05-26 to 2026-06-15, past | municipality, county, nonprofit | direct |
| BRIC | unknown | tribe ("local communities" is not a tag) | pass_through |
| Homeland Security Grant Program | closed: "not accepting additional applications" | none named | pass_through |
| Outdoor Recreation Matching Grants, FUN Park Grants | unknown: window 2026-05-01 to 2026-08-28, past | municipality, county | direct |
| Trails for Life Grants (Great Strides) | unknown: window 2026-03-09 to 2026-06-30, past | municipality, county | direct |
| Community Development Block Grant | unknown: deadlines are in the guidelines PDF | municipality, county | pass_through |
| Arkansas Site Development Program | unknown: opened 2026-08-25, closed 2026-11-06 | municipality, county | direct |
| **Rural Community Grant Program** | **open to 2027-03-11** (Cycle II; Cycle I, 2026-08-13, has passed) | municipality | direct |
| Rural Services Block Grant Program | unknown: deadline 2026-10-16, past | municipality | direct |
| Wildlife Education Grant Program | unknown: deadline 2026-11-12, past | school | direct |

The Arkansas page builds with one open state row (Rural Community Grant), four under "Status not confirmed" and seven under
"Closed recently"; no script errors and no sideways scroll at 390px.

### Shared changes (`connectors/hand_list.py`)

Each measured on its own: the database restored from `gh-pages` (7,734 stored records) re-normalized through
`scripts/measure_tagger.py` before and after, and the 143 fixture records of every other agency-page connector (Vermont,
Connecticut, North Dakota, Kentucky, Missouri, Nebraska) compared by `record_hash`. **Every change: 0 tag moves, 0 hash
moves, 143 of 143 fixtures identical.**

- `OPENS_RE` reads "Opens:" (Outdoor Recreation's "Opens: May 1, 2026 Due: August 28, 2026"; `opening()` already takes the
  date between the two words).
- `AGENCY_CLOSED_RE` reads "not accepting additional applications" and "not accepting new applications" (HSGP).
- `APPLICATION_RE` counts a Notice of Intent as the application stage, so the state mitigation program's "accepting Notices of
  Intent (NOI's) May 26, 2026 through June 15, 2026" is a window.
- `cycle_deadline`: a plural "Deadlines are:" over two or more dates gives the first one still ahead of the run date, or the
  last once all have passed (Rural Community Grant's two cycles). The singular word keeps the old rule.
- `BENEFITS_RE`, cut before tagging: "cities and counties may apply for projects that will benefit non-profit groups, for-profit
  companies, or LMI persons" tagged nonprofit and business on CDBG. Whom a project benefits does not apply.
- `APPLICANT_SENTENCE_RE`: "must be submitted by local governments ..." and "Applicants from incorporated towns ...".

### Gaps and follow-ups

- ~~**ARDOT is not read** (`ClaudeBot: Disallow: /`), so Arkansas's Transportation Alternatives, Recreational Trails and Safe
  Routes rounds are missing. Reopen only if ARDOT changes its robots file or gives permission.~~ Superseded 2026-12-01 by the
  robots rule (our reader is bound by `User-agent: *`, which allows it, not by the `ClaudeBot` group): built as `ar_ardot`;
  its own scope and gaps are in the ARDOT section below.
- The CDBG round's deadlines are in its guidelines PDF; the record stays `unknown` until the page states them.
- BRIC: FEMA ended the program in 2025; the page does not say so, and the registry stores what the page says.
- Not read, so neither in nor out: Heritage's county courthouse and historic preservation grants (`arkansasheritage.com`),
  Agriculture's "Water and Sewer Treatment Facility Grant Program (State Matching Grant)", named on the water page as
  coming, no page yet.

# ARDOT (2026-12-01): survey and field mapping

Reopened by the robots rule of 2026-12-01 (Start here, decisions log). Surveyed read-only with the connectors' User-Agent
(`funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)`), 10 s apart, pages saved under `/tmp/ardot/` and read from
disk: 22 requests (the robots file on both hosts, the home page, the Yoast sitemap index and page sitemap, the Local Programs
and Local Funding Opportunities hubs, and 15 program or division pages).

**robots.txt, re-read 2026-12-01** (200, served by Cloudflare; `www.ardot.gov` redirects to `ardot.gov`). A Cloudflare-managed
block, then Yoast's. In substance:

```
User-agent: *
Content-Signal: search=yes,ai-train=no,use=reference
Allow: /

# Training crawlers
User-agent: Amazonbot / Applebot-Extended / Bytespider / CCBot / ClaudeBot / ... / GPTBot / anthropic-ai / Claude-Web / ...
Disallow: /                      (one group each, 31 agents)

Crawl-delay: 10                  (after the last group, outside any `*` group)

User-agent: *                    (the Yoast block)
Disallow: /?s=  /page/*/?s=  /search/  /wp-json/  /?rest_route=
```

Under the rule, our reader is bound by the two `*` groups: everything is allowed except site search and the REST API
(`/wp-json/`), neither of which the connector touches; the `ClaudeBot`, `anthropic-ai` and `GPTBot` groups are training
crawlers' and do not bind it. `scripts/robots_audit.py`'s own `refused()` allows all four program pages and refuses
`/wp-json/`. The `Content-Signal` line (Cloudflare's) says `search=yes, ai-train=no, use=reference`: the registry builds an
index of program pages and links back to them, and trains nothing. The `Crawl-delay: 10` sits after the last training-crawler
group, so a strict parser gives it to that group; the module waits 10 s between GETs all the same, as `ar_adem` and `ar_ooo`
do.

**Platform.** The state's WordPress build, the same as Agriculture's and Outdoor Recreation's: Hello Elementor with the child
theme `hello-theme-child-master`, Elementor 4.3, Yoast 28.8, WP Rocket, behind Cloudflare. The page's text is the theme's
post-content widget (`.elementor-widget-theme-post-content`), server-rendered; the `<title>` is "<page> - Arkansas Department of
Transportation". No challenge or wall from here: every request answered 200 (one 404, an old Safe Routes path from the sitemap).
So ARDOT goes on the Arkansas base, `connectors/arkansas_wordpress.py` (`ArAgency`), in a module of its own, `ar_ardot`.

**Where ARDOT lists local funding.** The Local Programs Division's "Local Funding Opportunities" page
(`/divisions/local-programs/local-funding-opportunities/`) lists nine programs, each with a page: ACTSEP, Economic Development
Funding, FLAP, the Intersection Improvement Program, the Local Bridge Program, NEVI, RTP, TAP and TRWD. The hub is a list of
links, not a record source; each program is read from its own page.

## Pages surveyed, and the keep rule

The rule of 12.11 (2026-11-25): a page is built only when it names who applies, and a local government among them.

| Page (under `/divisions/local-programs/local-funding-opportunities/` unless shown) | Names a local applicant? | Verdict |
|---|---|---|
| `transportation-alternatives-program-tap/` | "Eligible Sponsors": "local governments, including city and county governments", school districts, tribal governments, MPOs ... | **built** |
| `recreational-trails-program/` | "Who is Eligible": the same list plus "Nonprofit 501(c)(3)" | **built** |
| `local-bridge-program-lbp/` | "A Local Public Agency (LPA) must make the funding request via letter to the ARDOT Director"; the bridge "Owned by a county, town, township, city, municipality or other local agency, or federally recognized tribe" | **built** |
| `iip/` | "provides funds for projects in unincorporated areas and cities with less than 200,000 populations"; "Eligible sponsors can request this funding at any time" | **built** |
| Safe Routes to School | no page: TAP's "Safe Routes to School program funding has been incorporated into the TAP program", its link goes to FHWA; the sitemap's old SRTS path answers 404 | in TAP, not a record |
| `federal-lands-access-program-flap/` | the facility's owner is "a State, county, city, township, tribal, municipal, or local government"; the call for projects is FHWA Eastern Federal Lands' ("Please explore the EFL FLAP website ... to download the application"), and "The Federal Fiscal Years 2027-2029 FLAP application cycle is currently closed" | left out (applied for at FHWA, as ADECA's regional commissions; the next cycle is years off) |
| `economic-development-funding/` | no application: AEDC asks for the release of funds, the Governor supports it, the Highway Commission authorizes it by Minute Order | left out (not applied for) |
| `arkansas-commercial-truck-safety-and-education-program-actsep/` | names no applicant ("cooperative public private programs"); "The 2026 ACTSEP application cycle is now closed." | left out (names no applicant) |
| `transportation-related-research-and-workforce-development-grant-program/` | "Eligible applicants include any publicly funded institution of higher education." | left out (no local government) |
| `national-electric-vehicle-infrastructure-nevi-program/` | "Who is an Eligible Proposer": utilities, businesses, nonprofits, tribal organizations; the 2024 RFP closed in 2025 | left out (no local government) |
| `/divisions/state-aid/` | the State Aid County Road and City Street programs, described as the division's work with counties and cities; no application or round on the page | left out (formula programs, not applied for) |
| `/divisions/local-programs/public-transportation-programs/federal-programs-applications/` | six FTA programs in `details` accordions: 5339 ("Non-profit and public transit agencies"), 5310 ("Private nonprofit organizations and public entities"), 5303/5304 (MPO planning, by formula), 5311 ("state agencies, local public bodies, non-profit organizations, Indian Tribes ..."), SSO (rail safety oversight), 5307 (by formula) | left out for now: transit operators' programs, as ALDOT's transit pages (12.9); 5311 and 5310 are a follow-up for Saj (Gaps) |
| `/divisions/local-programs/public-transportation-programs/state-programs-applications/` | TransLease (vans for 5310 and 5311 agencies) and the rental-vehicle tax program | left out (operators already funded; no local government named) |
| `/programs/infrastructure-for-rebuilding-america-infra-grants/` | ARDOT's own INFRA applications to USDOT | left out (ARDOT is the applicant) |

## Scope, one record per program

`ar_ardot`, four pages, four records: **Transportation Alternatives Program (TAP)** (`tap`), **Recreational Trails Program
(RTP)** (`rtp`), **Local Bridge Program** (`local-bridge`), **Intersection Improvement Program (IIP)** (`iip`). No page holds
two programs, so no `SPLITS`. TAP and RTP share one application cycle ("they may apply to both the TAP and RTP in the same
application cycle"), but each has its own page, advisory committee and eligibility list: two records.

## Field mapping

The Arkansas base (`ArAgency`: the post-content widget, the `<title>` with " - Arkansas Department of Transportation" cut, the
base's contact drops) and the agency-page table in `connectors/hand_list.py`; the module adds its own drops and readings.

- **Text**: the base reader. Dropped as well (local `DROP_RE`): the "Awarded Projects Kickoff Meeting" heading and its two
  session lines ("Virtual – Tuesday, December 8, 2026 at 10:00 a.m.": a meeting for last round's winners, not a round), the
  document and link lines of the news block (the sample resolution, the example map, the webinar, the year's PowerPoint and
  Q&A, the "Award List" lines back to 2015, "ARDOT Guidance", "FHWA Guidance", "To access and download forms", the "Link to
  ..." lines) and the bold "TAP Flyer" / "RTP Flyer" line that ends the page. The read stops at "Resources" (the base).
- `name`: the `<title>`, as the base: "Transportation Alternatives Program (TAP)", "Recreational Trails Program (RTP)", "Local
  Bridge Program", "Intersection Improvement Program (IIP)".
- `summary`: the first paragraph after the "Program Information" heading (all four pages have one). The shared rule would
  take the news block's cycle sentence.
- `status`, dates: the shared `round_for`, then two local readings:
  - TAP and RTP: "The 2026 TAP application cycle closed on Thursday, April 30, 2026 at 4:00 p.m. CDT." The shared reader
    does not take "closed on" as a deadline. The module reads a sentence "application cycle closed on <date with a year>" as
    the round's deadline when the shared reader found none: `closes_at` 2026-04-30, the sentence kept, status `unknown` (a
    past window, as Outdoor Recreation's). When ARDOT opens the 2027 cycle the page changes ("is now open" is the shared
    open wording).
  - IIP: "Eligible sponsors can request this funding at any time." The shared rolling rule reads "submitted ... any time"
    and "accepted on a continuous basis", not this: the module reads it as `open` and `rolling`, the sentence kept, when
    the page dates nothing else (the ADECA "continuous funding cycle" pattern, local).
  - Local Bridge: no timing on the page (a request letter, "The number of projects per LPA may be limited per FFY"):
    `unknown`.
- `eligibility_text` and applicants: the shared reader (`applicant_lines`), plus:
  - TAP: the list items under "Eligible Sponsors" (the shared label regex knows "Eligible Applicants" and "Who is
    Eligible", not "Eligible Sponsors"; local `SPONSORS_LABEL_RE`).
  - Local Bridge and IIP: sentences the module names itself (`OWN_APPLICANT_RE`, the `al_dot` pattern): "A Local Public
    Agency (LPA) must make the funding request ...", the ownership item "Owned by a county, town, township, city,
    municipality or other local agency, or federally recognized tribe" (the LPA that asks owns the bridge), and IIP's
    "provides funds for projects in unincorporated areas and cities with less than 200,000 populations" with the sentence
    after it, "Municipalities within the urbanized boundary of a federally designated Transportation Management Area must
    seek funding availabilities from the corresponding Metropolitan Planning Organization." Both IIP sentences are kept in
    `eligibility_text` for the reader; the second is not tagged (it says who goes elsewhere), and the shared tagger reads
    "projects in ... cities" as a place, not an applicant (its location rule, the Florida ORLP precedent), so **IIP carries
    no applicant tag**. "Unincorporated areas" is not read as a county either: the page names none. IIP is built all the
    same: the page names municipalities as the ones who seek the funding, and it is ARDOT's one open program (a call for
    Saj if he would rather tag it, Gaps).
- `funding_type`: `grant` for all four (TAP and RTP: "a reimbursement-type grant program"; Local Bridge and IIP have no
  keyword in the name and are federal-aid project funding, the shared default).
- `funding_source`: `pass_through` for all four. RTP by the shared rule (it names the Federal Highway Administration); TAP
  ("The program provides for an 80 percent federal share"; FHWA is named only on the "FHWA Guidance" link, which is
  dropped), Local Bridge ("provides Federal-aid funding", "ARDOT will provide 90% Federal-aid funding") and IIP ("80%
  Federal-aid, 10% State, and 10% Local match") set in `FUNDING_SOURCES`: the shared rule knows "funded with federal aid",
  not these.
- `match_required`: the shared rule. TAP's "a 20 percent match required from the eligible sponsor" reads `true`; RTP's "20%
  non-federal share", Local Bridge's "the LPA will provide the 10% local match" and IIP's "10% Local match" do not match the
  shared wording and stay null (see Gaps).
- `categories`: "transportation" (TAP, Local Bridge, IIP); RTP "parks and recreation", as ADECA's RTP and Outdoor
  Recreation's trails grants.

## Sample of the raw data (2026-12-01)

```
TAP  <title> Transportation Alternatives Program (TAP) - Arkansas Department of Transportation
p   Local Programs Division Email: [email protected] Phone: (479) 360-7161          (dropped)
h   News and Upcoming Events:
h   2026 Awarded Projects Kickoff Meeting Registration Below                      (dropped, with its two session lines)
p   The 2026 TAP application cycle closed on Thursday, April 30, 2026 at 4:00 p.m. CDT.
p   2026 Award List ... 2015 Award List / ARDOT Guidance / FHWA Guidance          (dropped)
h   Program Information
p   The TAP and RTP were reauthorized under the current Federal transportation bill, the Infrastructure Investment and Jobs
    Act (IIJA). ...
h   Program Funding
p   The Transportation Alternatives Program (TAP) is a reimbursement-type grant program. The program provides for an 80
    percent federal share with a 20 percent match required from the eligible sponsor. ...
h   Eligible Sponsors
p   Applications for funding will be accepted from the following: [23 U.S.C. 133(h)(4)(B)]
li  local governments, including city and county governments / regional transportation authorities / transit agencies /
    natural resource or public land agencies / school districts, local education agencies, or schools / tribal governments /
    Metropolitan planning organizations that serve an urbanized area with a population of 200,000 of fewer / ...
h   Safe Routes to School
p   Safe Routes to School program funding has been incorporated into the TAP program. ...
p   TAP Flyer                                                                     (dropped)

IIP <title> Intersection Improvement Program (IIP) - Arkansas Department of Transportation
h   Program Information
p   ARDOT's Intersection Improvement Program provides funds for projects in unincorporated areas and cities with less than
    200,000 populations. Municipalities within the urbanized boundary of a federally designated Transportation Management
    Area must seek funding availabilities from the corresponding Metropolitan Planning Organization.
h   Program Funding
p   ... Projects are typically 80% Federal-aid, 10% State, and 10% Local match.
p   ◆ $1,000,000 Maximum Federal-aid per project
p   ArDOT prepares plans, awards the construction contract, and inspects each project as an eligible project expense.
    Eligible sponsors can request this funding at any time.
h   Resources                                                                     (the read stops)
```

## Implemented (2026-12-01)

`connectors/ar_ardot.py` on the Arkansas base (`ArAgency`, `connectors/arkansas_wordpress.py`; the base is unchanged) with
`DELAY_S = 10`; `scripts/probe_arkansas.py` saved the fixtures (`tests/fixtures/ar_ardot/`, four pages; the only contact line
on them is the division's). `tests/test_arkansas.py`: 17 tests (five new for ARDOT, and the fetch-and-fallback test now runs
for `ar_ooo` and `ar_ardot`, both 10 s apart). Wired into `pipeline/run.py`, the daily loop in `site.yml` and
`CONNECTOR_LABEL`; `scripts/probe_hosts.py` lists the hub as `AR-ARDOT`, to check the Actions runner is not walled by
Cloudflare. `scripts/measure_fixtures.py`: 306 fixture records of the other agency-page connectors unchanged, 4 new; no
shared rule was touched (`connectors/text.py`, `hand_list.py` and `arkansas_wordpress.py` are as they were).

Two live reads through `cli.py run ar_ardot` into a fresh database, 2026-12-01 at 18:34Z: run 1 fetched 4, added 4; run 2
fetched 4, added 0, changed 0, missing 0. Four GETs a run, 10 s apart.

| Record | Status on 2026-12-01 | Applicants tagged | Type, source, match |
|---|---|---|---|
| Transportation Alternatives Program (TAP) | unknown: "The 2026 TAP application cycle closed on Thursday, April 30, 2026 at 4:00 p.m. CDT." (date kept) | municipality, county, school, tribe, special district, nonprofit | grant, pass_through, **true** (20 percent) |
| Recreational Trails Program (RTP) | unknown: the same sentence for RTP (date kept) | municipality, county, school, tribe, special district, nonprofit | grant, pass_through (FHWA), null |
| Local Bridge Program | unknown (no timing on the page) | municipality, county, tribe | grant, pass_through, null |
| Intersection Improvement Program (IIP) | **open**, rolling: "Eligible sponsors can request this funding at any time." | none (see the applicant mapping) | grant, pass_through, null |

Requests to `ardot.gov` this session: 22 for the survey (robots on both hosts included), 4 for the fixtures, 8 for the two
live reads.

## Gaps (ARDOT)

- **Transit (5311, 5310)**: the Public Transportation pages name "local public bodies" (5311, rural areas: "Application
  Period: Continuous") and "public entities" (5310: "The 2026 Application Cycle is now closed"). Alabama's ALDOT transit pages
  were left out as operators' programs (12.9) while Nebraska's NDOT transit page was built (12.6g): a call for Saj. They sit
  in `details` accordions inside one page, so building them is a `SPLITS` on `summary` headings, which the base reader does
  not read today.
- **FLAP**: the FY2027-2029 call ran April 30 to July 31, 2025; FHWA's Eastern Federal Lands takes the applications. A record
  only if Saj wants federal calls listed through a state page.
- **Round dates in documents**: TAP and RTP's guidelines and fact sheet (PDFs on `media.ark.org`) are not read; the page's
  own cycle sentence is the only date.
- **IIP's applicants**: no tag (above). If Saj reads "projects in ... cities with less than 200,000 populations" plus the MPO
  sentence as naming municipalities, a local tag is one line.
- **Shared-rule wishes** (not changed; a shared rule is measured on every record first): "application cycle closed on
  <date>" as a deadline; "can request this funding at any time" as rolling; "Eligible Sponsors" as an eligibility label;
  "Federal-aid funding" as federal; "20% non-federal share" and "will provide the 10% local match" as a match.
