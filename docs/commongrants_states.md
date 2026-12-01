# The states' CommonGrants feeds against our readers (roadmap 14.4, 2026-12-01)

Roadmap 14.4: "Read the states' own CommonGrants feeds (California, Maryland, Pennsylvania, Washington) where they beat a
page reader, before another connector for those states." Saj's instruction for the session: survey and verdict, then
stop. Nothing here replaces a connector; no code changed. A switch would change stored record keys (change logs, stars,
per-program feeds), so any switch waits on Saj's yes.

**How it was checked.** One sitting on 2026-12-01, 18:10 to 18:20 UTC. `httpx` with the registry's User-Agent, each
host's `robots.txt` read first, at least 3.2 s between requests to a host, no login, no key, no browser. Every feed was
paged in full; the registry side is a copy of the database restored from `gh-pages` (last run 2026-11-30, 22:29 to
22:50 UTC), queried read-only. The samples and the comparison database are in `/tmp/cg14/` on the session machine and
are not kept; the queries are at the end of this file so the comparison can be rerun.

## The headline: these are not the states' feeds

The implementations page (https://commongrants.org/implementations/) lists California Grants Portal, Maryland
Community Compass, Pennsylvania eGrants and Washington FundHub. Each listing says the same thing: **"Built by Agile Six
as a reference implementation, using public data from"** the state's portal. Maintainer: Agile Six. Code: MIT, at
`github.com/agilesix/cg-api-ca`, `-md`, `-pa`, `-wa`. Each README calls itself "a proof of concept ... and a reference
template". They run on Cloudflare Workers under `a6lab.ai`, not on any state host.

So no state publishes CommonGrants itself. What exists is a third party's proxy of each state's portal. Two rules in
every README matter to us:

- **"Records are never deleted — an opportunity removed upstream stays at its last-known state."** A proxy keeps
  dropped records with no marker. The registry's `missing` change and `lastSeen` field have no equivalent.
- **Incremental sync** on the source's last-modified value (California, Maryland, Washington): a record's status is
  computed when the record last changed upstream, not on the run date.

All four answer publicly with no key. Their `robots.txt` is Cloudflare's content-signal preamble with no directives
and no signals set, so nothing disallows us. Routes, the same on all four:

| Route | Answers | Notes |
|---|---|---|
| `GET /common-grants/opportunities?page=&pageSize=` | 200 | `pageSize` at most 100 (OpenAPI at `/openapi.json`); `paginationInfo.totalItems` |
| `GET /common-grants/opportunities/{oppId}` | 200 | tried on Washington |
| `POST /common-grants/opportunities/search` | 200 | tried on Pennsylvania with a status filter: 82 open; sorts by close date |
| `GET /health` | 200 | `{"lastSync": ...}`, the last ETL run, not the newest record |

Ids are UUID version 5, deterministic from the source key under a namespace the READMEs do not state (it is not the
standard DNS, URL, OID or X.500 namespace). Each record also carries the native key as a custom field (`caPortalId`,
`mdSlug`, `paSlug`, `waWordPressId`/`waSlug`), which is what a connector would key on. The registry's own CommonGrants
ids (`docs/commongrants.md`) are already UUID v5 of our own keys, so the feeds' ids would never be ours either way.

## Per state

| State | Feed (base URL) | Public | Records | Upstream it proxies | Our reader | Verdict |
|---|---|---|---|---|---|---|
| CA | `https://ca.api.cg.a6lab.ai/common-grants` | yes, no key | 2,013 | data.ca.gov CKAN DataStore (the same Grants Portal data as our CSV) | `ca_grants`, 2,036 | **worse** |
| MD | `https://md.api.cg.a6lab.ai/common-grants` | yes, no key | 728 | Community Compass API, `compass.maryland.gov/api/v1/incentives/` | eight agency readers, 147 | **worse as a replacement**; 14.3's material |
| PA | `https://pa.api.cg.a6lab.ai/common-grants` | yes, no key | 395 | "Pennsylvania eGrants Beta API", `egrants-apibeta.azurewebsites.net/api/grants/` | `pa_grants`, 380 | **feed worse**; its upstream **equal in content and far cheaper** |
| WA | `https://wa.api.cg.a6lab.ai/common-grants` | yes, no key | 129 | FundHub's WordPress REST route, `fundhub.wa.gov/wp-json/wp/v2/funding` | `wa_fund_directory`, 128 | **feed worse than FundHub's own route**; FundHub is a different, richer catalogue: a new-connector candidate, not a switch |

### California: worse

The feed is a reshaping of the same Grants Portal data our CSV reader reads, and it is behind.

- **Count and overlap** (C1): ours 2,036, feed 2,013; 2,008 share a PortalID. 28 are ours only, 21 of them open or
  forecasted rows first seen between 2026-10-28 and 2026-11-24 (C2); 5 are the feed's only (rows the CSV no longer
  carries, kept by the never-delete rule).
