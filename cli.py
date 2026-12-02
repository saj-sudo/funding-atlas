"""funding-atlas CLI.  uv run python cli.py --help"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated

import typer

import db
from pipeline.diff import latest_run_id, render
from pipeline.run import CONNECTORS, run_connector
from scripts import build_site

app = typer.Typer(no_args_is_help=True, add_completion=False)
DbOpt = Annotated[str, typer.Option("--db", help="SQLite file")]


@app.command("init-db")
def init_db(db_path: DbOpt = db.DEFAULT_DB) -> None:
    """Create the SQLite database and schema."""
    conn = db.connect(db_path)
    db.apply_schema(conn)
    typer.echo(f"{db_path}: schema version {db.schema_version(conn)}")


@app.command("code-releases")
def code_releases(
    ref: Annotated[str, typer.Option(help="the git ref whose first-parent history counts as released (main in CI)")] = "HEAD",
    db_path: DbOpt = db.DEFAULT_DB,
) -> None:
    """Record which commits changed how each connector reads (migration 0010), from git history."""
    from pipeline.code_release import refresh
    conn = db.connect(db_path)
    db.apply_schema(conn)
    n = refresh(conn, CONNECTORS, ref)
    typer.echo(f"{db_path}: {n} code releases across {len(CONNECTORS)} connectors (ref {ref})")


@app.command()
def run(
    connector: Annotated[str, typer.Argument(help=f"one of: {', '.join(CONNECTORS)}")],
    limit: Annotated[int | None, typer.Option(help="fetch at most N records; skips the missing-record check")] = None,
    db_path: DbOpt = db.DEFAULT_DB,
) -> None:
    """Fetch a connector, upsert, and print the diff."""
    if connector not in CONNECTORS:
        raise typer.BadParameter(f"unknown connector {connector!r}; choose from {', '.join(CONNECTORS)}")
    conn = db.connect(db_path)
    db.apply_schema(conn)
    run_id = run_connector(connector, conn, limit=limit)
    typer.echo(render(conn, run_id))
    row = conn.execute("SELECT fallback_count, fallback_note FROM run WHERE id = ?", (run_id,)).fetchone()
    if row["fallback_note"] and os.environ.get("GITHUB_ACTIONS") == "true":
        # a page served from its stored copy is a read that did not happen; say so in the run summary (0017)
        typer.echo(f"::warning title={connector} served {row['fallback_count']} record(s) from stored copies::"
                   f"pages not read: {row['fallback_note']}")


@app.command()
def diff(
    run_id: Annotated[int | None, typer.Option(help="defaults to the latest run")] = None,
    db_path: DbOpt = db.DEFAULT_DB,
) -> None:
    """Print the change report for a run."""
    conn = db.connect(db_path)
    rid = run_id if run_id is not None else latest_run_id(conn)
    if rid is None:
        typer.echo("No runs yet.")
        raise typer.Exit(1)
    typer.echo(render(conn, rid))


@app.command("open")
def open_programs(
    tier: Annotated[str, typer.Option(help="likely, possible, unlikely, or all (comma-separate to combine)")] = "likely",
    db_path: DbOpt = db.DEFAULT_DB,
) -> None:
    """List open and forecasted programs a municipality can apply for, best signal first."""
    conn = db.connect(db_path)
    db.apply_schema(conn)
    tiers = ["likely", "possible", "unlikely"] if tier == "all" else [t.strip() for t in tier.split(",")]
    rows = conn.execute(
        f"SELECT * FROM v_open_for_municipalities WHERE municipal_tier IN ({','.join('?' * len(tiers))})", tiers
    ).fetchall()
    typer.echo(f"{len(rows)} programs · tier {', '.join(tiers)}\n")
    typer.echo("| tier | name | agency | status | closes | max award | source |")
    typer.echo("|---|---|---|---|---|---|---|")
    for r in rows:
        name = r["name"].replace("|", "/")
        name = name if len(name) <= 70 else name[:69] + "…"
        amt = f"{r['amount_max']:,}" if r["amount_max"] is not None else ""
        typer.echo(f"| {r['municipal_tier']} | {name} | {r['agency_code']} | {r['status']} | {r['closes_at'] or ''} | {amt} | {r['source_url']} |")


@app.command()
def aln(
    number: Annotated[str, typer.Argument(help="Assistance Listing Number, e.g. 97.106")],
    db_path: DbOpt = db.DEFAULT_DB,
) -> None:
    """Show one Assistance Listing and the opportunities that cite it."""
    conn = db.connect(db_path)
    db.apply_schema(conn)
    listing = conn.execute(
        "SELECT * FROM program WHERE source_connector = 'sam_assistance_listings' AND source_id = ?", (number,)
    ).fetchone()
    if listing is None:
        typer.echo(f"{number}: no listing stored (run `run sam_assistance_listings` first, or the number is not in SAM.gov)")
    else:
        types = [r[0] for r in conn.execute(
            "SELECT DISTINCT applicant_type FROM program_applicant_type WHERE program_id = ? ORDER BY 1", (listing["id"],))]
        amt = " to ".join(f"{listing[c]:,}" for c in ("amount_min", "amount_max") if listing[c] is not None)
        match = {None: "unknown", 0: "no", 1: "yes"}[listing["match_required"]]
        typer.echo(f"{number} · {listing['name']}")
        typer.echo(f"  agency: {listing['administering_agency'] or ''} ({listing['agency_code'] or ''})")
        typer.echo(f"  type: {listing['funding_type'] or ''} · award range: {amt or 'n/a'} · match required: {match}")
        typer.echo(f"  applicants: {', '.join(types) or 'n/a'}")
        typer.echo(f"  deadlines: {listing['closes_at_text'] or 'n/a'}")
        typer.echo(f"  {listing['source_url']}")
    rows = conn.execute(
        "SELECT * FROM v_opportunity_listing WHERE aln = ? ORDER BY opportunity_closes_at IS NULL, opportunity_closes_at",
        (number,),
    ).fetchall()
    typer.echo(f"\n{len(rows)} opportunities cite {number}")
    if rows:
        typer.echo("| name | status | closes | source |")
        typer.echo("|---|---|---|---|")
        for r in rows:
            name = r["opportunity_name"].replace("|", "/")
            name = name if len(name) <= 70 else name[:69] + "…"
            url = conn.execute("SELECT source_url FROM program WHERE id = ?", (r["opportunity_id"],)).fetchone()[0]
            typer.echo(f"| {name} | {r['opportunity_status']} | {r['opportunity_closes_at'] or ''} | {url} |")


@app.command()
def export(
    out: Annotated[Path, typer.Option(help="directory to write the site into (wiped first)")] = build_site.DEFAULT_OUT,
    db_path: DbOpt = db.DEFAULT_DB,
    editions: Annotated[Path, typer.Option(help="frozen About editions to draw (editions/<date>.json)")] = build_site.EDITIONS_DIR,
) -> None:
    """Build the navigator site (index + one page per state) from the navigator views."""
    conn = db.connect(db_path)
    db.apply_schema(conn)
    path, counts = build_site.write(conn, out, editions_dir=editions)
    md_page = conn.execute("SELECT COUNT(*) FROM v_municipal_page").fetchone()[0]
    typer.echo(f"{path}: index + {len(counts)} state pages")
    typer.echo(f"  MD: {counts.get('MD', 0)} rows (v_municipal_page: {md_page})")


@app.command()
def briefing(
    state: Annotated[str, typer.Option(help="two-letter state code, e.g. MD")],
    applicant: Annotated[str, typer.Option(help="who is applying: municipality, county, nonprofit, housing_authority ...")] = "municipality",
    federal: Annotated[bool, typer.Option(help="also list federal notices (many; off by default)")] = False,
    db_path: DbOpt = db.DEFAULT_DB,
) -> None:
    """Print what one kind of applicant in one state can apply for now, as Markdown for a memo (v_briefing)."""
    from pipeline.models import ALL_APPLICANT_TYPES
    state = state.upper()
    if applicant not in ALL_APPLICANT_TYPES:
        raise typer.BadParameter(f"unknown applicant {applicant!r}; choose from {', '.join(ALL_APPLICANT_TYPES)}")
    conn = db.connect(db_path)
    db.apply_schema(conn)
    typer.echo(build_site.render_briefing(conn, state, applicant, federal=federal))


@app.command("mcp")
def mcp_server(
    db_path: Annotated[str | None, typer.Option("--db", help="a local SQLite file; default: the published atlas.db.gz, cached a day")] = None,
    refresh: Annotated[bool, typer.Option(help="download the published database even if the cached copy is fresh")] = False,
) -> None:
    """Run the read-only MCP server on stdio (docs/mcp.md). Needs the mcp group: uv run --group mcp python cli.py mcp"""
    try:
        import mcp  # noqa: F401

        import atlas_mcp
    except ModuleNotFoundError as e:
        raise SystemExit(f"{e}. Install the MCP group: uv run --group mcp python cli.py mcp") from e
    atlas_mcp.main(db_path, refresh=refresh)


@app.command()
def edition(
    db_path: DbOpt = db.DEFAULT_DB,
    editions: Annotated[Path, typer.Option(help="where the frozen editions are kept")] = build_site.EDITIONS_DIR,
) -> None:
    """Freeze today's About figures as a dated edition (editions/<date>.json); every later export draws it."""
    conn = db.connect(db_path)
    db.apply_schema(conn)
    typer.echo(f"edition written: {build_site.make_edition(conn, editions)}")


