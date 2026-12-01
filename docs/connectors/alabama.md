# Alabama's agency pages: survey (12.9, 2026-11-24)

Alabama has no public state index of funding programs (`docs/surveys/state_portals.md`). Surveyed read-only with the
connectors' User-Agent, 3 s apart, pages saved and read from disk.

**ADECA is not read** (superseded 2026-12-01). The Department of Economic and Community Affairs (`adeca.alabama.gov`) holds
Alabama's municipal core: CDBG, the Land and Water Conservation Fund, the Recreational Trails Program, the energy and
law-enforcement grants. Its `robots.txt` disallows `ClaudeBot`, and Saj's decision (2026-11-24) is that ADECA is never fetched;
Alabama's other agencies are read where their own `robots.txt` allows. No request was made to that host. So Alabama's records are
the environment and transportation programs only, and the state page will lack CDBG until ADECA gives permission.

> **Superseded 2026-12-01 by the robots rule** (decisions log): the registry's reader, `funding-atlas/0.1`, is bound by
> `User-agent: *` and by groups that name it, not by a group for an AI-training crawler. ADECA's file has one group,
> `User-agent: ClaudeBot` / `Disallow: /`, and nothing for `*`, so the paragraph above and Saj's 2026-11-24 line no longer
> hold. ADECA was surveyed and built as `al_adeca` on 2026-12-01: see "ADECA (2026-12-01)" below.

| Agency | Host | CMS | robots | Verdict |
|---|---|---|---|---|
| Economic and Community Affairs (ADECA: CDBG, LWCF, RTP, SEP, ESG, VAWA) | `adeca.alabama.gov` | WordPress 7.1.5 on Pantheon | `ClaudeBot` disallowed, nothing for `*` (no `Crawl-delay`) | ~~not read (Saj, 2026-11-24)~~ **readable under the robots rule (2026-12-01)**, built: `al_adeca` |
| Environmental Management (ADEM) | `adem.alabama.gov` | Drupal | the stock Drupal file, no `ClaudeBot` rule, no `Crawl-delay` | **readable**, built: `al_adem` |
| Transportation (ALDOT) | `www.dot.state.al.us` | static pages (Dreamweaver templates, IIS) | none: `/robots.txt` redirects to the not-found page | **readable**, built: `al_dot` |
| Emergency Management (AEMA) | `ema.alabama.gov` | WordPress | allows all but `/wp-admin/` | readable, **nothing to read**: no grant program page (see Gaps) |

## What the two agencies give

**ADEM.** The home page's "Grants and Funding" menu lists nine links. Three are programs a town applies to, each on a page
of its own text: the State Revolving Fund (`/water/state-revolving-fund-srf`), the Alabama Recycling Fund grants (a section
of `/waste/recycling-program`) and the Section 319(h) nonpoint source grant
(`/water/nonpoint-source-pollution-program/section-319-grant-resources`).

**ALDOT.** `/programs.html` lists some forty programs; under "Local Transportation" sit the ones a city or county applies
to. Each page is a heading, one or two paragraphs and a list of the year's documents (guidelines, application, FAQ, awarded
projects): the round's dates are in the PDFs, not on the page.

## Scope, one record per program

`al_adem`, three records:

- **State Revolving Fund (SRF)**: one record for the Clean Water and Drinking Water funds, because the page describes them
  together (one eligibility paragraph, one "How to Apply"). `/water/guidance-srf-applicants` has a section for each fund
  (Form 370 for public water systems, Form 340 for public bodies): the split into two records is a follow-up.
- **Alabama Recycling Fund Grants**: the page's "Recycling Grants" section only. The rest of the page (facility
  registration, reporting) is regulation and is cut away as tails of the split; the "Recycling Announcements" list at the
  top of the page is kept with the record because it dates the round.
- **NPS Section 319(h) Grant**.