- **Freshness** (C17, CA LastUpdated check): the newest record in the feed was modified 2026-10-06, and no record
  has synced since 2026-10-06, though `/health` reports an ETL run at 16:00 UTC today. Our stored CSV rows carry
  `LastUpdated` up to 2026-11-25, 66 of them after 2026-10-06; our log holds 191 `changed` entries on 182 California
  programs since 2026-10-07 (C5). The incremental high-watermark is stuck, or the DataStore stopped updating; which,
  we cannot check, because data.ca.gov's `robots.txt` disallows `/api/` for every agent (the reason `ca_grants` reads
  the CSV download and not the API, `docs/connectors/ca_grants.md`). The feed reads a path we do not.
- **Status** (C3, X1, X2): 215 rows say `open`; 76 of them closed by their own close date before today. 79 rows we
  call `closed` the feed calls `open`, 76 of them past their close date.
- **Fields**: close dates agree on 1,880 of 2,008 shared rows and the rest are both null bar 4 (C4); award maxima agree
  808 of 809 and the feed has none we lack (C18, C19). It adds `totalAmountAvailable` (1,782 rows), which the CSV
  carries too (`EstAvailFunds`) and the registry chooses not to store. Applicant types are the portal's labels as
  `custom` (`Public Agency`, `Nonprofit`, `Business`): no more than the CSV says, and our tagger maps more of them.
- **Cost**: the CSV is one request a run; the feed would be 21.

Nothing to gain. Keep `ca_grants` on the CSV.

### Maryland: worse as a replacement; leave to 14.3

A public route exists and answers. 728 records from Compass, filtered by the proxy to grants scoped state, county,
local or regional, publicly funded, and not rated low by Compass's own data-quality field. 14.3 (another session) owns
coverage against Compass and OpenGrants; what follows is only what the feed serves.

- **Scope** (a rough split by link host): 318 rows link to a `maryland.gov` page, about 222 to a county or city,
  about 188 elsewhere (federal, private, regional bodies). 376 distinct agency names.
- **Status** (C14, C15): 191 `open`, 486 `custom: Recurring`, 51 `custom: Confirm with agency`. These are Compass's
  curation (its "accepting applications" and "recurring" flags), not what an agency's page says on the run date, so
  they do not meet the registry's status rule. Only 2 of the 191 open rows are past a stated close date.
- **Freshness**: every record last synced 2026-11-24 08:01 UTC; `/health` reports an ETL run 2026-12-01 08:01.
- **Against our eight readers** (C16, a pointer only): 64 of our 147 Maryland state records share a source URL with a
  feed row.

