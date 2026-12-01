# Prior art: who else publishes public funding programs (checked 2026-11-29)

Why this file exists: a review on 2026-11-29 asked whether the registry repeats work someone else has done, and
whether it should become something else. The answer recorded in the decisions log is no pivot. This file holds the
evidence, with what was and was not verified, so the question is not re-argued from memory.

**How it was checked.** Web searches and page reads on 2026-11-29, in one sitting. "Opened" means the page was
loaded; "snippet" means only a search result summary was seen. Prices and counts are each site's own claims. Nothing
here was tested by signing up, and no download or API link was exercised. Re-check a row before quoting it.

## The standard: CommonGrants

CommonGrants (https://commongrants.org, code at https://github.com/HHS/simpler-grants-protocol) is an open standard
for funding-opportunity data from the HHS Simpler.Grants.gov team. Releases seen on 2026-11-29: core 0.5.0
(2026-10-13), a TypeScript SDK and CLI, and a Python SDK (`common-grants-sdk` 0.9.0). Opened: the releases page and
the Opportunity model page.

Its implementations page (https://commongrants.org/implementations/, opened) lists Simpler.Grants.gov and four state
systems: the California Grants Portal, Maryland Community Compass, Pennsylvania eGrants and Washington FundHub. The
repository carries a state adoption playbook.

**What that means here.** A new schema would be wrong, and "an adapter that publishes one state in CommonGrants"
repeats work the states themselves are doing. The registry publishes in the standard instead
(`docs/commongrants.md`).

## Who covers what

| Who | What it is | Free? | State programs for local governments? | Change history? | How checked |
|---|---|---|---|---|---|
| Grants.gov / Simpler.Grants.gov | Federal notices | Yes | No (federal only) | No | known source; we read it |
| California Grants Portal | One state's own portal, CSV and API on data.ca.gov | Yes | California only | No | snippet; we read its CSV (`ca_grants`) |
| Maryland Community Compass (https://compass.mgo.benefits.maryland.gov/) | Maryland's own directory, 3,100+ programs by its count, mostly for residents and organizations | Yes | Maryland only | Not seen | opened |
| Maryland InfoPortal (Department of Planning) | "700-plus state programs" for local governments, organizations and individuals; HTML search, no download or API seen | Yes | Maryland only | No | app opened; the count is from a snippet |
| Governor's Grants Office (grants.maryland.gov) | A resource library of links and a contacts directory | Yes | Links only | No | opened; also `docs/connectors/md_dhcd.md` |
| OpenGrants (opengrants.io) | Grant search; a Maryland page claiming 612 state programs from 28 agencies with CommonGrants routes, CSV and JSON, marked CC BY 4.0 | Maryland page open; the product is $9 a month after a trial | One state seen in the open | Not seen | Maryland page and home page opened |
| Granted (grantedai.com) | Grant discovery and drafting; claims 144 sources across 50 states | Search is free by its own account | Unverified | Not seen | snippets only |
| GrantExec (Euna Solutions) | Grant search for governments with eligibility pages such as cities and townships | Trial, then paid; no prices shown | Yes, by its own pages | Not seen | home page opened |
| Grantable | Grant search with a state filter; its page showed 24 grants under that filter | Free tier, paid plans from $50 a month | Thin on the day checked | Not seen | opened |
| Instrumentl | Discovery and tracking for nonprofits | No; about $299 a month and up | Some | Not seen | snippets |
| GrantWatch | Listings for nonprofits, businesses and individuals | No; $22 a week to $100 a quarter | Some | Not seen | snippets |
| Local Infrastructure Hub | Free help for towns on federal grants | Ended March 2026 | Mainly federal | No | snippet; SPEC already names it |
| Lexipol GrantFinder, eCivis | Paid grant search sold to governments | No | Yes | Not seen | not re-checked on 2026-11-29 |

## The position

No one was found publishing, free and under an open licence, a registry of state funding programs across many
states that is indexed by who may apply and keeps a field-level record of every change. Single states publish their
own; the multi-state tools are paid or keep their data closed. That is the registry's place, and it is stated here
as "none found on 2026-11-29", not as "none exists".

Three consequences:

1. **Publish in the standard.** Done: `commongrants/<state>.json` on every build.
2. **Measure coverage against the open single-state sources.** Maryland first: the registry's Maryland records
   against OpenGrants' open Maryland download and Community Compass (roadmap).
3. **Read the states' own CommonGrants feeds where they beat a page reader** (California, Maryland, Pennsylvania,
   Washington), before writing another connector for those states (roadmap).

## Not verified

- Whether Simpler.Grants.gov serves CommonGrants routes in production (a decision record of October 2025 said
  staging).
- Whether the four state implementations publish complete catalogues or pilots.
- OpenGrants' coverage outside Maryland, and the terms of its general API.
- Any vendor's actual coverage of state programs. Their own counts disagree between pages.

## Re-check for 14.1, the application burden index (2026-12-01)

Three web searches before building, snippets only (no page opened): program-level application burden scoring;
GAO on grant application burden for small and rural communities; Headwaters Economics' Rural Capacity Index.

- **Headwaters Economics, Rural Capacity Index**: scores *communities* 0 to 100 on staffing, resources and expertise to
  apply for and manage funding (12 indicators); used to steer funders toward low-capacity places, and in an analysis
  of FEMA's BRIC awards. A community score, not a program score.
- **GAO**: several 2025 products describe application and reporting requirements as a barrier (GAO-25-107674 on
  Tribes, GAO-25-107455 on rural and tribal transit, a rural water report); they describe burden and recommend
  technical assistance. None scores programs.
- **Academic**: one study measures the burden of local match requirements on federal grants over time (one item, federal
  awards); "Reducing Local Capacity Bias in Government Grantsmanship" argues access depends on state choices and local
  capacity. Neither codes state programs item by item.
- States publish their own scoring rubrics (how they rank applications), which is the reverse question.

**Verdict, as before: none found** scoring individual state programs on what an applicant must have before applying.
Built as `docs/burden/` (2026-12-01).
