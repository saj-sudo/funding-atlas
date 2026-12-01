"""wa_fundhub (docs/connectors/wa_fundhub.md): FundHub's REST route read from fixtures through a mock transport.
No network."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import httpx
import pytest

from connectors import wa_fundhub as fh
from pipeline.models import RawRecord

FIX = Path(__file__).parent / "fixtures" / "wa_fundhub"
TODAY = date(2026, 12, 1)
POSTS = json.loads((FIX / "funding_page1.json").read_text())


def transport(page_status: int = 200) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path.rsplit("/", 1)[-1]
        if path in fh.TAXONOMIES:
            return httpx.Response(200, json=json.loads((FIX / f"terms_{path}.json").read_text()))
        if path == "funding":
            page = int(request.url.params.get("page", "1"))
            # two pages: the fixture split in half, to exercise paging
            half = len(POSTS) // 2
            body = POSTS[:half] if page == 1 else POSTS[half:]
            return httpx.Response(page_status, json=body, headers={"X-WP-TotalPages": "2", "X-WP-Total": str(len(POSTS))})
        return httpx.Response(404, json={})
    return httpx.MockTransport(handler)


@pytest.fixture
def mocked(monkeypatch):
    monkeypatch.setattr(fh, "_client", lambda: httpx.Client(transport=transport()))
    monkeypatch.setattr(fh.time, "sleep", lambda s: None)


@pytest.fixture
def records(mocked):
    return {r.source_id: r for r in fh.fetch()}


def program(records, pid: int):
    return fh.normalize(records[str(pid)], today=TODAY)


def test_scope_state_and_state_bodies_only(records):
    # 2240 is federal, 1796 is blank with a federal funder: left to grants_gov; 715 is blank with the Public Works Board
    assert "2240" not in records and "1796" not in records
    assert "715" in records and "2231" in records
    assert len(records) == len(POSTS) - 2


def test_payload_keeps_labels_not_contacts(records):
    p = records["2231"].payload
    assert "contact" not in p["acf"] and "technical_assistance_contact" not in p["acf"]
    assert "Local Government" in p["funding-audience"]


def test_active_open_until_its_close_date_inclusive(records):
    dairy = program(records, 2231)
    assert dairy.name == "Anaerobic Dairy Digester Program"
    assert (dairy.status, dairy.opens_at, dairy.closes_at) == ("open", date(2026, 10, 12), date(2026, 12, 1))
    assert dairy.source_url.startswith("https://fundhub.wa.gov/funding/")
    assert fh.normalize(records["2231"], today=date(2026, 12, 2)).status == "unknown"   # label and date disagree


def test_expired_and_closed_read_closed(records):
    assert program(records, 2213).status == "closed"
    assert program(records, 715).status == "closed"
    assert program(records, 715).administering_agency == "WA State Public Works Board"


def test_active_with_no_dates_is_open(records):
    cdbg = program(records, 877)
    assert (cdbg.status, cdbg.closes_at) == ("open", None)
    assert cdbg.name == "Community Development Block Grants"


def test_a_future_opening_is_forecasted():
    raw = RawRecord(source_connector=fh.CONNECTOR, source_id="1", payload={
        "id": 1, "title": "Next round", "acf": {"funding_status": "closed", "application_open_date": "20270115",
                                                 "application_close_date": "20270301"}})
    assert fh.normalize(raw, today=TODAY).status == "forecasted"


def test_amounts_match_and_types(records):
    p = program(records, 2028)
    assert p.match_required is True
    assert p.amount_max and p.amount_max > 0
    assert p.funding_type in ("grant", "loan", "rebate", "cooperative_agreement", None)
    # the form's defaults (0 and 1) are not a stated minimum
    assert fh.amount("0", 1) is None and fh.amount("1", 1) is None and fh.amount("50,000", 1) == 50000
    assert fh.amount("Unspecified", 0) is None


def test_applicants_from_audience_labels(records):
    tags = {t.value for t in program(records, 2231).applicant_types}
    assert {"municipality", "county"} <= tags


def test_sectors_map_through_the_shared_table():
    tags = fh.category_tags(["Energy Efficiency", "Resilience", "Land & Water Management", "Energy Efficiency"])
    assert [(t.value, t.source_code) for t in tags] == [("energy", "Energy Efficiency"),
                                                        ("water", "Land & Water Management")]


def test_entities_decoded(records):
    assert "&#8211;" not in program(records, 2213).name


def test_fetch_failure_raises(monkeypatch):
    monkeypatch.setattr(fh, "_client", lambda: httpx.Client(transport=transport(page_status=500)))
    monkeypatch.setattr(fh.time, "sleep", lambda s: None)
    with pytest.raises(httpx.HTTPStatusError):
        fh.fetch()


def test_resolve_missing(monkeypatch):
    monkeypatch.setattr(fh, "_client", lambda: httpx.Client(transport=transport()))
    assert fh.resolve_missing("999999") == {"status": "unknown"}