Not a replacement for an agency reader. The Compass API itself (`compass.maryland.gov/api/v1/incentives/`, per the
proxy's README) was not fetched here; 14.3 should read it directly rather than through the proxy, for the never-delete
reason above.

### Pennsylvania: the feed is worse; its upstream would make `pa_grants` far cheaper with no key change

**The feed.** Fresh: all 380 live records synced today (2026-12-01, 15:15 to 16:00 UTC; refreshed every four hours).
But for our purposes worse than what we have:

- **Overlap** (C6, C7): all 380 of ours are in it by key (our `dced/51` is its `dced51`). It has 15 more: one Council
  on the Arts round (`open`, no close date), five State Fire Commissioner and nine Fish and Boat Commission grants
  (`closed`), last synced in June or August 2026. None is in pa.gov's index or the beta API below today, and none is
  in our store. The never-delete rule again.
- **No applicant types at all**: `acceptedApplicantTypes` is empty on all 395 rows (C10). We tag 297 of 380.
- **Source link**: `source` is the apply link (192 rows point at `https://grants.pa.gov/Login.aspx`); the pa.gov grant
  page, which is ours, is not in the record.
- **Status** (C8, X3): the nine DCNR and DMVA rounds that open in January and February 2027, which we call
  `forecasted`, the feed calls `closed`. Close dates agree on 376 of 380 (two more are null on both sides); the two
  that differ are PHMC rounds that rolled to 2027 dates in today's data, after our last run.
- It adds `totalAmountAvailable` (185 rows), process steps, FAQs and resource links, all of which are in the record we
  already store.

**Its upstream** is the finding. The README names `https://egrants-apibeta.azurewebsites.net/api/grants/`. It answered
one GET (no `robots.txt`, 404, so nothing disallows; no key) with `{"grants": [...]}`: **380 grants, 1.1 MB, the same
34-field object pa.gov embeds in each grant page** (`data-page-api-data`), which is what `pa_grants` reads today with
380 detail-page GETs, four search posts and about ten minutes a run.

- **Keys**: `shortIssuingAgency` + `/` + `issuingAgencyGrantNumber` equals our `source_id` for all 380, both ways. No
  record key, slug, star, feed or change log would change.
- **Content** (`/tmp/cg14/pa_hash.py`: today's `pa_grants.normalize` run on both payloads for the same date): 60 of
  380 hash-identical. The rest differ by capitalisation only, plus real changes made after our last run:
  `categories` on 300 (the API says "Health & Human Services" where pa.gov's page says "Health & human services"; the
  label is kept as the tag's `source_code`), `eligibility_text` on 74 (the same casing in "Population served"), and
  `status`, `opens_at` or `closes_at` on 3 (the PHMC roll-over, a DEP round closing). The Coveo hit is not needed:
  without it the result is the same.
- **`last_modified`** is stamped on every record at each rebuild (all 380 at 2026-12-01T15:15), not a change date.
  It is not usable as a per-record freshness signal.

Verdict: equal in content, beats the page reader on cost. Not verified: who runs the host (it is on
`azurewebsites.net`, not a pa.gov name; the README calls it "Pennsylvania eGrants Beta API"), whether pa.gov's own
pages call it, and whether it stays up or stays keyless. The plan is below.

### Washington: the feed is worse than FundHub's own route; FundHub is a new source for us

The feed proxies Washington FundHub (`https://fundhub.wa.gov/`, the state's funding finder, WordPress; `robots.txt`
allows everything). FundHub's public route `GET /wp-json/wp/v2/funding?per_page=100` answered 555 posts in six pages
(`X-WP-Total: 555`): 422 federal, 129 state, 4 with the federal-or-state field blank. The proxy keeps the 129 state
posts and drops the federal ones and the 4 blank ones.

- **Not stale, but mislabelled**: the feed's newest record (2026-10-13) is FundHub's own newest state post, so the
  feed is current with its source. But 14 of its 25 `open` rows are posts FundHub itself marks `closed` or `expired`,
  with close dates before today (C13 and the cross-tab in this session). Reading FundHub directly beats the proxy.
- **Against `wa_fund_directory`**: different catalogues. Ours is the Treasurer's Fund Directory, 128 programs from 16
  agencies with no status, dates, amounts or applicants (by design, `docs/connectors/wa_fund_directory.md`). FundHub's
  129 state posts carry status, open and close dates (123), award ranges (110), total amounts, cost share,
  pre-application flags, eligibility text, and applicant types (`government_municipal` on 88 in the proxy's mapping).
  Overlap is small: 3 exact titles (C11), 9 at a 0.8 fuzzy match, 1 shared link. About 90 of the 129 are Commerce's,
  under several spellings.
- **No history to migrate**: the registry's change log holds only the 128 `added` entries for `wa_fund_directory`.

Verdict: the feed, no. FundHub, read through its own WordPress route, would give Washington its first dated rows. That
is a new connector, not a switch: no keys map across, and nothing is replaced unless Saj decides the directory should
go. Per CLAUDE.md it starts as `docs/connectors/wa_fundhub.md` (URL, sample, mapping) in its own session.

## Switch plans

### Pennsylvania: read `pa_grants` from the eGrants beta API (a fetch-path change, keys unchanged)

Only if Saj says yes, and only after the host's standing is settled (one email to the Commonwealth's eGrants or pa.gov
team, or finding the API named in pa.gov's own script).

- **What changes**: `fetch()` becomes one GET of `/api/grants/` and yields one `RawRecord` per grant with
  `source_id = f"{shortIssuingAgency}/{issuingAgencyGrantNumber}"` and `payload = {"hit": None, "detail": grant}`.
  `normalize()` is unchanged: `source_url` stays the pa.gov grant page (`detail_url(source_id)`). The Coveo proxy, the
  search key and 380 page GETs go; a run drops from about ten minutes to one request.
- **Keys and history**: `source_connector`, `source_id`, `slug` and every row id stay. Stars, per-program Atom feeds and
  change logs carry on. No mapping table is needed.
- **The one-off wording run**: the first run would log about 320 `changed` entries that are casing only (categories'
  `source_code`, "Population served"). Two ways: (a) accept them; `v_change_cause` labels them `code` because the
  commit changed how `pa_grants` reads, and the Changes tab would show them for a week; or (b) case-fold the
  `source_code` and the population line in `normalize()` in the same commit, measured with `scripts/measure_fixtures.py`
  before and after so the only diffs are the intended ones. (b) is cleaner; it is a decision for Saj.
- **`resolve_missing`**: a grant absent from the API is what absent from the Coveo index is today; the rule stays.
- **Tests**: a fixture of three API records (one open, one forecasted, one closed with a placeholder date); a test
  that the key derivation gives our `source_id`; a test that `normalize` of an API record equals `normalize` of the
  matching stored page JSON apart from the casing fields; the existing `pa_grants` tests unchanged.
- **Risks**: a "beta" host on `azurewebsites.net` can move, add a key or vanish without notice (the run would then
  fail loudly, and the page reader is in git history to restore); casing differs from what pa.gov shows, so a source
  quote in the burden index (`data/burden/`) must still be checked against the pa.gov page; the API has no
  `robots.txt`, so politeness is ours to keep (one request a run).

### California, Maryland: none. Washington: a new connector, not a switch (above).

## Recommendations for Saj

1. **Switch no connector to the Agile Six feeds.** They are a contractor's proof-of-concept proxies, not state
   publications; they keep removed records forever, compute status at sync time, and for California have not taken a
   new record since 2026-10-06. No record key changes from this item.
2. **Pennsylvania, optional, low urgency**: move `pa_grants`' fetch to the eGrants beta API (keys unchanged, ten
   minutes to one request). First ask who runs `egrants-apibeta.azurewebsites.net` and whether it is meant for public
   use. Then the plan above, choosing (a) or (b) for the casing.
3. **Washington, a real gain**: plan a `wa_fundhub` connector from FundHub's WordPress route (129 state posts with
   status, dates, amounts and applicants; federal posts left to `grants_gov`). Decide separately whether
   `wa_fund_directory` stays as a seed list (small overlap says keep both).
4. **Maryland**: hand the feed figures and the Compass API route to 14.3; read Compass directly, not through the proxy.
5. **California**: nothing. The CSV is the better copy of the same data.
6. **Upstream note for the CommonGrants team** (with the listing question in `docs/commongrants.md`): the
   implementations page reads as four state systems; each listing is Agile Six's reference build over a state's
   public data, and the never-delete rule means a consumer cannot tell a withdrawn opportunity from a live one. A
   removal marker or a `lastSeenAt` would fix that.

## Comparison queries

Run against a scratch database holding the four feeds in one table, with the restored `atlas.db` attached read-only as
`a`. `feed_item` columns: `state`, `id` (the feed's UUID), `native_key` (`caPortalId`, `mdSlug`, `paSlug`, `waSlug`),
`title`, `status`, `status_custom`, `source_url`, `info_url` (`additionalInfo.url`), `post_date`, `close_date`,
`min_amt`, `max_amt`, `total_amt`, `applicant_types` (JSON list), `has_eligibility`, `agency`, `created_at`,
`last_modified_at`, `last_synced_at`, `raw`. Results as of 2026-12-01 are quoted above by query number.

```sql
-- C1 California: overlap by PortalID (our source_id = the feed's caPortalId)
SELECT
  (SELECT count(*) FROM a.program WHERE source_connector='ca_grants') AS ours,
  (SELECT count(*) FROM feed_item WHERE state='CA') AS feed,
  (SELECT count(*) FROM feed_item f JOIN a.program p ON p.source_connector='ca_grants' AND p.source_id=f.native_key WHERE f.state='CA') AS both_,
  (SELECT count(*) FROM a.program p WHERE p.source_connector='ca_grants' AND p.source_id NOT IN (SELECT native_key FROM feed_item WHERE state='CA')) AS ours_only,
  (SELECT count(*) FROM feed_item f WHERE f.state='CA' AND f.native_key NOT IN (SELECT source_id FROM a.program WHERE source_connector='ca_grants')) AS feed_only;
-- 2036 | 2013 | 2008 | 28 | 5

-- C2 California: our records missing from the feed, by when we first saw them
SELECT substr(p.first_seen,1,10) AS first_seen, p.status, count(*) AS n
FROM a.program p WHERE p.source_connector='ca_grants'
  AND p.source_id NOT IN (SELECT native_key FROM feed_item WHERE state='CA')
GROUP BY 1,2 ORDER BY 1;

-- C3 California: status agreement on shared records
SELECT p.status AS ours, f.status AS feed, count(*) AS n
FROM feed_item f JOIN a.program p ON p.source_connector='ca_grants' AND p.source_id=f.native_key
WHERE f.state='CA' GROUP BY 1,2 ORDER BY 3 DESC;
-- closed/closed 1793, open/open 134, closed/open 79, forecasted/forecasted 1, open/forecasted 1

-- C4 California: close-date agreement on shared records (same as C9 with ca_grants)
SELECT CASE WHEN p.closes_at IS NULL AND f.close_date IS NULL THEN 'both null'
            WHEN substr(p.closes_at,1,10)=f.close_date THEN 'same date'
            WHEN p.closes_at IS NULL THEN 'feed only' WHEN f.close_date IS NULL THEN 'ours only'
            ELSE 'different' END AS close_date, count(*) AS n
FROM feed_item f JOIN a.program p ON p.source_connector='ca_grants' AND p.source_id=f.native_key
WHERE f.state='CA' GROUP BY 1;
-- same date 1880, both null 124, ours only 4

-- C5 California: our logged changes since the feed's newest record
SELECT count(DISTINCT c.program_id) AS programs_changed_since, count(*) AS changes
FROM a.program_change c JOIN a.program p ON p.id=c.program_id
WHERE p.source_connector='ca_grants' AND c.change_type='changed' AND c.changed_at > '2026-10-07';
-- 182 | 191

-- X1, X2 California: feed 'open' rows past their own close date
SELECT count(*) AS open_rows, sum(close_date < '2026-12-01') AS open_but_past_close
FROM feed_item WHERE state='CA' AND status='open';
-- 215 | 76

-- C18, C19 California: fields stated on shared records
SELECT sum(p.amount_max IS NOT NULL) AS our_max, sum(f.max_amt IS NOT NULL) AS feed_max,
       sum(f.total_amt IS NOT NULL) AS feed_total,
       sum(p.amount_max IS NOT NULL AND f.max_amt IS NOT NULL AND p.amount_max = CAST(f.max_amt AS REAL)) AS same_max
FROM feed_item f JOIN a.program p ON p.source_connector='ca_grants' AND p.source_id=f.native_key
WHERE f.state='CA';
-- 809 | 809 | 1782 | 808

-- C6 Pennsylvania: overlap by key (our 'dced/51' is the feed's 'dced51')
SELECT
  (SELECT count(*) FROM a.program WHERE source_connector='pa_grants') AS ours,
  (SELECT count(*) FROM feed_item WHERE state='PA') AS feed,
  (SELECT count(*) FROM feed_item f JOIN a.program p ON p.source_connector='pa_grants' AND replace(p.source_id,'/','')=f.native_key WHERE f.state='PA') AS both_,
  (SELECT count(*) FROM feed_item f WHERE f.state='PA' AND f.native_key NOT IN (SELECT replace(source_id,'/','') FROM a.program WHERE source_connector='pa_grants')) AS feed_only;
-- 380 | 395 | 380 | 15

-- C7 Pennsylvania: the feed-only records
SELECT f.native_key, f.status, f.close_date, substr(f.last_synced_at,1,10) AS synced, f.title
FROM feed_item f WHERE f.state='PA'
  AND f.native_key NOT IN (SELECT replace(source_id,'/','') FROM a.program WHERE source_connector='pa_grants');

-- C8 Pennsylvania: status agreement on shared records
SELECT p.status AS ours, f.status AS feed, count(*) AS n
FROM feed_item f JOIN a.program p ON p.source_connector='pa_grants' AND replace(p.source_id,'/','')=f.native_key
WHERE f.state='PA' GROUP BY 1,2 ORDER BY 3 DESC;
-- closed/closed 289, open/open 79, forecasted/closed 9, closed/open 2, open/closed 1

-- C10 Pennsylvania: fields stated on shared records
SELECT sum(EXISTS (SELECT 1 FROM a.program_applicant_type t WHERE t.program_id=p.id)) AS our_applicant_tags,
       sum(f.applicant_types <> '[]') AS feed_applicant_types,
       sum(f.source_url LIKE 'https://www.pa.gov/%') AS feed_url_on_pa_gov,
       sum(f.total_amt IS NOT NULL) AS feed_total
FROM feed_item f JOIN a.program p ON p.source_connector='pa_grants' AND replace(p.source_id,'/','')=f.native_key
WHERE f.state='PA';
-- 297 | 0 | 38 | 185

-- C11 Washington: overlap by normalised title with the Treasurer's directory
WITH f AS (SELECT lower(trim(replace(title,'&','and'))) AS t FROM feed_item WHERE state='WA'),
     o AS (SELECT lower(trim(replace(name,'&','and'))) AS t FROM a.program WHERE source_connector='wa_fund_directory')
SELECT (SELECT count(*) FROM o) AS ours, (SELECT count(*) FROM f) AS feed, (SELECT count(*) FROM f JOIN o USING (t)) AS same_title;
-- 128 | 129 | 3

-- C12 Washington: status, dates and municipal applicants, feed against ours
SELECT 'feed' AS side, status, count(*) AS n, sum(close_date IS NOT NULL) AS with_close_date,
       sum(applicant_types LIKE '%government_municipal%') AS municipal
FROM feed_item WHERE state='WA' GROUP BY status
UNION ALL
SELECT 'ours', status, count(*), sum(closes_at IS NOT NULL),
       sum(EXISTS (SELECT 1 FROM a.program_applicant_type t WHERE t.program_id=program.id AND t.applicant_type='municipality'))
FROM a.program WHERE source_connector='wa_fund_directory' GROUP BY status;
-- feed closed 104/104/69, feed open 25/19/19, ours unknown 128/0/0

-- C13 Washington: feed 'open' rows past their close date
SELECT count(*) AS open_rows, sum(close_date < '2026-12-01') AS open_but_past_close, max(substr(last_synced_at,1,10)) AS newest_sync
FROM feed_item WHERE state='WA' AND status='open';
-- 25 | 14 | 2026-10-14

-- C14 Maryland: the feed's statuses
SELECT f.status, f.status_custom, count(*) AS n, sum(f.source_url LIKE '%maryland.gov%') AS on_maryland_gov,
       sum(f.close_date IS NOT NULL) AS with_close_date
FROM feed_item f WHERE f.state='MD' GROUP BY 1,2;
-- custom Recurring 486, open 191, custom Confirm with agency 51

-- C16 Maryland: our records found in the feed by source URL (a pointer for 14.3)
SELECT p.source_connector, count(*) AS ours,
       sum(EXISTS (SELECT 1 FROM feed_item f WHERE f.state='MD'
                   AND rtrim(replace(replace(f.source_url,'https://',''),'www.',''),'/')
                     = rtrim(replace(replace(p.source_url,'https://',''),'www.',''),'/'))) AS same_url
FROM a.program p WHERE p.jurisdiction='MD' AND p.level='state' GROUP BY 1;
-- 64 of 147

-- C17 Freshness: newest record change and newest per-record sync in each feed
SELECT state, max(last_modified_at) AS newest_modified, max(last_synced_at) AS newest_synced, count(*) AS n
FROM feed_item GROUP BY state;
-- CA 2026-10-06, MD 2026-11-24, PA 2026-12-01, WA 2026-10-14
```
