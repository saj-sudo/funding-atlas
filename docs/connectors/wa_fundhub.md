# `wa_fundhub`: Washington FundHub (surveyed and built 2026-12-01)

**Why.** 14.4 (`docs/commongrants_states.md`) found that Washington's own funding finder, FundHub, serves its
catalogue through WordPress's public REST route, with statuses, dates, amounts, cost share and applicant types: the
first dated rows for Washington. `wa_fund_directory` (the Treasurer's Fund Directory, no status or dates) stays
alongside (Saj, 2026-12-01); the overlap is small and noted below for a later dedupe.

## Source

- **Site**: https://fundhub.wa.gov/ (WordPress with Yoast). `robots.txt`: `User-agent: *` / `Disallow:` (nothing
  refused), read 2026-12-01.
- **Route**: `GET https://fundhub.wa.gov/wp-json/wp/v2/funding?per_page=100&page=N`, no key. Headers `X-WP-Total`
  (555 on 2026-12-01) and `X-WP-TotalPages` (6). One post per funding opportunity, custom post type `funding`.
- **Term names**: `GET /wp-json/wp/v2/funding-audience`, `/funding-sector`, `/funding-type` (`?per_page=100`), so a
  post's term ids read as FundHub's own labels. Nine requests a run, 1 s apart.

## What a post holds (fields read)

| Field | Example | Notes |
|---|---|---|
| `id` | `2231` | stable WordPress post id; our `source_id` |
| `link` | `https://fundhub.wa.gov/funding/anaerobic-dairy-digester-program/` | FundHub's page for the post; our `source_url` |
| `title.rendered` | `Anaerobic Dairy Digester Program` | HTML entities decoded |
| `acf.federal_or_state` | `state` / `federal` / blank | 129 state, 422 federal, 4 blank |
| `acf.funding_status` | `active` / `closed` / `expired` | FundHub's own label |
| `acf.application_open_date`, `acf.application_close_date` | `20261012`, `20261201` | `YYYYMMDD` or null |
| `acf.source` | `WA Department of Commerce` | the funder as typed; several spellings of one agency |
| `acf.award_start`, `acf.ending_amount`, `acf.total_amount` | `0`, `10000000`, `10,000,000` | `0` and `1` are the form's defaults |
| `acf.cost_share` | `yes` / `no` / blank | |
| `acf.pre_application` | `yes` / `no` / blank | |
| `acf.description`, `acf.eligibility` | prose, some HTML | |
| `funding-audience` | term ids: Local Government, Tribes, Nonprofits, Businesses, State Agencies, Utilities, Education, Individuals, Agriculture, Rural | |
| `funding-sector` | term ids: Resilience, Energy Efficiency, Climate, Land & Water Management ... | |
| `funding-type` | term ids: Grant, Loan, Rebate, Cooperative Agreement, Competition, Request for Proposal, Request for Information, Incentive | |
| `modified_gmt` | `2026-11-05T23:39:01` | stored in the payload, not mapped |

Not read: `contact` (a named person and e-mail: never saved, as with `nm_dfa`), `technical_assistance_contact`,
`score`, `score_reason` (empty), `yoast_head*`, `requirements`, `resources`.

## Scope

- **Posts marked `state`** (129). **Blank** posts only when `source` names a Washington state body: on 2026-12-01 one
  of four, Public Works Board Pre-Construction Funding (715); the other three are USDA Forest Service, a DOE program
  and Washington Sea Grant. **Federal** posts are left to `grants_gov`.
- A post FundHub marks `state` is kept as FundHub marks it, even where `source` names a city or an association (City
  of Bellevue, AWC): FundHub's classification, not ours.

## Mapping