Left out of `al_adem`: the Scrap Tire Program page (ADEM awards cleanup contracts to contractors from a ranked site list;
no grant a town applies for is described); Brownfields and the Boating Infrastructure Grant (both link to
`storymaps.arcgis.com`, another host and a script-rendered story); the Storage Tank Trust Fund (tank owners); Groundwater
Festivals, the Coastal Program and Remediation and Cleanup (not funding programs); the ARPA/SRF updates and dashboard
(awards made).

`al_dot`, four records: the **Transportation Alternatives Program (TAP)**, **ATRIP-II**, the **Rebuild Alabama Act Annual
Grant Program** and the **Industrial Access Program** (the sponsor is a city or county). Left out: the Alabama
Transportation Infrastructure Bank (a heading and five document links, no sentence; loans), ATRIP-I (closed bond
programme), the transit pages (5310, 5311, urbanized areas: operators, not towns), HSIP and Rail-Highway (ALDOT selects the
projects), Local Public Agency Projects (the manual for a project already funded), the "Rebuild Alabama Grant ATRIP II Beta
Application" page (a heading over a script-loaded form).

## Field mapping

The agency-page table in `connectors/hand_list.py`; each module has a reader of its own.

`al_adem` (Drupal):

- **Text**: `<main>`; headings `h2` to `h4`, paragraphs and list items. An accordion's `h2` holds a `button`; its text is
  the heading. The read stops at "Technical Assistance" (SRF: needs surveys, reports, forms, the contact block) and at "EPA
  Grant Resources" (319: link lists). Contact blocks, "Helpful Links" and document links at the end are dropped.
- `name`: the page's `h1`; the recycling record takes the program's own name from the grant section's first sentence
  ("Alabama Recycling Fund Grants"), set in `SPLITS`.
- `status`, dates: the shared `round_for`. SRF states no round ("the SRF Intended Use Plan ... is updated up to 4 times per
  year"). Recycling: the announcement "March 2nd, 2026: Grant Application deadline" is a deadline with a date, past today,
  so `unknown` with the date kept; "no later than March 1st of each year" has no year. 319: "(Priority Deadline is July
  1st)" has no year: `unknown`, the line kept as `closes_at_text` (`YEARLESS_RE`).
