"""The page usability scan (roadmap 14.2, docs/usability/method.md): the scoring functions on inline HTML, the record
CSVs' shape, and the loader and views on an in-memory database. No network."""

from __future__ import annotations

import csv
import sqlite3
import tempfile
from pathlib import Path

import pytest

import db
from pipeline import usability as u

PAGES = u.latest("pages")
RULES = u.latest("rules")
needs_data = pytest.mark.skipif(PAGES is None or RULES is None, reason="no usability CSVs yet")

PLAIN = " ".join(["The town may apply for this grant. It pays for parks and trails."] * 12)


def page(body: str, lang: str = ' lang="en"') -> str:
    return f"<!doctype html><html{lang}><head><title>t</title></head><body>{body}</body></html>"


def test_syllables_and_grade():
    assert u.syllables("the") == 1 and u.syllables("grant") == 1
    assert u.syllables("application") >= 4
    assert u.syllables("made") == 1 and u.syllables("municipality") >= 5
    assert u.fk_grade("Too short.") is None
    easy = u.fk_grade(PLAIN)
    hard = u.fk_grade(" ".join(["Eligible applicants include incorporated municipalities, county governments and "
                                "regional intergovernmental organizations demonstrating administrative capacity "
                                "consistent with applicable federal requirements."] * 8))
    assert easy is not None and hard is not None and easy < 6 < 14 < hard


def test_main_text_prefers_main_then_role_then_body_without_chrome():
    text, where = u.main_text(page("<nav>Home About</nav><main><p>Inside</p></main><footer>Foot</footer>"))
    assert (text, where) == ("Inside", "main")
    text, where = u.main_text(page('<div role="main">Role</div><p>Other</p>'))
    assert where == "role=main" and text == "Role"
    text, where = u.main_text(page("<header>Top</header><p>Body text</p><script>x()</script><footer>Foot</footer>"))
    assert (text, where) == ("Body text", "body")


def test_language_declared_and_offered():
    assert u.html_lang(page("x")) == ("en", True)
    assert u.html_lang(page("x", ' lang="en-US"')) == ("en-US", True)
    assert u.html_lang(page("x", "")) == (None, False)
    assert u.html_lang(page("x", ' lang="english language"')) == ("english language", False)
    assert u.translation_offer(page('<a href="/es">Español</a>')) == (True, "a: Español")
    assert u.translation_offer(page('<select><option>Select Language</option></select>'))[0]
    assert u.translation_offer(page('<div id="google_translate_element"></div>'))[0]
    # a disclaimer or a plan is not an offer; the widget after it is
    assert u.translation_offer(page('<a>Title VI Plan and Language Access Plan</a>')) == (False, None)
    assert u.translation_offer(page('<a>Translation Disclaimer</a><a>Translate</a>')) == (True, "a: Translate")
    # prose about language is not an offer
    assert u.translation_offer(page("<p>Applications must be written in plain language.</p>")) == (False, None)


def test_rules_split_wcag21_from_22():
    rows = u.rule_rows("https://e.example/a", [
        {"id": "image-alt", "impact": "critical", "tags": ["cat.text-alternatives", "wcag2a", "wcag111"], "nodes": 3},
        {"id": "target-size", "impact": "serious", "tags": ["wcag22aa", "wcag258"], "nodes": 1},
        {"id": "link-name", "impact": None, "tags": ["wcag2a"], "nodes": 2}])
    assert [(r["rule"], r["wcag21"], r["impact"]) for r in rows] == [
        ("image-alt", 1, "critical"), ("target-size", 0, "serious"), ("link-name", 1, "minor")]
    t = u.tally(rows)
    assert (t["rules_failed"], t["wcag21_rules_failed"], t["wcag21_serious_critical"], t["critical"]) == (3, 2, 1, 1)


