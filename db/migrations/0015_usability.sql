-- 0015: the page usability scan (roadmap 14.2, 2026-12-01; docs/usability/method.md).
--
-- How hard a state grant page is to use, read once on a date: axe-core's automated WCAG checks on the page as a
-- browser loads it, a Flesch-Kincaid grade of its main text, and whether it declares its language and offers another.
-- Loaded from data/usability/*.csv by `cli.py usability-load` (delete then insert), so the CSVs in the repository are
-- the record and the tables a copy. Keyed on the URL; a page that has since left the registry keeps its reading.

CREATE TABLE IF NOT EXISTS usability_page (
    url                     TEXT PRIMARY KEY,
    state                   TEXT NOT NULL,
    source_connector        TEXT NOT NULL,
    source_id               TEXT NOT NULL,          -- the first stored program on this page
    host                    TEXT NOT NULL,
    read_on                 TEXT NOT NULL,
    outcome                 TEXT NOT NULL CHECK (outcome IN ('scanned', 'robots', 'blocked', 'http_error', 'error')),
    http_status             INTEGER,
    final_url               TEXT,
    requests                INTEGER,                -- requests the page load made (images, media and fonts not fetched)
    text_from               TEXT CHECK (text_from IN ('main', 'role=main', 'body')),
    words                   INTEGER,
    sentences               INTEGER,
    fk_grade                REAL,                   -- NULL: not scanned, or under 100 words
    html_lang               TEXT,
    lang_valid              INTEGER CHECK (lang_valid IN (0, 1)),
    translation_offer       INTEGER CHECK (translation_offer IN (0, 1)),
    translation_evidence    TEXT,
    axe_version             TEXT,
    rules_failed            INTEGER,                -- axe rules with at least one failing element
    critical                INTEGER,
    serious                 INTEGER,
    moderate                INTEGER,
    minor                   INTEGER,
    wcag21_rules_failed     INTEGER,                -- of them, rules tagged WCAG 2.0 or 2.1 A or AA (the ADA standard)
    wcag21_serious_critical INTEGER,
    note                    TEXT,
    CHECK (outcome <> 'scanned' OR rules_failed IS NOT NULL)
);

CREATE TABLE IF NOT EXISTS usability_rule (
    url         TEXT NOT NULL REFERENCES usability_page(url),
    rule        TEXT NOT NULL,                      -- axe rule id
    impact      TEXT NOT NULL CHECK (impact IN ('critical', 'serious', 'moderate', 'minor')),
    nodes       INTEGER NOT NULL,                   -- failing elements on the page
    wcag21      INTEGER NOT NULL CHECK (wcag21 IN (0, 1)),
    tags        TEXT,
    PRIMARY KEY (url, rule)
);

-- One row per state: what was tried, what was read, and the four measures. Shares are of scanned pages; the grade
-- is the median of pages with a grade (the middle value, or the mean of the two middle values).
DROP VIEW IF EXISTS v_usability_state;
CREATE VIEW v_usability_state AS
WITH graded AS (
    SELECT state, fk_grade,
           ROW_NUMBER() OVER (PARTITION BY state ORDER BY fk_grade) AS k,
           COUNT(*) OVER (PARTITION BY state) AS m
    FROM usability_page WHERE outcome = 'scanned' AND fk_grade IS NOT NULL
), median AS (
    SELECT state, ROUND(AVG(fk_grade), 1) AS median_grade
    FROM graded WHERE k IN ((m + 1) / 2, (m + 2) / 2) GROUP BY state
)
SELECT u.state,
       COUNT(*)                                                         AS pages_tried,
       SUM(u.outcome = 'scanned')                                       AS pages_scanned,
       SUM(u.outcome = 'robots')                                        AS refused_by_robots,
       SUM(u.outcome IN ('blocked', 'http_error', 'error'))             AS not_loaded,
       COUNT(DISTINCT u.host)                                           AS hosts,
       ROUND(100.0 * SUM(u.outcome = 'scanned' AND u.wcag21_serious_critical > 0)
             / NULLIF(SUM(u.outcome = 'scanned'), 0), 0)                AS pct_serious_wcag21,
       ROUND(1.0 * SUM(CASE WHEN u.outcome = 'scanned' THEN u.wcag21_rules_failed END)
             / NULLIF(SUM(u.outcome = 'scanned'), 0), 1)                AS mean_wcag21_rules,
       md.median_grade,
       ROUND(100.0 * SUM(u.fk_grade <= 10) / NULLIF(SUM(u.fk_grade IS NOT NULL), 0), 0) AS pct_grade_10_or_under,
       ROUND(100.0 * SUM(u.outcome = 'scanned' AND u.lang_valid = 1)
             / NULLIF(SUM(u.outcome = 'scanned'), 0), 0)                AS pct_lang_declared,
       ROUND(100.0 * SUM(u.outcome = 'scanned' AND u.translation_offer = 1)
             / NULLIF(SUM(u.outcome = 'scanned'), 0), 0)                AS pct_offers_translation
FROM usability_page u LEFT JOIN median md ON md.state = u.state
GROUP BY u.state;

-- Which rules fail, on how many scanned pages and in how many states.
DROP VIEW IF EXISTS v_usability_rule;
CREATE VIEW v_usability_rule AS
SELECT r.rule, r.impact, r.wcag21, r.tags,
       COUNT(*)                     AS pages,
       COUNT(DISTINCT p.state)      AS states,
       COUNT(DISTINCT p.host)       AS hosts,
       SUM(r.nodes)                 AS elements,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM usability_page WHERE outcome = 'scanned'), 0) AS pct_pages
FROM usability_rule r JOIN usability_page p ON p.url = r.url
GROUP BY r.rule, r.impact, r.wcag21, r.tags;

-- Each stored program whose page was read: the page's reading beside the program.
DROP VIEW IF EXISTS v_usability_program;
CREATE VIEW v_usability_program AS
SELECT pr.id AS program_id, pr.slug, pr.name, pr.source_connector, pr.source_id, u.state, u.url, u.read_on,
       u.outcome, u.fk_grade, u.wcag21_rules_failed, u.wcag21_serious_critical, u.lang_valid, u.translation_offer
FROM usability_page u JOIN program pr ON pr.source_url = u.url;
