"""The registry's state programs as CommonGrants Opportunity records (docs/commongrants.md has the mapping).

CommonGrants (commongrants.org, HHS Simpler.Grants.gov) is the open standard for funding-opportunity data.
This module only renames and reshapes what `program` already holds: every value comes from a stored column,
a value the standard has no word for goes to `customFields` in our own vocabulary, and a column that is null
stays out of the record. Nothing is inferred (a `nonprofit` tag does not become "with 501(c)(3)").

It writes plain dicts, so the site build needs no new dependency. tests/test_commongrants.py validates the
output against the standard's own models when `common-grants-sdk` is installed.
"""

from __future__ import annotations

import sqlite3
import uuid
from typing import Any

PROTOCOL_VERSION = "0.5.0"   # CommonGrants core release the mapping was written against (2026-10-13)

# CommonGrants ids are UUIDs. Ours are derived, not random: the same source record gives the same id on every
# export, so a reader can join one day's file to the next. The namespace is fixed for good.
NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "https://github.com/saj-sudo/funding-atlas")

# The standard's status has four words. Ours has six; the three it lacks travel as `custom` with our word.
STATUS = {"open": "open", "forecasted": "forecasted", "closed": "closed"}
CUSTOM_STATUS = {
    "paused": "The source says the program is paused.",
    "exhausted": "The source says the funds are spent.",
    "unknown": "The source states no status and no date that settles it.",
}

# Our thirteen applicant tags against the standard's list. Only an exact equivalent is mapped. The rest go out
# as `custom` with our tag, because the standard's nearest words say more than the source did: its nonprofit
# options state 501(c)(3) status, its higher-education options state public or private, its business options
# state size, and `school_district_independent` is narrower than our `school`.
APPLICANT = {
    "municipality": "government_municipal",
    "county": "government_county",
    "state": "government_state",
    "tribe": "government_tribal",
    "special_district": "government_special_district",
    "individual": "individual",
}

SELECT = """
SELECT p.*,
       (SELECT GROUP_CONCAT(applicant_type, ',')
          FROM (SELECT DISTINCT applicant_type FROM program_applicant_type WHERE program_id = p.id ORDER BY applicant_type))
           AS applicant_types,
       (SELECT GROUP_CONCAT(category, ',')
          FROM (SELECT DISTINCT category FROM program_category WHERE program_id = p.id ORDER BY category))
           AS categories,
       (SELECT GROUP_CONCAT(aln, ',') FROM (SELECT aln FROM program_aln WHERE program_id = p.id ORDER BY aln))
           AS alns
FROM program p
WHERE p.jurisdiction != 'US'
ORDER BY p.jurisdiction, p.administering_agency IS NULL, p.administering_agency, p.name, p.id
"""


def opportunity_id(source_connector: str, source_id: str) -> str:
    return str(uuid.uuid5(NAMESPACE, f"program/{source_connector}/{source_id}"))


def funder_id(jurisdiction: str, agency: str) -> str:
    """One id per agency name within a state. Two spellings of one agency are two ids: we do not merge names."""
    return str(uuid.uuid5(NAMESPACE, f"agency/{jurisdiction[:2]}/{agency}"))


def _custom(name: str, field_type: str, value: Any, description: str) -> dict[str, Any]:
    return {"name": name, "fieldType": field_type, "value": value, "description": description}


def _split(value: str | None) -> list[str]:
    return [v for v in (value or "").split(",") if v]


def _money(amount: int) -> dict[str, str]:
    return {"amount": str(amount), "currency": "USD"}


def _status(row: dict[str, Any]) -> dict[str, Any]:
    ours = row["status"]
    if ours in STATUS:
        return {"value": STATUS[ours]}
    return {"value": "custom", "customValue": ours, "description": CUSTOM_STATUS[ours]}


def _key_dates(row: dict[str, Any]) -> dict[str, Any] | None:
    dates: dict[str, Any] = {}
    if row["opens_at"]:
        dates["postDate"] = {"name": "Applications open", "eventType": "singleDate", "date": row["opens_at"][:10]}
    if row["closes_at"]:
        close: dict[str, Any] = {"name": "Application deadline", "eventType": "singleDate", "date": row["closes_at"][:10]}
        if row["closes_at_text"]:
            close["description"] = row["closes_at_text"]     # the source's own wording beside the date we read from it
        dates["closeDate"] = close
    elif row["closes_at_text"] or row["rolling"]:
        # No date: the deadline is whatever the source wrote, verbatim. A rolling program with no wording says so.
        dates["closeDate"] = {
            "name": "Application deadline", "eventType": "other",
            "details": row["closes_at_text"] or "Applications are accepted on a rolling basis.",
        }
    return dates or None


def _funding(row: dict[str, Any]) -> dict[str, Any] | None:
    funding: dict[str, Any] = {}
    if row["amount_min"] is not None:
        funding["minAwardAmount"] = _money(row["amount_min"])
    if row["amount_max"] is not None:
        funding["maxAwardAmount"] = _money(row["amount_max"])
    return funding or None


