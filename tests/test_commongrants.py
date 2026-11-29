"""The CommonGrants export (pipeline/commongrants.py, docs/commongrants.md) on an in-memory database. No network.

The last test checks every record against the standard's own models when `common-grants-sdk` is installed (it is
a dev dependency). The other tests hold the mapping rules whether or not it is."""

from __future__ import annotations

import json
from datetime import date

import pytest

import db
from pipeline import commongrants
from pipeline.models import ALL_APPLICANT_TYPES, ApplicantTag, CategoryTag, Program
from pipeline.upsert import upsert
from scripts import build_site

T1 = "2026-11-01T06:00:00Z"
GEN = "2026-11-29T06:00:00Z"


def prog(source_id, name, **over) -> Program:
    base = dict(
        source_connector="md_dhcd", source_id=source_id, source_url=f"https://dhcd.example/{source_id}", name=name,
        level="state", jurisdiction="MD", administering_agency="Maryland DHCD", agency_code="MD-DHCD",
        funding_type="grant", funding_source="direct", status="open",
        applicant_types=[ApplicantTag(value="municipality", source_code="a")],
    )
    base.update(over)
    return Program(**base)


PROGRAMS = [
    prog("full", "Community Legacy", closes_at=date(2027, 1, 15), opens_at=date(2026, 12, 1),
         closes_at_text="Applications are due January 15, 2027 at 5 p.m.", amount_min=10_000, amount_max=500_000,
         match_required=True, match_pct=25.0, rolling=False, summary="Revitalization projects.",
         eligibility_text="Local governments and community development organizations", external_number="CL-27",
         applicant_types=[ApplicantTag(value=t, source_code=str(i)) for i, t in enumerate(ALL_APPLICANT_TYPES)],
         categories=[CategoryTag(value="housing", source_code="h")], alns=["14.228"], funding_source="pass_through"),
    prog("bare", "Bare Program", administering_agency=None, agency_code=None, funding_type=None, status="unknown",
         applicant_types=[]),
    prog("rolling", "Rolling Loans", rolling=True, funding_type="loan"),
    prog("worded", "Worded Deadline", closes_at_text="Rounds are announced each spring.", status="exhausted"),
    prog("va", "Virginia Towns Fund", source_connector="va_test", jurisdiction="VA:Richmond", level="city",
         administering_agency="City of Richmond", agency_code="VA-RIC", status="closed"),
    prog("fed", "A Federal Notice", source_connector="grants_gov", level="federal", jurisdiction="US"),
]


@pytest.fixture(scope="module")
def conn():
    c = db.connect(":memory:")
    db.apply_schema(c)
    c.execute("INSERT INTO run (connector, started_at, finished_at, status) VALUES ('md_dhcd', ?, ?, 'ok')", (T1, T1))
    upsert(c, 1, PROGRAMS, T1)
    yield c
    c.close()


@pytest.fixture(scope="module")
def files(conn):
    return commongrants.state_files(conn, generated_at=GEN, repo_url="https://example/repo",
                                    page_urls={PROGRAMS[0].slug: "https://example/site/p/x/"})


def by_title(files, code):
    return {o["title"]: o for o in files[code]["items"]}


def test_one_file_per_state_and_no_federal_records(files):
    assert sorted(files) == ["MD", "VA"]                       # 'VA:Richmond' files under VA; 'US' is left out
    assert files["MD"]["count"] == len(files["MD"]["items"]) == 4
    assert "A Federal Notice" not in by_title(files, "MD")
    assert files["MD"]["license"]["records"] == "ODbL-1.0"
    assert files["MD"]["protocol"]["version"] == commongrants.PROTOCOL_VERSION


def test_required_fields_are_always_present(files):
    for payload in files.values():
        for o in payload["items"]:
            assert {"id", "title", "status", "description", "createdAt", "lastModifiedAt"} <= set(o)
            assert o["createdAt"] == T1 and o["lastModifiedAt"] == T1


def test_ids_are_stable_and_distinct(conn, files):
    again = commongrants.state_files(conn, generated_at="2027-01-01T00:00:00Z", repo_url="https://example/repo")
    first = {o["title"]: o["id"] for o in files["MD"]["items"]}
    assert first == {o["title"]: o["id"] for o in again["MD"]["items"]}
    assert len(set(first.values())) == len(first)
    assert first["Bare Program"] == commongrants.opportunity_id("md_dhcd", "bare")


