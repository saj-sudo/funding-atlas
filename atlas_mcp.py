"""A read-only MCP server over the published Funding Atlas database (docs/mcp.md, decision 2026-12-02).

    uv run --group mcp python cli.py mcp            # downloads the live atlas.db.gz, refreshed daily
    uv run --group mcp python cli.py mcp --db atlas.db

Four tools, each a plain function over the navigator's own views (v_briefing, v_navigator_change,
v_navigator_coverage, v_change_cause), so the answers an agent gets are the answers the site gives. Nothing here
writes: the database is opened with `mode=ro`. Every program carries its `source_url`, and status, dates and amounts
are what the source stated on the run date; a field the source does not state is null, never filled in.

The tool functions take a connection and return plain dicts; `build_server` wraps them for MCP. Tests call the
functions directly (tests/test_atlas_mcp.py). A stdio server must never print to stdout: messages go to stderr.
"""

from __future__ import annotations

import gzip
import json
import os
import shutil
import sqlite3
import sys
import time
from pathlib import Path
from typing import Annotated, Any

import httpx
from pydantic import Field

import db
from pipeline.models import ALL_APPLICANT_TYPES, ALL_CATEGORIES
from scripts.build_site import SITE_URL, STATE_NAME

DB_URL = SITE_URL + "atlas.db.gz"
CACHE_DIR = Path(os.environ.get("FUNDING_ATLAS_CACHE", Path.home() / ".cache" / "funding-atlas"))
MAX_AGE_S = 24 * 3600
MAX_LIMIT = 200
TEXT_CAP = 4000          # summary and eligibility text are verbatim and can run long; longer ones are cut and say so

INSTRUCTIONS = f"""\
Funding Atlas: public funding programs (federal notices and 38 states' agency programs) indexed by who may apply,
read daily from each agency's own pages and feeds. Site: {SITE_URL}

How to read it:
- status is what the source said on its last read: open, forecasted, closed, paused, exhausted or unknown.
  unknown means the source does not say; it is not "closed" and not "open".
- A null field means the source does not state it. Never fill one in or guess an amount, date or match.
- municipal_tier (likely, possible, unlikely) grades a record for a city or town only. Other applicant types have
  no grade, so broad federal notices that list every applicant type are included for them.
- Always give the user each program's source_url and tell them to confirm dates and eligibility there.
- registry_coverage says which states and agencies are read. A state or agency that is not read is a gap in the
  registry, not an absence of funding.
Records are under the ODbL; cite "Funding Atlas" with the site link."""


# ---------- the database ----------

