-- Queries behind docs/findings/connectors_2026-12.md (roadmap 14.6).
--
-- Run against the database restored from gh-pages: `sqlite3 atlas.db < docs/findings/queries.sql`, or in Python with
-- sqlite3 (split on complete statements). Read-only: the TEMP views below live in the session's temp schema and are
-- gone when it closes; nothing is written to atlas.db.
--
-- Each numbered query backs one claim in the draft. The result under it is pasted from a run on 2026-12-01 against
-- a copy of atlas.db whose last run started 2026-11-30T23:03:23Z (query 2). Rerun on a later database and the numbers
-- move; the draft is dated to this one.
--
-- Read types come from scripts/build_site.py CONNECTOR_KIND (copied here on 2026-12-01): a state portal with
-- structured rows, a directory with no status or dates, and everything else agency pages (the same default the site
-- uses). "Live" means the record was in its connector's last good run, so records a source has dropped are out.

DROP VIEW IF EXISTS temp.f_kind;
CREATE TEMP VIEW f_kind (connector, kind) AS
VALUES ('pa_grants', 'portal'), ('wv_grants', 'portal'), ('ca_grants', 'portal'), ('il_csfa', 'portal'),
       ('webgrants', 'portal'), ('tx_egrants', 'portal'), ('nj_dca_sage', 'portal'), ('ny_sfs', 'portal'),
       ('ky_dlg', 'portal'), ('nm_dfa', 'portal'), ('nc_grants', 'directory'), ('wa_fund_directory', 'directory');

DROP VIEW IF EXISTS temp.f_state;
CREATE TEMP VIEW f_state AS
SELECT p.*, substr(p.jurisdiction, 1, 2) AS state, COALESCE(k.kind, 'agencies') AS kind
FROM program p
LEFT JOIN f_kind k ON k.connector = p.source_connector
WHERE p.level = 'state';

DROP VIEW IF EXISTS temp.f_live;
CREATE TEMP VIEW f_live AS
SELECT s.*
FROM f_state s
JOIN (SELECT connector, MAX(started_at) AS t FROM run WHERE status = 'ok' GROUP BY connector) lr
  ON lr.connector = s.source_connector AND s.last_seen = lr.t;

-- Q1. Connectors with stored records, and how many read state sources. (pipeline/run.py CONNECTORS lists 81 on
-- 2026-12-01; al_adeca was built that day and has not run on the daily runner, so it holds nothing here.)
SELECT COUNT(DISTINCT source_connector)                                          AS connectors,
       COUNT(DISTINCT CASE WHEN level = 'state' THEN source_connector END)      AS state_connectors,
       COUNT(DISTINCT CASE WHEN level = 'state' THEN substr(jurisdiction, 1, 2) END) AS states,
       SUM(level = 'state')                                                      AS state_records,
       SUM(level = 'federal')                                                    AS federal_records
FROM program;
-- Result (run 2026-12-01):
--   connectors | state_connectors | states | state_records | federal_records
--   80 | 78 | 38 | 4120 | 3890

-- Q2. The window the change log covers: first and last run, runs per connector, failed runs.
SELECT MIN(started_at)                  AS first_run,
       MAX(started_at)                  AS last_run,
       COUNT(*)                         AS runs,
       SUM(status = 'failed')           AS failed_runs,
       (SELECT MIN(n) FROM (SELECT COUNT(*) AS n FROM run WHERE status = 'ok' GROUP BY connector)) AS fewest_ok_runs,
       (SELECT MAX(n) FROM (SELECT COUNT(*) AS n FROM run WHERE status = 'ok' GROUP BY connector)) AS most_ok_runs
FROM run;
-- Result (run 2026-12-01):
--   first_run | last_run | runs | failed_runs | fewest_ok_runs | most_ok_runs
--   2026-10-16T13:56:53Z | 2026-11-30T23:03:23Z | 1976 | 13 | 7 | 52

