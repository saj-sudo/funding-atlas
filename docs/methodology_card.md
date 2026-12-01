# Methodology card: the Funding Atlas registry

A one-page account of what the dataset is, how it is made and where it is weak, for someone deciding whether to
rely on it. The column-by-column reference is `docs/data_dictionary.md`. Figures are from the published database
of 2026-11-29 and will drift; the site's About page carries the current ones.

| | |
|---|---|
| **What it is** | A registry of public funding programs (grants, loans, rebates, tax credits) that governments in the United States offer, one row per source record, with a field-level log of every change |
| **Steward** | Saj Chandoo, solo. Questions and corrections: an issue on https://github.com/saj-sudo/funding-atlas |
| **Coverage** | Federal: Grants.gov notices and SAM.gov Assistance Listings. State: 38 states have at least one source; 12 states and DC have none, each with a recorded reason (`docs/ROADMAP.md`) |
| **Size** | 8,006 records: 3,888 federal, 4,118 state and local. 80 source readers |
| **Refresh** | Every source is read once a day by a scheduled job. Each run is logged with its counts and any error |
| **History** | Since 2026-10-16. 1,846 logged changes and 213 disappearances from a source as of 2026-11-29 |
| **Licence** | Records: Open Database License 1.0. Code: MIT |
| **Formats** | The whole SQLite database (`atlas.db.gz`); per state: `summary.json`, `commongrants/<state>.json` (open standard), `feed.xml` and `changes.json` (change log), `deadlines.ics` (calendar) |

## How a record is made

1. **Read.** A reader ("connector") fetches a public source: a portal's API or CSV where one exists, otherwise
   agency pages. One module per source, each with a document written before the code
   (`docs/connectors/`) stating the URL, a raw sample and the field mapping.
2. **Normalize.** The raw record is mapped to one model (`pipeline/models.py`). Rules shared by every state, such
   as which phrases mean a municipality may apply, live in one file (`connectors/text.py`).
3. **Compare.** The record is hashed. A new hash is logged as a change with the old and new value of each field.
   A record missing from its source is re-checked, then logged as missing.
4. **Publish.** The site and the downloads are rebuilt from SQL views. The analytical rules are in the views, so
   they can be read and audited (`db/migrations/`).

## Rules that protect accuracy

- **Nothing is inferred.** A field the source does not state is null. A deadline given as "February" is kept as
  those words, not turned into a date.
- **Status is what the source said on the run date**: open, forecasted, closed, paused, exhausted or unknown.
  `unknown` is used whenever the source does not settle it. 3,507 of 8,006 records are `unknown`, mostly federal
  Assistance Listings and state directory pages that describe a program without stating a round.
- **A past deadline outranks a stale page.** A record whose stated close date has passed is not listed as open
  even if its page still says it is.
- **Sources that refuse are not read.** A robots.txt that disallows the reader, a login wall or a block is
  recorded as the reason and left alone.
- **A rule change is measured before it ships**: on every stored record and every test fixture, so a change to
  one state's wording cannot quietly move another state's records.

## Known limits

- **Completeness is not claimed.** A state with a source is not a state fully covered. Most of the newest states
  have one or two agencies. No count of "all programs in a state" exists to measure against; a first measurement
  for Maryland is planned (`docs/prior_art.md`).
- **Many fields are sparse because sources are.** Of the 4,118 state records: 984 state no close date, 2,976 no
  maximum award, 1,783 do not say whether a match is required, 468 have no eligibility text, 306 no description.
- **Applicant tags come from wording.** 884 state records carry no applicant tag because the source names no
  applicant in text the rules recognize. A tag means the source's words matched a rule, not that an agency
  confirmed eligibility.
- **The municipal relevance tier is a heuristic** with one known weakness: business programs that merely admit
  local governments rank as likely (`docs/SPEC.md`).
- **Dates come from pages written for people.** A page that changes its layout can stop yielding a date; the
  reader then records `unknown`, and the change log shows the day it happened.
- **California dominates the state count** (2,036 of 4,118), because its portal publishes every past round.
- **The application burden reading is a first pass.** What 44 state programs say an applicant needs before applying
  (`docs/burden/`) was coded by AI agents from saved page and guide text, every quote checked by script against its
  source, reviewed by AI, and five programs re-coded blind by a second agent (57 of 60 items agreed; two
  corrected); no person has checked the codes. The program pages show the reading date and link this method. It counts what the applicant is told, not every
  rule that applies.
- **One person maintains it.** A source that changes shape is fixed when it is noticed in the daily run.

## Appropriate and inappropriate use

Use it to find programs, to watch for changes, and to compare what states publish. Do not treat a row as
eligibility advice or a deadline as authoritative: every row links to the agency page, which is the record of
truth. Do not use counts across states as a measure of how much funding a state offers; they measure what each
state publishes in a readable form.
