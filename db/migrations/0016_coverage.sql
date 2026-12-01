-- 0016: the Maryland coverage audit (roadmap 14.3, 2026-12-01; docs/coverage/maryland_2026-12.md).
--
-- The registry's Maryland state records against two other lists of Maryland's programs: OpenGrants' Maryland portal
-- (CommonGrants JSON, CC BY 4.0) and Maryland Community Compass's Find Funding download. One row per record of theirs,
-- and one per registry record that none of theirs matched. The match (`scripts/coverage_maryland.py` plus the hand
-- review in data/coverage/maryland_review_<date>.csv) is in data/coverage/maryland_<source>_<date>.csv, loaded by
-- `cli.py coverage-load` (delete then insert): the CSVs are the record and the table a copy. Both sides are a snapshot
-- of the read date, so the verdicts do not drift with the daily runs; v_coverage_maryland shows today's status beside.
-- Their status and applicant types are read into the registry's words in the CSV: status open, forecasted, closed or
-- unknown; applicants as coarse classes (government, nonprofit, business, individual, education), ';'-joined.

CREATE TABLE IF NOT EXISTS coverage_maryland (
    source              TEXT NOT NULL CHECK (source IN ('opengrants', 'compass')),
    read_on             TEXT NOT NULL,              -- the date both sides were read (the file's date)
    their_id            TEXT,                       -- NULL: a registry record none of theirs matched
    their_kind          TEXT CHECK (their_kind IN ('program', 'compass_listing', 'opengrants_listing', 'record')),
    their_title         TEXT,
    their_agency        TEXT NOT NULL,              -- an abbreviation (OpenGrants' own; for Compass, from the page host)
    reader              TEXT,                       -- the registry connector that reads this agency; NULL: not read
    their_url           TEXT,
    their_money         INTEGER CHECK (their_money IN (0, 1)),   -- NULL: their record does not say
    their_status        TEXT CHECK (their_status IN ('open', 'forecasted', 'closed', 'unknown')),
    their_closes_at     TEXT,
    their_applicants    TEXT,
    our_connector       TEXT,
    our_source_id       TEXT,
    our_name            TEXT,
    our_url             TEXT,
    our_status          TEXT,
    our_closes_at       TEXT,
    our_applicants      TEXT,
    our_last_seen       TEXT,
    match_method        TEXT CHECK (match_method IN ('url', 'name_agency', 'manual', 'umbrella')),
    note                TEXT,
    CHECK (their_id IS NOT NULL OR our_source_id IS NOT NULL),
    CHECK ((match_method IS NULL) = (their_id IS NULL OR our_source_id IS NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_coverage_maryland_theirs ON coverage_maryland (source, read_on, their_id)
    WHERE their_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_coverage_maryland_ours ON coverage_maryland (source, read_on, our_connector, our_source_id)
    WHERE their_id IS NULL;

-- One row per record of theirs (and per registry-only record) with its verdict:
--   found               the same program, status and applicants agree (or one side does not say)
--   stale               the same program, and the two disagree on whether it is open now (one says open, the other
--                       closed or expected; `unknown` on either side is no disagreement) or both state a deadline
--                       and the deadlines differ
--   differently_tagged  the same program, the status agrees, the applicant classes differ (both sides state some)
--   missing             theirs only (agency_read says whether the registry reads that agency; match_method
--                       'umbrella' marks one program on a page the registry reads as a single record)
--   registry_only       a registry record that none of theirs is
DROP VIEW IF EXISTS v_coverage_maryland;
CREATE VIEW v_coverage_maryland AS
WITH c AS (
    SELECT cm.*,
           CASE WHEN cm.our_status IN ('paused', 'exhausted') THEN 'closed' ELSE cm.our_status END AS our_state,
           cm.their_id IS NOT NULL AND cm.our_source_id IS NOT NULL AND cm.match_method <> 'umbrella' AS same
    FROM coverage_maryland cm
), f AS (
    SELECT c.*,
           c.same AND c.their_status <> 'unknown' AND c.our_state <> 'unknown'
                  AND ((c.their_status = 'open') <> (c.our_state = 'open'))                        AS stale_status,
           c.same AND c.their_closes_at IS NOT NULL AND c.our_closes_at IS NOT NULL
                  AND c.their_closes_at <> c.our_closes_at                                         AS stale_deadline,
           c.same AND c.their_applicants IS NOT NULL AND c.our_applicants IS NOT NULL
                  AND c.their_applicants <> c.our_applicants                                       AS tags_differ,
           c.same AND c.their_applicants IS NOT NULL AND c.our_applicants IS NOT NULL
                  AND (instr(c.their_applicants, 'government') > 0) <> (instr(c.our_applicants, 'government') > 0)
                                                                                                   AS government_differs,
           -- the registry holds open a round whose stated deadline had passed by the read date
           c.our_status = 'open' AND c.our_closes_at < c.read_on                                   AS our_open_past_deadline
    FROM c
)
SELECT f.source, f.read_on,
       CASE WHEN f.their_id IS NULL THEN 'registry_only'
            WHEN NOT f.same THEN 'missing'
            WHEN f.stale_status OR f.stale_deadline THEN 'stale'
            WHEN f.tags_differ THEN 'differently_tagged'
            ELSE 'found' END AS verdict,
       f.reader IS NOT NULL AS agency_read,
       f.their_id, f.their_kind, f.their_title, f.their_agency, f.reader, f.their_url, f.their_money,
       f.their_status, f.their_closes_at, f.their_applicants,
       f.our_connector, f.our_source_id, f.our_name, f.our_url, f.our_status, f.our_closes_at, f.our_applicants,
       f.our_last_seen, f.match_method,
       f.stale_status, f.stale_deadline, f.tags_differ, f.government_differs, f.our_open_past_deadline,
       p.status AS status_now, p.slug,
       f.note
FROM f
LEFT JOIN program p ON p.source_connector = f.our_connector AND p.source_id = f.our_source_id;

-- The counts: for each source, all records, then by kind of record, then by agency. `matched` is found + stale +
-- differently tagged; `government_differs` counts the matched whose sides disagree on whether a government may apply
-- (whatever their verdict). The missing are split: in an agency the registry reads, under a registry umbrella record,
-- stated as money by the source, and open to a government applicant by the source.
DROP VIEW IF EXISTS v_coverage_summary;
CREATE VIEW v_coverage_summary AS
WITH g AS (
    SELECT 'all' AS grouping, 'all' AS grp, * FROM v_coverage_maryland
    UNION ALL SELECT 'kind', COALESCE(their_kind, 'registry'), * FROM v_coverage_maryland
    UNION ALL SELECT 'agency', their_agency, * FROM v_coverage_maryland
)
SELECT source, grouping, grp, CASE WHEN grouping = 'agency' THEN MAX(reader) END AS reader,
       SUM(their_id IS NOT NULL)                                            AS their_records,
       SUM(verdict IN ('found', 'stale', 'differently_tagged'))             AS matched,
       SUM(verdict = 'found')                                               AS found,
       SUM(verdict = 'stale')                                               AS stale,
       SUM(verdict = 'differently_tagged')                                  AS differently_tagged,
       SUM(government_differs IS 1)                                         AS government_differs,
       SUM(verdict = 'missing')                                             AS missing,
       SUM(verdict = 'missing' AND agency_read)                             AS missing_read_agency,
       SUM(verdict = 'missing' AND match_method IS 'umbrella')              AS missing_umbrella,
       SUM(verdict = 'missing' AND their_money IS 1)                        AS missing_money,
       SUM(verdict = 'missing' AND (instr(their_applicants, 'government') > 0) IS 1) AS missing_government,
       SUM(verdict = 'registry_only')                                       AS registry_only
FROM g
GROUP BY source, grouping, grp
ORDER BY source, CASE grouping WHEN 'all' THEN 0 WHEN 'kind' THEN 1 ELSE 2 END,
         CASE WHEN grouping = 'agency' THEN -SUM(their_id IS NOT NULL) END, grp;
