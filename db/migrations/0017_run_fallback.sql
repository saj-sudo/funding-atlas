-- 0017: which pages a run served from stored copies (2026-12-02; docs/ROADMAP.md decisions log).
--
-- The agency-page readers fall back to a page's stored record when the page cannot be read (an error, a timeout, a
-- 403 or 5xx), so a run can say "fetched 4" when nothing was read. These two columns say how many records came from
-- stored copies and why, per page: "cdbg 403; tap ConnectTimeout". NULL on runs before 0017 and on connectors that
-- have no fallback.

ALTER TABLE run ADD COLUMN fallback_count INTEGER;
ALTER TABLE run ADD COLUMN fallback_note TEXT;
