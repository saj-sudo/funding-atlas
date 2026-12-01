"""The page usability scan (roadmap 14.2, `docs/usability/method.md`), around `scripts/a11y/pages.js`.

  uv run python scripts/usability_scan.py robots data/usability/sample_2026-12-01.csv OUT
      checks each sample URL's robots.txt with `burden_fetch.allowed` (our agent and `*`, the 2026-12-01 rule, one
      robots.txt GET per host, 3 s apart) and writes OUT/queue.json
  cd scripts/a11y && node pages.js OUT
      loads each allowed page once in Chromium, 3 s between pages of one host, runs axe-core, saves OUT/<n>.html and
      OUT/<n>.axe.json
  uv run python scripts/usability_scan.py score data/usability/sample_2026-12-01.csv OUT 2026-12-01
      scores the saved pages and writes data/usability/pages_<date>.csv and rules_<date>.csv
OUT sits outside the repository; only the scores are kept.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from burden_fetch import USER_AGENT, allowed, client  # noqa: E402

from pipeline.usability import PAGE_FIELDS, RULE_FIELDS, USABILITY_DIR, rule_rows, score, tally  # noqa: E402


def read_sample(path: str) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def robots(sample_path: str, out: str) -> None:
    outdir = Path(out)
    outdir.mkdir(parents=True, exist_ok=True)
    queue = []
    with client() as c:
        for row in read_sample(sample_path):
            ok, why = allowed(c, row["url"])
            queue.append({"n": int(row["n"]), "url": row["url"], "host": row["host"], "allowed": ok, "why": why})
    (outdir / "queue.json").write_text(json.dumps({"user_agent": USER_AGENT, "pages": queue}, indent=1))
    print(f"{sum(q['allowed'] for q in queue)} of {len(queue)} allowed -> {outdir / 'queue.json'}")


def score_all(sample_path: str, out: str, date: str) -> None:
    outdir = Path(out)
    queue = {q["n"]: q for q in json.loads((outdir / "queue.json").read_text())["pages"]}
    pages, rules = [], []
    for row in read_sample(sample_path):
        n = int(row["n"])
        page = {f: None for f in PAGE_FIELDS}
        page.update({k: row[k] for k in ("url", "state", "source_connector", "source_id", "host")})
        page["read_on"] = date
        q = queue.get(n)
        result_path = outdir / f"{n:03d}.axe.json"
        if q is None or not q["allowed"]:
            page["outcome"], page["note"] = "robots", (q or {}).get("why") or "not checked"
        elif not result_path.exists():
            page["outcome"], page["note"] = "error", "no result saved"
        else:
            res = json.loads(result_path.read_text())
            page.update({"outcome": res["outcome"], "http_status": res.get("status"), "final_url": res.get("final"),
                         "requests": res.get("requests"), "note": res.get("note")})
            if res["outcome"] == "scanned":
                html = (outdir / f"{n:03d}.html").read_text(encoding="utf-8")
                page.update(score(html))
                page["axe_version"] = res.get("axe")
                these = rule_rows(row["url"], res.get("violations", []))
                page.update(tally(these))
                rules.extend(these)
        pages.append(page)
    USABILITY_DIR.mkdir(parents=True, exist_ok=True)
    for name, fields, rows in (("pages", PAGE_FIELDS, pages), ("rules", RULE_FIELDS, rules)):
        with open(USABILITY_DIR / f"{name}_{date}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows([{k: ("" if v is None else v) for k, v in r.items()} for r in rows])
    done = sum(p["outcome"] == "scanned" for p in pages)
    print(f"{done} of {len(pages)} pages scanned, {len(rules)} failed rules -> {USABILITY_DIR}")


if __name__ == "__main__":
    mode, *args = sys.argv[1:]
    robots(*args) if mode == "robots" else score_all(*args)
