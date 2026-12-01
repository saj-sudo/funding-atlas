"""The Maryland coverage audit (roadmap 14.3, docs/coverage/maryland_2026-12.md): the match CSVs keep their shape, the
review file points at rows that exist, and the loader and views work on an in-memory database. No network."""

from __future__ import annotations

import csv
import sqlite3
import tempfile
from pathlib import Path

import pytest

import db
from pipeline import coverage

FILES = {s: coverage.latest(s) for s in coverage.SOURCES}
needs_data = pytest.mark.skipif(any(p is None for p in FILES.values()), reason="no coverage CSVs yet")
STATUS = {"open", "forecasted", "closed", "unknown"}
CLASSES = {"government", "nonprofit", "business", "individual", "education"}
METHODS = {"url", "name_agency", "manual", "umbrella"}


def rows(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


@needs_data
@pytest.mark.parametrize("source", coverage.SOURCES)
def test_match_rows_follow_the_method(source):
    path = FILES[source]
    with open(path, newline="", encoding="utf-8") as f:
        assert next(csv.reader(f)) == coverage.FIELDS
    data = rows(path)
    theirs = [r for r in data if r["their_id"]]
    assert len({r["their_id"] for r in theirs}) == len(theirs)
    matched = set()
    for r in data:
        assert r["source"] == source
        assert r["their_id"] or r["our_source_id"], r
        assert bool(r["match_method"]) == bool(r["their_id"] and r["our_source_id"]), r
        assert not r["match_method"] or r["match_method"] in METHODS, r
        if r["their_id"]:
            assert r["their_status"] in STATUS and r["their_title"] and r["their_agency"], r
            assert r["their_money"] in ("", "0", "1"), r
        for side in ("their_applicants", "our_applicants"):
            got = set(filter(None, r[side].split(";")))
            assert got <= CLASSES, r
            if source == "compass":
                assert "education" not in got, r          # Compass has no such class: left out of both sides
        if r["their_id"] and r["our_source_id"] and r["match_method"] != "umbrella":
            matched.add((r["our_connector"], r["our_source_id"]))
    only = [(r["our_connector"], r["our_source_id"]) for r in data if not r["their_id"]]
    assert len(only) == len(set(only))
    assert not set(only) & matched                       # registry only means no record of theirs is the same program


@needs_data
def test_the_review_points_at_rows_that_exist():
    review = rows(coverage.COVERAGE_DIR / f"maryland_review_{FILES['compass'].stem.rsplit('_', 1)[1]}.csv")
    by_source = {s: {r["their_id"]: r for r in rows(FILES[s]) if r["their_id"]} for s in coverage.SOURCES}
    for r in review:
        assert r["action"] in ("match", "umbrella", "unmatch", "note"), r
        assert r["note"].strip(), r
        row = by_source[r["source"]][r["their_id"]]
        if r["action"] in ("match", "umbrella"):
            assert (row["our_connector"], row["our_source_id"]) == (r["our_connector"], r["our_source_id"]), r
            assert row["match_method"] == ("manual" if r["action"] == "match" else "umbrella"), r
        if r["action"] == "unmatch":
            assert not row["our_source_id"], r


def write(path: Path, data: list[dict]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=coverage.FIELDS)
        w.writeheader()
        w.writerows([{k: r.get(k, "") for k in coverage.FIELDS} for r in data])


def ours(n: str, status: str = "open", closes: str = "", apps: str = "government") -> dict:
    return {"our_connector": "md_mde", "our_source_id": n, "our_name": f"Program {n}", "our_url": f"https://e.example/{n}",
            "our_status": status, "our_closes_at": closes, "our_applicants": apps, "our_last_seen": "2026-11-30"}


def theirs(i: str, status: str = "open", closes: str = "", apps: str = "government", agency: str = "MDE",
           reader: str = "md_mde", money: str = "1") -> dict:
    return {"their_id": i, "their_kind": "program", "their_title": f"Theirs {i}", "their_agency": agency,
            "reader": reader, "their_url": f"https://t.example/{i}", "their_money": money, "their_status": status,
            "their_closes_at": closes, "their_applicants": apps}


def test_loader_and_views():
    conn = db.connect(":memory:")
    db.apply_schema(conn)
    og = [
        {"source": "opengrants", **theirs("a"), **ours("1"), "match_method": "url"},                       # found
        {"source": "opengrants", **theirs("b", "closed"), **ours("2"), "match_method": "url"},             # stale
        {"source": "opengrants", **theirs("c", "unknown", "2026-12-01"), **ours("3", "open", "2026-11-01"),
         "match_method": "manual"},                                                                         # stale (date)
        {"source": "opengrants", **theirs("d", apps="business"), **ours("4"), "match_method": "name_agency"},  # tagged
        {"source": "opengrants", **theirs("e", "unknown"), **ours("5", "unknown", apps=""),
         "match_method": "url"},                                                                            # found
        {"source": "opengrants", **theirs("f"), **ours("1"), "match_method": "umbrella"},                  # missing
        {"source": "opengrants", **theirs("g", agency="MDH", reader="", money="")},                        # missing
        {"source": "opengrants", "their_agency": "MDE", "reader": "md_mde", **ours("6")},                  # registry only
    ]
    cc = [{"source": "compass", **theirs("x", "closed"), **ours("1"), "match_method": "url"}]
    with tempfile.TemporaryDirectory() as t:
        paths = [Path(t, "maryland_opengrants_2026-12-01.csv"), Path(t, "maryland_compass_2026-12-01.csv")]
        write(paths[0], og)
        write(paths[1], cc)
        assert coverage.load(conn, paths) == {"opengrants": len(og), "compass": 1}
        assert coverage.load(conn, paths) == {"opengrants": len(og), "compass": 1}      # idempotent
    v = {r["their_id"] or r["our_source_id"]: r for r in conn.execute(
        "SELECT * FROM v_coverage_maryland WHERE source = 'opengrants'")}
    assert {k: r["verdict"] for k, r in v.items()} == {
        "a": "found", "b": "stale", "c": "stale", "d": "differently_tagged", "e": "found", "f": "missing",
        "g": "missing", "6": "registry_only"}
    assert v["b"]["stale_status"] == 1 and v["c"]["stale_deadline"] == 1 and v["c"]["stale_status"] == 0
    assert v["c"]["our_open_past_deadline"] == 1 and v["a"]["our_open_past_deadline"] in (0, None)
    assert v["d"]["government_differs"] == 1
    assert v["g"]["agency_read"] == 0 and v["f"]["agency_read"] == 1
    assert v["a"]["status_now"] is None and v["a"]["read_on"] == "2026-12-01"       # not in program: the row stays
    s = {(r["source"], r["grouping"], r["grp"]): r for r in conn.execute("SELECT * FROM v_coverage_summary")}
    a = s[("opengrants", "all", "all")]
    assert (a["their_records"], a["matched"], a["found"], a["stale"], a["differently_tagged"]) == (7, 5, 2, 2, 1)
    assert (a["missing"], a["missing_read_agency"], a["missing_umbrella"], a["missing_money"]) == (2, 1, 1, 1)
    assert (a["missing_government"], a["registry_only"], a["government_differs"]) == (2, 1, 1)
    assert s[("opengrants", "agency", "MDH")]["reader"] is None
    assert s[("opengrants", "agency", "MDE")]["reader"] == "md_mde"
    assert s[("compass", "all", "all")]["stale"] == 1


def test_a_match_needs_both_sides():
    conn = db.connect(":memory:")
    db.apply_schema(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO coverage_maryland (source, read_on, their_id, their_agency, match_method) "
                     "VALUES ('compass', '2026-12-01', 'x', 'MDE', 'url')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO coverage_maryland (source, read_on, their_agency) VALUES ('compass', '2026-12-01', 'MDE')")
