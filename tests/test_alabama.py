"""Alabama's agency connectors (al_adem, al_dot, 12.9; al_adeca, 2026-12-01 under the robots rule) against saved pages."""

from __future__ import annotations

import importlib
from datetime import date
from pathlib import Path

import httpx
import pytest

from connectors import hand_list as hl
from pipeline.models import RawRecord

FIX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 11, 24)
ADECA_DAY = date(2026, 12, 1)   # the day ADECA's fixtures were read
AGENCIES = ["al_adem", "al_dot", "al_adeca"]


def mod(name: str):
    return importlib.import_module(f"connectors.{name}")


def page(name: str, slug: str) -> dict:
    return mod(name).SITE.parse_page((FIX / name / f"{slug}.html").read_text(encoding="utf-8"))


def every(name: str, today: date = TODAY) -> dict:
    m = mod(name)
    out: dict = {}
    for slug, path in m.PAGES.items():
        for sid, payload in m.SITE.records_for(slug, path, [page(name, slug)], 0):
            out[sid] = m.normalize(RawRecord(source_connector=name, source_id=sid, payload=payload), today)
    return out


def tags(p) -> set[str]:
    return {t.value for t in p.applicant_types}


def texts(name: str, slug: str) -> list[str]:
    return [t for _, t in page(name, slug)["blocks"]]


def test_seven_records_named_from_the_pages():
    adem, dot = every("al_adem"), every("al_dot")
    assert {s: p.name for s, p in adem.items()} == {
        "srf": "State Revolving Fund (SRF)",
        "recycling": "Alabama Recycling Fund Grants",   # the grant section's own name, not the page's "Recycling Program"
        "319": "NPS Section 319(h) Grant",
    }
    assert {s: p.name for s, p in dot.items()} == {
        "tap": "Transportation Alternatives Program (TAP)",
        "atrip-ii": "Alabama Transportation Rehabilitation & Improvement Program II",
        "raa-annual-grant": "Rebuild Alabama Act Annual Grant Program",
        "industrial-access": "Industrial Access Program",
    }
    for name, got in (("al_adem", adem), ("al_dot", dot)):
        for p in got.values():
            assert p.jurisdiction == "AL" and p.level == "state" and p.source_url.startswith(mod(name).BASE)
    assert adem["srf"].agency_code == "AL-ADEM" and dot["tap"].agency_code == "AL-DOT"
    # ADEM and ALDOT are their own hosts; ADECA's programs come only from `al_adeca` (2026-12-01)
    assert not any("adeca" in p.source_url for p in [*adem.values(), *dot.values()])
    adeca = every("al_adeca", ADECA_DAY)
    assert all(p.source_url.startswith("https://adeca.alabama.gov/") for p in adeca.values())


def test_adem_where_the_read_stops_and_what_is_dropped():
    srf = " ".join(texts("al_adem", "srf"))
    assert "may apply for SRF financing" in srf and "Project Priority List" in srf
    assert not any(w in srf for w in ("Needs Survey", "Intended Use Plan 2025", "Form 340", "srf@", "271-7714"))
    n319 = " ".join(texts("al_adem", "319"))
    assert "Priority Deadline is July 1st" in n319 and "Quick Guide" not in n319 and "303(d) List" not in n319


def test_adem_recycling_is_the_grant_section_only():
    blocks = dict(mod("al_adem").SITE.records_for("recycling", "/waste/recycling-program", [page("al_adem", "recycling")], 0))
    text = " ".join(t for _, t in blocks["recycling"]["page"]["blocks"])
    assert list(blocks) == ["recycling"]
    assert "reimbursement grants to local governments" in text and "March 1st of each year" in text
    assert "Grant Application deadline" in text                      # the announcement above the sections stays
    assert not any(w in text for w in ("Materials Recovery Facility", "annual report", "Statewide Solid Waste Reduction Goal",
                                       "334-274-4201", "Helpful Links", "A Plan for Boosting"))


def test_adem_status_dates_and_fields():
    got = every("al_adem")
    assert (got["srf"].status, got["srf"].closes_at, got["srf"].closes_at_text) == ("unknown", None, None)
    # a dated deadline that has passed: unknown, the date kept
    assert (got["recycling"].status, got["recycling"].closes_at) == ("unknown", date(2026, 3, 2))
    assert got["recycling"].closes_at_text.startswith("March 2nd, 2026: Grant Application deadline")
    assert every("al_adem", date(2026, 2, 1))["recycling"].status == "open"
    # a month and a day with no year is not a date; the line is kept
    assert (got["319"].status, got["319"].closes_at) == ("unknown", None)
    assert "Priority Deadline is July 1st" in got["319"].closes_at_text
    assert {s: (p.funding_type, p.funding_source) for s, p in got.items()} == {
        "srf": ("loan", "pass_through"), "recycling": ("grant", "direct"), "319": ("grant", "pass_through")}
    assert [c.value for c in got["srf"].categories] == ["water"] and [c.value for c in got["recycling"].categories] == ["other"]
    assert {"municipality", "county", "state"} <= tags(got["srf"])
    assert {"municipality", "county", "nonprofit"} <= tags(got["recycling"])
    assert {"municipality", "county", "nonprofit", "state", "higher_ed"} <= tags(got["319"])
    assert got["srf"].eligibility_text.startswith("Any public body, including counties")
    assert "Local governments – any municipality, county" in got["recycling"].eligibility_text
    assert got["srf"].summary.startswith("The Clean Water State Revolving Fund (CWSRF)")


