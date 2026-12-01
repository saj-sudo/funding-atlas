"""The application burden index (roadmap 14.1, docs/burden/method.md): the record CSVs hold the method's rules, and the
loader and views work on an in-memory database. No network."""

from __future__ import annotations

import csv
import sqlite3
import tempfile
from pathlib import Path

import pytest

import db
from pipeline import burden

PROGRAMS = burden.latest("programs")
CODES = burden.latest("codes")
needs_data = pytest.mark.skipif(PROGRAMS is None or CODES is None, reason="no burden CSVs yet")


def rows(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@needs_data
def test_every_program_has_every_item_once():
    programs = {(r["source_connector"], r["source_id"]) for r in rows(PROGRAMS)}
    seen: dict[tuple, list[str]] = {}
    for r in rows(CODES):
        seen.setdefault((r["source_connector"], r["source_id"]), []).append(r["item"])
    assert set(seen) == programs
    for key, items in seen.items():
        assert sorted(items) == sorted(burden.ITEMS), key


@needs_data
def test_codes_follow_the_method():
    for r in rows(CODES):
        assert r["code"] in burden.CODES
        if r["code"] == "not_stated":
            assert r["quote"] == "" and r["quote_url"] == "", r
        else:
            assert r["quote"].strip() and r["quote_url"].startswith("http"), r
            assert len(r["quote"]) <= 400, r
        if r["value"]:
            assert r["item"] in ("match", "required_attachments"), r
            assert 0 <= float(r["value"]) <= (100 if r["item"] == "match" else 500), r


@needs_data
def test_programs_are_dated_and_read_one_of_two_ways():
    for r in rows(PROGRAMS):
        assert r["read_as"] in ("portal", "agencies")
        assert r["read_on"][:4] == "2026" and len(r["read_on"]) == 10
        assert r["source_url"].startswith("http")


def test_loader_and_views():
    conn = db.connect(":memory:")
    db.apply_schema(conn)
    tmp_programs = [{"source_connector": "md_mde", "source_id": "x", "state": "MD", "name": "A grant",
                     "read_as": "agencies", "funding_source": "direct", "source_url": "https://e.example/x",
                     "guide_url": "https://e.example/x.pdf", "read_on": "2026-12-01", "note": ""}]
    codes = []
    for i, item in enumerate(burden.ITEMS):
        code = ("yes", "no", "not_stated")[i % 3]
        codes.append({"source_connector": "md_mde", "source_id": "x", "item": item, "code": code,
                      "value": "25" if item == "match" and code == "yes" else "",
                      "quote": "" if code == "not_stated" else "The applicant must ...",
                      "quote_url": "" if code == "not_stated" else "https://e.example/x.pdf"})
    with tempfile.TemporaryDirectory() as t:
        p, c = Path(t, "programs_2026-12-01.csv"), Path(t, "codes_2026-12-01.csv")
        for path, data, fields in ((p, tmp_programs, burden.PROGRAM_FIELDS), (c, codes, burden.CODE_FIELDS)):
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fields)
                w.writeheader()
                w.writerows(data)
        assert burden.load(conn, p, c) == (1, len(burden.ITEMS))
        assert burden.load(conn, p, c) == (1, len(burden.ITEMS))   # idempotent
    row = conn.execute("SELECT * FROM v_burden").fetchone()
    scored = [("yes", "no", "not_stated")[i % 3] for i, _ in enumerate(burden.SCORED)]
    assert row["burden_count"] == scored.count("yes")
    assert row["stated_count"] == scored.count("yes") + scored.count("no")
    assert row["status_now"] is None                                    # not in program: the reading stays
    summary = {(r["grouping"], r["grp"]): r for r in conn.execute("SELECT * FROM v_burden_summary")}
    assert summary[("all", "all")]["programs"] == 1
    assert ("read_as", "agencies") in summary and ("guide", "page and guide") in summary
    items = conn.execute("SELECT * FROM v_burden_item WHERE read_as = 'all'").fetchall()
    assert len(items) == len(burden.ITEMS)


def test_a_quote_is_required_unless_not_stated():
    conn = db.connect(":memory:")
    db.apply_schema(conn)
    conn.execute("INSERT INTO burden_program (source_connector, source_id, state, name, read_as, source_url, read_on) "
                 "VALUES ('a', 'b', 'MD', 'n', 'portal', 'https://x', '2026-12-01')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO program_burden (source_connector, source_id, item, code) VALUES ('a', 'b', 'audit', 'yes')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO program_burden (source_connector, source_id, item, code, quote) "
                     "VALUES ('a', 'b', 'audit', 'not_stated', 'x')")
