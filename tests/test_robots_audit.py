"""The robots rule of 2026-12-01 (scripts/robots_audit.py): our agent is bound by `*` and by a group naming it, not by
groups for AI-training crawlers. No network."""

from __future__ import annotations

import sqlite3

from scripts.robots_audit import refused, targets

URL = "https://agency.example/grants/program"

VERMONT = """User-agent: *
Disallow: /admin/

User-agent: ClaudeBot
Disallow: /

User-agent: anthropic-ai
Disallow: /
"""

VDOT = """User-Agent: googlebot
Allow: /
Disallow: /site-assets/

User-agent: *
Disallow: /
"""

OREGON = """User-agent: *
Disallow: /_layouts
Disallow: /biz
"""

NAMED = """User-agent: *
Allow: /

User-agent: funding-atlas
Disallow: /grants/
"""


def test_training_crawler_blocks_do_not_bind_us():
    assert not refused(VERMONT, URL)


def test_star_refusal_binds_us():
    assert refused(VDOT, URL)
    assert refused(OREGON, "https://www.oregon.gov/biz/programs/levee/Pages/default.aspx")
    assert not refused(OREGON, "https://www.oregon.gov/other/page")


def test_a_group_naming_us_binds_us():
    assert refused(NAMED, URL)


def test_empty_file_allows():
    assert not refused("", URL)


def test_targets_skip_link_only_connectors():
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE program (source_connector TEXT, source_url TEXT)")
    conn.executemany("INSERT INTO program VALUES (?, ?)", [
        ("va_vdot", "https://www.vdot.virginia.gov/a"), ("va_vdot", "https://www.vdot.virginia.gov/b"),
        ("ca_grants", "https://dbw.parks.ca.gov/x"),
        ("ny_sfs", "https://esupplier.sfs.ny.gov/p"), ("ny_sfs", "https://parks.ny.gov/q"),
    ])
    got = {(c, h): n for c, h, _u, n in targets(conn)}
    assert got == {("va_vdot", "www.vdot.virginia.gov"): 2, ("ny_sfs", "esupplier.sfs.ny.gov"): 1}
