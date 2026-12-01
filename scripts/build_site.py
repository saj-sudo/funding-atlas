"""Build the navigator site: one page per state plus an index, from the navigator views (migrations 0005 and 0006).

  uv run python cli.py export                     # writes site/ from atlas.db
  uv run python scripts/build_site.py --out site

Each state page is one self-contained HTML file: the state's data as JSON in a <script type="application/json">
block, the stylesheet and script from web/ inlined, no external requests, so it works at a URL, as an email
attachment, and offline. Python here only queries SQL and shapes JSON; the page logic lives in web/app.js.

Nothing here reads a source or invents a value: a NULL in the database is null in the JSON and blank on the page.
The only derived fields are display rules about the registry's own metadata (is_new, is_updated, days_to_close),
and the rules are stated in the page footer.

Beside every page sits its change log as a feed: `feed.xml` (Atom) and `changes.json`, the same rows the page's
Changes tab shows (the newest FEED_N federal plus the newest FEED_N of that state), and at the site root the newest
FEED_N across every source. An entry's id is a tag URI over the change-log row id, so it never changes; its summary
is the same wording web/app.js renders (FIELD_LABEL is kept in both places and a test holds them equal).

Each state also gets `summary.json`: the counts another site needs to say "N programs are open to towns in
this state" and link here, without parsing the page (docs/summary_json.md). It is counts and the next few
deadlines over the same rows the page lists, nothing new.
"""

from __future__ import annotations

import hashlib
import html
import json
import re
import shutil
import sqlite3
import sys
import xml.etree.ElementTree as ET
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import quote

import typer

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import db  # noqa: E402
from pipeline import commongrants  # noqa: E402

WEB = Path(__file__).resolve().parents[1] / "web"
DEFAULT_OUT = Path("site")
SITE_URL = "https://saj-sudo.github.io/funding-atlas/"
REPO_URL = "https://github.com/saj-sudo/funding-atlas"
# The day scripts/a11y/audit.js last ran clean bar the stated exception (2026-11-29; rerun 2026-12-01 with a coded
# program page added, 218 checks); the accessibility page prints it. Change it only after running the audit again on a build.
A11Y_TESTED = "2026-12-01"
# What applying takes (2026-12-01): the burden index's codes are shown on the 44 coded programs with a label saying no
# person has checked them. Set this to the date Saj's spot-check is recorded (docs/burden/spotcheck_2026-12.md) and
# the label says so instead.
BURDEN_CHECKED: str | None = None
BURDEN_METHOD_URL = REPO_URL + "/blob/main/docs/burden/method.md"
SHARE_IMAGE = SITE_URL + "share.png"   # web/share.png, 1200 by 630, from docs/design/share_image.html (13.23)
SHARE_ALT = "Funding Atlas: open public funding for local governments, by state."
# The mark (2026-11-28, Saj's pick C1 of mark C): one tile filled from the bottom, solid below and hatched above, the
# atlas tile itself: solid is what a source states, hatched what it leaves blank. Drawn once here: the top bar of every
# template gets it through {{MARK}} in currentColor, and the browser-tab icon is the same drawing in ink, light on a dark
# tab bar. URL-encoded SVG, never base64, so the pages stay readable.
_MARK_BODY = (
    "<clipPath id='fa-mark-top'><rect x='2' y='2' width='28' height='12'/></clipPath>"
    "<g clip-path='url(#fa-mark-top)' stroke='currentColor' stroke-width='2.6'>"
    + "".join(f"<line x1='{2 + k}' y1='14' x2='{14 + k}' y2='2'/>" for k in range(-12, 28, 9))
    + "</g><rect x='2' y='14' width='28' height='16' fill='currentColor'/>"
    "<rect x='2' y='2' width='28' height='28' fill='none' stroke='currentColor' stroke-width='2'/>"
)
MARK_SVG = f'<svg class="mark" viewBox="0 0 32 32" aria-hidden="true" focusable="false">{_MARK_BODY}</svg>'.replace("'", '"')
ICON = "data:image/svg+xml," + quote(
    "<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'>"
    "<style>svg{color:#14213d}@media (prefers-color-scheme:dark){svg{color:#e6eaf4}}</style>"
    + _MARK_BODY + "</svg>", safe=" /:=.'")

NEW_DAYS = 7           # first seen (after the source's first full read) within this many days -> "new"
UPDATED_DAYS = 7       # source changed within this many days -> "updated"
CLOSING_DAYS = 30      # closes within this many days -> "closing soon"
FEED_N = 200           # change-feed rows per state page: the newest N federal plus the newest N of that state
INDEX_FEED_N = 20      # change-feed rows on the index
SUMMARY_SOON_N = 5     # nearest stated deadlines listed in each state's summary.json
BETWEEN_MONTHS = 15    # mirrors v_navigator_between (migration 0006): last deadline within this many months
ATOM_NS = "http://www.w3.org/2005/Atom"
FEED_ID_PREFIX = "tag:saj-sudo.github.io,2026:funding-atlas/change/"   # a permanent id per change-log row
FEED_TITLE = "Funding Atlas: changes"
PLACEHOLDER_YEARS = 5  # a close date this far out is a portal's way of saying "no deadline" (pa.gov uses 2035-12-31 and 2999-07-01)

CONNECTOR_LABEL = {
    "grants_gov": "Grants.gov",
    "sam_assistance_listings": "SAM.gov Assistance Listings",
    "md_dhcd": "Maryland DHCD",
    "md_commerce": "Maryland Commerce",
    "md_mht": "Maryland Historical Trust",
    "md_mea": "Maryland Energy Administration",
    "md_dnr": "Maryland DNR",
    "md_mdem": "Maryland Department of Emergency Management",
    "md_mdot": "Maryland Department of Transportation",
    "md_mde": "Maryland Department of the Environment (MWIFA)",
    "pa_grants": "Pennsylvania grants portal (pa.gov)",
    "wv_grants": "West Virginia grants portal (grants.wv.gov)",
    "ca_grants": "California Grants Portal (grants.ca.gov)",
    "il_csfa": "Illinois Catalog of State Financial Assistance (GATA)",
    "webgrants": "WebGrants storefronts (Iowa, Montana, North Dakota, New Hampshire)",
    "tx_egrants": "Texas Office of the Governor eGrants",
    "nj_dca_sage": "New Jersey DCA SAGE (public RFP list)",
    "ny_sfs": "New York SFS Grant Opportunity Portal",
    "nm_dfa": "New Mexico DFA Grant Search Dashboard (agency rows)",
    "va_dcjs": "Virginia Department of Criminal Justice Services",
    "va_dhcd": "Virginia Department of Housing and Community Development",
    "va_dcr": "Virginia Department of Conservation and Recreation",
    "va_vdot": "Virginia Department of Transportation (Local Assistance)",
    "de_dnrec": "Delaware DNREC Environmental Finance",
    "de_dema": "Delaware Emergency Management Agency",
    "de_deldot": "Delaware DelDOT (TAP and Safe Routes to School)",
    "de_dsha": "Delaware State Housing Authority (Housing Delaware)",
    "ma_onestop": "Community One Stop for Growth (EOED, EOHLC, MassDevelopment)",
    "or_biz": "Business Oregon",
    "nc_grants": "nc.gov Grant Opportunities (directory)",
    "wa_fund_directory": "Washington Fund Directory (State Treasurer, directory)",
    "ky_dlg": "Kentucky DLG Portal (Office of State Grants)",
    "vt_accd": "Vermont ACCD (Housing and Community Development)",
    "vt_vtrans": "Vermont Agency of Transportation (Municipal Assistance)",
    "vt_fpr": "Vermont Forests, Parks and Recreation",
    "vt_vem": "Vermont Emergency Management",
    "ct_doh": "Connecticut Department of Housing",
    "ct_dot": "Connecticut Department of Transportation",
    "ct_deep": "Connecticut DEEP (Open Space)",
    "ct_demhs": "Connecticut DEMHS (Emergency Management)",
    "nd_commerce": "North Dakota Commerce (Community Development and Rural Prosperity)",
    "nd_dot": "North Dakota Department of Transportation",
    "nd_des": "North Dakota Department of Emergency Services",
    "nd_parks": "North Dakota Parks and Recreation",
    "ky_dlgfed": "Kentucky Department for Local Government (federal grants)",
    "ky_tc": "Kentucky Transportation Cabinet (Office of Local Programs)",
    "ky_eec": "Kentucky Energy and Environment Cabinet",
    "ky_kia": "Kentucky Infrastructure Authority",
    "mo_ded": "Missouri DED (Community Development Block Grants)",
    "mo_dnr": "Missouri Department of Natural Resources",
    "mo_modot": "Missouri Department of Transportation (Local Public Agency programs)",
    "mo_sema": "Missouri State Emergency Management Agency",
    "mo_parks": "Missouri State Parks (grants)",
    "ne_ded": "Nebraska Department of Economic Development",
    "ne_dwee": "Nebraska Department of Water, Energy, and Environment",
    "ne_dot": "Nebraska Department of Transportation",
    "ar_anrd": "Arkansas Department of Agriculture (Natural Resources Division)",
    "ar_adem": "Arkansas Division of Emergency Management",
    "ar_ooo": "Arkansas Office of Outdoor Recreation",
    "ar_aedc": "Arkansas Economic Development Commission",
    "sd_goed": "South Dakota Governor's Office of Economic Development",
    "sd_dot": "South Dakota Department of Transportation",
    "sd_danr": "South Dakota Department of Agriculture and Natural Resources (Environmental Funding)",
    "az_parks": "Arizona State Parks and Trails",
    "tn_ecd": "Tennessee Department of Economic and Community Development",
    "tn_tdot": "Tennessee Department of Transportation",
    "al_adem": "Alabama Department of Environmental Management",
    "al_dot": "Alabama Department of Transportation",
    "ms_mda": "Mississippi Development Authority",
    "in_ocra": "Indiana Office of Community and Rural Affairs",
    "in_indot": "Indiana Department of Transportation",
    "ga_dca": "Georgia Department of Community Affairs",
    "sc_commerce": "South Carolina Department of Commerce",
    "sc_ria": "South Carolina Rural Infrastructure Authority",
    "wi_doa": "Wisconsin Department of Administration (Energy, Housing and Community Resources)",
    "fl_dos": "Florida Department of State",
    "fl_dep": "Florida Department of Environmental Protection",
    "ok_commerce": "Oklahoma Department of Commerce",
    "ks_commerce": "Kansas Department of Commerce",
    "la_ocd": "Louisiana Office of Community Development",
}
# What each connector reads, for the index map (13.13): a state portal with structured rows, a directory with no
# status, or agency pages. A connector missing here counts as agency pages.
CONNECTOR_KIND = {
    "pa_grants": "portal", "wv_grants": "portal", "ca_grants": "portal", "il_csfa": "portal", "webgrants": "portal",
    "tx_egrants": "portal", "nj_dca_sage": "portal", "ny_sfs": "portal", "ky_dlg": "portal", "nm_dfa": "portal",
    "nc_grants": "directory", "wa_fund_directory": "directory",
}
# States with no state source read, and why, in one plain sentence each. From docs/surveys/state_portals.md and
# the roadmap's decisions (12.0, 12.5); a state that gains a connector drops out of this table by itself.
STATE_NOTE: dict[str, tuple[str, str]] = {
    "AK": ("blocked", "Alaska's community grants pages refuse automated readers (a bot wall answers every request)."),
    "CO": ("blocked", "Colorado's local funding guide refuses automated readers."),
    "ID": ("blocked", "Idaho Commerce's grants pages sit behind a bot challenge."),
    "ME": ("blocked", "Maine's community funding finder refuses automated readers."),
    "MI": ("blocked", "Michigan's grants pages refuse automated readers."),
    "RI": ("blocked", "Rhode Island's funding opportunities page sits behind a bot challenge."),
    "UT": ("stopped", "Utah's grants list loads only in a browser script; reading it would need a headless browser, which this registry does not use."),
    "WY": ("stopped", "Wyoming's grants list loads only in a browser script; reading it would need a headless browser, which this registry does not use."),
    "MN": ("blocked", "Minnesota's grants pages list agencies, not grants, and its economic development pages answer automated readers with a bot challenge."),
    "NV": ("none", "Nevada posts grant notices in its purchasing system, which listed none for local governments when last read."),
    "HI": ("none", "Hawaii's economic development department lists no grant a county applies for; federal block grants go to its four counties directly."),
    "OH": ("none", "Ohio's Department of Development site answered \"not found\" on every page when surveyed in November 2026."),
    "DC": ("none", "The District is out of scope for now: it has no towns or counties under it."),
}