-- Q3. Failed runs by connector and the kind of error.
SELECT connector,
       substr(error, 1, instr(error || ':', ':') - 1) AS error_kind,
       COUNT(*)                                       AS runs,
       MIN(date(started_at))                          AS first,
       MAX(date(started_at))                          AS last
FROM run
WHERE status = 'failed'
GROUP BY 1, 2
ORDER BY 3 DESC;
-- Result (run 2026-12-01):
--   connector | error_kind | runs | first | last
--   pa_grants | HTTPStatusError | 8 | 2026-10-29 | 2026-11-04
--   md_mea | ReadTimeout | 2 | 2026-11-01 | 2026-11-13
--   md_dhcd | RemoteProtocolError | 1 | 2026-11-12 | 2026-11-12
--   ny_sfs | RuntimeError | 1 | 2026-11-25 | 2026-11-25
--   pa_grants | ReadTimeout | 1 | 2026-10-25 | 2026-10-25

-- Q4. How each state is read, its live records, and how many state a status, or a date or rolling.
SELECT state,
       group_concat(DISTINCT kind)                                               AS read_as,
       COUNT(DISTINCT source_connector)                                          AS connectors,
       COUNT(*)                                                                  AS records,
       SUM(status = 'unknown')                                                   AS status_unknown,
       SUM(closes_at IS NOT NULL OR COALESCE(rolling, 0) = 1)                    AS date_or_rolling,
       ROUND(100.0 * SUM(closes_at IS NOT NULL OR COALESCE(rolling, 0) = 1) / COUNT(*)) AS pct_date_or_rolling
FROM f_live
GROUP BY state
ORDER BY read_as, pct_date_or_rolling DESC, state;
-- Result (run 2026-12-01):
--   state | read_as | connectors | records | status_unknown | date_or_rolling | pct_date_or_rolling
--   MA | agencies | 1 | 14 | 0 | 14 | 100.0
--   FL | agencies | 2 | 18 | 14 | 15 | 83.0
--   SC | agencies | 2 | 15 | 6 | 12 | 80.0
--   OK | agencies | 1 | 8 | 8 | 6 | 75.0
--   VA | agencies | 4 | 103 | 41 | 66 | 64.0
--   WI | agencies | 1 | 7 | 3 | 4 | 57.0
--   AR | agencies | 4 | 15 | 12 | 8 | 53.0
--   MD | agencies | 8 | 145 | 24 | 65 | 45.0
--   TN | agencies | 2 | 5 | 5 | 2 | 40.0
--   VT | agencies | 4 | 20 | 13 | 7 | 35.0
--   LA | agencies | 1 | 6 | 4 | 2 | 33.0
--   AL | agencies | 2 | 7 | 6 | 2 | 29.0
--   AZ | agencies | 1 | 5 | 4 | 1 | 20.0
--   SD | agencies | 3 | 10 | 9 | 2 | 20.0
--   DE | agencies | 4 | 42 | 32 | 8 | 19.0
--   NE | agencies | 3 | 27 | 22 | 4 | 15.0
--   CT | agencies | 4 | 14 | 12 | 2 | 14.0
--   MO | agencies | 5 | 38 | 17 | 5 | 13.0
--   GA | agencies | 1 | 9 | 8 | 1 | 11.0
--   OR | agencies | 1 | 102 | 87 | 7 | 7.0
--   IN | agencies | 2 | 10 | 5 | 0 | 0.0
--   KS | agencies | 1 | 10 | 0 | 0 | 0.0
--   MS | agencies | 1 | 8 | 8 | 0 | 0.0
--   NC | directory | 1 | 74 | 74 | 0 | 0.0
--   WA | directory | 1 | 128 | 128 | 0 | 0.0
--   CA | portal | 1 | 2036 | 0 | 2034 | 100.0
--   IA | portal | 1 | 19 | 0 | 19 | 100.0
--   IL | portal | 1 | 126 | 0 | 126 | 100.0
--   MT | portal | 1 | 14 | 0 | 14 | 100.0
--   NH | portal | 1 | 8 | 0 | 8 | 100.0
--   NJ | portal | 1 | 9 | 0 | 9 | 100.0
--   NY | portal | 1 | 270 | 0 | 270 | 100.0
--   PA | portal | 1 | 380 | 0 | 379 | 100.0
--   TX | portal | 1 | 147 | 0 | 147 | 100.0
--   WV | portal | 1 | 124 | 35 | 90 | 73.0
--   NM | portal | 1 | 53 | 0 | 30 | 57.0
--   KY | portal,agencies | 5 | 28 | 18 | 8 | 29.0
--   ND | portal,agencies | 5 | 22 | 12 | 5 | 23.0

