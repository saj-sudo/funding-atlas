# Data dictionary

Every column a reader of `atlas.db` meets, in plain words. The schema is `db/schema.sql`; the model is
`pipeline/models.py`. "Stated" always means stated by the source. A null means the source does not state it.

## `program`: one row per source record

| Column | Type | Meaning | Null means |
|---|---|---|---|
| `id` | integer | Row key inside this database. Not stable across rebuilds from scratch; use `slug` or the source pair | never null |
| `source_connector` | text | Which reader produced the row, e.g. `md_dhcd` | never null |
| `source_id` | text | The record's key at its source: an opportunity id, or a page path | never null |
| `source_url` | text | The agency page or notice a person can open | never null |
| `external_number` | text | The agency's own number for the program or round | the source gives none |
| `name` | text | The program's name as the source prints it | never null |
| `slug` | text | Readable unique key: the name, the reader and the source id | never null |
| `level` | text | `federal`, `state`, `county`, `city` or `utility`: who runs the program | never null |
| `jurisdiction` | text | `US`, a state code, or `MD:Baltimore` for a place within a state | never null |
| `administering_agency` | text | Agency name | not stated |
| `agency_code` | text | Short code for the agency (the source's, or ours as `STATE-AGENCY`) | none |
| `funding_type` | text | `grant`, `cooperative_agreement`, `rebate`, `loan`, `tax_credit`, `forgivable_loan`, `formula`, `voucher`, `other` | the source's wording fits none clearly |
| `funding_source` | text | `direct` (the agency's own money) or `pass_through` (federal money the agency awards) | never null |
| `parent_program_id` | integer | Reserved for linking a pass-through round to its federal parent | not linked (always, today) |
| `amount_min`, `amount_max` | integer | Smallest and largest award, whole dollars | not stated |
| `match_required` | 0 or 1 | Whether the applicant must contribute matching funds | not stated (it does not mean "no") |
| `match_pct` | real | The stated match, as a percent | not stated |
| `status` | text | `open`, `forecasted`, `closed`, `paused`, `exhausted`, `unknown`, as stated on the last read | never null; `unknown` is the honest null |
| `opens_at`, `closes_at` | ISO date | When applications open and close | no date stated |
| `closes_at_text` | text | The source's own deadline wording, kept verbatim | no wording |
| `rolling` | 0 or 1 | Whether applications are taken at any time | not stated |
| `summary` | text | The source's description, markup removed | none given |
| `eligibility_text` | text | Who may apply, in the source's words | none given |
| `eligibility_structured` | JSON | Reserved | always, today |
| `record_hash` | text | SHA-256 of the record's content; a new hash is a change | never null |
| `first_seen` | UTC timestamp | First run that read the record | never null |
| `last_seen` | UTC timestamp | Latest run in which the source still listed it | never null |
| `last_changed` | UTC timestamp | Latest run in which its content differed | never null |

## Tags (one row per tag)

| Table | Column | Values |
|---|---|---|
| `program_applicant_type` | `applicant_type` | `municipality`, `county`, `state`, `tribe`, `special_district`, `school`, `higher_ed`, `housing_authority`, `nonprofit`, `business`, `household`, `individual`, `utility` |
| | `source_code` | The portal's own code, or the phrase that matched, so a tag can be traced to its evidence |
| `program_category` | `category` | `infrastructure`, `housing`, `energy`, `water`, `transportation`, `broadband`, `public_safety`, `parks`, `health`, `workforce`, `other` |
| `program_aln` | `aln` | Federal Assistance Listing Numbers the record names, e.g. `14.228` |

## History and operations

| Table | What a row is | Key columns |
|---|---|---|
| `run` | One read of one source | `connector`, `started_at`, `finished_at`, `status` (`ok`, `failed`), counts fetched, added, changed, missing, and `error` |
| `program_change` | One logged event on one record | `change_type` (`added`, `changed`, `missing`), `changed_fields` (JSON: each field's old and new value), `changed_at`, `run_id` |
| `raw_record` | The latest raw payload per source record, as received | `payload` (JSON), `fetched_at` |
| `code_release` | Commits that changed how a reader works, so a change can be told apart from a change at the source | see migration 0010 |
| `burden_program` | One state program in the application burden reading (2026-12-01, 46 programs) | source key, `state`, `read_as` (`portal`, `agencies`), `funding_source`, `guide_url` (NULL: page or record only), `read_on`, `note` |
| `program_burden` | One item of that reading: what the source says an applicant needs | `item` (ten scored: `sam_uei`, `state_vendor`, `portal_account`, `audit`, `match`, `resolution`, `letters`, `pre_application`, `plans_reports`, `reimbursement`; two recorded: `required_attachments`, `ta_offered`), `code` (`yes`, `no`, `not_stated`), `value` (match percent or attachment count), verbatim `quote`, `quote_url`. Loaded from `data/burden/*.csv` by `cli.py burden-load`; method in `docs/burden/method.md` |

## Views worth knowing

| View | Answers |
|---|---|
| `v_navigator_program` | What can a local government apply to now? (the state pages) |
| `v_navigator_between` | Which state rounds closed recently and may return? |
| `v_navigator_unstated` | Which eligible state programs state no status or date? |
| `v_navigator_change` | What changed, newest first? |
| `v_navigator_coverage` | Per state: agencies and records read, and when |
| `v_municipal_relevance` | Why is a record graded likely, possible or unlikely for a municipality? Every rule is a column |
| `v_change_cause` | Was a logged change the source's, or possibly ours (a reader was edited)? |
| `v_briefing` | What is open for one kind of applicant? (`cli.py briefing`) |
| `v_burden` | Per coded program: the ten burden codes, `burden_count` (requirements stated) and `stated_count` (items the source settles); read the two together |
| `v_burden_summary`, `v_burden_item` | The burden reading by how the state is read, funding source and guide; each item's yes, no and not-stated counts (`docs/burden/memo_2026-12.md`) |

The same records in the CommonGrants open standard: `docs/commongrants.md`.