def coverage_kind(code: str, connectors: dict[str, list[str]]) -> tuple[str, str | None]:
    """How a state is read, for the index map: portal, agencies, portal_agencies, directory, or a STATE_NOTE kind,
    else 'federal' (nothing built yet). Derived from the connectors that hold records for the state."""
    kinds = {CONNECTOR_KIND.get(c, "agencies") for c in connectors.get(code, [])}
    if "portal" in kinds and "agencies" in kinds:
        return "portal_agencies", None
    if "portal" in kinds:
        return "portal", None
    if "agencies" in kinds:
        return "agencies", None
    if "directory" in kinds:
        return "directory", None
    if code in STATE_NOTE:
        return STATE_NOTE[code]
    return "federal", None


# "One federal program, three states" on About (2026-11-27, Saj kept the cards from the entry-piece mockup): the same
# part of the Community Development Block Grant, public facilities, as a state portal, an agency page with words and
# an agency page that says nothing state it. Read from the stored record each build; a slug no longer stored drops
# its card, and About hides the section with fewer than two.
CARD_SLUGS = (
    "cdbg-public-facilities-2026-round-2-webgrants-nh-42431",
    "cdbg-public-works-facilities-ne-ded-cdbg#public-works-facilities",
    "community-development-block-grant-cdbg-public-facilities-program-la-ocd-cdbg",
)


def load_cards(conn: sqlite3.Connection, listed_slugs: set[str]) -> list[dict[str, Any]]:
    """The stored fields of each CARD_SLUGS record, exactly as stored: nothing is filled in."""
    out = []
    for slug in CARD_SLUGS:
        r = conn.execute(
            "SELECT name, slug, jurisdiction, source_connector, administering_agency, status, closes_at, closes_at_text,"
            " rolling, amount_min, amount_max, match_required, source_url FROM program WHERE slug = ?", (slug,),
        ).fetchone()
        if r is None:
            continue
        d = dict(r)
        d["state"] = d.pop("jurisdiction")[:2]
        d["read_as"] = CONNECTOR_KIND.get(d.pop("source_connector"), "agencies")
        d["listed"] = slug in listed_slugs
        out.append(d)
    return out


READER_QUESTIONS = (
    "What is open right now that is not on this page?",
    "Which rows should not be here, and why?",
    "Which columns do you actually use when deciding whether to apply? Which are noise?",
    "Where do you look for this today, and what does that source get right that this one does not?",
)

# (code, name, tile row, tile column): the 50 states and DC on the familiar tile-grid cartogram
# (11 columns, 8 rows). Rendered as a CSS grid on the index; no map asset needed.
STATES: tuple[tuple[str, str, int, int], ...] = (
    ("AK", "Alaska", 0, 0), ("ME", "Maine", 0, 10),
    ("VT", "Vermont", 1, 9), ("NH", "New Hampshire", 1, 10),
    ("WA", "Washington", 2, 0), ("ID", "Idaho", 2, 1), ("MT", "Montana", 2, 2), ("ND", "North Dakota", 2, 3),
    ("MN", "Minnesota", 2, 4), ("IL", "Illinois", 2, 5), ("WI", "Wisconsin", 2, 6), ("MI", "Michigan", 2, 7),
    ("NY", "New York", 2, 8), ("MA", "Massachusetts", 2, 9),
    ("OR", "Oregon", 3, 0), ("NV", "Nevada", 3, 1), ("WY", "Wyoming", 3, 2), ("SD", "South Dakota", 3, 3),
    ("IA", "Iowa", 3, 4), ("IN", "Indiana", 3, 5), ("OH", "Ohio", 3, 6), ("PA", "Pennsylvania", 3, 7),
    ("NJ", "New Jersey", 3, 8), ("CT", "Connecticut", 3, 9), ("RI", "Rhode Island", 3, 10),
    ("CA", "California", 4, 0), ("UT", "Utah", 4, 1), ("CO", "Colorado", 4, 2), ("NE", "Nebraska", 4, 3),
    ("MO", "Missouri", 4, 4), ("KY", "Kentucky", 4, 5), ("WV", "West Virginia", 4, 6), ("VA", "Virginia", 4, 7),
    ("MD", "Maryland", 4, 8), ("DE", "Delaware", 4, 9),
    ("AZ", "Arizona", 5, 1), ("NM", "New Mexico", 5, 2), ("KS", "Kansas", 5, 3), ("AR", "Arkansas", 5, 4),
    ("TN", "Tennessee", 5, 5), ("NC", "North Carolina", 5, 6), ("SC", "South Carolina", 5, 7),
    ("DC", "District of Columbia", 5, 8),
    ("OK", "Oklahoma", 6, 3), ("LA", "Louisiana", 6, 4), ("MS", "Mississippi", 6, 5), ("AL", "Alabama", 6, 6),
    ("GA", "Georgia", 6, 7),
    ("HI", "Hawaii", 7, 0), ("TX", "Texas", 7, 3), ("FL", "Florida", 7, 8),
)
STATE_NAME = {code: name for code, name, _, _ in STATES}


# ---------- data ----------

def runs(conn: sqlite3.Connection) -> dict[str, dict[str, str | None]]:
    """Per connector: first and last successful run (finished_at). The first one drives the 'new' rule."""
    return {
        r["connector"]: {"first_ok": r["first_ok"], "last_ok": r["last_ok"]}
        for r in conn.execute(
            "SELECT connector,"
            " MIN(CASE WHEN status = 'ok' THEN finished_at END) AS first_ok,"
            " MAX(CASE WHEN status = 'ok' THEN finished_at END) AS last_ok"
            " FROM run GROUP BY connector ORDER BY connector"
        )
    }


