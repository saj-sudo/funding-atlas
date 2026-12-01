"""Draw the application burden sample (roadmap 14.1, `docs/burden/method.md`).

State programs on a state page with municipal tier `likely`; within each state ordered by the first eight characters
of `record_hash`; up to two a state: the first, then one read the other way (portal or agency pages) if the state has
both, else one from another connector, else the next.
  uv run python scripts/burden_sample.py atlas.db data/burden/sample_2026-12-01.csv
`atlas.db` is the database restored from `gh-pages` (`git show origin/gh-pages:atlas.db.gz | gunzip > atlas.db`).
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from build_site import CONNECTOR_KIND  # noqa: E402

import db  # noqa: E402

PER_STATE = 2
FIELDS = ["state", "source_connector", "source_id", "slug", "name", "read_as", "funding_source", "source_url"]

QUERY = """
SELECT v.state, v.source_connector, p.source_id, v.slug, v.name, v.funding_source, v.source_url
FROM v_navigator_program v JOIN program p ON p.id = v.id
WHERE v.level = 'state' AND v.municipal_tier = 'likely' AND v.source_url IS NOT NULL
ORDER BY v.state, substr(p.record_hash, 1, 8), p.source_id
"""


def draw(rows: list[dict]) -> list[dict]:
    by_state: dict[str, list[dict]] = {}
    for r in rows:
        r["read_as"] = CONNECTOR_KIND.get(r["source_connector"], "agencies")
        by_state.setdefault(r["state"], []).append(r)
    out = []
    for _state, cands in sorted(by_state.items()):
        picked = [cands[0]]
        rest = cands[1:]
        while len(picked) < PER_STATE and rest:
            kinds = {p["read_as"] for p in picked}
            conns = {p["source_connector"] for p in picked}
            nxt = (next((c for c in rest if c["read_as"] not in kinds), None)
                   or next((c for c in rest if c["source_connector"] not in conns), None)
                   or rest[0])
            picked.append(nxt)
            rest.remove(nxt)
        out.extend(picked)
    return out


def main(db_path: str, out_path: str) -> None:
    conn = db.connect(db_path)
    rows = [dict(r) for r in conn.execute(QUERY).fetchall()]
    sample = draw(rows)
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(sample)
    kinds = [s["read_as"] for s in sample]
    print(f"{len(rows)} candidates in {len({r['state'] for r in rows})} states; drew {len(sample)}: "
          f"{kinds.count('portal')} portal, {kinds.count('agencies')} agency pages")


if __name__ == "__main__":
    main(*sys.argv[1:3])
