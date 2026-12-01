"""Match OpenGrants' and Maryland Community Compass's Maryland programs to the registry's (roadmap 14.3,
`docs/coverage/maryland_2026-12.md`). Shapes and matches only; the verdicts are SQL (migration 0016).

  uv run python scripts/coverage_maryland.py atlas.db og_md_commongrants.json cc_incentives.csv data/coverage 2026-12-01

The two downloads are OpenGrants' https://opengrants.io/grants-in-maryland/commongrants.json and Compass's
https://compass.maryland.gov/api/v1/incentives/csv/ (the file behind its "Download list as CSV" button). `atlas.db` is
the database restored from `gh-pages`. Each of their records is matched to at most one registry record: by URL first,
then by normalized name within the same agency; the review file `maryland_review_<date>.csv` then adds (`match`,
method `manual`), removes (`unmatch`) or annotates (`note`) matches by hand, or points a record of theirs that is one
program on a page the registry reads as a whole at that record (`umbrella`: not the same program, so not found). Every
registry Maryland state record that no record of theirs matched, umbrellas aside, gets a row of its own (registry only). Writes `maryland_opengrants_<date>.csv` and `maryland_compass_<date>.csv`.
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
import sys
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

FIELDS = ["source", "their_id", "their_kind", "their_title", "their_agency", "reader", "their_url", "their_money",
          "their_status", "their_closes_at", "their_applicants", "our_connector", "our_source_id", "our_name", "our_url",
          "our_status", "our_closes_at", "our_applicants", "our_last_seen", "match_method", "note"]
REVIEW_FIELDS = ["source", "their_id", "action", "our_connector", "our_source_id", "note"]

# The agencies the registry reads, and which connector reads each. MET's pages are on dnr.maryland.gov (md_dnr).
READER = {"DHCD": "md_dhcd", "Commerce": "md_commerce", "MHT": "md_mht", "MEA": "md_mea", "DNR": "md_dnr",
          "MET": "md_dnr", "MDEM": "md_mdem", "MDE": "md_mde", "MDOT": "md_mdot"}
CONNECTOR_AGENCY = {v: k for k, v in READER.items() if k != "MET"}
GROUP = {"MET": "DNR"}          # name matching treats MET as part of DNR, as the registry reads it

# Compass names its sources in free text; the agency is read from the page's host instead. Hosts of state agencies
# and state-created bodies only: a county, city, nonprofit or private host is not a state program here.
HOST_AGENCY = {
    "health.maryland.gov": "MDH", "dda.health.maryland.gov": "MDH", "phpa.health.maryland.gov": "MDH",
    "stopoverdose.maryland.gov": "MOOR", "dnr.maryland.gov": "DNR", "nursery.dnr.maryland.gov": "DNR",
    "labor.maryland.gov": "Labor", "mwejobs.maryland.gov": "Labor", "gwdb.maryland.gov": "Labor",
    "dhcd.maryland.gov": "DHCD", "mmp.maryland.gov": "DHCD", "dhs.maryland.gov": "DHS", "mhec.maryland.gov": "MHEC",
    "gocpp.maryland.gov": "GOCPP", "mda.maryland.gov": "MDA", "dors.maryland.gov": "MSDE",
    "marylandpublicschools.org": "MSDE", "earlychildhood.marylandpublicschools.org": "MSDE",
    "mde.maryland.gov": "MDE", "commerce.maryland.gov": "Commerce", "business.maryland.gov": "Commerce",
    "energy.maryland.gov": "MEA", "mdot.maryland.gov": "MDOT", "roads.maryland.gov": "MDOT",
    "mta.maryland.gov": "MDOT", "mva.maryland.gov": "MDOT", "mht.maryland.gov": "MHT", "planning.maryland.gov": "MDP",
    "dat.maryland.gov": "SDAT", "sdathtc.dat.maryland.gov": "SDAT", "veterans.maryland.gov": "DVMF",
    "aging.maryland.gov": "MDoA", "mdod.maryland.gov": "MDOD", "mdem.maryland.gov": "MDEM", "dsci.maryland.gov": "DSCI",
    "rural.maryland.gov": "RMC", "gomdsmallbiz.maryland.gov": "GOSBA", "msac.org": "MSAC", "tedcomd.com": "TEDCO",
    "marbidco.org": "MARBIDCO", "medco-corp.com": "MEDCO", "mdcleanenergy.org": "MCEC",
}

# Applicant types to five coarse classes both sides can be read into. `utility` has no class: it can be public or not.
OUR_CLASS = {"municipality": "government", "county": "government", "state": "government", "tribe": "government",
             "special_district": "government", "housing_authority": "government", "nonprofit": "nonprofit",
             "business": "business", "household": "individual", "individual": "individual", "school": "education",
             "higher_ed": "education"}
LABEL_CLASS = {"government": "government", "non-profit": "nonprofit", "for-profit": "business",
               "individuals": "individual", "individual": "individual", "higher education institution": "education"}
# Compass's assistance types (also on OpenGrants' Compass listings) that are money; training, technical assistance,
# "subsidy" and "other-financial-assistance" alone are not counted as money (they cover park passes and fee waivers).
MONEY = {"grant", "loan", "tax-credit", "rebate", "tax-exemption", "equity-investment"}
STOP = {"the","program", "programs", "maryland", "marylands", "md", "of", "for", "and", "a", "an", "in"}


def host(u: str) -> str:
    h = urlsplit(u or "").netloc.lower().split(":")[0]
    return h[4:] if h.startswith("www.") else h


def norm_url(u: str) -> str:
    if not u:
        return ""
    p = urlsplit(u.strip())
    path = unquote(p.path).lower().rstrip("/")
    query = "&".join(f"{k.lower()}={v.lower()}" for k, v in sorted(parse_qsl(p.query)) if not k.startswith("utm_"))
    return host(u) + path + (f"?{query}" if query else "")


def tokens(name: str) -> list[str]:
    s = (name or "").lower().replace("&", " and ").replace("’", "'")
    s = re.sub(r"\([^)]*\)", " ", s).replace("'s", "")
    return [t for t in re.split(r"[^a-z0-9]+", s) if t and t not in STOP]


def similarity(a: str, b: str) -> float:
    x, y = set(tokens(a)), set(tokens(b))
    return len(x & y) / len(x | y) if x and y else 0.0


def classes(values) -> str:
    return ";".join(sorted({c for c in values if c}))


def og_class(t: dict) -> str | None:
    v = t.get("value") or ""
    if v == "custom":
        return LABEL_CLASS.get((t.get("customValue") or "").lower())
    if v.startswith("government_"):
        return "government"
    if v.startswith(("non_profit", "nonprofit")):
        return "nonprofit"
    if v.startswith("for_profit"):
        return "business"
    if v == "individual":
        return "individual"
    if v.startswith(("higher_education", "school_district")):
        return "education"
    return None


def og_rows(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for o in data["opportunities"]:
        cf = o.get("customFields") or {}
        ids = (o.get("identifiers") or {}).get("otherIds") or {}
        kind = ("program" if "opp:opengrants:program" in ids
                else "compass_listing" if "mdCompassId" in cf else "opengrants_listing")
        st = o["status"]
        status = {"open": "open", "forecasted": "forecasted"}.get(st["value"])
        if status is None:
            status = "closed" if st.get("customValue") == "Recurring" else "unknown"   # "Between cycles" on its page
        close = ((o.get("keyDates") or {}).get("closeDate") or {}).get("date") or ""
        agency = cf["agencyAbbrev"]["value"]
        # Its cards are its verified programs, money by the portal's own scope; a Compass listing carries Compass's
        # assistance types; its own database listings are all labelled "grant" by default, so they say nothing.
        money = "1" if kind == "program" else ""
        if kind == "compass_listing":
            money = "1" if MONEY & set((cf.get("mdAssistanceTypes") or {}).get("value") or []) else "0"
        out.append({"source": "opengrants", "their_id": o["id"], "their_kind": kind, "their_title": o["title"],
                    "their_agency": agency, "reader": READER.get(agency, ""), "their_url": o.get("source") or "",
                    "their_money": money, "their_status": status, "their_closes_at": close[:10],
                    "their_applicants": classes(og_class(t) for t in o.get("acceptedApplicantTypes") or [])})
    return out


def compass_rows(path: Path) -> list[dict]:
    out = []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            h = host(r["URL"])
            agency = HOST_AGENCY.get(h) or (h if h.endswith("maryland.gov") else None)
            if agency is None:
                continue                         # a county, city, nonprofit or private source: not a state program
            if agency == "DNR" and urlsplit(r["URL"]).path.lower().startswith("/met/"):
                agency = "MET"
            status = {"true": "open", "false": "closed"}.get(r["is_accepting_applications"], "unknown")
            apps = [LABEL_CLASS.get(a.strip()) for a in r["eligible_organization_types"].split(";")]
            money = "1" if MONEY & {a.strip() for a in r["assistance_type"].split(";")} else "0"
            out.append({"source": "compass", "their_id": r["compass_link"].rsplit("/", 1)[-1],
                        "their_kind": "record", "their_title": r["program_name"], "their_agency": agency,
                        "reader": READER.get(agency, ""), "their_url": r["URL"], "their_money": money,
                        "their_status": status,
                        "their_closes_at": r["application_deadline_date"][:10], "their_applicants": classes(apps)})
    return out


def our_rows(db_path: str) -> list[dict]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute("""
        SELECT p.source_connector, p.source_id, p.name, p.source_url, p.status, p.closes_at, substr(p.last_seen, 1, 10)
               AS last_seen, (SELECT GROUP_CONCAT(DISTINCT a.applicant_type) FROM program_applicant_type a
                              WHERE a.program_id = p.id) AS applicants
        FROM program p WHERE p.jurisdiction LIKE 'MD%' AND p.level = 'state'
        ORDER BY p.source_connector, p.source_id""").fetchall()
    out = []
    for r in rows:
        agency = CONNECTOR_AGENCY[r["source_connector"]]
        if agency == "DNR" and "/met/" in r["source_url"].lower():
            agency = "MET"
        out.append({"our_connector": r["source_connector"], "our_source_id": r["source_id"], "our_name": r["name"],
                    "our_url": r["source_url"], "our_status": r["status"], "our_closes_at": r["closes_at"] or "",
                    "our_last_seen": r["last_seen"], "agency": agency,
                    "classes": {OUR_CLASS.get(a) for a in (r["applicants"] or "").split(",") if a} - {None}})
    return out


def match(theirs: list[dict], ours: list[dict]) -> None:
    by_url: dict[str, list[dict]] = {}
    by_name: dict[tuple, list[dict]] = {}
    for o in ours:
        by_url.setdefault(norm_url(o["our_url"]), []).append(o)
        by_name.setdefault((GROUP.get(o["agency"], o["agency"]), " ".join(tokens(o["our_name"]))), []).append(o)
    for t in theirs:
        hit, method = None, ""
        cands = by_url.get(norm_url(t["their_url"])) if t["their_url"] else None
        if cands:
            hit, method = max(cands, key=lambda o: similarity(o["our_name"], t["their_title"])), "url"
        else:
            cands = by_name.get((GROUP.get(t["their_agency"], t["their_agency"]), " ".join(tokens(t["their_title"]))))
            if cands:
                hit, method = cands[0], "name_agency"
        t["_hit"], t["match_method"] = hit, method


def apply_review(theirs: list[dict], ours: list[dict], review: list[dict], source: str) -> None:
    key = {(o["our_connector"], o["our_source_id"]): o for o in ours}
    by_id = {t["their_id"]: t for t in theirs}
    for r in review:
        if r["source"] != source:
            continue
        t = by_id[r["their_id"]]                 # a review row for a record that is gone is an error: fix the file
        if r["action"] in ("match", "umbrella"):
            method = "manual" if r["action"] == "match" else "umbrella"
            t["_hit"], t["match_method"] = key[(r["our_connector"], r["our_source_id"])], method
        elif r["action"] == "unmatch":
            t["_hit"], t["match_method"] = None, ""
        elif r["action"] != "note":
            raise ValueError(f"unknown review action: {r}")
        t["note"] = "; ".join(n for n in (t.get("note"), r["note"]) if n)


def finish(theirs: list[dict], ours: list[dict], source: str) -> list[dict]:
    # Compass has no class for schools and colleges, so education is left out of both sides of that comparison.
    keep = None if source == "opengrants" else {"government", "nonprofit", "business", "individual"}
    rows, seen = [], set()
    for t in sorted(theirs, key=lambda t: (t["their_agency"], t["their_title"].lower(), t["their_id"])):
        o = t.pop("_hit")
        row = {f: t.get(f, "") for f in FIELDS}
        if keep is not None:
            row["their_applicants"] = classes(set(row["their_applicants"].split(";")) & keep)
        if o is not None:
            if t["match_method"] != "umbrella":      # one program on a page read as a whole: not the same program
                seen.add((o["our_connector"], o["our_source_id"]))
            row.update({f: o[f] for f in FIELDS if f.startswith("our_") and f != "our_applicants"})
            row["our_applicants"] = classes(o["classes"] if keep is None else o["classes"] & keep)
        rows.append(row)
    for o in ours:
        if (o["our_connector"], o["our_source_id"]) in seen:
            continue
        row = {f: "" for f in FIELDS}
        row.update({f: o[f] for f in FIELDS if f.startswith("our_") and f != "our_applicants"})
        row.update({"source": source, "their_agency": o["agency"], "reader": READER[o["agency"]],
                    "our_applicants": classes(o["classes"] if keep is None else o["classes"] & keep)})
        rows.append(row)
    return rows


def write(path: Path, rows: list[dict], fields: list[str]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(db_path: str, og_json: str, compass_csv: str, out_dir: str, date: str) -> None:
    out = Path(out_dir)
    review_path = out / f"maryland_review_{date}.csv"
    review = []
    if review_path.exists():
        with open(review_path, newline="", encoding="utf-8") as f:
            review = list(csv.DictReader(f))
    for source, theirs in (("opengrants", og_rows(Path(og_json))), ("compass", compass_rows(Path(compass_csv)))):
        ours = our_rows(db_path)
        match(theirs, ours)
        apply_review(theirs, ours, review, source)
        rows = finish(theirs, ours, source)
        write(out / f"maryland_{source}_{date}.csv", rows, FIELDS)
        matched = sum(1 for r in rows if r["their_id"] and r["our_source_id"])
        print(f"{source}: {sum(1 for r in rows if r['their_id'])} of theirs, {matched} matched, "
              f"{sum(1 for r in rows if not r['their_id'])} registry only")


if __name__ == "__main__":
    main(*sys.argv[1:6])