| Program field | From |
|---|---|
| `source_id` | `id` |
| `source_url` | `link` |
| `name` | `title.rendered`, entities decoded |
| `level`, `jurisdiction` | `state`, `WA` |
| `administering_agency` | `acf.source`, trimmed; null if blank |
| `funding_type` | the first `funding-type` term that names ours (Grant, Loan, Rebate, Cooperative Agreement); else the shared keyword on the name |
| `funding_source` | `direct` (FundHub does not say whether state money is federal pass-through) |
| `amount_min` | `acf.award_start` when above 1 (0 and 1 are the form's defaults, read as not stated) |
| `amount_max` | `acf.ending_amount` when above 0 |
| `match_required` | `acf.cost_share`: yes true, no false, blank null |
| `opens_at`, `closes_at` | the application dates (a full year always) |
| `status` | below |
| `summary` | `acf.description`, HTML stripped |
| `eligibility_text` | `acf.eligibility`, HTML stripped |
| `eligibility_structured` | `{"audience": [...labels], "pre_application": ..., "total_amount": ...}` where stated |
| `applicant_types` | the audience labels through the shared tagger (`applicant_types_for`; "Local Government" reads as municipality and county, as New Mexico's label does); the prose eligibility is not tagged, since it often names partners |
| `categories` | each sector label through `PORTAL_CATEGORIES` (four FundHub labels added there, below) |

**Status** (what FundHub says, held to its own dates on the run date):
- `active`: `open`, unless its open date is after today (`forecasted`) or its close date is before today (`unknown`:
  the label and the post's own date disagree; 14.4 found the CommonGrants proxy calling such rows open).
- `closed`, `expired`: `closed`, unless the open date is after today (`forecasted`, the `pa_grants` rule).

**Category labels added to `connectors/text.py`** (once, measured): Energy Efficiency to `energy`, Buildings &
Infrastructure to `infrastructure`, Land & Water Management to `water`, Hazard & Emergency Management to
`public_safety`. Resilience, Climate, Environmental Justice, Agriculture, Manufacturing, Technology and Home & Vehicle
Upgrades name none of ours and fall to `other`.

## The sample, 2026-12-01

130 posts in scope: FundHub labels 11 `active`, 116 `closed`, 3 `expired`. Funding types 98 Grant, 22 Request for
Proposal, 7 Competition, 4 Loan, 3 Rebate. Audiences: Local Government 91, Tribes 85, Nonprofits 78, Businesses 48,
State Agencies 43. Close dates on 126; award maximum on about 110. Last modified from 2024-09 to 2026-11.

## Against `wa_fund_directory`

Different catalogues (the Treasurer's list of standing programs against FundHub's rounds). 14.4 found 3 exact title
matches, 9 at a 0.8 fuzzy match and 1 shared link. The query that counts them after the first run is below; a dedupe
is a later decision.

```sql
SELECT f.source_id, f.name, d.source_id AS dir_id, d.name AS dir_name
FROM program f JOIN program d ON d.source_connector = 'wa_fund_directory'
 AND (lower(trim(d.name)) = lower(trim(f.name)) OR d.source_url = f.source_url)
WHERE f.source_connector = 'wa_fundhub';
```

## Implemented (2026-12-01)

`connectors/wa_fundhub.py`; tests `tests/test_wa_fundhub.py` (fixtures in `tests/fixtures/wa_fundhub/`: nine posts
covering active with and without dates, expired, closed with cost share and amounts, the Public Works Board blank post,
a blank federal funder and a federal post, both left out; the three term lists). The four sector labels in
`connectors/text.py` moved nothing: `measure_tagger.py` 0 of 8,010 stored records, `measure_fixtures.py` 0 of 321.

**Two live reads** into a copy of the database restored from `gh-pages`: 130 added, then no changes. 11 `open`, 119
`closed`; close dates on 124, an award maximum on 98, cost share stated on 107. Applicant tags: municipality and county
89, tribe 83, nonprofit 76, business 47, state 42, individual 11. Categories: energy 42, infrastructure 23, water 18,
public safety 2, transportation 1.

The 11 open include five with no dates at all (Weatherization Assistance, Green Jobs Grant Program 2025, Climate Corps
Network, Community Development Block Grants, Multiuse Roadway Safety Account): FundHub labels them active and states no
window, so they read as FundHub says. A label left `active` after a round ends would show here; no post was in that
state on 2026-12-01 (every `active` post's close date, where it has one, is today or later).

**Overlap with `wa_fund_directory`** (the query above): 3 programs by exact title or link (Aquatic Invasive Plants
Management, Freshwater Algae Control, Safe Routes to School). Both stay; a dedupe is a later decision.