def load_programs(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    return [dict(r) for r in conn.execute("SELECT * FROM v_navigator_program")]


def load_between(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """State programs a town could apply to that are closed or past their deadline: the page's appendix."""
    return [dict(r) for r in conn.execute("SELECT * FROM v_navigator_between")]


def load_unstated(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """State programs a town could apply to whose source states no status and no date (migration 0008)."""
    return [dict(r) for r in conn.execute("SELECT * FROM v_navigator_unstated")]


def load_gone(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Programs that had a page and are on no list now (migration 0012): each keeps a tombstone page."""
    return [dict(r) for r in conn.execute("SELECT * FROM v_navigator_gone")]


STATUS_WORD = {"open": "open", "forecasted": "announced", "closed": "closed", "exhausted": "out of funds", "unknown": "not confirmed"}


def tombstone_for(row: dict[str, Any], today: date) -> dict[str, Any]:
    """Why a program is on no list, in one sentence from stored data only (2026-11-28, Saj: T1, kept always)."""
    day = lambda iso: edition_label(iso[:10])  # noqa: E731
    if row["last_change"] == "missing":
        why = "missing"
        text = (f"No longer listed since {day(row['left_at'])}. The agency's list stopped showing this program that day"
                + (f", when its status was {STATUS_WORD.get(row['status_before'], row['status_before'])}." if row["status_before"] else "."))
    elif row["last_change"] == "changed" and row["last_status_old"] in ("open", "forecasted") and row["last_status_new"]:
        why = "status"
        text = (f"No longer listed since {day(row['last_change_at'])}, when the agency's page changed its status from "
                f"{STATUS_WORD.get(row['last_status_old'])} to {STATUS_WORD.get(row['last_status_new'], row['last_status_new'])}.")
    elif row["status"] in ("open", "forecasted") and row["closes_at"] and row["closes_at"][:10] < today.isoformat():
        why = "deadline"
        text = f"No longer listed: its stated deadline, {day(row['closes_at'])}, has passed."
    else:
        why = "aged"
        text = (f"This round closed on {day(row['closes_at'])} and is no longer on the site's lists, which keep a closed round "
                "for 15 months after its deadline." if row["closes_at"] else "No longer on the site's lists.")
    return {"why": why, "text": text + " Below is the record as the registry last stored it. If it is listed again, this "
            "page returns to normal.", "status_before": row["status_before"] if why == "missing" else row["last_status_old"] if why == "status" else None}


HISTORY_FIELDS = ("status", "closes_at", "opens_at")


# The burden items shown, in the order a clerk meets them; ta_offered is left out (help is not a requirement).
BURDEN_SHOWN = ("resolution", "plans_reports", "match", "pre_application", "portal_account", "sam_uei",
                "state_vendor", "audit", "letters", "reimbursement", "required_attachments")


def load_burden(conn: sqlite3.Connection, ids: set[int]) -> dict[int, dict[str, Any]]:
    """What applying takes, for the programs the burden index coded (migration 0014, docs/burden/method.md).

    {program_id: {"read_on", "checked", "guide": bool, "items": [[item, code, quote, quote_url, value], ...]}} in
    BURDEN_SHOWN order. Empty when the database has no burden tables (a database older than 0014)."""
    if not ids or not conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'program_burden'").fetchone():
        return {}
    marks = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT p.id, b.read_on, b.guide_url, pb.item, pb.code, pb.quote, pb.quote_url, pb.value "
        f"FROM program_burden pb "
        f"JOIN burden_program b ON b.source_connector = pb.source_connector AND b.source_id = pb.source_id "
        f"JOIN program p ON p.source_connector = pb.source_connector AND p.source_id = pb.source_id "
        f"WHERE p.id IN ({marks})",
        sorted(ids),
    )
    order = {k: i for i, k in enumerate(BURDEN_SHOWN)}
    out: dict[int, dict[str, Any]] = {}
    for pid, read_on, guide_url, item, code, words, quote_url, value in rows:
        if item not in order:
            continue
        entry = out.setdefault(pid, {"read_on": read_on, "checked": BURDEN_CHECKED, "guide": bool(guide_url), "items": []})
        entry["items"].append([item, code, words, quote_url, value])
    for entry in out.values():
        entry["items"].sort(key=lambda it: order[it[0]])
    return out


def load_history(conn: sqlite3.Connection, ids: set[int]) -> dict[int, list[list[Any]]]:
    """Each listed program's own change log, compacted for the detail panel's history strip (13.7).

    Every event is [date, kind, old, new, cause]: kind 'added' or 'missing' (old and new null), a field name for status,
    closes_at and opens_at, or 'edit' for a change that touched only other fields (old = how many). cause is the
    change's label from v_change_cause (source, code, first_read, unknown). Oldest first.
    Nothing is inferred: these are the rows program_change holds, in their own order."""
    out: dict[int, list[list[Any]]] = {}
    if not ids:
        return out
    marks = ",".join("?" * len(ids))
    rows = conn.execute(
        f"SELECT c.program_id, c.changed_at, c.change_type, c.changed_fields, v.cause FROM program_change c "
        f"LEFT JOIN v_change_cause v ON v.change_id = c.id WHERE c.program_id IN ({marks}) ORDER BY c.changed_at, c.id",
        sorted(ids),
    )
    for pid, at, kind, fields, cause in rows:
        day = at[:10]
        events = out.setdefault(pid, [])
        if kind in ("added", "missing"):
            events.append([day, kind, None, None, cause])
            continue
        raw = json.loads(fields) if fields else {}
        hit = [f for f in HISTORY_FIELDS if f in raw]
        for f in hit:
            events.append([day, f, raw[f].get("old"), raw[f].get("new"), cause])
        if not hit and raw:
            events.append([day, "edit", len(raw), None, cause])
    return out


def load_stats(conn: sqlite3.Connection) -> dict[str, Any]:
    """The three chart views of migration 0009, as plain rows."""
    months: dict[str, list[int]] = {}
    for r in conn.execute("SELECT state, month, n FROM v_stats_deadline_month"):
        months.setdefault(r["state"], [0] * 12)[r["month"] - 1] = r["n"]
    stated = [dict(r) for r in conn.execute("SELECT * FROM v_stats_stated ORDER BY n DESC, state")]
    flips = [dict(r) for r in conn.execute("SELECT * FROM v_stats_status_flips")]
    return {"months": months, "stated": stated, "flips": flips}


def load_changes(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """The change feed, each row with its cause (migration 0010: source, code, first_read or unknown)."""
    return [dict(r) for r in conn.execute(
        "SELECT n.*, v.cause FROM v_navigator_change n LEFT JOIN v_change_cause v ON v.change_id = n.change_id"
        " ORDER BY n.changed_at DESC, n.change_id DESC"
    )]


def load_coverage(conn: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    return {r["state"]: dict(r) for r in conn.execute("SELECT * FROM v_navigator_coverage")}


def state_connectors(conn: sqlite3.Connection) -> dict[str, list[str]]:
    """Which connectors feed which jurisdiction ('US' or a state code), from the records themselves."""
    out: dict[str, list[str]] = {}
    for r in conn.execute(
        "SELECT DISTINCT CASE WHEN jurisdiction = 'US' THEN 'US' ELSE substr(jurisdiction, 1, 2) END AS j,"
        " source_connector FROM program ORDER BY 1, 2"
    ):
        out.setdefault(r["j"], []).append(r["source_connector"])
    return out


def excluded_unlikely(conn: sqlite3.Connection, state: str) -> int:
    """Open, municipality-eligible, not past deadline, federal or this state, but tier 'unlikely': the rows a
    state page leaves off. Counted so the exclusion is visible in the footer, not silent."""
    return conn.execute(
        "SELECT COUNT(*) FROM program p JOIN v_municipal_relevance r ON r.program_id = p.id"
        " WHERE p.status IN ('open', 'forecasted')"
        "   AND (p.closes_at IS NULL OR p.closes_at >= date('now'))"
        "   AND (p.jurisdiction = 'US' OR substr(p.jurisdiction, 1, 2) = ?)"
        "   AND r.municipal_tier = 'unlikely'"
        "   AND EXISTS (SELECT 1 FROM program_applicant_type a"
        "               WHERE a.program_id = p.id AND a.applicant_type = 'municipality')",
        (state,),
    ).fetchone()[0]


# ---------- shaping ----------

def split_list(value: str | None, sep: str = ", ") -> list[str]:
    return [v for v in (value or "").split(sep) if v]


def split_listings(value: str | None) -> list[dict[str, str]]:
    out = []
    for line in (value or "").split("\n"):
        if " · " in line:
            aln, name = line.split(" · ", 1)
            out.append({"aln": aln, "name": name})
    return out


def flag(value: int | None) -> bool | None:
    return None if value is None else bool(value)


def days_to(iso: str | None, today: date) -> int | None:
    return None if not iso else (date.fromisoformat(iso[:10]) - today).days


def is_placeholder(iso: str | None, today: date) -> bool:
    """True when a close date lies more than PLACEHOLDER_YEARS past today (see the constant)."""
    if not iso:
        return False
    try:
        return date.fromisoformat(iso[:10]) > today.replace(year=today.year + PLACEHOLDER_YEARS)
    except ValueError:
        return False

def shape_program(row: dict[str, Any], run_info: dict[str, dict[str, str | None]], today: date) -> dict[str, Any]:
    first_ok = (run_info.get(row["source_connector"]) or {}).get("first_ok")
    # 'new' means new to the registry after the source's first full read: on the first run everything is
    # 'added', and a page claiming 133 new programs on day one would be true and useless.
    is_new = (
        row["days_since_first_seen"] is not None
        and row["days_since_first_seen"] <= NEW_DAYS
        and bool(first_ok)
        and row["first_seen"] > first_ok
    )
    is_updated = (
        not is_new
        and row["days_since_changed"] is not None
        and row["days_since_changed"] <= UPDATED_DAYS
        and row["last_changed"] != row["first_seen"]
    )
    return {
        "id": row["id"],
        "slug": row["slug"],
        "name": row["name"],
        "number": row["external_number"],
        "level": row["level"],
        "state": row["state"],
        "agency": row["administering_agency"],
        "agency_code": row["agency_code"],
        "connector": row["source_connector"],
        "funding_type": row["funding_type"],
        "funding_source": row["funding_source"],
        "status": row["status"],
        "opens_at": row["opens_at"],
        "closes_at": row["closes_at"],
        "closes_text": row["closes_at_text"],
        "rolling": flag(row["rolling"]),
        "amount_min": row["amount_min"],
        "amount_max": row["amount_max"],
        "match_required": flag(row["match_required"]),
        "match_pct": row["match_pct"],
        "summary": row["summary"],
        "eligibility": row["eligibility_text"],
        "applicant_types": split_list(row["applicant_types"]),
        "categories": split_list(row["categories"]),
        "alns": split_list(row["alns"]),
        "listings": split_listings(row["listings"]),
        "first_seen": row["first_seen"],
        "last_changed": row["last_changed"],
        "source_url": row["source_url"],
        "tier": row["municipal_tier"],
        "is_new": is_new,
        "is_updated": is_updated,
        "days_to_close": days_to(row["closes_at"], today),
        # A stated date more than PLACEHOLDER_YEARS out is kept as the source states it but shown as "no deadline
        # stated": pa.gov writes 2035-12-31 and 2999-07-01 on recurring programs and loans.
        "deadline_placeholder": is_placeholder(row["closes_at"], today),
        # v_navigator_between and v_navigator_unstated only: days since the last stated deadline, and the last time the change log saw
        # the record flip to open or forecasted (null until observed; never computed from a calendar).
        "days_since_deadline": row.get("days_since_deadline"),
        "last_reopened": row.get("last_reopened"),
    }


def shape_change(row: dict[str, Any], listed_ids: set[int]) -> dict[str, Any]:
    raw = json.loads(row["changed_fields"]) if row["changed_fields"] else {}
    fields = [{"field": k, "old": v.get("old"), "new": v.get("new")} for k, v in raw.items()]
    return {
        "id": row["change_id"],
        "at": row["changed_at"],
        "type": row["change_type"],
        "program_id": row["program_id"],
        "slug": row["slug"],
        "name": row["name"],
        "level": row["level"],
        "state": row["state"],
        "agency": row["administering_agency"],
        "connector": row["source_connector"],
        "status": row["status"],
        "closes_at": row["closes_at"],
        "source_url": row["source_url"],
        "tier": row["municipal_tier"],
        "fields": fields,
        "status_flip": "status" in raw,
        "cause": row.get("cause"),
        "listed": row["program_id"] in listed_ids,
    }


# ---------- the change feed (Atom + JSON), the same wording as web/app.js ----------

FIELD_LABEL = {
    "status": "status", "closes_at": "closes", "opens_at": "opens", "closes_at_text": "deadline wording",
    "amount_max": "max award", "amount_min": "min award", "match_required": "match required", "match_pct": "match %",
    "name": "name", "summary": "summary", "eligibility_text": "eligibility text", "funding_type": "funding type",
    "administering_agency": "agency", "applicant_types": "applicant tags", "categories": "categories",
    "alns": "listings cited", "rolling": "rolling", "source_url": "source URL", "external_number": "number",
}
LEAD_FIELDS = ("status", "closes_at", "amount_max", "opens_at")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def fmt_val(field: str, v: Any) -> str:
    if v is None or v == "":
        return "(blank)"
    if field in ("amount_max", "amount_min"):
        try:
            return f"${float(v):,.0f}"
        except (TypeError, ValueError):
            return str(v)
    if field in ("match_required", "rolling"):
        return "yes" if v else "no"
    if isinstance(v, list):
        return f"{len(v)} values"
    if isinstance(v, dict):
        return "changed"
    text = str(v)
    return text if len(text) <= 40 else text[:39] + "…"


def describe_change(c: dict[str, Any]) -> str:
    """One line of plain text per change: the port of describe() in web/app.js."""
    lead: list[str] = []
    rest: list[str] = []
    for f in c["fields"]:
        if f["field"] in LEAD_FIELDS:
            lead.append(f"{FIELD_LABEL[f['field']]} {fmt_val(f['field'], f['old'])} → {fmt_val(f['field'], f['new'])}")
        else:
            rest.append(FIELD_LABEL.get(f["field"], f["field"].replace("_", " ")))
    out = " · ".join(lead)
    if c["type"] == "added":
        out = "added to the registry" + (" · " + out if out else "")
    if c["type"] == "missing":
        out = "no longer listed by the source" + (" · " + out if out else "")
    if rest:
        out += (" · " if out else "") + ("also " if lead or c["type"] != "changed" else "") + ", ".join(rest)
    return out or "changed"


def feed_link(c: dict[str, Any], state: str | None) -> str:
    """The program's own page while it is listed, else the source's page."""
    if c.get("listed") and c.get("slug"):
        return program_url(c["slug"])
    return c.get("source_url") or SITE_URL


def _who(c: dict[str, Any]) -> str:
    where = "federal" if c.get("level") == "federal" else (STATE_NAME.get(c.get("state") or "", c.get("state")) or c.get("level") or "")
    return f"{c.get('agency') or CONNECTOR_LABEL.get(c.get('connector'), c.get('connector'))} · {where}"


def _text(value: Any) -> str:
    return _CONTROL_RE.sub("", str(value if value is not None else ""))


def render_atom(entries: list[dict[str, Any]], *, state: str | None, self_url: str, alternate_url: str, updated: str,
                title: str | None = None) -> str:
    """An Atom feed of the change entries. Built with the standard library; the library escapes the text."""
    feed = ET.Element("feed", xmlns=ATOM_NS)
    where = f"{STATE_NAME[state]} and federal" if state else "every source"
    ET.SubElement(feed, "title").text = _text(title or f"{FEED_TITLE} ({where})")
    ET.SubElement(feed, "subtitle").text = "Programs a local government could apply to: added, changed or no longer listed, as read from each source."
    ET.SubElement(feed, "id").text = self_url
    ET.SubElement(feed, "updated").text = updated
    ET.SubElement(feed, "link", rel="self", href=self_url, type="application/atom+xml")
    ET.SubElement(feed, "link", rel="alternate", href=alternate_url, type="text/html")
    ET.SubElement(ET.SubElement(feed, "author"), "name").text = "Funding Atlas"
    for c in entries:
        e = ET.SubElement(feed, "entry")
        ET.SubElement(e, "id").text = f"{FEED_ID_PREFIX}{c['id']}"
        ET.SubElement(e, "title").text = _text(f"{c['type']}: {c['name']}")
        ET.SubElement(e, "updated").text = c["at"]
        ET.SubElement(e, "link", rel="alternate", href=feed_link(c, state), type="text/html")
        ET.SubElement(e, "category", term=c.get("state") or "federal")
        ET.SubElement(ET.SubElement(e, "author"), "name").text = _text(c.get("agency") or CONNECTOR_LABEL.get(c.get("connector"), c.get("connector")))
        note = " · after a change to how this source is read" if c.get("cause") == "code" else ""
        ET.SubElement(e, "summary", type="text").text = _text(f"{describe_change(c)} · {_who(c)}{note}")
    return '<?xml version="1.0" encoding="utf-8"?>\n' + ET.tostring(feed, encoding="unicode")


def changes_json(entries: list[dict[str, Any]], *, state: str | None, generated_at: str, base: str) -> str:
    """The same entries as JSON: {generated_at, site_url, state, feed, changes}."""
    return json.dumps({
        "generated_at": generated_at,
        "site_url": SITE_URL,
        "state": state,
        "feed": {"atom": base + "feed.xml", "json": base + "changes.json"},
        "changes": [{**c, "link": feed_link(c, state), "summary": describe_change(c)} for c in entries],
    }, ensure_ascii=False, separators=(",", ":"))


def summary_json(data: dict[str, Any]) -> str:
    """One state's page as a small machine-readable summary (docs/summary_json.md).

    Built from the state payload the page itself embeds, so the two cannot disagree. Counts and deadlines are
    over the state's own rows; federal rows are one number, because they are the same on every state page.
    A deadline is listed only when the source states a real one: no placeholder dates, nothing already past.
    """
    code = data["state"]["code"]
    page = f"{SITE_URL}{code.lower()}/"
    rows = data["programs"]
    own = [p for p in rows if p["state"] is not None]
    by_category: dict[str, int] = {}
    for p in own:
        for c in p["categories"]:
            by_category[c] = by_category.get(c, 0) + 1
    dated = [
        p for p in own
        if p["days_to_close"] is not None and p["days_to_close"] >= 0 and not p["deadline_placeholder"]
    ]
    dated.sort(key=lambda p: (p["days_to_close"], p["name"]))
    return json.dumps({
        "generated_at": data["generated_at"],
        "state": data["state"],
        "page": page,
        # What "open" means here, so a reader of the file does not have to guess: the page's own rule.
        "audience": "local governments",
        "license": {"records": "ODbL-1.0", "attribution": "Funding Atlas", "source": REPO_URL},
        "open": {"state": len(own), "federal": len(rows) - len(own)},
        "by_category": [
            {"category": c, "open": n}
            for c, n in sorted(by_category.items(), key=lambda kv: (-kv[1], kv[0]))
        ],
        "closing_soon": [
            {
                "name": p["name"],
                "agency": p["agency"],
                "closes_at": p["closes_at"],
                "days_to_close": p["days_to_close"],
                "link": f"{page}#p={quote(p['slug'] or '')}",
            }
            for p in dated[:SUMMARY_SOON_N]
        ],
    }, ensure_ascii=False, indent=1)


def _ics_text(value: str) -> str:
    """Escape a TEXT value (RFC 5545 3.3.11): backslash, semicolon, comma, and newlines as a literal \\n."""
    value = _CONTROL_RE.sub("", value or "")
    return value.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n")


def _ics_fold(line: str) -> str:
    """Fold a content line at 75 octets (RFC 5545 3.1): continuation lines start with one space. Splits on
    characters, never inside a multi-byte one."""
    out, cur, size = [], "", 0
    for ch in line:
        n = len(ch.encode("utf-8"))
        if size + n > 75:
            out.append(cur)
            cur, size = " ", 1
        cur += ch
        size += n
    out.append(cur)
    return "\r\n".join(out)


def render_ics(data: dict[str, Any]) -> str:
    """A state's stated deadlines as a calendar a clerk can subscribe to (<state>/deadlines.ics, 2026-11-29).

    The same rows and the same rule as summary.json's closing_soon, without the cap of five: the state's own
    rows on the page whose source states a date that is not past and not a placeholder. A rolling program, a
    deadline given only in words and a federal notice are never events: nothing is put on a calendar that the
    source did not date. The UID is the program's slug, so a deadline that moves updates its event in place."""
    state, generated = data["state"], data["generated_at"]
    stamp = re.sub(r"[-:]", "", generated)                    # 2026-11-29T06:00:00Z -> 20261129T060000Z
    rows = [p for p in data["programs"]
            if p["state"] is not None and p["closes_at"] and not p["deadline_placeholder"]
            and p["days_to_close"] is not None and p["days_to_close"] >= 0]
    rows.sort(key=lambda p: (p["closes_at"], p["name"]))
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Funding Atlas//Deadlines//EN", "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_ics_text('Funding Atlas: ' + state['name'] + ' deadlines')}",
        f"X-WR-CALDESC:{_ics_text('Application deadlines that ' + state['name'] + ' agencies state for programs a local government can apply to. Read from each source daily; a date can move.')}",
        "REFRESH-INTERVAL;VALUE=DURATION:P1D", "X-PUBLISHED-TTL:P1D",
    ]
    for p in rows:
        day = date.fromisoformat(p["closes_at"][:10])
        page = program_url(p["slug"])
        detail = [p["closes_text"] or "", f"Status: {STATUS_WORD.get(p['status'], p['status'])}.",
                  f"Record and change history: {page}", f"Agency page: {p['source_url']}"]
        lines += [
            "BEGIN:VEVENT",
            f"UID:{_slug_part(p['slug'])}@funding-atlas",
            f"DTSTAMP:{stamp}",
            f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
            f"DTEND;VALUE=DATE:{date.fromordinal(day.toordinal() + 1):%Y%m%d}",     # all-day: the end is exclusive
            f"SUMMARY:{_ics_text('Deadline: ' + p['name'] + (' (' + p['agency'] + ')' if p['agency'] else ''))}",
            f"DESCRIPTION:{_ics_text(chr(10).join(d for d in detail if d))}",
            f"URL:{page}",
            "TRANSP:TRANSPARENT",
            "END:VEVENT",
        ]
    lines.append("END:VCALENDAR")
    return "\r\n".join(_ics_fold(line) for line in lines) + "\r\n"


def _briefing_deadline(r: dict[str, Any]) -> str:
    if r["closes_at"]:
        return f"{r['closes_at'][:10]} ({r['days_to_close']} days)"
    if r["rolling"]:
        return "rolling"
    return (r["closes_at_text"] or "not stated").replace("|", "/").replace("\n", " ")


def _briefing_award(r: dict[str, Any]) -> str:
    lo, hi = r["amount_min"], r["amount_max"]
    if lo is not None and hi is not None:
        return f"${lo:,} to ${hi:,}"
    if hi is not None:
        return f"up to ${hi:,}"
    return f"from ${lo:,}" if lo is not None else "not stated"


def _briefing_match(r: dict[str, Any]) -> str:
    if r["match_required"] is None:
        return "not stated"
    if not r["match_required"]:
        return "none"
    return f"{r['match_pct']:g}%" if r["match_pct"] is not None else "required"


def render_briefing(conn: sqlite3.Connection, state: str, applicant: str, *, federal: bool = False) -> str:
    """The table of a funding memo for one kind of applicant in one state (cli.py briefing, migration 0013).

    Every cell is a stored value or the words "not stated": the memo's judgement (which of these fit this town's
    plans) is the writer's to add. A municipality gets the page's rule (tier likely or possible); any other
    applicant gets every record tagged for it, because no relevance tier exists for it yet."""
    rows = [dict(r) for r in conn.execute("SELECT * FROM v_briefing WHERE applicant_type = ?", (applicant,))]
    if applicant == "municipality":
        rows = [r for r in rows if r["municipal_tier"] in ("likely", "possible")]
    own = [r for r in rows if r["state"] == state]
    fed = [r for r in rows if r["state"] is None]
    last = conn.execute(
        "SELECT MAX(last_seen) FROM program WHERE substr(jurisdiction, 1, 2) = ? AND jurisdiction != 'US'", (state,)
    ).fetchone()[0]
    who = applicant.replace("_", " ")
    name = STATE_NAME.get(state, state)

    def table(items: list[dict[str, Any]]) -> list[str]:
        out = ["| Program | Agency | Status | Deadline | Award | Match | Type | Source |", "|---|---|---|---|---|---|---|---|"]
        for r in items:
            out.append("| " + " | ".join([
                r["name"].replace("|", "/"), (r["administering_agency"] or "not stated").replace("|", "/"),
                STATUS_WORD.get(r["status"], r["status"]), _briefing_deadline(r), _briefing_award(r), _briefing_match(r),
                (r["funding_type"] or "not stated").replace("_", " ") + (", federal pass-through" if r["funding_source"] == "pass_through" else ""),
                r["source_url"],
            ]) + " |")
        return out

    lines = [f"# Funding open to a {who} in {name}", ""]
    if last is None:
        lines += [f"The registry reads no {name} state source, so there are no state programs to list.", ""]
    else:
        lines += [f"{len(own)} state programs are open or announced with a deadline that has not passed. "
                  f"{name} sources last read {last[:10]}. Status, dates and amounts are what each source states; "
                  "\"not stated\" means the source does not say.", ""]
        if applicant != "municipality":
            lines += [f"These are the records tagged for a {who}. Unlike the municipal pages, they are not graded for "
                      "relevance, so a broad program that lists many applicant types is included.", ""]
        if own:
            lines += table(own) + [""]
    if federal:
        lines += [f"## Federal notices ({len(fed)})", ""] + (table(fed) + [""] if fed else [])
    else:
        lines += [f"{len(fed)} federal notices are also open to a {who} (add `--federal` to list them).", ""]
    lines += [f"Source: Funding Atlas, {SITE_URL}{state.lower()}/ (records under ODbL). Check each agency page before relying on a date."]
    return "\n".join(lines)


def sources_for(codes: list[str], run_info: dict[str, dict[str, str | None]]) -> list[dict[str, Any]]:
    return [
        {"connector": c, "label": CONNECTOR_LABEL.get(c, c), "last_ok": (run_info.get(c) or {}).get("last_ok")}
        for c in codes
    ]


def state_payload(
    code: str,
    *,
    programs: list[dict[str, Any]],
    between: list[dict[str, Any]],
    unstated: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    coverage: dict[str, dict[str, Any]],
    connectors: dict[str, list[str]],
    run_info: dict[str, dict[str, str | None]],
    excluded: int,
    generated_at: str,
    stats: dict[str, Any] | None = None,
) -> dict[str, Any]:
    rows = [p for p in programs if p["state"] is None or p["state"] == code]
    between_rows = [p for p in between if p["state"] == code]          # state rows only, by construction
    unstated_rows = [p for p in unstated if p["state"] == code]        # state rows only, by construction
    listed = {p["id"] for p in rows} | {p["id"] for p in between_rows} | {p["id"] for p in unstated_rows}
    # Newest N federal plus newest N state rows, merged: a day of 1,000 federal changes must not push the
    # state's own log off its page.
    fed = [c for c in changes if c["state"] is None][:FEED_N]
    own = [c for c in changes if c["state"] == code][:FEED_N]
    merged = sorted(fed + own, key=lambda c: (c["changed_at"], c["change_id"]), reverse=True)
    feed = [shape_change(c, listed) for c in merged]
    cov = coverage.get(code)
    federal_open = sum(1 for p in rows if p["state"] is None)
    return {
        "generated_at": generated_at,
        "site_url": SITE_URL,
        "repo_url": REPO_URL,
        "state": {"code": code, "name": STATE_NAME[code]},
        "states": [{"code": c, "name": n} for c, n, _, _ in STATES],
        "rules": {"new_days": NEW_DAYS, "updated_days": UPDATED_DAYS, "closing_days": CLOSING_DAYS, "feed_n": FEED_N,
                  "between_months": BETWEEN_MONTHS},
        "coverage": {
            "federal": {
                "open": federal_open,
                "sources": sources_for(connectors.get("US", []), run_info),
            },
            "state": None if cov is None else {
                "agencies": cov["n_agencies"],
                "programs": cov["n_programs"],
                "open": cov["n_open_municipal"],
                "between": cov["n_between_rounds"],
                "unstated": cov["n_unstated"],
                "last_ok": cov["last_ok"],
                "sources": sources_for(connectors.get(code, []), run_info),
            },
        },
        "excluded_unlikely": excluded,
        "questions": list(READER_QUESTIONS),
        "programs": rows,
        "between": between_rows,
        "unstated": unstated_rows,
        "season": (stats or {}).get("months", {}).get(code),
        "changes": feed,
    }


def closing_week(programs: list[dict[str, Any]], n: int = 5) -> dict[str, Any]:
    """The index's "Closing this week" (2026-11-26): every listed program with a stated deadline in the next 7 days,
    counted, and the `n` soonest by name. A placeholder date is not a deadline."""
    rows = sorted((p for p in programs if p["closes_at"] and not p["deadline_placeholder"]
                   and p["days_to_close"] is not None and 0 <= p["days_to_close"] <= 7),
                  key=lambda p: (p["closes_at"], p["name"]))
    own = [p for p in rows if p["state"]]
    return {
        "total": len(rows), "state": len(own), "states": len({p["state"] for p in own}), "federal": len(rows) - len(own),
        "rows": [{"slug": p["slug"], "name": p["name"], "number": p["number"], "state": p["state"], "agency": p["agency"],
                  "agency_code": p["agency_code"], "closes_at": p["closes_at"]} for p in rows[:n]],
    }


def week_changes(changes: list[dict[str, Any]], generated_at: str, days: int, listed_ids: set[int], n: int = 3) -> dict[str, Any]:
    """The index's "What changed": the changes of the last `days` days by kind, and the `n` newest status changes by
    name. A change counts once, by the first kind that fits: first seen, no longer listed, status, dates, else wording."""
    cutoff = date.fromordinal(date.fromisoformat(generated_at[:10]).toordinal() - days).isoformat()
    kinds = {"added": 0, "status": 0, "dates": 0, "wording": 0, "missing": 0}
    flips: list[dict[str, Any]] = []
    for c in changes:                                          # newest first
        if (c["changed_at"] or "")[:10] <= cutoff:
            continue
        fields = json.loads(c["changed_fields"]) if c.get("changed_fields") else {}
        if c["change_type"] in ("added", "missing"):
            kinds[c["change_type"]] += 1
        elif "status" in fields:
            kinds["status"] += 1
            if len(flips) < n:
                flips.append({"at": c["changed_at"], "state": c["state"], "name": c["name"], "slug": c["slug"],
                              "old": fields["status"].get("old"), "new": fields["status"].get("new"),
                              "listed": c["program_id"] in listed_ids})
        elif "closes_at" in fields or "opens_at" in fields:
            kinds["dates"] += 1
        else:
            kinds["wording"] += 1
    return {"days": days, "kinds": kinds, "status_changes": flips}


def stated_by_kind(stated: list[dict[str, Any]], connectors: dict[str, list[str]]) -> list[dict[str, Any]]:
    """The index's "What the states publish": v_stats_stated summed by how each state is read, federal notices first.
    Counts only; the page works out the shares."""
    out: dict[str, dict[str, Any]] = {}
    for r in stated:
        kind = "federal" if r["state"] == "US" else coverage_kind(r["state"], connectors)[0]
        g = out.setdefault(kind, {"kind": kind, "states": 0, "n": 0, "status": 0, "date": 0, "amount": 0})
        g["states"] += 1
        g["n"] += r["n"] or 0
        g["status"] += r["status_stated"] or 0
        g["date"] += r["date_stated"] or 0
        g["amount"] += r["amount_stated"] or 0
    order = ["federal", "portal", "portal_agencies", "agencies", "directory"]
    return [out[k] for k in order if k in out and out[k]["n"]]


def index_payload(
    *,
    programs: list[dict[str, Any]],
    changes: list[dict[str, Any]],
    coverage: dict[str, dict[str, Any]],
    connectors: dict[str, list[str]],
    run_info: dict[str, dict[str, str | None]],
    generated_at: str,
    stats: dict[str, Any] | None = None,
    listed_ids: set[int] | None = None,
) -> dict[str, Any]:
    listed = {p["id"] for p in programs}
    states = []
    for code, name, row, col in STATES:
        cov = coverage.get(code)
        states.append({
            "code": code, "name": name, "row": row, "col": col,
            "agencies": cov["n_agencies"] if cov else 0,
            "programs": cov["n_programs"] if cov else 0,
            "open": cov["n_open_municipal"] if cov else 0,
            "between": cov["n_between_rounds"] if cov else 0,
            "unstated": cov["n_unstated"] if cov else 0,
            "last_ok": cov["last_ok"] if cov else None,
            "kind": coverage_kind(code, connectors)[0],
            "note": coverage_kind(code, connectors)[1],
        })
    return {
        "generated_at": generated_at,
        "site_url": SITE_URL,
        "repo_url": REPO_URL,
        "rules": {"new_days": NEW_DAYS, "closing_days": CLOSING_DAYS},
        "federal": {
            "open": sum(1 for p in programs if p["state"] is None),
            "closing_soon": sum(
                1 for p in programs
                if p["state"] is None and p["days_to_close"] is not None and 0 <= p["days_to_close"] <= CLOSING_DAYS
            ),
            "new": sum(1 for p in programs if p["state"] is None and p["is_new"]),
            "sources": sources_for(connectors.get("US", []), run_info),
        },
        "states": states,
        "changes": [shape_change(c, listed) for c in changes[:INDEX_FEED_N]],
        "changes_week": changes_within(changes, generated_at, NEW_DAYS),
        "closing_week": closing_week(programs),
        "week": week_changes(changes, generated_at, NEW_DAYS, listed_ids if listed_ids is not None else listed),
        "stated": stated_by_kind((stats or {}).get("stated", []), connectors),
        "questions": list(READER_QUESTIONS),
    }


def changes_within(changes: list[dict[str, Any]], generated_at: str, days: int) -> int:
    """How many logged changes fall in the `days` days up to the build date (every change, not the index's slice)."""
    cutoff = date.fromordinal(date.fromisoformat(generated_at[:10]).toordinal() - days).isoformat()
    return sum(1 for c in changes if (c["changed_at"] or "")[:10] > cutoff)


# ---------- rendering ----------

def embed_json(data: Any) -> str:
    """JSON safe inside a <script> block: '</' can never close the tag, U+2028/9 never break a parser."""
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return text.replace("</", "<\\/").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def fill(template: str, **slots: str) -> str:
    for key, value in slots.items():
        template = template.replace("{{" + key + "}}", value)
    return template


FEDERAL_JS = "federal.js"


DARK_SLOT = '    /* DARK TOKENS: scripts/build_site.py copies the :root[data-theme="dark"] block below in here when it writes app.css */\n'


def dark_tokens_once(css: str) -> str:
    """The dark tokens are written once in web/app.css, under :root[data-theme="dark"] (2026-11-27); the dark
    preference's rule gets the same declarations here, so the switch and the preference cannot drift."""
    m = re.search(r'^:root\[data-theme="dark"\] \{\n(.*?)^\}', css, re.S | re.M)
    if not m or DARK_SLOT not in css:
        raise ValueError("app.css: the dark token block or its slot is missing")
    return css.replace(DARK_SLOT, "".join("  " + line + "\n" for line in m.group(1).splitlines()), 1)


def asset_version(css: str, js: str) -> str:
    """The cache key on app.css and app.js: it changes when either file's text does, not on every daily build."""
    return hashlib.sha256((css + "\0" + js).encode("utf-8")).hexdigest()[:10]


def split_federal(data: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """A state payload without its federal rows, and those rows (13.16). Federal notices and their changes are the
    same on all 51 pages, so they ship once in federal.js on the same origin and every state page loads it from the
    browser cache: the pages drop from 600KB to 900KB to the state's own weight. app.js merges them back."""
    page = dict(data,
                programs=[p for p in data["programs"] if p["state"]],
                changes=[c for c in data["changes"] if c["state"]])
    federal = {"programs": [p for p in data["programs"] if not p["state"]],
               "changes": [c for c in data["changes"] if not c["state"]]}
    return page, federal


def split_changes(page: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """A state payload without its own change log, and that log (2026-11-26). The log is read only by the Changes tab,
    so it ships in the state's changes.js and loads when the tab opens. The page keeps what it shows on arrival: the
    count for the tab, and the week's status changes for the briefing line."""
    changes = page["changes"]
    cutoff = date.fromordinal(date.fromisoformat(page["generated_at"][:10]).toordinal() - NEW_DAYS).isoformat()
    slim = {k: v for k, v in page.items() if k != "changes"}
    slim["changes_n"] = len(changes)
    slim["week_flips"] = [c for c in changes if c["status_flip"] and (c["at"] or "")[:10] >= cutoff]
    return slim, changes


def render_changes_js(changes: list[dict[str, Any]]) -> str:
    return "window.FA_CHANGES = " + embed_json(changes) + ";\n"


def render_federal(federal: dict[str, Any]) -> str:
    return "window.FA_FEDERAL = " + embed_json(federal) + ";\n"


def render_state(data: dict[str, Any], assets: str, template: str) -> str:
    data = split_changes(split_federal(data)[0])[0]
    name = data["state"]["name"]
    return fill(
        template,
        TITLE=f"{name}: open funding for local governments · Funding Atlas",
        DESCRIPTION=f"Federal and {name} public funding programs that are open or forecasted and name local governments as eligible, with what changed and what closes soon.",
        ROOT="../",
        URL=f"{SITE_URL}{data['state']['code'].lower()}/",
        SHARE_IMAGE=SHARE_IMAGE,
        SHARE_ALT=SHARE_ALT,
        ICON=ICON,
        FEED="feed.xml",
        FEED_TITLE="Funding Atlas: changes",
        ASSETS=assets,
        DATA=embed_json(data),
        GENERATED=data["generated_at"][:10],
    )


def render_index(data: dict[str, Any], assets: str, template: str) -> str:
    return fill(
        template,
        TITLE="Funding Atlas: open public funding for local governments, by state",
        DESCRIPTION="A registry of federal and state funding programs open to towns, cities and counties, with change detection. Pick a state.",
        ROOT="",
        URL=SITE_URL,
        SHARE_IMAGE=SHARE_IMAGE,
        SHARE_ALT=SHARE_ALT,
        ICON=ICON,
        FEED="feed.xml",
        FEED_TITLE="Funding Atlas: changes",
        ASSETS=assets,
        DATA=embed_json(data),
        GENERATED=data["generated_at"][:10],
    )


def build(conn: sqlite3.Connection, *, generated_at: str | None = None) -> dict[str, Any]:
    """Everything the site needs, as data: {'index': {...}, 'states': {code: {...}}}."""
    generated_at = generated_at or datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    today = date.fromisoformat(generated_at[:10])
    run_info = runs(conn)
    programs = [shape_program(r, run_info, today) for r in load_programs(conn)]
    between = [shape_program(r, run_info, today) for r in load_between(conn)]
    unstated = [shape_program(r, run_info, today) for r in load_unstated(conn)]
    gone_rows = load_gone(conn)
    gone = [shape_program(r, run_info, today) for r in gone_rows]
    changes = load_changes(conn)
    coverage = load_coverage(conn)
    connectors = state_connectors(conn)
    history = load_history(conn, {p["id"] for p in programs + between + unstated + gone})
    stats = load_stats(conn)
    burden = load_burden(conn, {p["id"] for p in programs + between + unstated + gone})
    for p in programs + between + unstated + gone:
        p["history"] = history.get(p["id"], [])
        if p["id"] in burden:
            p["burden"] = burden[p["id"]]
    unknown = sorted({p["state"] for p in programs if p["state"] and p["state"] not in STATE_NAME})
    if unknown:
        typer.echo(f"warning: records with a jurisdiction that is not a state page: {', '.join(unknown)}", err=True)
    states = {
        code: state_payload(
            code, programs=programs, between=between, unstated=unstated, changes=changes, coverage=coverage, connectors=connectors,
            run_info=run_info, excluded=excluded_unlikely(conn, code), generated_at=generated_at, stats=stats,
        )
        for code, _, _, _ in STATES
    }
    listed_all = {p["id"] for p in programs} | {p["id"] for p in between} | {p["id"] for p in unstated}
    index = index_payload(
        programs=programs, changes=changes, coverage=coverage, connectors=connectors,
        run_info=run_info, generated_at=generated_at, stats=stats, listed_ids=listed_all,
    )
    # The site-wide feed: the newest FEED_N across every source (the index page itself embeds only INDEX_FEED_N).
    feed = [shape_change(c, listed_all) for c in changes[:FEED_N]]
    # One feed per program (13.9, widened in 13.15): every program a local government could apply to that is listed
    # on a page or has ever had a change logged, so a starred program keeps its feed after it leaves every page and
    # the feed carries the change that took it off.
    own: dict[int, list[dict[str, Any]]] = {}
    meta: dict[int, dict[str, Any]] = {}
    for c in changes:
        own.setdefault(c["program_id"], []).append(shape_change(c, listed_all))
        meta.setdefault(c["program_id"], {"slug": c["slug"], "name": c["name"], "state": c["state"], "source_url": c["source_url"]})
    for p in programs + between + unstated:
        meta[p["id"]] = {"slug": p["slug"], "name": p["name"], "state": p["state"], "source_url": p["source_url"]}
    # a program on no list but with a tombstone page (2026-11-28) links its feed to that page, like a listed one
    tomb_ids = {p["id"] for p in gone}
    program_feeds = [dict(m, entries=own.get(pid, []), listed=pid in listed_all or pid in tomb_ids) for pid, m in meta.items()]
    about = about_payload(
        programs=programs, stats=stats, generated_at=generated_at, connectors=connectors, run_info=run_info, coverage=coverage,
        cards=load_cards(conn, {p["slug"] for p in programs + between + unstated}),
    )
    # One page per listed program (2026-11-26): open or announced, closed recently, status not confirmed.
    seen: set[int] = set()
    program_pages = []
    for p in programs + between + unstated:
        if p["id"] not in seen:
            seen.add(p["id"])
            program_pages.append(program_payload(p, run_info, generated_at))
    # Tombstones: a page for each program that had one and is on no list now (2026-11-28, Saj: T1, kept always)
    for p, row in zip(gone, gone_rows, strict=True):
        if p["id"] not in seen:
            seen.add(p["id"])
            program_pages.append(dict(program_payload(p, run_info, generated_at), tombstone=tombstone_for(row, today)))
    return {"index": index, "states": states, "feed": feed, "program_feeds": program_feeds, "about": about,
            "program_pages": program_pages}


def about_payload(
    *, programs: list[dict[str, Any]], stats: dict[str, Any], generated_at: str, connectors: dict[str, list[str]] | None = None,
    run_info: dict[str, dict[str, str | None]] | None = None, coverage: dict[str, dict[str, Any]] | None = None,
    cards: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """The About the data page (13.14): the chart views plus the open rows' deadlines and awards, nothing else.
    "What sources state" (2026-11-27) is drawn by how each state is read: `stated_kinds` is the index's sum by kind,
    and each `stated` row carries its kind. A count the view returns as NULL (no row could say) is 0."""
    connectors = connectors or {}
    # for the essay's limits (2026-11-27): the states with no state source read (DC is out of scope), and the date
    # of the registry's first successful read, before which nothing was logged
    read_kinds = {"portal", "agencies", "portal_agencies", "directory"}
    unread = sum(1 for c, _, _, _ in STATES if c != "DC" and coverage_kind(c, connectors)[0] not in read_kinds)
    firsts = [v["first_ok"] for v in (run_info or {}).values() if v.get("first_ok")]
    stated = [
        {**{k: (r[k] or 0) for k in ("n", "status_stated", "date_stated", "amount_stated")}, "state": r["state"],
         "kind": "federal" if r["state"] == "US" else coverage_kind(r["state"], connectors)[0]}
        for r in stats["stated"]
    ]
    # the atlas at the top of About (2026-11-27, Saj's pick H1): every state's tile, how it is read, the reason when it
    # is not, and the deadline counts behind its fill; a directory's own row count, since it states no dates
    by_state = {r["state"]: r for r in stated}
    atlas = []
    for code, name, row, col in STATES:
        kind, note = coverage_kind(code, connectors)
        r, cov = by_state.get(code), (coverage or {}).get(code)
        atlas.append({"code": code, "name": name, "row": row, "col": col, "kind": kind, "note": note,
                      "listed": cov["n_programs"] if cov else 0,
                      "n": r["n"] if r else 0, "date": r["date_stated"] if r else 0})
    return {
        "generated_at": generated_at,
        "site_url": SITE_URL,
        "repo_url": REPO_URL,
        "rules": {"new_days": NEW_DAYS, "closing_days": CLOSING_DAYS},
        "states": [{"code": c, "name": n} for c, n, _, _ in STATES],
        "atlas": atlas,
        "cards": cards or [],
        "deadlines": [[p["state"], p["closes_at"], p["deadline_placeholder"]] for p in programs if p["closes_at"]],
        "awards": [[p["state"], p["amount_max"], p["name"]] for p in programs if p["amount_max"]],
        "open": {"state": sum(1 for p in programs if p["state"]), "federal": sum(1 for p in programs if not p["state"])},
        "months": stats["months"],
        "stated": stated,
        "stated_kinds": stated_by_kind(stats["stated"], connectors),
        "unread": unread,
        "log_since": min(firsts)[:10] if firsts else None,
        "flips": stats["flips"],
        "questions": list(READER_QUESTIONS),
    }


EDITIONS_DIR = Path("editions")   # frozen About payloads, carried forward on gh-pages by the daily run (2026-11-27)


def edition_label(day: str) -> str:
    """'2026-11-27' -> 'Nov 27, 2026', as the pages write dates."""
    d = date.fromisoformat(day)
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def render_about(data: dict[str, Any], assets: str, template: str, *, editions: list[str] | None = None) -> str:
    """About, live; or, when `data` carries an `edition` date, its frozen copy at about/edition/<date>/ (2026-11-27):
    the same template and script, three folders deep, with a banner saying the figures are frozen."""
    day = data.get("edition")
    root = "../../../" if day else "../"
    banner = (
        f'<p class="edition-banner" role="note">The edition of {edition_label(day)}. Every figure on this page is frozen as of '
        f'that day. <a href="{root}about/">Today\'s numbers are on About.</a></p>' if day else ""
    )
    listing = ""
    if editions and not day:
        links = ", ".join(f'<a href="edition/{e}/">{edition_label(e)}</a>' for e in sorted(editions, reverse=True))
        listing = f'<p class="muted">Dated editions, with every figure frozen as of the day: {links}. Their data is in <code>editions/</code>.</p>'
    return fill(
        template,
        TITLE=(f"About the data, edition of {edition_label(day)}" if day else "About the data") + " · Funding Atlas",
        DESCRIPTION="What the Funding Atlas registry reads, what its sources state, and what the change log has seen, in five charts.",
        ROOT=root,
        EDITION=banner,
        EDITIONS=listing,
        URL=SITE_URL + (f"about/edition/{day}/" if day else "about/"),
        SHARE_IMAGE=SHARE_IMAGE,
        SHARE_ALT=SHARE_ALT,
        ICON=ICON,
        FEED=root + "feed.xml",
        FEED_TITLE="Funding Atlas: changes",
        ASSETS=assets,
        DATA=embed_json(data),
        GENERATED=data["generated_at"][:10],
    )


def make_edition(conn: sqlite3.Connection, editions_dir: Path = EDITIONS_DIR, *, generated_at: str | None = None) -> Path:
    """Freeze today's About payload as editions/<date>.json (`cli.py edition`). The page is drawn from it by every later
    build, with the code of that build: the figures stay, the design follows the site."""
    about = build(conn, generated_at=generated_at)["about"]
    day = about["generated_at"][:10]
    editions_dir.mkdir(parents=True, exist_ok=True)
    path = editions_dir / f"{day}.json"
    path.write_text(json.dumps(dict(about, edition=day), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return path


def load_editions(editions_dir: Path | None) -> dict[str, dict[str, Any]]:
    """Every editions/<date>.json, by date. A file whose name is not a date is skipped."""
    out: dict[str, dict[str, Any]] = {}
    if editions_dir and editions_dir.is_dir():
        for f in sorted(editions_dir.glob("*.json")):
            try:
                date.fromisoformat(f.stem)
            except ValueError:
                continue
            out[f.stem] = dict(json.loads(f.read_text(encoding="utf-8")), edition=f.stem)
    return out


def program_feed_path(slug: str) -> str:
    """Where a program's own feed lives, relative to the site root (p/<slug>.xml); app.js builds the same path."""
    return "p/" + _slug_part(slug) + ".xml"


def _slug_part(slug: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", (slug or "").lower())


def program_page_path(slug: str) -> str:
    """A listed program's own page, relative to the site root (p/<slug>/); app.js builds the same path."""
    return "p/" + _slug_part(slug) + "/index.html"


def program_url(slug: str) -> str:
    return SITE_URL + "p/" + _slug_part(slug) + "/"


# The same words as STATUS_LABEL in web/app.js (a test compares the two).
STATUS_LABEL = {"open": "Open", "forecasted": "Announced", "unknown": "Status not confirmed", "closed": "Closed",
                "paused": "Paused", "exhausted": "Funds used up"}


def status_sentence(p: dict[str, Any]) -> str:
    """One line from stored fields for a program page's static text and link preview: the status label and the stated
    deadline. Nothing inferred: no date stated is said as such."""
    label = STATUS_LABEL.get(p["status"], (p["status"] or "").capitalize())
    if p["closes_at"] and not p["deadline_placeholder"]:
        d = date.fromisoformat(p["closes_at"][:10])
        past = p["days_to_close"] is not None and p["days_to_close"] < 0
        when = f"{'Last deadline' if past else 'Closes'} {d:%b} {d.day}, {d.year}"
    elif p["rolling"]:
        when = "Rolling deadline"
    elif p["closes_text"]:
        when = "Deadline in the source's words"
    else:
        when = "No deadline stated"
    return f"{label}. {when}."


def program_payload(p: dict[str, Any], run_info: dict[str, dict[str, str | None]], generated_at: str) -> dict[str, Any]:
    """What one program's page embeds: the shaped program (with its history) and the little the shared detail
    renderer in app.js needs around it."""
    code = p["state"]
    return {
        "generated_at": generated_at,
        "site_url": SITE_URL,
        "repo_url": REPO_URL,
        "rules": {"new_days": NEW_DAYS, "updated_days": UPDATED_DAYS, "closing_days": CLOSING_DAYS},
        "state": {"code": code, "name": STATE_NAME[code]} if code in STATE_NAME else None,
        "states": [{"code": code, "name": STATE_NAME[code]}] if code in STATE_NAME else [],
        "sources": sources_for([p["connector"]], run_info),
        "questions": list(READER_QUESTIONS),
        "program": p,
    }


# ---- a link-preview image per program page (2026-11-29, Saj's pick C) ----
# scripts/og/render.js draws web/og.html for each card in og/manifest.json; the export first writes the site image
# under every name, so a page always has a picture even when the renderer did not run.
OG_DIR = "og"


def og_card(p: dict[str, Any], state: dict[str, Any] | None, tomb: dict[str, Any] | None) -> dict[str, Any]:
    """What a program's preview draws, from stored fields only: no status word (a cached preview must not turn
    false), the stated deadline and the stated maximum, None where the source does not say."""
    if p["closes_at"] and not p["deadline_placeholder"]:
        d = date.fromisoformat(p["closes_at"][:10])
        deadline: str | None = f"{d:%b} {d.day}, {d.year}"
    elif p["rolling"]:
        deadline = "Rolling"
    elif p["closes_text"]:
        deadline = "In the agency's words"
    else:
        deadline = None
    lo, hi = p.get("amount_min") or None, p.get("amount_max")     # a minimum of 0 is a form default, as on the cards
    amount = (f"${lo:,.0f} to ${hi:,.0f}" if lo is not None and hi is not None and lo != hi
              else f"Up to ${hi:,.0f}" if hi is not None else f"From ${lo:,.0f}" if lo is not None else None)
    return {"name": p["name"], "agency": p["agency"], "where": state["name"] if state else "Federal",
            "federal": not state, "deadline": deadline, "amount": amount, "gone": bool(tomb)}


def og_key(card: dict[str, Any], template_hash: str) -> str:
    """The image's name: a hash of what it draws and of the template, so an unchanged card keeps its picture."""
    return hashlib.sha256((template_hash + json.dumps(card, sort_keys=True)).encode()).hexdigest()[:16]


def og_alt(card: dict[str, Any]) -> str:
    return (f"{card['name']}, {card['where']}. Deadline: {card['deadline'] or 'the source does not say'}. "
            f"Amount: {card['amount'] or 'the source does not say'}." + (" No longer listed." if card["gone"] else ""))


def render_program(data: dict[str, Any], assets: str, template: str, *, og: str | None = None, og_alt_text: str | None = None) -> str:
    p, state, tomb = data["program"], data["state"], data.get("tombstone")
    esc = lambda v: html.escape(str(v or ""), quote=True)  # noqa: E731
    where = state["name"] if state else "Federal"
    agency = p["agency"] or "Agency not stated"
    crumb = '<a href="../../">All states</a> <span aria-hidden="true">›</span> ' + (
        f'<a href="../../{state["code"].lower()}/">{esc(state["name"])}</a>' if state
        else "<span>Federal notice, listed on every state page</span>")
    page = fill(
        template,
        TOMBSTONE=f'<p class="gone" role="note">{esc(tomb["text"])}</p>' if tomb else "",
        SOURCE_CLASS="btn src" if tomb else "btn primary src",
        SOURCE_LABEL="The agency's page (it may no longer work)" if tomb else "Apply or read more on the agency's page",
        TITLE=esc(f"{p['name']} · {where} · " + ("No longer listed · " if tomb else "") + "Funding Atlas"),
        DESCRIPTION=esc(f"{status_sentence(p)} {agency}, {where}. Read daily from the agency's own page; what it does not state is left blank."),
        ROOT="../../",
        URL=program_url(p["slug"]),
        SHARE_IMAGE=SITE_URL + og if og else SHARE_IMAGE,
        SHARE_ALT=esc(og_alt_text) if og_alt_text else SHARE_ALT,
        ICON=ICON,
        FEED="../" + _slug_part(p["slug"]) + ".xml",
        FEED_TITLE=esc(f"{FEED_TITLE}: {p['name']}"),
        ASSETS=assets,
        CRUMB=crumb,
        NAME=esc(p["name"]),
        AGENCY=esc(f"{agency} · {where}"),
        STATUS=esc(status_sentence(p)),
        SOURCE_URL=esc(p["source_url"]),
        GENERATED=data["generated_at"][:10],
        DATA=embed_json(data),
    )
    # a tombstone stays for the links that point at it, not for search: it asks not to be indexed
    return page.replace('<meta name="description"', '<meta name="robots" content="noindex">\n<meta name="description"', 1) if tomb else page


def render_accessibility(generated_at: str, assets: str, template: str) -> str:
    """The accessibility statement at accessibility/ (2026-11-29): fixed text, dated by A11Y_TESTED."""
    return fill(
        template,
        TITLE="Accessibility · Funding Atlas",
        DESCRIPTION="How Funding Atlas meets WCAG 2.2 AA, how it was checked, the one known exception, and how to report a problem.",
        ROOT="../",
        URL=SITE_URL + "accessibility/",
        SHARE_IMAGE=SHARE_IMAGE,
        SHARE_ALT=SHARE_ALT,
        ICON=ICON,
        FEED="../feed.xml",
        FEED_TITLE="Funding Atlas: changes",
        ASSETS=assets,
        REPO=REPO_URL,
        TESTED_LABEL=edition_label(A11Y_TESTED),
        DATA=embed_json({"generated_at": generated_at, "repo_url": REPO_URL}),
    )


def render_sitemap(urls: list[str], day: str) -> str:
    rows = "".join(f"<url><loc>{html.escape(u)}</loc><lastmod>{day}</lastmod></url>\n" for u in urls)
    return '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + rows + "</urlset>\n"


def write(
    conn: sqlite3.Connection, out: Path = DEFAULT_OUT, *, generated_at: str | None = None, editions_dir: Path | None = None,
) -> tuple[Path, dict[str, int]]:
    """Build the site into `out` (wiped first). Returns (out, {state code: program rows}). Each frozen edition in
    `editions_dir` is drawn at about/edition/<date>/ and its JSON published at editions/<date>.json."""
    site = build(conn, generated_at=generated_at)
    css = dark_tokens_once((WEB / "app.css").read_text(encoding="utf-8"))
    js = (WEB / "app.js").read_text(encoding="utf-8")
    assets = asset_version(css, js)
    head_tpl = re.sub(r"\A<!--.*?-->\n", "", (WEB / "head.html").read_text(encoding="utf-8"), flags=re.S)

    def template(name: str) -> str:
        """A page template with the shared head in place; the slots of both are filled together."""
        return (WEB / name).read_text(encoding="utf-8").replace("{{HEAD}}", head_tpl).replace("{{MARK}}", MARK_SVG)

    state_tpl = template("state.html")
    index_tpl = template("index.html")

    out = Path(out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / ".nojekyll").write_text("")
    # The two web fonts (SIL Open Font License, the licence files go with them): same origin, so the pages still
    # make no request to anyone else. The @font-face rules open app.css, with paths relative to it.
    shutil.copytree(WEB / "fonts", out / "fonts")
    # The stylesheet and the script, once, beside the pages (2026-11-26): every page links them from the same origin
    # and the browser keeps them, where each page used to carry its own 137KB copy.
    (out / "app.css").write_text(css, encoding="utf-8")
    (out / "app.js").write_text(js, encoding="utf-8")
    shutil.copy(WEB / "share.png", out / "share.png")     # the link-preview image every page names (13.23)
    (out / "index.html").write_text(render_index(site["index"], assets, index_tpl), encoding="utf-8")
    generated_at = site["index"]["generated_at"]
    (out / "feed.xml").write_text(render_atom(site["feed"], state=None, self_url=SITE_URL + "feed.xml",
                                              alternate_url=SITE_URL, updated=generated_at), encoding="utf-8")
    (out / "changes.json").write_text(changes_json(site["feed"], state=None, generated_at=generated_at, base=SITE_URL), encoding="utf-8")
    counts: dict[str, int] = {}
    # federal rows once, for every state page (split_federal); any state's payload carries the same federal rows
    (out / FEDERAL_JS).write_text(render_federal(split_federal(site["states"]["MD"])[1]), encoding="utf-8")
    for code, data in site["states"].items():
        d = out / code.lower()
        d.mkdir()
        (d / "index.html").write_text(render_state(data, assets, state_tpl), encoding="utf-8")
        base = f"{SITE_URL}{code.lower()}/"
        (d / "feed.xml").write_text(render_atom(data["changes"], state=code, self_url=base + "feed.xml",
                                                alternate_url=base, updated=generated_at), encoding="utf-8")
        (d / "changes.json").write_text(changes_json(data["changes"], state=code, generated_at=generated_at, base=base), encoding="utf-8")
        (d / "summary.json").write_text(summary_json(data), encoding="utf-8")
        (d / "deadlines.ics").write_bytes(render_ics(data).encode("utf-8"))   # bytes: the CRLF line ends are the format's
        (d / "changes.js").write_text(render_changes_js(split_changes(split_federal(data)[0])[1]), encoding="utf-8")
        counts[code] = len(data["programs"])
    about_tpl = template("about.html")
    (out / "about").mkdir()
    editions = load_editions(editions_dir)
    (out / "about" / "index.html").write_text(render_about(site["about"], assets, about_tpl, editions=list(editions)), encoding="utf-8")
    for day, frozen in editions.items():
        page = out / "about" / "edition" / day
        page.mkdir(parents=True)
        page.joinpath("index.html").write_text(render_about(frozen, assets, about_tpl), encoding="utf-8")
        (out / "editions").mkdir(exist_ok=True)
        (out / "editions" / f"{day}.json").write_text(json.dumps(frozen, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "p").mkdir()
    for pf in site["program_feeds"]:
        path = program_feed_path(pf["slug"])
        alt = program_url(pf["slug"]) if pf["listed"] else (pf["source_url"] or SITE_URL)
        (out / path).write_text(render_atom(pf["entries"], state=pf["state"], self_url=SITE_URL + path, alternate_url=alt,
                                            updated=generated_at, title=f"{FEED_TITLE}: {pf['name']}"), encoding="utf-8")
    (out / "accessibility").mkdir()
    (out / "accessibility" / "index.html").write_text(
        render_accessibility(generated_at, assets, template("accessibility.html")), encoding="utf-8")
    program_tpl = template("program.html")
    urls = [SITE_URL] + [f"{SITE_URL}{code.lower()}/" for code in site["states"]] + [SITE_URL + "about/", SITE_URL + "accessibility/"]
    urls += [f"{SITE_URL}about/edition/{day}/" for day in editions]
    og_hash = hashlib.sha256((WEB / "og.html").read_bytes()).hexdigest()
    (out / OG_DIR).mkdir()
    manifest: dict[str, dict[str, Any]] = {}
    for data in site["program_pages"]:
        path = out / program_page_path(data["program"]["slug"])
        path.parent.mkdir(parents=True, exist_ok=True)
        card = og_card(data["program"], data["state"], data.get("tombstone"))
        key = og_key(card, og_hash)
        if key not in manifest:
            manifest[key] = card
            shutil.copy(WEB / "share.png", out / OG_DIR / f"{key}.png")   # the site image until render.js draws it
        path.write_text(render_program(data, assets, program_tpl, og=f"{OG_DIR}/{key}.png", og_alt_text=og_alt(card)), encoding="utf-8")
        if not data.get("tombstone"):                  # a tombstone stays for its links, not for search
            urls.append(program_url(data["program"]["slug"]))
    (out / OG_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (out / "sitemap.xml").write_text(render_sitemap(urls, generated_at[:10]), encoding="utf-8")
    # Every stored state program, any status, as CommonGrants Opportunity records (docs/commongrants.md): one file
    # per state at commongrants/<state>.json. A record with a page here links to it.
    page_urls = {d["program"]["slug"]: program_url(d["program"]["slug"]) for d in site["program_pages"]}
    (out / "commongrants").mkdir()
    for code, payload in commongrants.state_files(conn, generated_at=generated_at, repo_url=REPO_URL, page_urls=page_urls).items():
        (out / "commongrants" / f"{code.lower()}.json").write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    return out, counts


app = typer.Typer(add_completion=False)


@app.command()
def main(
    db_path: Annotated[str, typer.Option("--db", help="SQLite file")] = db.DEFAULT_DB,
    out: Annotated[Path, typer.Option(help="directory to write the site into (wiped first)")] = DEFAULT_OUT,
) -> None:
    conn = db.connect(db_path)
    db.apply_schema(conn)
    path, counts = write(conn, out)
    md_page = conn.execute("SELECT COUNT(*) FROM v_municipal_page").fetchone()[0]
    md_between = conn.execute("SELECT COUNT(*) FROM v_navigator_between WHERE state = 'MD'").fetchone()[0]
    typer.echo(f"{path}: index + {len(counts)} state pages")
    typer.echo(f"  federal rows on every page: {counts.get('VA', 0)}")
    typer.echo(f"  MD: {counts.get('MD', 0)} rows (v_municipal_page: {md_page}), {md_between} between rounds")
    for code, n in counts.items():
        if n != counts.get("VA", 0) and code != "MD":
            typer.echo(f"  {code}: {n} rows")


if __name__ == "__main__":
    app()