- `eligibility_text` and applicants: the shared reader ("Any public body, including counties, ... may apply for SRF
  financing"; the three items under "Who is Eligible for Funding:"; "Grant funding is available to state agencies, ...").
- `funding_type`: SRF is a loan (`FUNDING_TYPES`; the name has no keyword).
- `funding_source`: SRF `pass_through` ("funded with a blend of state and federal capitalization funds"), 319
  `pass_through` (a Clean Water Act Section 319(h) subaward with a "non-federal match"), recycling `direct` (the state's
  solid waste disposal fee). Set per record in `FUNDING_SOURCES`: the shared rule looks for FHWA, FEMA, HUD or NPS by name.
- `match_required`: the shared rule (319: "Commit to a minimum 40% non-federal match").

`al_dot` (static pages):

- **Text**: the `div.container` that holds the `h1`. The lead-in question of the first paragraph ("What is the
  Transportation Alternatives program?", a `span` before a `br`) is removed. The read stops at "SELECTED PROJECTS"; lines
  that name staff ("For questions pertaining to ... contact ...") and "... Awarded Projects" links are dropped. The
  year's document links stay as lines ("FY 2027 TAP Guidelines"): they are all the ATRIP-II page says.
- **The Industrial Access table** (board meeting date, time, place, application deadline, twelve rows to 2029) is read into
  two lines: "Application deadlines are: Friday, January 9, 2026; Friday, April 3, 2026; ..." (the table's last column
  under its own header, in the words the shared cycle rule reads) and "Board of Directors meetings: ...". The deadline is
  the first one still ahead.
- `name`: the `h1`.
- `status`: `unknown` on TAP, ATRIP-II and the Annual Grant (no page dates a round); Industrial Access `open` to the next
  application deadline.
- Applicants: the shared reader plus two sentences this module names itself (`OWN_APPLICANT_RE`): TAP's "This program is
  application based for cities, towns, county commissions and metropolitan planning organizations" and Industrial Access's
  "The project sponsor (city or county) will assume ...". ATRIP-II and the Annual Grant name no applicant on the page: null.
- `funding_source`: TAP `pass_through` (its "Federal Highway Administration BIL TAP-Fact Sheet" line), the others `direct`.
- "Funding ratio is 80/20" is not parsed (the shared match rule needs the word "match"); it stays in the text.

## Sample of the raw data (2026-11-24)

```
ADEM, /water/state-revolving-fund-srf
h1  State Revolving Fund (SRF)
p   The Clean Water State Revolving Fund (CWSRF) and the Drinking Water State Revolving Fund (DWSRF) are low interest loan
    programs intended to finance public infrastructure improvements in Alabama. The programs are funded with a blend of
    state and federal capitalization funds. ...
h2  Entities Eligible for an SRF Loan
p   Any public body, including counties, state agencies, incorporated cities and towns, boards, and authorities, may apply
    for SRF financing. ...
h2  How to Apply
p   The first step towards receiving SRF assistance is to submit a preapplication form in order to be listed on the
    Department's Project Priority List (PPL). The PPL is a component of the SRF Intended Use Plan, which is updated up to 4
    times per year. ...
h2  Technical Assistance   (the read stops)

ADEM, /waste/recycling-program
h2  Recycling Announcements
li  March 2nd, 2026: Grant Application deadline ( AEPACS )
h2  General Overview ... Recycling Facility Regulations ... Recycling Facility Reporting Requirements   (cut away)
h2  Recycling Grants
p   Alabama Recycling Fund Grants promote local recycling efforts by providing reimbursement grants to local governments ...
p   Who is Eligible for Funding:
li  Local governments – any municipality, county, or district or authority or any agency thereof which has ...
li  Applications must be received on AEPACS no later than March 1st of each year to be considered for funding.

ALDOT, /programs/TAP.html
h1  Transportation Alternatives Program (TAP)
p   [What is the Transportation Alternatives program?]  MAP-21 established the tap program which essentially replaces the
    long standing Transportation Enhancement (TE) Program.
p   Many of the past TE activities are still eligible under TAP. This program is application based for cities, towns,
    county commissions and metropolitan planning organizations. Funding ratio is 80/20.
h2  GENERAL INFORMATION
li  Federal Highway Administration BIL TAP-Fact Sheet / FY 2027 TAP Memo / FY 2027 TAP Guidelines / FY 2027 TAP Application
p   For questions pertaining to the Transportation Alternatives Program (TAP) contact ...   (dropped)
```

## Implemented (2026-11-24)

`connectors/al_adem.py` and `connectors/al_dot.py`, each a reader of its own on `AgencyPageConnector`;
`scripts/probe_alabama.py` saved the fixtures (`tests/fixtures/al_adem/`, `tests/fixtures/al_dot/`; in the ALDOT fixtures the
staff names of the contact lines are replaced by `[name]`). `tests/test_alabama.py`: 9 tests. Not run through
`cli.py run` (the connector table in `pipeline/run.py` is added centrally): the modules were called directly, as the probe
does. The probe's lines, live, 2026-11-24:

```
== al_adem
  srf                                        unknown    open=None close=None pass_through ['municipality', 'municipality', 'county', 'state'] |
  recycling                                  unknown    open=None close=2026-03-02 direct       ['municipality', 'county', 'municipality', 'county', 'nonprofit'] | March 2nd, 2026: Grant Application deadline ( AEPACS )
  319                                        unknown    open=None close=None pass_through ['municipality', 'county', 'nonprofit', 'state', 'higher_ed'] | Grant Announcement - FY2027 Grant Request for Proposals (Priority Deadline is Ju
== al_dot
  tap                                        unknown    open=None close=None pass_through ['municipality', 'municipality', 'county'] |
  atrip-ii                                   unknown    open=None close=None direct       [] |
  raa-annual-grant                           unknown    open=None close=None direct       [] |
  industrial-access                          open       open=None close=2027-01-08 direct       ['municipality', 'county'] | Application deadlines are: Friday, January 9, 2026; Friday, April 3, 2026; Frida
```

| Connector | Record | Status on 2026-11-24 | Applicants tagged | Type, source |
|---|---|---|---|---|
| `al_adem` | State Revolving Fund (SRF) | unknown (no round stated) | municipality, county, state | loan, pass_through |
| `al_adem` | Alabama Recycling Fund Grants | unknown: "March 2nd, 2026: Grant Application deadline" (past, date kept) | municipality, county, nonprofit | grant, direct |
| `al_adem` | NPS Section 319(h) Grant | unknown: "(Priority Deadline is July 1st)" (kept, no year) | municipality, county, nonprofit, state, higher_ed | grant, pass_through |
| `al_dot` | Transportation Alternatives Program (TAP) | unknown | municipality, county | grant, pass_through (FHWA) |
| `al_dot` | Alabama Transportation Rehabilitation & Improvement Program II | unknown | none (the page names none) | grant, direct |
| `al_dot` | Rebuild Alabama Act Annual Grant Program | unknown | none (the page names none) | grant, direct |
| `al_dot` | Industrial Access Program | **open**, closes 2027-01-08 (the next application deadline in the board table) | municipality, county | grant, direct |

Requests made, survey and probe together: `adem.alabama.gov` 9 (plus the `robots.txt` read before the session),
`www.dot.state.al.us` 12, `ema.alabama.gov` 3. No `Crawl-delay` on any of them; both modules wait 3 s between GETs.

## Gaps and follow-ups

- ~~**ADECA** (CDBG, LWCF, RTP and the rest): not read, by its `robots.txt` and Saj's decision. Ask the department; until
  then Alabama has no community development record.~~ Superseded 2026-12-01: built as `al_adeca` under the robots rule; its
  own gaps are in the ADECA section below.
- **Alabama EMA**: readable, and nothing to read. The site has no grant program page: the home page, "Agency Divisions"
  and "Resources" describe the Recovery Division's Public Assistance and Hazard Mitigation work in a sentence each and link
  the mitigation plans (PDF) and a login portal (`portal.ema.alabama.gov`, not fetched). No connector until the agency
  publishes a mitigation or preparedness grant page.
- **SRF as two records**: `/water/guidance-srf-applicants` has a "Drinking Water State Revolving Fund Program" and a "Clean
  Water State Revolving Fund Program" section (who submits which preapplication form). Splitting the SRF record in two
  needs both pages in one record, which the base's `records_for` does not do for a split.
- **Round dates in documents**: the SRF Intended Use Plans, the 319 request for proposals (an HTML file under
  `/sites/default/files/`, with the year's dates), ALDOT's TAP memo and the ATRIP-II and Annual Grant guidelines are PDFs or
  attachments and are not read. ATRIP-II and the Annual Grant therefore carry a name and nothing else.
- **ALDOT's Annual Grant page links FY 2026 documents** while TAP and ATRIP-II link FY 2027: the page is stale or the
  FY 2027 round is not announced; the record says `unknown` either way.
- **Brownfields and the Boating Infrastructure Grant** live on `storymaps.arcgis.com` (another host, script-rendered): not
  read. The **Alabama Transportation Infrastructure Bank** page states nothing but its document links: left out.
- 319's "Commit to a minimum 40% non-federal match" is not read as a match requirement and TAP's "Funding ratio is 80/20"
  is not read at all: `match_required` is null on both (see the shared-rule wishes in the session report).

# ADECA (2026-12-01): survey and field mapping

Reopened by the robots rule of 2026-12-01 (Start here, decisions log). Surveyed read-only with the connectors' User-Agent
(`funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)`), 3 s apart, pages saved under `/tmp/adeca/` and read from
disk: 27 requests (robots, the index, the program list, the calendar and 23 program or document pages).

**robots.txt, re-read 2026-12-01** (200, `last-modified: Wed, 25 Nov 2026`), the whole file:

```
User-agent: ClaudeBot
Disallow: /
```

One group, for `ClaudeBot` only; nothing for `*` and nothing naming `funding-atlas`, so under the rule nothing refuses the pages
this connector reads. No `Crawl-delay`; the module waits 3 s between GETs all the same.

**Platform.** WordPress 7.1.5 (`<meta name="generator">`) on Pantheon behind Fastly (`x-pantheon-styx-hostname`, nginx). Every
program page is a WordPress page: the title is `h1.entry-title` inside `header.entry-header`, the text is `div.entry-content`
(`h3` headings, `p`, `ul/li`, bold-only paragraphs as labels), and a division sidebar of links sits outside it. Server-rendered;
no script needed. A Spanish copy lives under `/es/` and is not read.

**Where ADECA lists funding.** `/about/funding-opportunities/` (the census index) "lists currently open opportunities only": on
2026-12-01 it held one item, the Southeast Crescent Regional Commission's FY2027 SEID program ("Deadline: Feb. 27, 2027"),
applied for on `grants.scrc.gov`. `/programs-a-z/` lists 61 programs with their division; `/grant-calendar/` gives 23 programs
an "Anticipated Application Period" by season only ("Spring", "Summer/Fall", "Year-round"), with no year. Neither list is a
record source: the index is one federal commission's round today, the calendar has no year. Each program is read from its own
page, as Alabama's other agencies are.

## Pages surveyed, and the keep rule

The rule of 12.11 (2026-11-25): a page is built only when it names who applies, and a local government among them.

| Page | Names a local applicant? | Verdict |
|---|---|---|
| `/cdbg/` | "available to all non-entitlement communities"; the competitive "Large City, Small City and County categories"; the other funds "available to all eligible communities" | **built**, four records (below) |
| `/lwcf/` | "Eligible applicants include municipalities, counties, state agencies and state authorities ..." | **built** |
| `/trails/` | "The RTP provides grant assistance to State and Federal agencies and local units of government ..." | **built** |
| `/sep/` | the FY27 Energy-Efficient Retrofits round: "Eligible Applicants (in Alabama only): Local Government, Public K-12 Public School systems, Non-profit organizations" | **built**, two records (below) |
| `/esg/` | "The ESG program is available to Non-Profit Organizations and Units of Local Government ..." | **built** |
| `/vawa/` | "Eligible applicants include state agencies, public or private nonprofit organizations, units of local governments, ..." | **built** |
| `/byrnejag/` | "provides states, tribes, and local governments with critical funding": the federal program's reach, not who applies to ADECA; the page is that sentence and two document links (strategic plan, program narrative) | left out (the Florida ORLP precedent: where money goes, not who applies) |
| `/coverdell/` | "awards grants to states and units of local government": the federal award, one sentence; not on ADECA's calendar | left out (same) |
| `/bulletproofvests/` | a pointer to the Department of Justice's own site, where agencies apply | left out (federal, applied for at OJP) |
| `/step/` | "utilized by state and local agencies": enforcement details by law enforcement agencies, no application | left out (names no applicant) |
| `/voca/` | "Eligible applicants include public and private nonprofit organizations ..." | left out (no local government) |
| `/vwsettlement/` | "We are now accepting applications until October 6, 2026": names no applicant on the page (the guide does) | left out (names no applicant; round past) |
| `/ev/`, `/alabama-ev/` | the state EV charging program's last round was 2024 ("Applications will be accepted from Tuesday, August 13, 2024 until ... September 24, 2024"); no applicant named | left out |
| `/state-funded-programs/` | legislative line items, the Healthy Food Financing Program (businesses, nonprofits, schools, grocers) | left out (line items are not applied for; HFF names no local government) |
| `/scrc/`, `/arc/`, `/arc/arc-application-information/`, `/dra/` | the regional commissions: counties in the region, match rates by county status, local development districts; DRA's applications "are submitted to DRA directly"; SCRC's SEID round is applied for at `grants.scrc.gov` | left out (no applicant named; the commissions take the applications) |
| `/juvenile-justice-title-ii-grant/` | the state plan and the advisory group | left out (no applicant named) |
| `/lwcf/lwcf-information-and-application-documents/`, `/trails/rtp-information-and-application-documents/` | link lists ("2026 LWCF Grant Application", "2026 RTP Program Summary"): no dates in the HTML | not read by the connector |

Not surveyed (from the program list, none a local-government grant on its face): broadband (BEAD, the Capital Projects Fund,
middle-mile, the Broadband Accessibility Fund: providers), weatherization, LIHEAP, CSBG, HOPWA, NSP, OMBE, the Enterprise and
Opportunity Zone programs (designations), surplus property, water resources, the research and aerospace programs, the
traffic-safety campaigns other than STEP, the victim-service grants other than VOCA and VAWA. CDBG-DR is its own page and a
follow-up.

## Scope, one record per program

`al_adeca`, six pages, ten records:

- **CDBG** (`/cdbg/`), split at its `h3` headings into the four funds the page names under "Types of Program Funds" (Saj's rule
  of 2026-11-11, one record per program): **CDBG Competitive Fund** (keeps the page's id, `cdbg`), **CDBG Community Enhancement
  Fund** (`cdbg#community-enhancement`), **CDBG Planning Fund** (`cdbg#planning`) and **CDBG Economic Development Fund**
  (`cdbg#economic-development`). The overview above the first fund (HUD, non-entitlement communities, the national objectives)
  follows every fund. The read stops at "Contact".
- **Land and Water Conservation Fund** (`lwcf`), **Recreational Trails Program** (`trails`): one page each; the read stops at
  "Contact".
- **SEP** (`/sep/`), split at its two paragraph-named rounds: **SEP Energy-Efficient Retrofits** (`sep`) and **SEP
  Energy-Efficient Retrofits of Wastewater Treatment Facilities** (`sep#wastewater`). The names drop the page's "FY27" so a new
  year's round stays the same record. The overview follows both. The read stops at "Documents Required Along with
  Application..." (vendor forms), "Grant Administration" (invoices, reports) and "Contact". The wastewater round's only applicant
  line is "Wastewater Treatment Facilities in Alabama", which names no kind of government: it is built because the page is (one
  record per program), and its applicant tags are what the shared tagger finds, none.
- **Emergency Solutions Grant** (`esg`): the photo caption and the overview. The read stops at the first memo heading
  ("PY2026 ESG Grant Compliance Workshop – Dec. 9, 2026"): the rest of the page is a dated list of memos back to 2023 (workshops,
  HUD Form 2516, the PY2025 deadline "by Friday, June 27, 2025"), whose dates are not the current round's. The PY2026
  application deadline is in a memo (PDF), not on the page. The "call 211" lines for people in need are dropped.
- **STOP Violence Against Women Act Grant Program** (`vawa`): the whole page (five paragraphs).

## Field mapping

The agency-page table in `connectors/hand_list.py` (`AgencyPageConnector`); the module carries its own reader.

- **Text**: `div.entry-content`; blocks `h2` to `h4`, `p`, `li` (`blocks_from`, bold-only paragraphs up to 90 characters as
  labels). A short paragraph ending in a colon ("Eligible Applicants (in Alabama only):", "Competitive categories are:") is a
  label, as on ADEM's pages. Dropped: telephone numbers, e-mail addresses, the ESG "call 211" lines, "Rating Criteria" links.
- `name`: the `h1`; split records take their names from `SPLITS`.
- `status`, dates: the shared `round_for`, then two local readings:
  - SEP: "SEP FY27 Energy-Efficient Retrofits – deadline: 11:59 p.m. CST on Dec. 18, 2026" is a deadline with a year: both SEP
    records `open`, closing 2026-12-18, while the date is ahead; `unknown` with the date kept after.
  - CDBG Economic Development Fund: "The program is available on a continuous funding cycle." The shared rolling rule reads
    "accepted on a continuous basis" and "submitted at any time", not this; the module reads it as `open` and `rolling`, with
    the sentence kept, when the page dates nothing else (`CONTINUOUS_RE`, local; the calendar says the same, "Year-round").
  - CDBG Competitive and Community Enhancement: "Applications deadlines are announced during the annual workshop in the first
    quarter of the year." No date: `unknown`, the sentence kept as `closes_at_text` (the base's `YEARLESS_RE` hook, used here
    for a cycle sentence with no date). VAWA: "A Request for Applications will usually be issued mid-summer for applicants
    seeking funding consideration." Same.
  - LWCF, RTP, the Planning Fund and ESG state no round on the page: `unknown`.
- `eligibility_text` and applicants: the shared reader (`applicant_lines`), plus sentences the module names itself
  (`OWN_APPLICANT_RE`, the `al_dot` pattern): CDBG's "ADECA annually awards CDBG money for the Large City, Small City and County
  categories" and RTP's "provides grant assistance to ... local units of government". Before tagging, "Large City" and "Small
  City" are lower-cased (`CITY_CATEGORY_RE`): the shared tagger reads a capitalized word before "City" as one named city
  ("Baltimore City"), and here they are kinds of applicant; the stored text keeps the page's words. The overview's "available
  to all non-entitlement communities" tags nothing (Saj's 10.6 rule: "communities" is a municipality only where the sentence
  says they apply or are eligible; "eligible communities" counts), so the **Planning Fund has no applicant tag** ("allows
  communities to develop ..." is about what the money does); its eligibility text keeps the overview sentence.
- `summary`: the shared rule (the first paragraph that is not a status or deadline line), except that a fund's "Grant
  Ceiling: $400,000" line is skipped (`NOT_SUMMARY_RE`; the Community Enhancement Fund's only paragraph carries its deadline
  sentence, so the overview's first paragraph is its summary).
- `funding_type`: `grant` for all ten.
- `funding_source`: the shared rule gives `pass_through` for CDBG (the name), LWCF (National Park Service), RTP (Federal Highway
  Administration) and ESG (HUD). Set in `FUNDING_SOURCES`: both SEP records `pass_through` ("SEP is federally funded by the U.S.
  Department of Energy", an agency the shared rule does not name) and VAWA `pass_through` (a grant under the federal Violence
  Against Women Act, a formula award to the state).
- `match_required`: the shared rule. CDBG Economic Development "A 20 percent local match is required" and VAWA "A 25 percent
  funding match is required" read as `true`; LWCF's "50 percent matching assistance" and RTP's "must provide at least 20
  percent match" do not match the shared wording and stay null (see Gaps).
- `categories` (the portal-label table): CDBG "community development", LWCF and RTP "parks and recreation", SEP "energy", ESG
  "housing", VAWA "public safety".

## Sample of the raw data (2026-12-01)

```
/cdbg/  h1  Community Development Block Grant (CDBG)
h3  Overview
p   The program is available to all non-entitlement communities (those not receiving direct funds from HUD) that meet
    applicable thresholds.
h3  Types of Program Funds     li Competitive Fund / Community Enhancement Fund / Planning Fund / Economic Development Fund
h3  Competitive Fund
p   ADECA annually awards CDBG money for the Large City, Small City and County categories. ... Applications deadlines are
    announced during the annual workshop in the first quarter of the year.
h3  Economic Development Fund (ED)
p   The ED Infrastructure Fund is available to all eligible communities for projects supporting the creation or retention of
    jobs. ... The program is available on a continuous funding cycle. A 20 percent local match is required, ...
h3  Contact   (the read stops)

/sep/  h1  State Energy Program (SEP) and Energy Efficiency Programs
h3  FY 2027 Grant Application Information
p   SEP FY27 Energy-Efficient Retrofits – deadline: 11:59 p.m. CST on Dec. 18, 2026
p   Eligible Applicants (in Alabama only):     li Local Government / Public K-12 Public School systems, / Non-profit organizations
p   SEP FY27 Energy-Efficient Retrofits of Wastewater Treatment Facilities– deadline: 11:59 p.m. CST on Dec. 18, 2026
p   Eligible Applicants:     li Wastewater Treatment Facilities in Alabama
h3  Documents Required Along with Application/Actions to Take Before Application Submitted:   (the read stops)
```

## Implemented (2026-12-01)

`connectors/al_adeca.py` on `AgencyPageConnector`, a reader of its own (`div.entry-content`); `scripts/probe_alabama.py` saved
the fixtures (`tests/fixtures/al_adeca/`, six pages; the scrub now keeps `header.entry-header`, where WordPress puts the
`h1`). `tests/test_alabama.py`: 14 tests (five new for ADECA, and the fetch-and-fallback test, now counted per page so that a
split page passes, runs for all three agencies). Wired into `pipeline/run.py`, the daily loop in `site.yml` and
`CONNECTOR_LABEL`. `scripts/measure_fixtures.py`: 306 fixture records of the other agency-page connectors unchanged, 10 new;
no shared rule was touched (`connectors/text.py` and `hand_list.py` are as they were).

Two live reads through `cli.py run al_adeca` into a fresh database, 2026-12-01 at 18:15Z: run 1 fetched 10, added 10; run 2
fetched 10, added 0, changed 0, missing 0. Six GETs a run, 3 s apart.

| Record | Status on 2026-12-01 | Applicants tagged | Type, source, match |
|---|---|---|---|
| CDBG Competitive Fund | unknown: "Applications deadlines are announced during the annual workshop in the first quarter of the year." (kept) | municipality, county | grant, pass_through (HUD), null |
| CDBG Community Enhancement Fund | unknown: the same sentence for its deadline (kept) | municipality | grant, pass_through, null |
| CDBG Planning Fund | unknown | none (see the applicant mapping) | grant, pass_through, null |
| CDBG Economic Development Fund | **open**, rolling: "The program is available on a continuous funding cycle." | municipality | grant, pass_through, **true** (20 percent local match) |
| Land and Water Conservation Fund | unknown | municipality, county, state | grant, pass_through (NPS), null |
| Recreational Trails Program | unknown | municipality, county | grant, pass_through (FHWA), null |
| SEP Energy-Efficient Retrofits | **open**, closes 2026-12-18 ("deadline: 11:59 p.m. CST on Dec. 18, 2026") | municipality, county, school, nonprofit | grant, pass_through (DOE), null |
| SEP Energy-Efficient Retrofits of Wastewater Treatment Facilities | **open**, closes 2026-12-18 | none ("Wastewater Treatment Facilities in Alabama") | grant, pass_through (DOE), null |
| Emergency Solutions Grant | unknown | municipality, county, nonprofit | grant, pass_through (HUD), null |
| STOP Violence Against Women Act Grant Program | unknown: "A Request for Applications will usually be issued mid-summer ..." (kept) | municipality, county, nonprofit, tribe, state | grant, pass_through, **true** (25 percent) |

Requests to `adeca.alabama.gov` this session: 27 for the survey (robots included), 6 for the fixtures, 12 for the two live
reads.

## Gaps (ADECA)

- **Round dates in documents**: LWCF's and RTP's 2026 application packets, ESG's PY2026 deadline memo, VAWA's Request for
  Applications and Byrne JAG's program narrative are PDFs; not read. The grant calendar's seasons have no year.
- **The funding-opportunities index** is the one place ADECA says a round is open. It is not read: on the survey date it held
  only the SCRC's SEID round. A later session could read it as a status source for the programs it names.
- **Left out for now**: the three regional commissions (ARC, DRA, SCRC: their own applications), Byrne JAG and Coverdell (the
  federal program described, not who applies to ADECA), CDBG-DR (not surveyed), the VW Settlement (no applicant on the page).
- **Shared-rule wishes** (not changed; a shared rule is measured on every record first): LWCF's "50 percent matching
  assistance" and RTP's "must provide at least 20 percent match" are not read as a match; "available on a continuous funding
  cycle" is read locally.
