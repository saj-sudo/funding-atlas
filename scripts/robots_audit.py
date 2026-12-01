"""Check every page reader's hosts against their `robots.txt` (decision 2026-12-01, Saj).

The rule: the registry's reader, `funding-atlas/0.1`, is bound by `User-agent: *` and by any group that names it. A
group for an AI-training crawler (`ClaudeBot`, `anthropic-ai`, `GPTBot` ...) is about training and does not bind it.

For each connector, its distinct page hosts from the stored `source_url`s, one sample URL each, and one `robots.txt`
GET per host. A report, not a block: it prints one line per host and, under GitHub Actions, a `::warning::` for each
refusal, then exits 0. Connectors whose stored URLs are links a portal lists, never fetched, are skipped.

  uv run python scripts/robots_audit.py atlas.db
"""

from __future__ import annotations

import os
import sqlite3
import sys
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

USER_AGENT = "funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)"
AGENT = "funding-atlas"
# Their source_url is the agency page a portal or a directory lists; the connector reads the portal, not the page.
LINK_ONLY = {"ca_grants", "nm_dfa", "nc_grants", "wa_fund_directory", "grants_gov", "sam_assistance_listings"}
# Read from one host; the other stored URLs are agency links.
ONLY_HOSTS = {"ny_sfs": {"esupplier.sfs.ny.gov"}}


def refused(robots_text: str, url: str) -> bool:
    """True when the file refuses `url` to our agent: through a group naming it, else through `*`. A group naming
    only other agents (ClaudeBot and the like) is not ours and is ignored, which is how `robotparser` already reads
    a file: the first group whose agent matches ours, else the `*` group."""
    rp = RobotFileParser()
    rp.parse(robots_text.splitlines())
    return not rp.can_fetch(AGENT, url)


def targets(conn: sqlite3.Connection) -> list[tuple[str, str, str, int]]:
    """(connector, host, sample URL, records) for every page host a connector reads."""
    rows = conn.execute("SELECT source_connector, source_url FROM program ORDER BY source_connector, source_url")
    seen: dict[tuple[str, str], list] = {}
    for connector, url in rows:
        if connector in LINK_ONLY:
            continue
        host = urlparse(url).netloc
        if connector in ONLY_HOSTS and host not in ONLY_HOSTS[connector]:
            continue
        seen.setdefault((connector, host), [url, 0])[1] += 1
    return [(c, h, u, n) for (c, h), (u, n) in seen.items()]


def main(db_path: str) -> int:
    conn = sqlite3.connect(db_path)
    files: dict[str, str | None] = {}
    actions = os.environ.get("GITHUB_ACTIONS") == "true"
    refusals = 0
    with httpx.Client(timeout=20, headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        for connector, host, url, n in targets(conn):
            if host not in files:
                try:
                    r = client.get(f"{urlparse(url).scheme}://{host}/robots.txt")
                    files[host] = r.text if r.status_code == 200 else ""
                except httpx.HTTPError:
                    files[host] = None
            text = files[host]
            if text is None:
                print(f"{connector:22s} {host:40s} {n:4d}  robots.txt unreachable")
            elif refused(text, url):
                refusals += 1
                print(f"{connector:22s} {host:40s} {n:4d}  REFUSED  {url}")
                if actions:
                    print(f"::warning title=robots.txt refuses {connector}::{host} refuses {url} to "
                          f"'{AGENT}' or '*' ({n} records); see the 2026-12-01 robots rule in docs/ROADMAP.md")
            else:
                print(f"{connector:22s} {host:40s} {n:4d}  ok")
    print(f"robots audit: {len(files)} hosts, {refusals} connector hosts refused")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "atlas.db"))