def _applicants(row: dict[str, Any]) -> list[dict[str, Any]] | None:
    out = []
    for tag in _split(row["applicant_types"]):
        if tag in APPLICANT:
            out.append({"value": APPLICANT[tag]})
        else:
            out.append({"value": "custom", "customValue": tag})
    return out or None


def _custom_fields(row: dict[str, Any], page_urls: dict[str, str]) -> dict[str, Any]:
    fields = {
        "jurisdiction": _custom("jurisdiction", "string", row["jurisdiction"],
                                "Where the program applies: a state code, or state:place for a local program."),
        "level": _custom("level", "string", row["level"], "Level of government that runs the program."),
        "fundingSource": _custom("fundingSource", "string", row["funding_source"],
                                 "direct: the agency's own money. pass_through: federal money the agency awards."),
        "atlasStatus": _custom("atlasStatus", "string", row["status"],
                               "Funding Atlas status: open, forecasted, closed, paused, exhausted or unknown."),
        "lastSeen": _custom("lastSeen", "string", row["last_seen"],
                            "Last time the source was read and this record was on it (UTC)."),
        "sourceConnector": _custom("sourceConnector", "string", row["source_connector"],
                                   "Which Funding Atlas reader produced the record."),
    }
    optional = (
        ("fundingType", "string", row["funding_type"], "grant, loan, rebate, tax_credit and so on, as the source describes it."),
        ("matchRequired", "boolean", None if row["match_required"] is None else bool(row["match_required"]),
         "Whether the source says the applicant must put up matching funds."),
        ("matchPercent", "number", row["match_pct"], "Match the source states, as a percent of the award or project."),
        ("rolling", "boolean", None if row["rolling"] is None else bool(row["rolling"]),
         "Whether the source says applications are taken at any time."),
        ("eligibilityText", "string", row["eligibility_text"], "Who may apply, in the source's own words."),
        ("agencyCode", "string", row["agency_code"], "Funding Atlas short code for the agency."),
    )
    for name, field_type, value, description in optional:
        if value is not None:
            fields[name] = _custom(name, field_type, value, description)
    for name, value, description in (
        ("categories", _split(row["categories"]), "Funding Atlas topics."),
        ("assistanceListings", _split(row["alns"]), "Federal Assistance Listing Numbers the source names."),
    ):
        if value:
            fields[name] = _custom(name, "array", value, description)
    if row["slug"] in page_urls:
        fields["atlasPage"] = _custom("atlasPage", "string", page_urls[row["slug"]],
                                      "This program's page on Funding Atlas, with its change history.")
    return fields


def opportunity(row: dict[str, Any], *, page_urls: dict[str, str] | None = None) -> dict[str, Any]:
    """One `program` row (plus its comma-joined list columns, as SELECT returns them) as an Opportunity."""
    opp: dict[str, Any] = {
        "id": opportunity_id(row["source_connector"], row["source_id"]),
        "title": row["name"],
        "status": _status(row),
        # `description` is required by the standard. A source that gives none gets an empty string, not our words.
        "description": row["summary"] or "",
        # When Funding Atlas first read the record and last saw it change. Not the agency's own posting dates.
        "createdAt": row["first_seen"],
        "lastModifiedAt": row["last_changed"],
        "source": row["source_url"],
    }
    other_ids = {"fundingAtlas": {"id": row["slug"]}}
    if row["external_number"]:
        other_ids["sourceNumber"] = {"id": row["external_number"]}
    opp["identifiers"] = {"otherIds": other_ids}
    if row["administering_agency"]:
        opp["funders"] = {"primary": {"id": funder_id(row["jurisdiction"], row["administering_agency"]),
                                      "name": row["administering_agency"]}}
    for key, value in (("funding", _funding(row)), ("keyDates", _key_dates(row)),
                       ("acceptedApplicantTypes", _applicants(row))):
        if value is not None:
            opp[key] = value
    opp["customFields"] = _custom_fields(row, page_urls or {})
    return opp


def state_files(conn: sqlite3.Connection, *, generated_at: str, repo_url: str,
                page_urls: dict[str, str] | None = None) -> dict[str, dict[str, Any]]:
    """{state code: file payload} for every state with at least one stored program, any status.

    Federal records are left out on purpose: Grants.gov's own are published in this format by
    Simpler.Grants.gov, and a second copy with our ids would only be a worse one."""
    by_state: dict[str, list[dict[str, Any]]] = {}
    for r in conn.execute(SELECT):
        row = dict(r)
        by_state.setdefault(row["jurisdiction"][:2], []).append(opportunity(row, page_urls=page_urls))
    return {
        code: {
            "generatedAt": generated_at,
            "protocol": {"name": "CommonGrants", "version": PROTOCOL_VERSION, "model": "OpportunityBase",
                         "mapping": f"{repo_url}/blob/main/docs/commongrants.md"},
            "license": {"records": "ODbL-1.0", "attribution": "Funding Atlas", "source": repo_url},
            "state": code,
            "count": len(items),
            "items": items,
        }
        for code, items in sorted(by_state.items())
    }