def test_dot_pages_lead_in_contacts_and_awards():
    tap = texts("al_dot", "tap")
    assert tap[0].startswith("MAP-21 established")                  # "What is the Transportation Alternatives program?" removed
    assert "FY 2027 TAP Guidelines" in tap
    for slug in mod("al_dot").PAGES:
        joined = " ".join(texts("al_dot", slug))
        assert not any(w in joined for w in ("For questions", "334", "Awarded Projects", "SELECTED PROJECTS", "ALDOT News"))
    assert texts("al_dot", "atrip-ii") == ["FY 2027 ATRIP-II Application", "FY 2027 ATRIP-II Procedural Guidelines", "FY 2027 ATRIP-II FAQ's"]


def test_dot_status_and_the_industrial_access_table():
    got = every("al_dot")
    for sid in ("tap", "atrip-ii", "raa-annual-grant"):
        assert (got[sid].status, got[sid].closes_at, got[sid].closes_at_text) == ("unknown", None, None)
    ia = got["industrial-access"]
    assert (ia.status, ia.closes_at, ia.opens_at) == ("open", date(2027, 1, 8), None)     # the first deadline still ahead
    assert ia.closes_at_text.startswith("Application deadlines are: Friday, January 9, 2026; Friday, April 3, 2026")
    assert "March 10, 2026" not in ia.closes_at_text                                       # meeting dates are another line
    assert every("al_dot", date(2026, 3, 1))["industrial-access"].closes_at == date(2026, 4, 3)
    assert every("al_dot", date(2027, 8, 6))["industrial-access"].closes_at == date(2027, 8, 6)
    past = every("al_dot", date(2030, 1, 1))["industrial-access"]                          # every row passed: unknown, the last kept
    assert (past.status, past.closes_at) == ("unknown", date(2029, 8, 3))


def test_dot_funding_source_and_applicants():
    got = every("al_dot")
    assert {s: p.funding_source for s, p in got.items()} == {
        "tap": "pass_through", "atrip-ii": "direct", "raa-annual-grant": "direct", "industrial-access": "direct"}
    assert tags(got["tap"]) == {"municipality", "county"}
    assert got["tap"].eligibility_text == ("This program is application based for cities, towns, county commissions and "
                                           "metropolitan planning organizations.")
    assert tags(got["industrial-access"]) == {"municipality", "county"}
    assert got["industrial-access"].eligibility_text.startswith("The project sponsor (city or county)")
    # a page that names no applicant gives none
    for sid in ("atrip-ii", "raa-annual-grant"):
        assert got[sid].eligibility_text is None and not got[sid].applicant_types
    assert got["atrip-ii"].summary is None
    assert all(p.categories[0].value == "transportation" and p.funding_type == "grant" for p in got.values())


@pytest.mark.parametrize("name", AGENCIES)
def test_fetch_and_fallback(monkeypatch, name):
    m = mod(name)
    sleeps: list[float] = []
    monkeypatch.setattr(hl.time, "sleep", sleeps.append)

    def site(client, url, broken=()):
        if url in broken:
            raise httpx.ConnectError("down")
        slug = next(s for s, p in m.PAGES.items() if url == m.BASE + p)
        return (FIX / name / f"{slug}.html").read_text(encoding="utf-8")

    def pages_of(records) -> list[str]:   # a split page gives `slug` and `slug#sub`: one entry per page, in order
        return list(dict.fromkeys(r.source_id.split("#")[0] for r in records))

    monkeypatch.setattr(hl, "get", site)
    records = m.fetch()
    assert pages_of(records) == list(m.PAGES)
    assert sleeps == [3.0] * (len(m.PAGES) - 1)
    prior = {r.source_id: r.payload for r in records}
    last = list(m.PAGES)[-1]
    monkeypatch.setattr(hl, "get", lambda c, u: site(c, u, broken=(m.BASE + m.PAGES[last],)))
    assert {r.source_id: r.payload for r in m.fetch(prior=prior)}[last] == prior[last]
    assert pages_of(m.fetch()) == list(m.PAGES)[:-1]          # nothing stored: the page is skipped


