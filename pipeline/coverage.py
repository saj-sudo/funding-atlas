"""Load the Maryland coverage audit (roadmap 14.3, `docs/coverage/maryland_2026-12.md`) into the database.

The CSVs under `data/coverage/` are the record: `maryland_<source>_<date>.csv`, one per source (`opengrants`,
`compass`), written by `scripts/coverage_maryland.py`. The latest file of each source by date is loaded; the table is
emptied first, so a reload is idempotent and a corrected CSV replaces the old reading."""

from __future__ import annotations

import csv
import re
from pathlib import Path

COVERAGE_DIR = Path(__file__).resolve().parents[1] / "data" / "coverage"
SOURCES = ("opengrants", "compass")
FIELDS = ["source", "their_id", "their_kind", "their_title", "their_agency", "reader", "their_url", "their_money",
          "their_status", "their_closes_at", "their_applicants", "our_connector", "our_source_id", "our_name",
          "our_url", "our_status", "our_closes_at", "our_applicants", "our_last_seen", "match_method", "note"]
NAME = re.compile(r"maryland_(?P<source>[a-z]+)_(?P<date>\d{4}-\d{2}-\d{2})\.csv$")


def latest(source: str, folder: Path = COVERAGE_DIR) -> Path | None:
    files = sorted(folder.glob(f"maryland_{source}_*.csv"))
    return files[-1] if files else None


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(conn, paths: list[Path] | None = None) -> dict[str, int]:
    """Replace coverage_maryland with the CSVs (default: the latest of each source); returns rows loaded by source."""
    if paths is None:
        paths = [p for p in (latest(s) for s in SOURCES) if p is not None]
    conn.execute("DELETE FROM coverage_maryland")
    counts = {}
    for path in paths:
        m = NAME.search(path.name)
        if m is None or m["source"] not in SOURCES:
            raise ValueError(f"not a coverage file: {path.name}")
        rows = read_csv(path)
        conn.executemany(
            f"INSERT INTO coverage_maryland (read_on, {', '.join(FIELDS)}) "
            f"VALUES (?, {', '.join('?' * len(FIELDS))})",
            [[m["date"]] + [int(r[f]) if f == "their_money" and r[f] else (r[f] or None) for f in FIELDS]
             for r in rows])
        counts[m["source"]] = len(rows)
    conn.commit()
    return counts
