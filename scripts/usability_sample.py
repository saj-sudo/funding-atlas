"""Draw the page usability sample (roadmap 14.2, `docs/usability/method.md`).

Every state program page a connector reads (link-only connectors and `ny_sfs`'s agency links left out, as in
`scripts/robots_audit.py`), one row per distinct URL, up to ten per connector and state, ordered by the first eight
characters of `record_hash` (the burden sample's order).
  uv run python scripts/usability_sample.py atlas.db data/usability/sample_2026-12-01.csv
`atlas.db` is the database restored from `gh-pages` (`git show origin/gh-pages:atlas.db.gz | gunzip > atlas.db`).
"""

from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))

from robots_audit import LINK_ONLY, ONLY_HOSTS  # noqa: E402

PER_GROUP = 10
FIELDS = ["n", "state", "source_connector", "source_id", "host", "url"]

QUERY = """
SELECT substr(jurisdiction, 1, 2) AS state, source_connector, source_id, source_url
FROM program
WHERE level = 'state'
ORDER BY state, source_connector, substr(record_hash, 1, 8), source_id
"""


def draw(rows: list[tuple[str, str, str, str]]) -> list[dict]:
    seen: set[str] = set()
    taken: dict[tuple[str, str], int] = {}
    out = []
    for state, connector, source_id, url in rows:
        host = urlparse(url).netloc
        if connector in LINK_ONLY or url in seen:
            continue
        if connector in ONLY_HOSTS and host not in ONLY_HOSTS[connector]:
            continue
        if taken.get((connector, state), 0) >= PER_GROUP:
            continue
        seen.add(url)
        taken[(connector, state)] = taken.get((connector, state), 0) + 1
        out.append({"state": state, "source_connector": connector, "source_id": source_id, "host": host,
                    "url": url})
    for n, r in enumerate(out, start=1):
        r["n"] = n
    return out


def main(db_path: str, out_path: str) -> None:
    conn = sqlite3.connect(db_path)
    sample = draw(conn.execute(QUERY).fetchall())
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(sample)
    print(f"{len(sample)} pages, {len({r['host'] for r in sample})} hosts, "
          f"{len({r['state'] for r in sample})} states -> {out_path}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
