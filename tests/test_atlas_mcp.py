"""The MCP server's tool functions (atlas_mcp.py) on the navigator tests' records, in a file opened read-only.
No network: fetch_db is tested against a local gzip served by httpx's mock transport."""

from __future__ import annotations

import gzip
import importlib.util
import sqlite3

import httpx
import pytest

import atlas_mcp
import db
from pipeline.upsert import upsert
from tests.test_build_site import FIRST_RUN, SECOND_RUN, T1, T2


@pytest.fixture(scope="module")
def db_file(tmp_path_factory):
    path = tmp_path_factory.mktemp("atlas") / "atlas.db"
    c = db.connect(path)
    db.apply_schema(c)
    for conn_name in ("grants_gov", "md_mht", "md_dhcd"):
        c.execute("INSERT INTO run (connector, started_at, finished_at, status) VALUES (?, ?, ?, 'ok')", (conn_name, T1, T1))
    c.execute("INSERT INTO run (connector, started_at, status) VALUES ('va_test', ?, 'failed')", (T1,))
    upsert(c, 1, FIRST_RUN, T1)
    c.execute("INSERT INTO run (connector, started_at, finished_at, status) VALUES ('grants_gov', ?, ?, 'ok')", (T2, T2))
    c.execute("INSERT INTO run (connector, started_at, finished_at, status) VALUES ('md_dhcd', ?, ?, 'ok')", (T2, T2))
    upsert(c, 5, SECOND_RUN, T2)
    c.commit()
    c.close()
    return path


@pytest.fixture()
def conn(db_file):
    c = atlas_mcp.connect_ro(db_file)
    yield c
    c.close()


def names(result):
    return [p["name"] for p in result["programs"]]


def test_connection_is_read_only(conn):
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("DELETE FROM program")


def test_find_programs_follows_the_municipal_page(conn):
    r = atlas_mcp.find_programs(conn, "md")
    assert r["state"] == "MD" and r["state_name"] == "Maryland"
    # state rows only by default; closed and unlikely records never appear
    assert set(names(r)) == {"Rolling State Thing"}
    assert all(p["state"] == "MD" for p in r["programs"])
    assert any("federal notices are also open" in n for n in r["notes"])
    rolling = r["programs"][0]
    assert rolling["rolling"] is True and rolling["closes_at"] is None and rolling["amount_max"] is None
    assert rolling["source_url"].startswith("https://")


def test_find_programs_with_federal_puts_the_state_first_and_sorts_by_deadline(conn):
    r = atlas_mcp.find_programs(conn, "MD", include_federal=True)
    assert names(r)[0] == "Rolling State Thing"
    fed = [p for p in r["programs"] if p["state"] is None]
    assert [p["name"] for p in fed][0] == "Wildlife Crossings Pilot"          # the soonest stated deadline
    assert "Early-Onset Cancers (R01 Clinical Trial Optional)" not in names(r)  # tier unlikely for a town
    assert not any("federal notices are also open" in n for n in r["notes"])


def test_find_programs_for_another_applicant_is_ungraded(conn):
    r = atlas_mcp.find_programs(conn, "MD", applicant_type="nonprofit", include_federal=True)
    assert "Early-Onset Cancers (R01 Clinical Trial Optional)" in names(r)
    assert any("not graded" in n for n in r["notes"])


def test_find_programs_filters(conn):
    assert names(atlas_mcp.find_programs(conn, "MD", include_federal=True, closes_within_days=30)) == ["Wildlife Crossings Pilot"]
    assert names(atlas_mcp.find_programs(conn, "MD", include_federal=True, query="critters")) == ["Wildlife Crossings Pilot"]
    assert names(atlas_mcp.find_programs(conn, "MD", include_federal=True, query="100%")) == []    # LIKE is escaped
    assert "Wildlife Crossings Pilot" in names(atlas_mcp.find_programs(conn, "MD", include_federal=True, category="water"))
    assert atlas_mcp.find_programs(conn, "MD", include_federal=True, limit=1)["returned"] == 1


