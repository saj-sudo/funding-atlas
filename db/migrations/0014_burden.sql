-- 0014: the application burden index (roadmap 14.1, 2026-12-01; docs/burden/method.md).
--
-- What a local government must have in hand, or do first, before it can apply: ten items hand-coded from each sampled
-- program's page and one guide, every yes and no with a verbatim quote. Loaded from data/burden/*.csv by
-- `cli.py burden-load` (delete then insert), so the CSVs in the repository are the record and the table a copy.
-- Keyed on the source's own key, not program.id, so a reading survives a rebuilt database; a program that has since
-- left the registry keeps its reading (the join to program is a LEFT JOIN).

CREATE TABLE IF NOT EXISTS burden_program (
    source_connector    TEXT NOT NULL,
    source_id           TEXT NOT NULL,
    state               TEXT NOT NULL,
    name                TEXT NOT NULL,
    read_as             TEXT NOT NULL CHECK (read_as IN ('portal', 'agencies')),  -- how the registry reads the state's source
    funding_source      TEXT CHECK (funding_source IN ('direct', 'pass_through')),
    source_url          TEXT NOT NULL,
    guide_url           TEXT,                                                    -- NULL: coded from the page or record alone
    read_on             TEXT NOT NULL,                                           -- the date the texts were read
    note                TEXT,
    PRIMARY KEY (source_connector, source_id)
);

CREATE TABLE IF NOT EXISTS program_burden (
    source_connector    TEXT NOT NULL,
    source_id           TEXT NOT NULL,
    item                TEXT NOT NULL CHECK (item IN (
                            'sam_uei', 'state_vendor', 'portal_account', 'audit', 'match', 'resolution', 'letters',
                            'pre_application', 'plans_reports', 'reimbursement',      -- the ten scored items
                            'required_attachments', 'ta_offered')),                   -- recorded, not scored
    code                TEXT NOT NULL CHECK (code IN ('yes', 'no', 'not_stated')),
    value               REAL,                -- match: percent of project cost; required_attachments: the count
    quote               TEXT,                -- verbatim; NULL only when not_stated
    quote_url           TEXT,
    PRIMARY KEY (source_connector, source_id, item),
    FOREIGN KEY (source_connector, source_id) REFERENCES burden_program (source_connector, source_id),
    CHECK ((code = 'not_stated') = (quote IS NULL))
);

-- One row per coded program: the ten codes side by side, the count of requirements (yes) and the count of items the
-- sources settle (yes or no). Always read the two counts together: a low burden_count with a low stated_count means
-- the sources say little, not that applying is easy.
DROP VIEW IF EXISTS v_burden;
CREATE VIEW v_burden AS
SELECT b.source_connector, b.source_id, b.state, b.name, b.read_as, b.funding_source, b.source_url, b.guide_url,
       b.read_on, p.slug, p.status AS status_now,
       MAX(CASE WHEN pb.item = 'sam_uei'         THEN pb.code END) AS sam_uei,
       MAX(CASE WHEN pb.item = 'state_vendor'    THEN pb.code END) AS state_vendor,
       MAX(CASE WHEN pb.item = 'portal_account'  THEN pb.code END) AS portal_account,
       MAX(CASE WHEN pb.item = 'audit'           THEN pb.code END) AS audit,
       MAX(CASE WHEN pb.item = 'match'           THEN pb.code END) AS match,
       MAX(CASE WHEN pb.item = 'match'           THEN pb.value END) AS match_pct,
       MAX(CASE WHEN pb.item = 'resolution'      THEN pb.code END) AS resolution,
       MAX(CASE WHEN pb.item = 'letters'         THEN pb.code END) AS letters,
       MAX(CASE WHEN pb.item = 'pre_application' THEN pb.code END) AS pre_application,
       MAX(CASE WHEN pb.item = 'plans_reports'   THEN pb.code END) AS plans_reports,
       MAX(CASE WHEN pb.item = 'reimbursement'   THEN pb.code END) AS reimbursement,
       MAX(CASE WHEN pb.item = 'required_attachments' THEN pb.value END) AS required_attachments,
       MAX(CASE WHEN pb.item = 'ta_offered'      THEN pb.code END) AS ta_offered,
       SUM(pb.item NOT IN ('required_attachments', 'ta_offered') AND pb.code = 'yes')         AS burden_count,
       SUM(pb.item NOT IN ('required_attachments', 'ta_offered') AND pb.code IN ('yes', 'no')) AS stated_count
FROM burden_program b
JOIN program_burden pb ON pb.source_connector = b.source_connector AND pb.source_id = b.source_id
LEFT JOIN program p ON p.source_connector = b.source_connector AND p.source_id = b.source_id
GROUP BY b.source_connector, b.source_id;

-- The counts by group: every coded program, then by how the state is read, by funding source, and by whether a guide
-- was read. Means to one decimal; min and max beside them.
DROP VIEW IF EXISTS v_burden_summary;
CREATE VIEW v_burden_summary AS
WITH g AS (
    SELECT 'all' AS grouping, 'all' AS grp, * FROM v_burden
    UNION ALL SELECT 'read_as', read_as, * FROM v_burden
    UNION ALL SELECT 'funding_source', COALESCE(funding_source, 'unknown'), * FROM v_burden
    UNION ALL SELECT 'guide', CASE WHEN guide_url IS NULL THEN 'page or record only' ELSE 'page and guide' END, *
              FROM v_burden
)
SELECT grouping, grp, COUNT(*) AS programs,
       ROUND(AVG(burden_count), 1) AS mean_burden, MIN(burden_count) AS min_burden, MAX(burden_count) AS max_burden,
       ROUND(AVG(stated_count), 1) AS mean_stated, MIN(stated_count) AS min_stated, MAX(stated_count) AS max_stated
FROM g
GROUP BY grouping, grp
ORDER BY CASE grouping WHEN 'all' THEN 0 WHEN 'read_as' THEN 1 WHEN 'funding_source' THEN 2 ELSE 3 END, grp;

-- Each item: how many programs require it, say it is not required, or say nothing, overall and by how the state is read.
DROP VIEW IF EXISTS v_burden_item;
CREATE VIEW v_burden_item AS
WITH g AS (
    SELECT 'all' AS read_as, pb.* FROM program_burden pb
    UNION ALL
    SELECT b.read_as, pb.* FROM program_burden pb
    JOIN burden_program b ON b.source_connector = pb.source_connector AND b.source_id = pb.source_id
)
SELECT item, read_as, COUNT(*) AS programs,
       SUM(code = 'yes') AS yes, SUM(code = 'no') AS no, SUM(code = 'not_stated') AS not_stated
FROM g
GROUP BY item, read_as
ORDER BY item, read_as;
