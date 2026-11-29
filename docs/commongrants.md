# CommonGrants export: `commongrants/<state>.json`

One file per state with at least one stored program: `https://saj-sudo.github.io/funding-atlas/commongrants/md.json`.
Written on every build by `pipeline/commongrants.py`, called from `scripts/build_site.py`. Each item is a
CommonGrants `OpportunityBase` record (https://commongrants.org/protocol/models/opportunity/), core 0.5.0, the
release current on 2026-11-29. `docs/prior_art.md` says why the registry publishes in this standard.

**This is a file, not an API.** CommonGrants also defines routes (`/common-grants/opportunities` and search). A
static site cannot serve search, so this export is the record model only. Being listed as an implementation may
need the routes; that is a question for the CommonGrants team (roadmap).

## What is in it

- Every stored **state and local** program, any status: open, announced, closed, and status not confirmed. That is
  wider than a state page, which lists what a local government can apply to. On 2026-11-29 that was 4,118 records
  in 38 states, 12.6 MB in all.
- **No federal records.** Grants.gov's notices are published in this format by Simpler.Grants.gov itself. A second
  copy under our ids would be a worse one.

## Envelope

```json
{
 "generatedAt": "2026-11-29T06:00:00Z",
 "protocol": {"name": "CommonGrants", "version": "0.5.0", "model": "OpportunityBase", "mapping": "<this file>"},
 "license": {"records": "ODbL-1.0", "attribution": "Funding Atlas", "source": "https://github.com/saj-sudo/funding-atlas"},
 "state": "MD",
 "count": 146,
 "items": [ { "...one OpportunityBase per program..." } ]
}
```

## Field mapping

| CommonGrants | From `program` | Rule |
|---|---|---|
| `id` | `source_connector`, `source_id` | A UUID (version 5) derived from the two, under a fixed namespace. The same source record has the same id on every build. It is ours, not the agency's. |
| `title` | `name` | As stored. |
| `description` | `summary` | Required by the standard. When the source gives none it is an empty string, never our wording (306 records on 2026-11-29). |
| `status.value` | `status` | See the status table. |
| `createdAt` | `first_seen` | When the registry first read the record. Not the agency's posting date. |
| `lastModifiedAt` | `last_changed` | When the registry last saw the record change. |
| `source` | `source_url` | The agency's page. |
| `funding.minAwardAmount`, `maxAwardAmount` | `amount_min`, `amount_max` | Whole dollars as a decimal string, currency `USD`. Absent when null. `totalAmountAvailable` and award counts are never set: the registry does not store them. |
| `keyDates.postDate` | `opens_at` | A single-date event. Absent when null. |
| `keyDates.closeDate` | `closes_at`, `closes_at_text`, `rolling` | A date gives a single-date event, with the source's wording as its `description` when stored. No date gives an `other` event whose `details` is the source's wording; a rolling program with no wording says "Applications are accepted on a rolling basis." No date, no wording and not rolling: absent. |
| `funders.primary` | `administering_agency` | The name as stored, with a derived UUID per agency name within a state. Two spellings are two ids: names are not merged. Absent when null. |
| `acceptedApplicantTypes` | `program_applicant_type` | See the applicant table. Absent when the record has no tags. |
| `identifiers.otherIds.fundingAtlas` | `slug` | The registry's own key. |
| `identifiers.otherIds.sourceNumber` | `external_number` | The agency's number, when it has one. |

### Status

| Ours | CommonGrants |
|---|---|
| `open` | `open` |
| `forecasted` | `forecasted` |
| `closed` | `closed` |
| `paused` | `custom`, `customValue: "paused"` |
| `exhausted` | `custom`, `customValue: "exhausted"` |
| `unknown` | `custom`, `customValue: "unknown"` |

`unknown` means the source states no status and no date that settles it. It is the registry's rule that `unknown`
beats a guess, so it is never folded into `closed`.

### Applicant types

Only an exact equivalent is mapped. Everything else goes out as `custom` with our tag, because the standard's
nearest word says more than the source did.

| Ours | CommonGrants | Why |
|---|---|---|
| `municipality` | `government_municipal` | same thing |
| `county` | `government_county` | same thing |
| `state` | `government_state` | same thing |
| `tribe` | `government_tribal` | same thing |
| `special_district` | `government_special_district` | same thing |
| `individual` | `individual` | same thing |
| `nonprofit` | `custom` | the standard's two nonprofit values state 501(c)(3) status; we do not record it |
| `higher_ed` | `custom` | the standard splits public and private |
| `business` | `custom` | the standard splits by size |
| `school` | `custom` | `school_district_independent` is narrower than our tag |
| `housing_authority`, `household`, `utility` | `custom` | no equivalent |

This is the mapping's main loss: a reader filtering on the standard's nonprofit values will not find our nonprofit
rows. It is feedback to send upstream (a plain `nonprofit` value, or guidance on unknown sub-type).

### `customFields`

Each is `{name, fieldType, value, description}`. Always present: `jurisdiction`, `level`, `fundingSource`,
`atlasStatus` (our six-value status, so nothing is lost in `custom`), `lastSeen`, `sourceConnector`. Present when the
source states them: `fundingType`, `matchRequired`, `matchPercent`, `rolling`, `eligibilityText`, `agencyCode`,
`categories`, `assistanceListings`. Present when the program has a page on the site: `atlasPage`, which carries its
change history.

`lastSeen` is how a reader tells a record still on its source from one the source dropped.

## Checks

`tests/test_commongrants.py` holds the rules above and validates every fixture record against the standard's own
models (`common-grants-sdk`, a dev dependency only; the build does not import it). On 2026-11-29 all 4,118 records
of the published database validated.