def fetch_db(dest_dir: Path = CACHE_DIR, url: str = DB_URL, max_age_s: int = MAX_AGE_S,
             client: httpx.Client | None = None) -> Path:
    """The published database, downloaded to `dest_dir/atlas.db` when missing or older than `max_age_s`.
    A failed download keeps a cached copy (and says so on stderr); with no copy at all it raises."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / "atlas.db"
    if dest.exists() and time.time() - dest.stat().st_mtime < max_age_s:
        return dest
    gz_tmp, db_tmp = dest_dir / "atlas.db.gz.part", dest_dir / "atlas.db.part"
    try:
        with (client or httpx.Client(timeout=120)).stream("GET", url, follow_redirects=True) as r:
            r.raise_for_status()
            with gz_tmp.open("wb") as fh:
                for chunk in r.iter_bytes():
                    fh.write(chunk)
        with gzip.open(gz_tmp, "rb") as src, db_tmp.open("wb") as out:
            shutil.copyfileobj(src, out)
        db_tmp.replace(dest)
        print(f"funding-atlas: downloaded {url} -> {dest}", file=sys.stderr)
    except (httpx.HTTPError, OSError, EOFError) as e:
        if not dest.exists():
            raise RuntimeError(f"could not download {url} ({e}) and no cached copy exists; pass --db") from e
        print(f"funding-atlas: download failed ({e}); using the cached copy from "
              f"{time.strftime('%Y-%m-%d', time.gmtime(dest.stat().st_mtime))}", file=sys.stderr)
    finally:
        gz_tmp.unlink(missing_ok=True)
        db_tmp.unlink(missing_ok=True)
    return dest


def connect_ro(path: str | Path) -> sqlite3.Connection:
    """The database opened read-only, with the same row factory and REGEXP as db.connect."""
    conn = sqlite3.connect(f"file:{Path(path).resolve()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.create_function("REGEXP", 2, db._regexp, deterministic=True)
    return conn


# ---------- shaping ----------

def _bool(v: Any) -> bool | None:
    return None if v is None else bool(v)


def _text(v: str | None) -> str | None:
    if v is None or len(v) <= TEXT_CAP:
        return v
    return v[:TEXT_CAP] + " [cut here; the full text is on the source page]"


def _state(state: str) -> str:
    s = (state or "").strip().upper()
    if s not in STATE_NAME:
        raise ValueError(f"unknown state {state!r}: give a two-letter code such as MD or VA")
    return s


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _program_row(r: sqlite3.Row) -> dict[str, Any]:
    d = dict(r)
    return {
        "slug": d["slug"], "name": d["name"], "level": d["level"], "state": d["state"],
        "agency": d["administering_agency"], "status": d["status"],
        "opens_at": d["opens_at"], "closes_at": d["closes_at"], "closes_at_text": d["closes_at_text"],
        "rolling": _bool(d["rolling"]), "days_to_close": d.get("days_to_close"),
        "amount_min": d["amount_min"], "amount_max": d["amount_max"],
        "match_required": _bool(d["match_required"]), "match_pct": d["match_pct"],
        "funding_type": d["funding_type"], "funding_source": d["funding_source"],
        "municipal_tier": d["municipal_tier"], "source_url": d["source_url"],
    }


def _last_read(conn: sqlite3.Connection, state: str | None) -> str | None:
    if state is None:
        row = conn.execute("SELECT MAX(last_seen) FROM program WHERE jurisdiction = 'US'").fetchone()
    else:
        row = conn.execute("SELECT MAX(last_seen) FROM program WHERE substr(jurisdiction, 1, 2) = ? "
                           "AND jurisdiction != 'US'", (state,)).fetchone()
    return row[0]


# ---------- the tools ----------

def find_programs(
    conn: sqlite3.Connection,
    state: str,
    applicant_type: str = "municipality",
    category: str | None = None,
    closes_within_days: int | None = None,
    query: str | None = None,
    include_federal: bool = False,
    limit: int = 25,
) -> dict[str, Any]:
    """Programs one kind of applicant in one state can apply for now: open or forecasted, deadline not passed
    (v_briefing, the rule of `cli.py briefing`). A municipality gets the site's rule (tier likely or possible)."""
    state = _state(state)
    if applicant_type not in ALL_APPLICANT_TYPES:
        raise ValueError(f"unknown applicant_type {applicant_type!r}; choose from {', '.join(ALL_APPLICANT_TYPES)}")
    if category is not None and category not in ALL_CATEGORIES:
        raise ValueError(f"unknown category {category!r}; choose from {', '.join(ALL_CATEGORIES)}")
    limit = max(1, min(int(limit), MAX_LIMIT))

    where = ["b.applicant_type = ?", "(b.state = ? OR (? AND b.state IS NULL))"]
    args: list[Any] = [applicant_type, state, int(bool(include_federal))]
    if applicant_type == "municipality":
        where.append("b.municipal_tier IN ('likely', 'possible')")
    if category is not None:
        where.append("EXISTS (SELECT 1 FROM program_category c WHERE c.program_id = b.id AND c.category = ?)")
        args.append(category)
    if closes_within_days is not None:
        where.append("b.closes_at IS NOT NULL AND b.days_to_close <= ?")
        args.append(int(closes_within_days))
    if query:
        where.append("(p.name LIKE ? ESCAPE '\\' OR p.summary LIKE ? ESCAPE '\\' OR p.administering_agency LIKE ? ESCAPE '\\')")
        args += [_like(query)] * 3
    sql = (f"SELECT b.* FROM v_briefing b JOIN program p ON p.id = b.id WHERE {' AND '.join(where)} "
           "ORDER BY b.state IS NULL, b.closes_at IS NULL, b.closes_at, b.name")
    rows = conn.execute(sql, args).fetchall()

    notes = ["Status, dates and amounts are what each source states; null means the source does not say. "
             "Confirm on source_url before relying on a date."]
    last = _last_read(conn, state)
    if last is None:
        notes.append(f"The registry reads no {STATE_NAME[state]} state source, so no state programs can be listed"
                     " (a gap in the registry, not an absence of funding).")
    if applicant_type != "municipality":
        notes.append(f"Records tagged for a {applicant_type.replace('_', ' ')} are not graded for relevance, so broad "
                     "programs that list many applicant types are included.")
    if not include_federal:
        n_fed = conn.execute(
            "SELECT COUNT(*) FROM v_briefing WHERE applicant_type = ? AND state IS NULL"
            + (" AND municipal_tier IN ('likely', 'possible')" if applicant_type == "municipality" else ""),
            (applicant_type,)).fetchone()[0]
        notes.append(f"{n_fed} federal notices are also open to this applicant; pass include_federal=true to list them.")
    return {
        "state": state, "state_name": STATE_NAME[state], "applicant_type": applicant_type,
        "state_sources_last_read": last, "total": len(rows), "returned": min(len(rows), limit),
        "programs": [_program_row(r) for r in rows[:limit]], "notes": notes,
    }