def test_find_programs_says_when_a_state_is_not_read(conn):
    r = atlas_mcp.find_programs(conn, "WY")
    assert r["programs"] == [] and r["state_sources_last_read"] is None
    assert any("reads no Wyoming state source" in n for n in r["notes"])


@pytest.mark.parametrize("kw", [{"state": "ZZ"}, {"state": "MD", "applicant_type": "city"}, {"state": "MD", "category": "art"}])
def test_find_programs_rejects_unknown_values(conn, kw):
    with pytest.raises(ValueError):
        atlas_mcp.find_programs(conn, **kw)


def test_get_program_returns_stored_fields_and_history(conn):
    slug = atlas_mcp.find_programs(conn, "MD", include_federal=True, query="critters")["programs"][0]["slug"]
    p = atlas_mcp.get_program(conn, slug)
    assert p["summary"] == "Crossings for critters" and p["match_required"] is True
    assert p["assistance_listings"] == ["20.205", "99.999"]
    assert "municipality" in p["applicant_types"] and p["categories"] == ["water"]
    assert p["changes"][0]["change_type"] == "added"
    with pytest.raises(ValueError):
        atlas_mcp.get_program(conn, "no-such-program")


def test_recent_changes_keeps_the_closed_flip(conn):
    r = atlas_mcp.recent_changes(conn, "MD", days=7)
    flip = next(c for c in r["changes"] if c["name"] == "Will Close Later")
    assert flip["change_type"] == "changed" and "status" in flip["changed_fields"] and flip["status"] == "closed"
    assert all(c["state"] == "MD" for c in r["changes"])
    assert atlas_mcp.recent_changes(conn, days=1)["total"] == 0          # the second run was two days ago


def test_registry_coverage(conn):
    every = atlas_mcp.registry_coverage(conn)
    assert [s["state"] for s in every["states_read"]] == ["MD", "VA"]
    assert "WY" in every["states_not_read"]
    md = atlas_mcp.registry_coverage(conn, "MD")
    assert md["read"] is True and {a["connector"] for a in md["agencies"]} == {"md_dhcd", "md_mht"}
    assert atlas_mcp.registry_coverage(conn, "WY")["read"] is False


def test_fetch_db_downloads_once_and_keeps_a_stale_copy(tmp_path, db_file):
    body = gzip.compress(db_file.read_bytes())
    calls = []

    def handler(request):
        calls.append(request.url)
        return httpx.Response(200, content=body)

    ok = httpx.Client(transport=httpx.MockTransport(handler))
    path = atlas_mcp.fetch_db(tmp_path, url="https://example.test/atlas.db.gz", client=ok)
    assert path.read_bytes()[:15] == b"SQLite format 3" and len(calls) == 1
    atlas_mcp.fetch_db(tmp_path, url="https://example.test/atlas.db.gz", client=ok)
    assert len(calls) == 1                                                  # fresh: no second download

    def broken(request):
        raise httpx.ConnectError("offline")

    down = httpx.Client(transport=httpx.MockTransport(broken))
    assert atlas_mcp.fetch_db(tmp_path, url="https://example.test/atlas.db.gz", max_age_s=0, client=down) == path
    assert not list(tmp_path.glob("*.part"))                                # no half-written files left
    with pytest.raises(RuntimeError):
        atlas_mcp.fetch_db(tmp_path / "empty", url="https://example.test/atlas.db.gz", max_age_s=0, client=down)


@pytest.mark.skipif(importlib.util.find_spec("mcp") is None, reason="the mcp group is not installed")
def test_server_lists_the_four_read_only_tools(db_file):
    import anyio

    server = atlas_mcp.build_server(db_file)
    tools = anyio.run(server.list_tools)
    assert {t.name for t in tools} == {"find_programs", "get_program", "recent_changes", "registry_coverage"}
    assert all(t.annotations.read_only_hint for t in tools)