@app.command("burden-load")
def burden_load(db_path: DbOpt = db.DEFAULT_DB) -> None:
    """Load the hand-coded application burden index (data/burden/*.csv) into program_burden (migration 0014)."""
    from pipeline import burden
    conn = db.connect(db_path)
    db.apply_schema(conn)
    programs, codes = burden.load(conn)
    typer.echo(f"burden index: {programs} programs, {codes} codes loaded")


@app.command("usability-load")
def usability_load(db_path: DbOpt = db.DEFAULT_DB) -> None:
    """Load the page usability scan (data/usability/*.csv) into usability_page and usability_rule (migration 0015)."""
    from pipeline import usability
    conn = db.connect(db_path)
    db.apply_schema(conn)
    pages, rules = usability.load(conn)
    typer.echo(f"usability scan: {pages} pages, {rules} failed rules loaded")


@app.command("coverage-load")
def coverage_load(db_path: DbOpt = db.DEFAULT_DB) -> None:
    """Load the Maryland coverage audit (data/coverage/maryland_*.csv) into coverage_maryland (migration 0016)."""
    from pipeline import coverage
    conn = db.connect(db_path)
    db.apply_schema(conn)
    counts = coverage.load(conn)
    typer.echo("coverage audit: " + ", ".join(f"{s} {n} rows" for s, n in counts.items()) + " loaded")


if __name__ == "__main__":
    app()