def get_program(conn: sqlite3.Connection, slug: str) -> dict[str, Any]:
    """One program in full: its stored fields, applicant types, categories, Assistance Listings, and its last ten
    logged changes with their cause (v_change_cause)."""
    p = conn.execute(
        "SELECT p.*, CASE WHEN p.jurisdiction = 'US' THEN NULL ELSE substr(p.jurisdiction, 1, 2) END AS state, "
        "r.municipal_tier FROM program p LEFT JOIN v_municipal_relevance r ON r.program_id = p.id WHERE p.slug = ?",
        (slug,)).fetchone()
    if p is None:
        raise ValueError(f"no program with slug {slug!r}; take slugs from find_programs or recent_changes")
    pid = p["id"]
    one = lambda sql: [r[0] for r in conn.execute(sql, (pid,))]  # noqa: E731
    changes = []
    for c in conn.execute(
        "SELECT c.changed_at, c.change_type, c.changed_fields, k.cause FROM program_change c "
        "LEFT JOIN v_change_cause k ON k.change_id = c.id WHERE c.program_id = ? "
        "ORDER BY c.changed_at DESC, c.id DESC LIMIT 10", (pid,)):
        fields = json.loads(c["changed_fields"]) if c["changed_fields"] else None
        changes.append({"changed_at": c["changed_at"], "change_type": c["change_type"],
                        "changed_fields": fields, "cause": c["cause"]})
    out = _program_row(p)
    out.update({
        "jurisdiction": p["jurisdiction"], "agency_code": p["agency_code"], "external_number": p["external_number"],
        "source_connector": p["source_connector"],
        "summary": _text(p["summary"]), "eligibility_text": _text(p["eligibility_text"]),
        "applicant_types": one("SELECT DISTINCT applicant_type FROM program_applicant_type WHERE program_id = ? ORDER BY 1"),
        "categories": one("SELECT DISTINCT category FROM program_category WHERE program_id = ? ORDER BY 1"),
        "assistance_listings": one("SELECT aln FROM program_aln WHERE program_id = ? ORDER BY 1"),
        "first_seen": p["first_seen"], "last_seen": p["last_seen"], "last_changed": p["last_changed"],
        "changes": changes,
        "note": "cause: source = the agency changed its page; code = our reader changed in between, so it may be ours; "
                "first_read = the first time this source was read.",
    })
    out.pop("days_to_close", None)
    return out


def recent_changes(
    conn: sqlite3.Connection,
    state: str | None = None,
    days: int = 7,
    include_federal: bool = False,
    limit: int = 50,
) -> dict[str, Any]:
    """Logged adds, changes and vanishings on records a municipality could care about (v_navigator_change),
    newest first, with each change's cause."""
    days = max(1, min(int(days), 365))
    limit = max(1, min(int(limit), MAX_LIMIT))
    where = ["n.changed_at >= strftime('%Y-%m-%dT%H:%M:%SZ', 'now', ?)"]
    args: list[Any] = [f"-{days} days"]
    if state is not None:
        where.append("(n.state = ? OR (? AND n.state IS NULL))")
        args += [_state(state), int(bool(include_federal))]
    elif not include_federal:
        where.append("n.state IS NOT NULL")
    rows = conn.execute(
        "SELECT n.*, k.cause FROM v_navigator_change n LEFT JOIN v_change_cause k ON k.change_id = n.change_id "
        f"WHERE {' AND '.join(where)} ORDER BY n.changed_at DESC, n.change_id DESC", args).fetchall()
    out = []
    for r in rows[:limit]:
        out.append({
            "changed_at": r["changed_at"], "change_type": r["change_type"], "cause": r["cause"],
            "changed_fields": sorted(json.loads(r["changed_fields"])) if r["changed_fields"] else None,
            "slug": r["slug"], "name": r["name"], "state": r["state"], "agency": r["administering_agency"],
            "status": r["status"], "closes_at": r["closes_at"], "source_url": r["source_url"],
        })
    return {"days": days, "total": len(rows), "returned": len(out), "changes": out,
            "note": "Only records a municipality could apply to are listed (the site's change feed). "
                    "get_program shows each change's old and new values."}


