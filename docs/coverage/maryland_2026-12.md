# Maryland coverage audit (roadmap 14.3, 2026-12-01)

The registry's Maryland state records against two other lists of Maryland's programs: OpenGrants' open Maryland
portal and Maryland Community Compass's Find Funding directory. The question: of the programs they list, which does the
registry hold (found), which does it lack (missing), which does it hold differently (stale: open or not, or the
deadline; differently tagged: who may apply), and which does it hold that they lack (registry only).

Files: the match rows `data/coverage/maryland_opengrants_2026-12-01.csv` and `data/coverage/maryland_compass_2026-12-01.csv`,
the hand review `data/coverage/maryland_review_2026-12-01.csv`, the matcher `scripts/coverage_maryland.py`, migration
`db/migrations/0016_coverage.sql` (table `coverage_maryland`, views `v_coverage_maryland` and `v_coverage_summary`), the
loader `pipeline/coverage.py` (`cli.py coverage-load`), tests `tests/test_coverage.py`. Matched and coded by an AI agent;
no person has checked the review yet.

## The terms, read on 2026-12-01

### OpenGrants (opengrants.io)

- **Terms of Service** (https://opengrants.io/opengrants-legal/, "Last updated Mar 22, 2022, Effective Mar 23, 2022").
  Section 7(b): you agree not to "Use any robot, spider, or other automatic device, process, or means to access the
  Service for any purpose, including monitoring or copying any of the material on the Service." Section 10(a): "You may
  not distribute, modify, transmit, reuse, download, repost, copy, or use the OpenGrants Content, whether in whole or in
  part, for commercial purposes or for personal gain, without express advance written permission from us."
- **API Terms** (same page, "Last updated Jan 1, 2023"), for its developer API: you will not "Scrape, build databases,
  or otherwise create permanent copies of such content" returned from the APIs, "Unless expressly permitted by the
  content owner".
- **The Maryland page** (https://opengrants.io/grants-in-maryland/). Its schema.org `Dataset` record says
  `"license":"https://creativecommons.org/licenses/by/4.0/","isAccessibleForFree":true` and lists the CSV and JSON as
  `DataDownload`s. The page says: "Everything here is exportable. Download the CSV or JSON, or read the CommonGrants API
  — every record follows the open CommonGrants protocol, so you can move this data into your own tools." Its FAQ: "Can I
  export this data? Yes. ... No key is needed." The licence appears only in that machine-readable record; the visible
  page shows no licence line.
- **robots.txt**: "All crawlers welcome unless listed otherwise below." The `User-agent: *` group disallows only
  `/admin/` and `/learn/lesson-content/`, with `Content-Signal: search=yes, ai-input=yes, ai-train=no`. Its `llms.txt`
  lists each state's `opportunities.csv`, `commongrants.json` and CommonGrants API.

**What that allows, as read here.** The 2022 terms forbid automated access of any kind; the Maryland dataset, published
later, is offered for download and declared CC BY 4.0. The audit took the dataset's own licence and the page's
invitation as governing those files and fetched each once with the project's agent string. CC BY 4.0 would allow
committing the data with attribution. Because the two texts conflict, the repository holds only the match table
(their id, title, agency, link, and the status, deadline, applicant classes and money flag in the registry's words),
not their descriptions or the download. **Attribution**: Maryland State Grants Portal, OpenGrants
(https://opengrants.io/grants-in-maryland/), CC BY 4.0, read 2026-12-01; the match table is adapted from it.

### Maryland Community Compass (compass.maryland.gov)

- **Website Terms of Service** (https://compass.maryland.gov/terms-of-service/, "Last Updated: 08/07/2026"). They
  "govern your access and use of the Maryland Community Compass website located at https://compass.maryland.gov and
  the Maryland Community Compass Model Context Protocol ('MCP') server". They contain no clause on automated access,
  copying or reuse. Section 6: "Third-party data providers retain their own terms of use, and you are responsible for
  reviewing and complying with those terms where applicable." Section 7 describes rate limits on AI queries that "are
  not intended to restrict any person's access to public information otherwise available through Maryland State
  agencies." No licence for the data is stated anywhere seen.
- **How This Site Works** (https://compass.maryland.gov/how-this-site-works/): Find Funding "is assembled automatically
  by a generative-AI extraction pipeline that reads publicly available web pages", and "program entries may be
  inaccurate, incomplete, or outdated relative to the source." The footer links Methodology, the Terms, How This Site
  Works, the MCP page and a sitemap; no separate privacy or data-use page for the website was found (the MCP page
  refers to an MCP Server Privacy Policy, not read).
- **robots.txt**: `User-agent: *` / `Allow: /`. The old address in `docs/prior_art.md`,
  compass.mgo.benefits.maryland.gov, now serves the same site.
- **The bulk route**: Find Funding's own "Download list as CSV" button calls `GET /api/v1/incentives/csv/`, which needs
  no key.

**What that allows, as read here.** Nothing forbids the download, and nothing licenses reuse. The CSV was fetched
once. Per the session rule for an unlicensed source, the repository holds only the match table (their slug, title,
agency, link and our keys, with their status, deadline, applicant classes and money flag in the registry's words as
the inputs to the verdict). Their descriptions and the download itself are not committed.

### The CommonGrants route

Compass is listed as a CommonGrants implementation, but that implementation is not a state publication. It is Agile
Six's proof-of-concept proxy at https://md.api.cg.a6lab.ai/common-grants, a third-party copy of Compass. Roadmap 14.4
(`docs/commongrants_states.md` on main) found it last synced 2026-11-24, carrying Compass's own status labels
("Recurring", "Confirm with agency") and never deleting a record. Its `openapi.json` names the licence MIT, and its
robots.txt holds content-signal comments and no rules. One page was read to see its size: 728 opportunities on
2026-12-01, against 3,171 rows in Compass's own CSV. **This audit does not use it for the Compass side**, which is
Compass's own public download. It reaches the audit only indirectly: OpenGrants' 107 `compass_listing` records come
through this proxy (OpenGrants labels them "Via Maryland Community Compass, synced Nov 24, 2026"), so they are a copy
of a copy as of that sync date.

## What was downloaded (kept in /tmp, not committed)

| File | Route | Size | Records |
|---|---|---|---|
| `commongrants.json` | https://opengrants.io/grants-in-maryland/commongrants.json | 4.8 MB | 612 |
| `opportunities.csv` | https://opengrants.io/grants-in-maryland/opportunities.csv | 1.2 MB | 612 (the same, flattened) |
| `data.json` | https://opengrants.io/grants-in-maryland/data.json | 5.0 MB | the page's own view |
| `incentives.csv` | https://compass.maryland.gov/api/v1/incentives/csv/ | 3.8 MB | 3,171 |
| one API page | https://md.api.cg.a6lab.ai/common-grants/opportunities?page=1&pageSize=1 | 5 KB | 1 (count: 728) |

Each host's robots.txt was read first; one GET per file, at least 3 s apart on a host, agent
`funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)`. The terms pages themselves were read the same way.

## Method

**The registry side**: every `program` row with `jurisdiction LIKE 'MD%'` and `level = 'state'` in the database restored
from `gh-pages` (last run 2026-11-30): 147 records from eight connectors. Two Commerce records were last seen on
2026-10-29 and 2026-11-19 (column `our_last_seen`).

**Their side.** OpenGrants: all 612 records, of three kinds it marks itself. These are 254 editorial `program` cards
(its "verified programs"), 107 `compass_listing`s taken through Agile Six's proxy of Compass (synced 2026-11-24), and 251 `opengrants_listing`s
auto-listed from its own database. Compass: its CSV has no field for who runs a program, only free-text sources, so a
row is a state program when its link is on a `maryland.gov` host or on the site of a state-created body (MSDE's
`marylandpublicschools.org`, MSAC, TEDCO, MARBIDCO, MEDCO, MCEC). That gives 1,029 of 3,171 rows. The rest are
county, city, nonprofit and private programs, and are out of scope. The agency is read from the host (the table is in
the script).

**Matching.** Each of their records is matched to at most one registry record. First by URL: host without `www.`, path
decoded and lowercased, query kept (MDOT's `PageId`), fragment dropped. Then by name within the agency: lowercased,
parentheses and the words "program", "Maryland", "the", "of", "for", "and" dropped, MET counted as DNR since `md_dnr`
reads MET's pages. Then a hand review (`maryland_review_2026-12-01.csv`, 110 rows, each with its reason):

- `match` (method `manual`): the same program under another link or name, or filed under another agency (the Jane E.
  Lawton loan is MEA's, listed under MCEC; CREP links MDA's page, the registry reads DNR's). 18 rows.
- `umbrella`: one program named on a page the registry reads as a single record, such as BRNI and Community Legacy
  inside DHCD's "State Revitalization Programs", or Grants Gateway's outcomes. Each was checked against the stored page
  text. Not the same program, so it counts as **missing**, but under a page the registry reads. 63 rows.
- `note`: the match stands, with a remark (which side the stored page supports, or that their record is the whole of
  several registry records). 29 rows.

**Vocabularies, in the CSV.** Status: OpenGrants' `open` and `forecasted` as they are, its "Recurring" (shown as
"Between cycles") as `closed`, "Confirm with agency" as `unknown`. Compass's `is_accepting_applications`
true/false/blank as `open`/`closed`/`unknown`. The registry's `paused` and `exhausted` count as closed. Applicants go
into five classes: government, nonprofit, business, individual, education. Education is dropped from both sides for
Compass, which has no such class. Money: a record is money when the source's own types include grant, loan, tax credit,
rebate, tax exemption or equity investment. OpenGrants' editorial cards count as money (its stated scope). Its own
database listings stay blank, since it labels every one "grant" by default.

**Verdicts, in SQL** (`v_coverage_maryland`):

- **stale**: the same program, where one side says open and the other closed or expected (`unknown` is no
  disagreement), or both state a deadline and they differ.
- **differently tagged**: the same program, where the applicant classes differ. `government_differs` marks the cases
  where the sides disagree on whether a government may apply.
- **missing**: theirs only. `agency_read` says whether a registry connector reads that agency.
- **registry only**: a registry record none of theirs is.
- **found**: the rest of the matches.

`our_open_past_deadline` marks a registry record held open after its stated deadline.

## The counts (from `v_coverage_summary`)

| Source | Records | Matched | Found | Stale | Diff. tagged | Gov. differs | Missing | in a read agency | under an umbrella | money | open to government | Registry only |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| OpenGrants, all | 612 | 97 | 63 | 9 | 25 | 8 | 515 | 141 | 33 | 282 | 170 | 52 |
| program cards | 254 | 62 | 35 | 7 | 20 | 7 | 192 | 52 | 12 | 192 | 124 | |
| Compass listings | 107 | 17 | 10 | 2 | 5 | 1 | 90 | 22 | 10 | 90 | 46 | |
| OpenGrants listings | 251 | 18 | 18 | 0 | 0 | 0 | 233 | 67 | 11 | (not stated) | 0 | |
| Compass (state hosts) | 1,029 | 137 | 81 | 19 | 37 | 4 | 892 | 229 | 30 | 427 | 320 | 19 |

The agencies the registry reads:

| Agency | Reader | OpenGrants records | matched | missing | Compass records | matched | missing |
|---|---|---|---|---|---|---|---|
| DNR | md_dnr | 72 | 13 | 59 | 117 | 14 | 103 |
| DHCD | md_dhcd | 48 | 26 | 22 | 77 | 39 | 38 |
| MEA | md_mea | 35 | 21 | 14 | 34 | 22 | 12 |
| Commerce | md_commerce | 22 | 17 | 5 | 35 | 29 | 6 |
| MDE | md_mde | 15 | 4 | 11 | 37 | 10 | 27 |
| MDOT | md_mdot | 18 | 3 | 15 | 24 | 3 | 21 |
| MHT | md_mht | 12 | 8 | 4 | 19 | 12 | 7 |
| MET (on DNR's site) | md_dnr | 8 | 2 | 6 | 11 | 1 | 10 |
| MDEM | md_mdem | 7 | 2 | 5 | 9 | 4 | 5 |

How to read it:

- **Counted the other way**, 95 of the registry's 147 Maryland records are in OpenGrants and 128 are in Compass.
- **14 are in neither.** Seven are Commerce tax credits and programs: Film Production Activity, Hire Our Veterans,
  Opportunity Zone Enhancement, More Jobs for Marylanders, R&D, Maryland MADE, Global Gateway. Five are MEA's: Energy
  Storage Income Tax Credit, Maryland RISE, L-GEM, Geothermal Rebate, Ground Source Heat Pump pilot. Two are DNR page
  records: the MET Environmental Education page and Tax Benefits of Conservation Easement Donations.
- **In the agencies the registry reads**, counting only records the source calls money, the registry has 79 of
  OpenGrants' 153 (52%) and 129 of Compass's 252 (51%). 22 and 30 of the missing are programs named on a page the
  registry reads as one record.
- **Commerce, MEA, DHCD and MHT are well covered.** DNR, MDE and MDOT are not. `md_mde` reads only MWIFA's seven
  financing rows and `md_mdot` three hand-listed pages, by design.

## The agencies the registry does not read

Missing records in agencies no connector reads, with how many the source states are money and open to a government
(OpenGrants / Compass):

| Agency | OpenGrants missing | money, government | Compass missing | money, government |
|---|---|---|---|---|
| GOCPP (crime prevention) | 45 | 40 | 45 | 42 |
| MDH (health) | 57 | 15 | 152 | 22 |
| MSAC (arts council) | 21 | 11 | 25 | 14 |
| Labor | 37 | 11 | 82 | 12 |
| MDA (agriculture) | 28 | 6 | 40 | 6 |
| DSCI (service and civic innovation) | 5 | 5 | 6 | 6 |
| MSDE (education) | 32 | 5 | 68 | 5 |
| MCEC (clean energy center) | 11 | 3 | 20 | 6 |
| MEDCO, RMC | 4, 3 | 2, 3 | 6, 5 | 6, 5 |
| DHS, MDoA, TEDCO, MHEC | 28, 13, 26, 38 | 3, 3, 3, 2 | 63, 12, 22, 55 | 3, 3, 2, 2 |

GOCPP is the largest gap for local governments, and it is already known: its robots.txt blocks the registry (CLAUDE.md:
"ask the office"). MDH, Labor, MSDE, DHS and MHEC are large but mostly serve individuals, students, providers and
employers.

## Gaps in agencies the registry reads

These are the missing records that a source states are money and open to a government, and that are not under an
umbrella page; "both" means both sources list it. These are their claims, unchecked against the agency pages.

- **DHCD**: Local Government Infrastructure Financing (LGIF), HOME Investment Partnerships, the Community Services Block
  Grant, Sustainable Communities designation, Rental Housing Program, LIHTC, Section 811, UPLIFT (both), Healthy Homes
  Production, the multifamily MEEHA programs.
- **DNR**: Program Open Space Stateside, the Outdoor Recreation Legacy Partnership and RARI (both on `land/Pages/NCG.aspx`),
  the Chesapeake Bay Implementation Grant, CZMA grants, Coastal Resilience, Whole Watershed, Roots for Resilience,
  Community Forestry Catalyst Fund, Abandoned Boat and Debris, Outdoor Equity mini-grants (all both, except CF2).
- **MDE**: the Section 319(h) nonpoint source grants, Biological Nutrient Removal cost-share, Clean Diesel, the
  Voluntary Cleanup Program (all both).
- **MDEM**: the Local Cybersecurity Support Fund, the State and Local Cybersecurity Grant Program, the State Disaster
  Recovery Fund (all both).
- **MDOT**: TAP Safe Routes to School, the Recreational Trails Program, Freight Rail grants, the Climate Focused Funding
  Portal (all both), and Section 5310 (Compass).
- **MEA**: Public Facilities Solar (both); the two offshore wind programs.
- **MHT**: Certified Local Government grants (both), the heritage area mini-grants, management grants and loans
  (Compass).
- **Commerce**: BRAC zones (Compass).

## Stale: who has it right

Each stale row's note says what the registry's stored page text (read 2026-11-30) supports; no agency page was
fetched again for this audit.

**Registry side.**

- Five records are held `open` after the deadline their own stored text gives (`our_open_past_deadline`): CDBG Recovery
  Housing (November 1), NourishMD (November 2), Housing Leadership Awards (November 1), SolarAPP+ (November 18),
  Volunteer Fire Assistance (November 25). The pages still say "open"; Compass says closed.
- **MEAP** (`md_dhcd` `.../maryland-energy-assistance-program`) is held `exhausted`. Its stored page says 2025–2026
  funds are spent but gives the next cycle as November 1, 2026 to September 30, 2027. Compass says open. Each side has
  page text behind it.
- **AAHPP Non-Capital Grants** (`md_mht`) is held `open`. Its stored page gives the deadline as "mid-November"; Compass
  says closed.
- **Followed up 2026-12-02** (roadmap 12.13i): the five and MEAP now read `unknown` (a page that says open, or spent,
  against its own dates contradicts itself); AAHPP Non-Capital stays `open`, because MHT's own index lists it as open
  and "mid-November" names no date.
- **Resilient Maryland** (`md_mea`): both say closed. The page gives "December 31, 2025" and "January 9, 2026", and
  the registry kept the first.

**Their side.**

- **OpenGrants reads a next opening as a deadline.** It holds Maryland Manufacturing 4.0 (`9854fd65`) open to
  2027-08-02, where the page says the next window opens August 2, 2027. It holds Main Street Improvement (`02ea00bf`)
  open to 2027-02-01, where the page says "Application status: Closed", opening February 2027.
- **OpenGrants holds closed rounds open**: Kim Lamphier Bikeways, where the stored page says FY 2027 awards were
  announced, and Museum Assistance, where the deadline was October.
- **Compass carries past cycles' dates**: Volunteer Fire Assistance 2025-09-15, RCES 2026-06-05, Megawatts for Maryland
  closed 2026-10-01 against a page open to December 7.
- **MWIFA's five programs** are `forecasted` in the registry: the banner read 2026-11-30 says closed until December
  2026. Both sources show them open from about December 1. That may be the round reopening; recheck after the next run.

## Differently tagged

- **Mostly a class more on their side.** Compass and OpenGrants often add individual or nonprofit to business programs
  (Commerce's tax credits and loans).
- **Government differs** on 12 matched rows:
  - **Strategic Closing Fund** (`md_commerce` `.../strategic-closing-fund`; OpenGrants `5736dac7`, Compass
    `economic-development-opportunities-program-fund-sunny-day`): both sources say governments may apply; the registry
    says business only.
  - **Baltimore Vacants Reinvestment Initiative** (`a4d9a0f6`, `baltimore-vacants-reinvestment-initiative`): both
    sources include government; the registry says nonprofit only.
  - **TOD Capital Grant and Revolving Loan Fund** (`md_mdot` `tod`): OpenGrants says business only; the registry says
    government.
  - **Shelter and Transitional Housing Facilities** (`ca98a48c`): OpenGrants says individuals; the registry says
    government, individual and nonprofit.
  - **Vocabulary only**: three MEA school programs, where the registry's `school` meets OpenGrants' "Public Agency".

## Limits

- **A snapshot.** The registry was read 2026-11-30 and the sources 2026-12-01. The verdicts are those dates' and do
  not move with the daily runs; `status_now` beside them does.
- **Their lists are not all funding.** OpenGrants' database listings include park passes, certifications, training
  courses and three MEA PDF attachments ("Attachment A: MEA's General Provisions"). Compass's state hosts include hunter
  courses and fee waivers. The money flag is each source's own typing, and OpenGrants' own listings have none.
- **Compass's state scope is a host rule.** A state program linked to a county page is out; a county's note on a state
  host is in.
- **One match per record of theirs.** A record of theirs that covers two registry records (MWIFA's whole list, the
  Historic Revitalization Tax Credit) matches one and is noted.
- **The umbrella calls rest on the stored page text naming the program.** They do not say the registry should split
  those pages; that is a separate decision.
- **The applicant classes are coarse**, and status `unknown` on either side is never counted as a disagreement.
- **Not checked by a person.** The review was done by one AI agent and no person has checked it; the 110 review rows
  carry their reasons for that check.

## What to do next (suggestions for Saj, none done)

1. Check the read-agency gaps above against their pages, those both sources list first. Add the ones a municipality can
   apply to, one connector at a time. DHCD's LGIF and HOME, DNR's NCG page (ORLP, RARI) and Program Open Space
   Stateside, MDEM's two cyber programs, MDOT's TAP and RTP pages and MHT's CLG grants look nearest to the registry's
   purpose.
2. Decide what the registry shows for a round its source still calls open after the stated deadline (five Maryland
   records here). Look again at MEAP and AAHPP Non-Capital on the next run.
3. Run the tagger on the government-differs rows (Strategic Closing Fund, BVRI, TOD, Shelter and Transitional Housing)
   and measure any rule change with `scripts/measure_tagger.py`.
4. For Maryland's next agencies: GOCPP (ask the office, as recorded), then MSAC, DSCI, RMC and MDA, which the sources
   say fund governments. Compass's CSV could serve as a discovery list of pages to read, never as a source of record:
   its entries are AI-extracted, by its own account.
5. Write to OpenGrants to confirm that CC BY 4.0 covers the Maryland downloads despite the 2022 terms' robot clause,
   and to Compass (compass@maryland.gov) to ask what licence its directory carries. Until then, keep committing only the
   match table.
6. Decide whether `cli.py coverage-load` joins the daily workflow. It only copies these CSVs, so it costs nothing, but
   the views are only useful after a fresh audit. Rerun the audit (`scripts/coverage_maryland.py` with the same review
   file) when Maryland's connectors change.