def test_a_full_record_maps_every_field(files):
    o = by_title(files, "MD")["Community Legacy"]
    assert o["status"] == {"value": "open"}
    assert o["description"] == "Revitalization projects."
    assert o["source"] == "https://dhcd.example/full"
    assert o["funding"] == {"minAwardAmount": {"amount": "10000", "currency": "USD"},
                            "maxAwardAmount": {"amount": "500000", "currency": "USD"}}
    assert o["keyDates"]["postDate"] == {"name": "Applications open", "eventType": "singleDate", "date": "2026-12-01"}
    assert o["keyDates"]["closeDate"] == {"name": "Application deadline", "eventType": "singleDate", "date": "2027-01-15",
                                          "description": "Applications are due January 15, 2027 at 5 p.m."}
    assert o["funders"]["primary"]["name"] == "Maryland DHCD"
    assert o["identifiers"]["otherIds"]["sourceNumber"] == {"id": "CL-27"}
    cf = o["customFields"]
    assert cf["fundingSource"]["value"] == "pass_through"
    assert cf["matchRequired"]["value"] is True and cf["matchPercent"]["value"] == 25.0
    assert cf["rolling"]["value"] is False                     # a stated "not rolling" is kept; only null is dropped
    assert cf["categories"]["value"] == ["housing"] and cf["assistanceListings"]["value"] == ["14.228"]
    assert cf["atlasPage"]["value"] == "https://example/site/p/x/"
    assert cf["eligibilityText"]["value"].startswith("Local governments")


def test_applicant_types_map_only_exact_equivalents(files):
    got = by_title(files, "MD")["Community Legacy"]["acceptedApplicantTypes"]
    mapped = {a["value"] for a in got if a["value"] != "custom"}
    custom = {a["customValue"] for a in got if a["value"] == "custom"}
    assert mapped == set(commongrants.APPLICANT.values())
    # no 501(c)(3) status, school-district kind, public or private, or business size is ever asserted
    assert custom == {"school", "higher_ed", "housing_authority", "nonprofit", "business", "household", "utility"}
    assert mapped | custom and len(got) == len(ALL_APPLICANT_TYPES)


def test_nulls_stay_out_and_nothing_is_invented(files):
    o = by_title(files, "MD")["Bare Program"]
    assert o["description"] == ""                              # required by the standard; the source gave none
    for absent in ("funding", "keyDates", "funders", "acceptedApplicantTypes"):
        assert absent not in o
    assert o["status"] == {"value": "custom", "customValue": "unknown",
                           "description": commongrants.CUSTOM_STATUS["unknown"]}
    cf = o["customFields"]
    for absent in ("fundingType", "matchRequired", "matchPercent", "rolling", "eligibilityText", "agencyCode",
                   "categories", "assistanceListings", "atlasPage"):
        assert absent not in cf
    assert "sourceNumber" not in o["identifiers"]["otherIds"]


def test_a_deadline_without_a_date_is_the_sources_words(files):
    md = by_title(files, "MD")
    assert md["Worded Deadline"]["keyDates"]["closeDate"] == {
        "name": "Application deadline", "eventType": "other", "details": "Rounds are announced each spring."}
    assert md["Rolling Loans"]["keyDates"]["closeDate"]["eventType"] == "other"
    assert md["Worded Deadline"]["status"]["customValue"] == "exhausted"
    assert by_title(files, "VA")["Virginia Towns Fund"]["status"] == {"value": "closed"}


def test_the_site_build_writes_the_files(conn, tmp_path):
    out, _ = build_site.write(conn, tmp_path / "site", generated_at=GEN)
    md = json.loads((out / "commongrants" / "md.json").read_text(encoding="utf-8"))
    assert md["state"] == "MD" and md["count"] == 4
    assert (out / "commongrants" / "va.json").exists()
    assert not (out / "commongrants" / "us.json").exists()
    linked = [o for o in md["items"] if "atlasPage" in o["customFields"]]
    assert linked and all(o["customFields"]["atlasPage"]["value"].startswith(build_site.SITE_URL + "p/") for o in linked)


def test_every_record_validates_against_the_standards_models(files):
    sdk = pytest.importorskip("common_grants_sdk.schemas.pydantic")
    for payload in files.values():
        for o in payload["items"]:
            sdk.OpportunityBase.model_validate(o)