def registry_coverage(conn: sqlite3.Connection, state: str | None = None) -> dict[str, Any]:
    """What the registry reads: per state, agencies, connectors and records, how many a town can apply to now,
    and when the state's sources were last read successfully (v_navigator_coverage)."""
    rows = {r["state"]: dict(r) for r in conn.execute("SELECT * FROM v_navigator_coverage")}
    n_fed = conn.execute("SELECT COUNT(*) FROM program WHERE jurisdiction = 'US'").fetchone()[0]
    if state is None:
        read = sorted(s for s in rows if s in STATE_NAME)
        return {"states_read": [rows[s] for s in read],
                "states_not_read": [s for s in STATE_NAME if s not in rows],
                "federal_records": n_fed,
                "note": "A state not read gets federal notices only. Each state's documented reason is in the "
                        "project's roadmap and surveys."}
    s = _state(state)
    if s not in rows:
        return {"state": s, "state_name": STATE_NAME[s], "read": False, "federal_records": n_fed,
                "note": f"No {STATE_NAME[s]} state source is read yet; only federal notices apply."}
    agencies = conn.execute(
        "SELECT p.source_connector AS connector, p.administering_agency AS agency, COUNT(*) AS records, "
        "(SELECT MAX(finished_at) FROM run r WHERE r.connector = p.source_connector AND r.status = 'ok') AS last_ok "
        "FROM program p WHERE substr(p.jurisdiction, 1, 2) = ? AND p.jurisdiction != 'US' "
        "GROUP BY 1, 2 ORDER BY 1, 2", (s,)).fetchall()
    return {"state": s, "state_name": STATE_NAME[s], "read": True, **rows[s],
            "agencies": [dict(a) for a in agencies], "federal_records": n_fed}


# ---------- MCP ----------

def build_server(db_path: str | Path):
    """The MCP server over one database file. Each call opens and closes its own read-only connection."""
    from mcp.server.mcpserver import MCPServer
    from mcp.server.mcpserver.exceptions import ToolError
    from mcp.types import ToolAnnotations

    path = Path(db_path)
    server = MCPServer(name="funding-atlas", title="Funding Atlas", instructions=INSTRUCTIONS, website_url=SITE_URL)
    ro = ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)

    def call(fn, *a, **kw):
        conn = connect_ro(path)
        try:
            return fn(conn, *a, **kw)
        except ValueError as e:          # a bad argument: the message tells the agent what to send instead
            raise ToolError(str(e)) from e
        finally:
            conn.close()

    @server.tool(name="find_programs", annotations=ro)
    def find_programs_tool(
        state: Annotated[str, Field(description="two-letter state code, e.g. MD")],
        applicant_type: Annotated[str, Field(description="who is applying: " + ", ".join(ALL_APPLICANT_TYPES))] = "municipality",
        category: Annotated[str | None, Field(description="one of: " + ", ".join(ALL_CATEGORIES))] = None,
        closes_within_days: Annotated[int | None, Field(description="only programs with a stated deadline within this many days")] = None,
        query: Annotated[str | None, Field(description="words to match in the name, agency or summary")] = None,
        include_federal: Annotated[bool, Field(description="also list federal notices (there are many)")] = False,
        limit: Annotated[int, Field(description="at most this many programs (max 200)")] = 25,
    ) -> dict[str, Any]:
        """Programs an applicant in one state can apply for now (open or announced, deadline not passed), soonest
        deadline first. Use get_program for one program's full text and history."""
        return call(find_programs, state, applicant_type, category, closes_within_days, query, include_federal, limit)

    @server.tool(name="get_program", annotations=ro)
    def get_program_tool(slug: Annotated[str, Field(description="the program's slug from another tool")]) -> dict[str, Any]:
        """One program in full: summary and eligibility as the source words them, applicant types, categories,
        Assistance Listings and its last ten logged changes."""
        return call(get_program, slug)

    @server.tool(name="recent_changes", annotations=ro)
    def recent_changes_tool(
        state: Annotated[str | None, Field(description="two-letter state code; omit for every state")] = None,
        days: Annotated[int, Field(description="look back this many days (max 365)")] = 7,
        include_federal: Annotated[bool, Field(description="also list federal notices")] = False,
        limit: Annotated[int, Field(description="at most this many changes (max 200)")] = 50,
    ) -> dict[str, Any]:
        """What changed lately on programs a municipality could apply to: added, changed (with the fields) or gone
        from the source, newest first."""
        return call(recent_changes, state, days, include_federal, limit)

    @server.tool(name="registry_coverage", annotations=ro)
    def registry_coverage_tool(
        state: Annotated[str | None, Field(description="two-letter state code; omit for the national picture")] = None,
    ) -> dict[str, Any]:
        """Which states and agencies the registry reads, how many records each holds and when each was last read.
        Use it before saying a state has no programs."""
        return call(registry_coverage, state)

    return server


def main(db_path: str | None = None, refresh: bool = False) -> None:
    path = Path(db_path) if db_path else fetch_db(max_age_s=0 if refresh else MAX_AGE_S)
    if not path.exists():
        raise SystemExit(f"{path}: no such database")
    build_server(path).run("stdio")