def test_adeca_ten_records_named_from_the_pages():
    got = every("al_adeca", ADECA_DAY)
    assert {s: p.name for s, p in got.items()} == {
        "cdbg": "CDBG Competitive Fund",
        "cdbg#community-enhancement": "CDBG Community Enhancement Fund",
        "cdbg#planning": "CDBG Planning Fund",
        "cdbg#economic-development": "CDBG Economic Development Fund",
        "lwcf": "Land and Water Conservation Fund",
        "trails": "Recreational Trails Program",
        "sep": "SEP Energy-Efficient Retrofits",
        "sep#wastewater": "SEP Energy-Efficient Retrofits of Wastewater Treatment Facilities",
        "esg": "Emergency Solutions Grant",
        "vawa": "STOP Violence Against Women Act Grant Program",
    }
    assert all(p.agency_code == "AL-ADECA" and p.jurisdiction == "AL" and p.funding_type == "grant" for p in got.values())
    assert got["cdbg#planning"].source_url == "https://adeca.alabama.gov/cdbg/"


def test_adeca_where_the_read_stops_and_what_is_dropped():
    cdbg = " ".join(texts("al_adeca", "cdbg"))
    assert "non-entitlement communities" in cdbg and "(334)" not in cdbg and "Staff Contact List" not in cdbg
    sep = " ".join(texts("al_adeca", "sep"))
    assert "Energy-Efficient Retrofits" in sep
    assert not any(w in sep for w in ("Beason-Hammon", "SEP Invoice Form", "Rating Criteria", "242-5290"))
    esg = " ".join(texts("al_adeca", "esg"))
    assert "Units of Local Government" in esg
    # the memo list (past rounds' dates) and the lines for people who need help are not read
    assert not any(w in esg for w in ("June 27, 2025", "Form 2516", "call 211", "Compliance Workshop", "353-0288"))
    # each CDBG fund has its own section; the overview follows every one
    blocks = dict(mod("al_adeca").SITE.records_for("cdbg", "/cdbg/", [page("al_adeca", "cdbg")], 0))
    ce = " ".join(t for _, t in blocks["cdbg#community-enhancement"]["page"]["blocks"])
    assert "quality of life issues" in ce and "Large City" not in ce and "continuous funding cycle" not in ce
    assert "non-entitlement communities" in ce


def test_adeca_status_and_dates():
    got = every("al_adeca", ADECA_DAY)
    for sid in ("sep", "sep#wastewater"):   # "deadline: 11:59 p.m. CST on Dec. 18, 2026"
        assert (got[sid].status, got[sid].closes_at) == ("open", date(2026, 12, 18))
        assert "Dec. 18, 2026" in got[sid].closes_at_text
    later = every("al_adeca", date(2026, 12, 19))["sep"]
    assert (later.status, later.closes_at) == ("unknown", date(2026, 12, 18))   # past: unknown, the date kept
    ed = got["cdbg#economic-development"]
    assert (ed.status, ed.rolling, ed.closes_at) == ("open", True, None)
    assert ed.closes_at_text == "The program is available on a continuous funding cycle."
    # a cycle with no date: unknown, the sentence kept
    for sid in ("cdbg", "cdbg#community-enhancement"):
        assert (got[sid].status, got[sid].closes_at) == ("unknown", None)
        assert "announced during the annual workshop" in got[sid].closes_at_text
    assert got["vawa"].status == "unknown" and "usually be issued mid-summer" in got["vawa"].closes_at_text
    for sid in ("cdbg#planning", "lwcf", "trails", "esg"):
        assert (got[sid].status, got[sid].closes_at, got[sid].closes_at_text) == ("unknown", None, None)


def test_adeca_applicants_sources_match_and_categories():
    got = every("al_adeca", ADECA_DAY)
    assert {s: tags(p) for s, p in got.items()} == {
        "cdbg": {"municipality", "county"},          # "the Large City, Small City and County categories"
        "cdbg#community-enhancement": {"municipality"},   # "available to all eligible communities"
        "cdbg#planning": set(),                      # "allows communities to develop ...": not a sentence about applying
        "cdbg#economic-development": {"municipality"},
        "lwcf": {"municipality", "county", "state"},
        "trails": {"municipality", "county"},        # "grant assistance to ... local units of government"
        "sep": {"municipality", "county", "school", "nonprofit"},
        "sep#wastewater": set(),                     # "Wastewater Treatment Facilities in Alabama"
        "esg": {"municipality", "county", "nonprofit"},
        "vawa": {"municipality", "county", "nonprofit", "tribe", "state"},
    }
    assert "Large City, Small City and County categories" in got["cdbg"].eligibility_text   # the page's words are kept
    assert got["trails"].eligibility_text.startswith("The RTP provides grant assistance to State and Federal agencies")
    assert all(p.funding_source == "pass_through" for p in got.values())
    assert {s for s, p in got.items() if p.match_required} == {"cdbg#economic-development", "vawa"}
    assert {s: [c.value for c in p.categories] for s, p in got.items()} == {
        **{s: ["infrastructure"] for s in got if s.startswith("cdbg")},
        "lwcf": ["parks"], "trails": ["parks"], "sep": ["energy"], "sep#wastewater": ["energy"], "esg": ["housing"],
        "vawa": ["public_safety"]}
    assert got["cdbg#community-enhancement"].summary.startswith("The Community Development Block Grant program")   # not "Grant Ceiling"
    assert got["sep"].summary.startswith("Total Available: At least $50,000")