@needs_data
def test_record_csvs_follow_the_method():
    with open(PAGES, newline="", encoding="utf-8") as f:
        pages = list(csv.DictReader(f))
    with open(RULES, newline="", encoding="utf-8") as f:
        rules = list(csv.DictReader(f))
    urls = {p["url"] for p in pages}
    assert len(urls) == len(pages)
    for p in pages:
        assert p["outcome"] in u.OUTCOMES
        assert len(p["read_on"]) == 10 and len(p["state"]) == 2
        if p["outcome"] == "scanned":
            assert p["rules_failed"] != "" and p["text_from"] in ("main", "role=main", "body")
        else:
            assert p["fk_grade"] == "" and p["rules_failed"] == ""
    for r in rules:
        assert r["url"] in urls and r["impact"] in u.IMPACTS and r["wcag21"] in ("0", "1")


def test_loader_and_views():
    conn = db.connect(":memory:")
    db.apply_schema(conn)
    base = {f: "" for f in u.PAGE_FIELDS}
    pages = [
        {**base, "url": "https://a.example/1", "state": "MD", "source_connector": "md_mde", "source_id": "1",
         "host": "a.example", "read_on": "2026-12-01", "outcome": "scanned", "http_status": "200", "fk_grade": "9.0",
         "text_from": "main", "lang_valid": "1", "translation_offer": "1", "rules_failed": "2", "critical": "1",
         "serious": "0", "moderate": "1", "minor": "0", "wcag21_rules_failed": "2", "wcag21_serious_critical": "1"},
        {**base, "url": "https://a.example/2", "state": "MD", "source_connector": "md_mde", "source_id": "2",
         "host": "a.example", "read_on": "2026-12-01", "outcome": "scanned", "http_status": "200", "fk_grade": "13.0",
         "text_from": "body", "lang_valid": "0", "translation_offer": "0", "rules_failed": "0", "critical": "0",
         "serious": "0", "moderate": "0", "minor": "0", "wcag21_rules_failed": "0", "wcag21_serious_critical": "0"},
        {**base, "url": "https://b.example/3", "state": "MD", "source_connector": "md_mdot", "source_id": "3",
         "host": "b.example", "read_on": "2026-12-01", "outcome": "robots", "note": "robots.txt disallows"}]
    rules = [{"url": "https://a.example/1", "rule": "image-alt", "impact": "critical", "nodes": "3", "wcag21": "1",
              "tags": "wcag111 wcag2a"},
             {"url": "https://a.example/1", "rule": "region", "impact": "moderate", "nodes": "5", "wcag21": "1",
              "tags": ""}]
    with tempfile.TemporaryDirectory() as t:
        p, r = Path(t, "pages_2026-12-01.csv"), Path(t, "rules_2026-12-01.csv")
        for path, data, fields in ((p, pages, u.PAGE_FIELDS), (r, rules, u.RULE_FIELDS)):
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fields)
                w.writeheader()
                w.writerows(data)
        assert u.load(conn, p, r) == (3, 2)
        assert u.load(conn, p, r) == (3, 2)   # idempotent
    s = dict(conn.execute("SELECT * FROM v_usability_state").fetchone())
    assert (s["pages_tried"], s["pages_scanned"], s["refused_by_robots"], s["hosts"]) == (3, 2, 1, 2)
    assert s["pct_serious_wcag21"] == 50 and s["median_grade"] == 11.0 and s["pct_grade_10_or_under"] == 50
    assert s["pct_lang_declared"] == 50 and s["pct_offers_translation"] == 50 and s["mean_wcag21_rules"] == 1.0
    top = conn.execute("SELECT rule, pages, pct_pages FROM v_usability_rule ORDER BY rule").fetchall()
    assert [tuple(x) for x in top] == [("image-alt", 1, 50), ("region", 1, 50)]


def test_a_scanned_page_needs_its_rule_count():
    conn = db.connect(":memory:")
    db.apply_schema(conn)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("INSERT INTO usability_page (url, state, source_connector, source_id, host, read_on, outcome) "
                     "VALUES ('u', 'MD', 'c', 'i', 'h', '2026-12-01', 'scanned')")