-- Q5. States by how they are read (from Q4's read_as).
SELECT read_as, COUNT(*) AS states, group_concat(state, ' ') AS which
FROM (SELECT state, group_concat(DISTINCT kind) AS read_as FROM (SELECT DISTINCT state, kind FROM f_live ORDER BY kind) GROUP BY state)
GROUP BY read_as
ORDER BY states DESC;
-- Result (run 2026-12-01):
--   read_as | states | which
--   agencies | 23 | AL AR AZ CT DE FL GA IN KS LA MA MD MO MS NE OK OR SC SD TN VA VT WI
--   portal | 11 | CA IA IL MT NH NJ NM NY PA TX WV
--   directory | 2 | NC WA
--   agencies,portal | 2 | KY ND

-- Q6. What live state records state, by read type: a status we can read, a deadline date, rolling, neither (and of
-- those, how many kept a timing sentence with no date in it).
SELECT kind,
       COUNT(DISTINCT source_connector)                                          AS connectors,
       COUNT(*)                                                                  AS records,
       SUM(status = 'unknown')                                                   AS status_unknown,
       ROUND(100.0 * SUM(status = 'unknown') / COUNT(*), 1)                      AS pct_unknown,
       SUM(closes_at IS NOT NULL)                                                AS dated,
       SUM(COALESCE(rolling, 0) = 1)                                             AS rolling,
       SUM(closes_at IS NULL AND COALESCE(rolling, 0) = 0)                       AS no_date_no_rolling,
       ROUND(100.0 * SUM(closes_at IS NULL AND COALESCE(rolling, 0) = 0) / COUNT(*), 1) AS pct_no_date,
       SUM(closes_at IS NULL AND COALESCE(rolling, 0) = 0 AND closes_at_text IS NOT NULL) AS sentence_no_date,
       SUM(closes_at IS NULL AND COALESCE(rolling, 0) = 0 AND closes_at_text IS NULL)     AS no_timing_text
FROM f_live
GROUP BY kind
UNION ALL
SELECT 'all', COUNT(DISTINCT source_connector), COUNT(*), SUM(status = 'unknown'),
       ROUND(100.0 * SUM(status = 'unknown') / COUNT(*), 1), SUM(closes_at IS NOT NULL), SUM(COALESCE(rolling, 0) = 1),
       SUM(closes_at IS NULL AND COALESCE(rolling, 0) = 0),
       ROUND(100.0 * SUM(closes_at IS NULL AND COALESCE(rolling, 0) = 0) / COUNT(*), 1),
       SUM(closes_at IS NULL AND COALESCE(rolling, 0) = 0 AND closes_at_text IS NOT NULL),
       SUM(closes_at IS NULL AND COALESCE(rolling, 0) = 0 AND closes_at_text IS NULL)
FROM f_live;
-- Result (run 2026-12-01):
--   kind | connectors | records | status_unknown | pct_unknown | dated | rolling | no_date_no_rolling | pct_no_date | sentence_no_date | no_timing_text
--   agencies | 66 | 682 | 370 | 54.3 | 209 | 37 | 438 | 64.2 | 151 | 287
--   directory | 2 | 202 | 202 | 100.0 | 0 | 0 | 202 | 100.0 | 0 | 202
--   portal | 10 | 3192 | 35 | 1.1 | 2885 | 287 | 64 | 2.0 | 48 | 16
--   all | 78 | 4076 | 607 | 14.9 | 3094 | 324 | 704 | 17.3 | 199 | 505

-- Q7. States read only through agency pages: how many give a date or rolling for under half their records, and for
-- none.
SELECT COUNT(*)                         AS agency_only_states,
       SUM(pct < 50)                    AS under_half,
       SUM(dated = 0)                   AS none,
       group_concat(CASE WHEN dated = 0 THEN state END, ' ') AS which_none
FROM (SELECT state,
             SUM(closes_at IS NOT NULL OR COALESCE(rolling, 0) = 1) AS dated,
             100.0 * SUM(closes_at IS NOT NULL OR COALESCE(rolling, 0) = 1) / COUNT(*) AS pct
      FROM f_live
      GROUP BY state
      HAVING group_concat(DISTINCT kind) = 'agencies');
-- Result (run 2026-12-01):
--   agency_only_states | under_half | none | which_none
--   23 | 16 | 3 | IN KS MS

-- Q8. Rolling and "contact us" wording in live state records. A floor, not a count: most readers drop contact lines
-- before storing text (docs/connectors/vermont.md, nm_dfa), so the stored text under-reports the phrase.
SELECT SUM(COALESCE(rolling, 0) = 1)                                             AS rolling,
       SUM(lower(COALESCE(summary, '') || ' ' || COALESCE(closes_at_text, '') || ' ' || COALESCE(eligibility_text, ''))
           LIKE '%contact the%'
        OR lower(COALESCE(summary, '') || ' ' || COALESCE(closes_at_text, '') || ' ' || COALESCE(eligibility_text, ''))
           LIKE '%please contact%')                                              AS contact_wording,
       SUM(closes_at_text IN ('Ongoing', 'No end date'))                         AS portal_open_ended_labels,
       COUNT(*)                                                                  AS records
FROM f_live;
-- Result (run 2026-12-01):
--   rolling | contact_wording | portal_open_ended_labels | records
--   324 | 25 | 211 | 4076

-- Q9. Every logged change to a state record after its first read, by type and cause (v_change_cause, migration
-- 0010). 'source': no code release for that connector between the run and the one before; 'code': one landed, so
-- the change may be ours and may also be the agency's (the log cannot tell).
SELECT c.change_type, v.cause, COUNT(*) AS changes, COUNT(DISTINCT c.program_id) AS programs
FROM program_change c
JOIN v_change_cause v ON v.change_id = c.id
JOIN program p ON p.id = c.program_id
WHERE p.level = 'state' AND v.cause != 'first_read'
GROUP BY 1, 2
ORDER BY 1, 2;
-- Result (run 2026-12-01):
--   change_type | cause | changes | programs
--   added | code | 48 | 48
--   added | source | 55 | 55
--   changed | code | 551 | 505
--   changed | source | 82 | 76
--   missing | code | 15 | 15
--   missing | source | 28 | 28

-- Q10. Changes (changed or missing) per 1,000 later reads of a record, by read type and cause. A later read is a
-- good run of the record's connector after the run that first saw it, up to the last run that saw it.
WITH reads AS (
    SELECT s.id, s.kind,
           (SELECT COUNT(*) FROM run r
             WHERE r.connector = s.source_connector AND r.status = 'ok'
               AND r.started_at > s.first_seen AND r.started_at <= s.last_seen) AS n
    FROM f_state s
),
ch AS (
    SELECT s.kind, v.cause, c.program_id
    FROM program_change c
    JOIN v_change_cause v ON v.change_id = c.id
    JOIN f_state s ON s.id = c.program_id
    WHERE c.change_type IN ('changed', 'missing')
)
SELECT r.kind,
       COUNT(*)                                                                 AS records,
       SUM(r.n)                                                                 AS later_reads,
       (SELECT COUNT(*) FROM ch WHERE ch.kind = r.kind AND cause = 'source')    AS source_changes,
       (SELECT COUNT(DISTINCT program_id) FROM ch WHERE ch.kind = r.kind AND cause = 'source') AS source_programs,
       ROUND(1000.0 * (SELECT COUNT(*) FROM ch WHERE ch.kind = r.kind AND cause = 'source') / SUM(r.n), 2) AS source_per_1000,
       (SELECT COUNT(*) FROM ch WHERE ch.kind = r.kind AND cause = 'code')      AS code_changes,
       ROUND(1000.0 * (SELECT COUNT(*) FROM ch WHERE ch.kind = r.kind AND cause = 'code') / SUM(r.n), 2) AS code_per_1000
FROM reads r
GROUP BY r.kind
UNION ALL
SELECT 'all', COUNT(*), SUM(n),
       (SELECT COUNT(*) FROM ch WHERE cause = 'source'),
       (SELECT COUNT(DISTINCT program_id) FROM ch WHERE cause = 'source'),
       ROUND(1000.0 * (SELECT COUNT(*) FROM ch WHERE cause = 'source') / SUM(n), 2),
       (SELECT COUNT(*) FROM ch WHERE cause = 'code'),
       ROUND(1000.0 * (SELECT COUNT(*) FROM ch WHERE cause = 'code') / SUM(n), 2)
FROM reads;
-- Result (run 2026-12-01):
--   kind | records | later_reads | source_changes | source_programs | source_per_1000 | code_changes | code_per_1000
--   agencies | 684 | 18548 | 33 | 28 | 1.78 | 63 | 3.4
--   directory | 203 | 5880 | 0 | 0 | 0.0 | 0 | 0.0
--   portal | 3233 | 118321 | 77 | 73 | 0.65 | 503 | 4.25
--   all | 4120 | 142749 | 110 | 101 | 0.77 | 566 | 3.97

-- Q11. Which fields changed on state records, by cause (the 'changed' entries; a 'missing' entry only sets status).
SELECT v.cause, j.key AS field, COUNT(*) AS changes
FROM program_change c
JOIN v_change_cause v ON v.change_id = c.id
JOIN program p ON p.id = c.program_id, json_each(c.changed_fields) j
WHERE p.level = 'state' AND c.change_type = 'changed'
GROUP BY 1, 2
ORDER BY 1 DESC, 3 DESC;
-- Result (run 2026-12-01):
--   cause | field | changes
--   source | status | 49
--   source | closes_at | 29
--   source | closes_at_text | 23
--   source | opens_at | 16
--   source | eligibility_text | 14
--   source | summary | 7
--   source | applicant_types | 5
--   source | rolling | 4
--   source | name | 3
--   source | eligibility_structured | 3
--   source | funding_source | 2
--   source | administering_agency | 2
--   source | categories | 1
--   source | amount_max | 1
--   code | applicant_types | 377
--   code | eligibility_structured | 186
--   code | funding_source | 120
--   code | eligibility_text | 109
--   code | summary | 90
--   code | external_number | 85
--   code | categories | 39
--   code | match_required | 28
--   code | status | 26
--   code | closes_at | 22
--   code | closes_at_text | 19
--   code | administering_agency | 11
--   code | opens_at | 4
--   code | name | 2
--   code | source_url | 1

-- Q12. Status moves on state records after the first read, by cause, including records that left their source
-- ('missing', which the reader sets to unknown or closed).
SELECT json_extract(c.changed_fields, '$.status.old') AS old_status,
       json_extract(c.changed_fields, '$.status.new') AS new_status,
       v.cause,
       COUNT(*)                                       AS changes
FROM program_change c
JOIN v_change_cause v ON v.change_id = c.id
JOIN program p ON p.id = c.program_id
WHERE p.level = 'state' AND json_extract(c.changed_fields, '$.status') IS NOT NULL
GROUP BY 1, 2, 3
ORDER BY 4 DESC;
-- Result (run 2026-12-01):
--   old_status | new_status | cause | changes
--   open | unknown | source | 28
--   open | closed | source | 25
--   open | unknown | code | 23
--   open | closed | code | 10
--   closed | forecasted | source | 8
--   unknown | open | source | 6
--   closed | unknown | source | 4
--   closed | open | code | 3
--   forecasted | open | code | 3
--   forecasted | open | source | 2
--   unknown | closed | code | 2
--   unknown | closed | source | 2
--   closed | open | source | 1
--   forecasted | unknown | source | 1

-- Q13. Where the source changes on state records happened, by connector.
SELECT p.source_connector, COUNT(*) AS source_changes, COUNT(DISTINCT c.program_id) AS programs
FROM program_change c
JOIN v_change_cause v ON v.change_id = c.id
JOIN program p ON p.id = c.program_id
WHERE p.level = 'state' AND v.cause = 'source' AND c.change_type IN ('changed', 'missing')
GROUP BY 1
ORDER BY 2 DESC, 1;
-- Result (run 2026-12-01):
--   source_connector | source_changes | programs
--   ca_grants | 19 | 18
--   il_csfa | 19 | 17
--   pa_grants | 16 | 16
--   webgrants | 14 | 14
--   md_commerce | 7 | 5
--   ny_sfs | 7 | 6
--   md_mea | 5 | 3
--   md_mht | 3 | 2
--   nj_dca_sage | 2 | 2
--   or_biz | 2 | 2
--   va_dcr | 2 | 2
--   vt_fpr | 2 | 2
--   vt_vtrans | 2 | 2
--   az_parks | 1 | 1
--   ct_deep | 1 | 1
--   in_ocra | 1 | 1
--   ma_onestop | 1 | 1
--   md_dhcd | 1 | 1
--   md_dnr | 1 | 1
--   mo_parks | 1 | 1
--   ne_ded | 1 | 1
--   va_dhcd | 1 | 1
--   vt_vem | 1 | 1

-- Q14. The headline split: of the changed and missing entries on state records after their first read, how many
-- followed a code release, and how many state programs the sources changed at least once.
SELECT SUM(v.cause = 'code')                                                     AS after_code_release,
       SUM(v.cause = 'source')                                                   AS source,
       ROUND(100.0 * SUM(v.cause = 'code') / COUNT(*), 1)                        AS pct_after_code_release,
       COUNT(DISTINCT CASE WHEN v.cause = 'source' THEN c.program_id END)        AS programs_source_changed,
       (SELECT COUNT(*) FROM program WHERE level = 'state')                      AS state_programs,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN v.cause = 'source' THEN c.program_id END)
             / (SELECT COUNT(*) FROM program WHERE level = 'state'), 1)          AS pct_programs_source_changed
FROM program_change c
JOIN v_change_cause v ON v.change_id = c.id
JOIN program p ON p.id = c.program_id
WHERE p.level = 'state' AND c.change_type IN ('changed', 'missing') AND v.cause != 'first_read';
-- Result (run 2026-12-01):
--   after_code_release | source | pct_after_code_release | programs_source_changed | state_programs | pct_programs_source_changed
--   566 | 110 | 83.7 | 101 | 4120 | 2.5

-- Q15. State records that left their source's list after the first read ('missing'), by connector and cause.
SELECT p.source_connector, v.cause, COUNT(*) AS left_list
FROM program_change c
JOIN v_change_cause v ON v.change_id = c.id
JOIN program p ON p.id = c.program_id
WHERE p.level = 'state' AND c.change_type = 'missing'
GROUP BY 1, 2
ORDER BY 2 DESC, 3 DESC, 1;
-- Result (run 2026-12-01):
--   source_connector | cause | left_list
--   il_csfa | source | 12
--   webgrants | source | 11
--   nj_dca_sage | source | 2
--   ny_sfs | source | 2
--   ca_grants | source | 1
--   webgrants | code | 8
--   il_csfa | code | 7
