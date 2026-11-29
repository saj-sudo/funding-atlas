-- 0013: the briefing (2026-11-29). `cli.py briefing --state MD --applicant municipality` prints what one kind of
-- applicant in one state can apply for now, as a memo's table. One row per (program, applicant type): state and
-- federal programs that are open or forecasted, whose stated deadline has not passed, tagged for that applicant.
--
-- Wider than v_navigator_program on purpose: that view is the municipal page (municipality only, relevance tier
-- likely or possible). Here the applicant is a column, so the same view answers for a county, a nonprofit or a
-- housing authority. The municipal tier is carried along (it grades a record for a municipality, and says nothing
-- about any other applicant); the CLI applies it only when the applicant is a municipality. For other applicants
-- there is no tier yet, so broad federal notices that list every applicant type are in: the CLI says so.

DROP VIEW IF EXISTS v_briefing;
CREATE VIEW v_briefing AS
SELECT a.applicant_type,
       p.id, p.slug, p.name, p.level, p.jurisdiction,
       CASE WHEN p.jurisdiction = 'US' THEN NULL ELSE substr(p.jurisdiction, 1, 2) END AS state,
       p.administering_agency, p.source_connector,
       p.funding_type, p.funding_source,
       p.status, p.opens_at, p.closes_at, p.closes_at_text, p.rolling,
       p.amount_min, p.amount_max, p.match_required, p.match_pct,
       p.source_url, p.last_seen,
       r.municipal_tier,
       CAST(julianday(p.closes_at) - julianday(date('now')) AS INTEGER) AS days_to_close
FROM program p
JOIN (SELECT DISTINCT program_id, applicant_type FROM program_applicant_type) a ON a.program_id = p.id
JOIN v_municipal_relevance r ON r.program_id = p.id
WHERE p.status IN ('open', 'forecasted')
  AND (p.closes_at IS NULL OR p.closes_at >= date('now'))
ORDER BY p.closes_at IS NULL, p.closes_at, p.name;
