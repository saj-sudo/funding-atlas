"""Check every burden quote against the text it cites, then write the record CSVs (roadmap 14.1,
`docs/burden/method.md`).

Reads the coding JSON (`<texts>/codes/batch_*.json`), the draw (`data/burden/sample_<date>.csv`) and the guide choices
(`data/burden/guides_<date>.csv`). A quote counts as found when, whitespace collapsed (and soft hyphens, non-breaking
spaces and curly quotes made plain), it is a substring of the file named by its `source` (page, guide or record). With
`--write`, and only when every quote is found, writes `data/burden/programs_<date>.csv` and `codes_<date>.csv`.

  uv run python scripts/burden_check.py TEXTS 2026-12-01 [--write]
"""

from __future__ import annotations

import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline.burden import BURDEN_DIR, CODE_FIELDS, CODES, ITEMS, PROGRAM_FIELDS  # noqa: E402

PLAIN = str.maketrans({"­": "", " ": " ", "‘": "'", "’": "'", "“": '"', "”": '"',
                       "–": "-", "—": "-", "•": "", "": ""})


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s).translate(PLAIN)
    return re.sub(r"\s+", " ", s).strip().lower()


def first_url(path: Path) -> str | None:
    """The address a saved text came from: its 'URL: ' line (the page's final address after redirects)."""
    if not path.exists():
        return None
    for line in path.read_text().splitlines()[:2]:
        if line.startswith("URL: "):
            return line[5:].strip()
    return None


def main(texts: str, day: str, write: bool) -> int:
    tdir = Path(texts)
    sample = list(csv.DictReader(open(BURDEN_DIR / f"sample_{day}.csv", encoding="utf-8")))
    guides = {int(r["n"]): r for r in csv.DictReader(open(BURDEN_DIR / f"guides_{day}.csv", encoding="utf-8"))}
    coded: dict[int, dict] = {}
    for f in sorted((tdir / "codes").glob("batch_*.json")):
        for entry in json.loads(f.read_text()):
            coded[int(entry["n"])] = entry
    cache: dict[Path, str] = {}
    misses, problems = [], []
    programs, codes = [], []
    for n, row in enumerate(sample, start=1):
        if n not in coded:
            print(f"SKIPPED {n:02d}: {guides[n]['note']}")
            continue
        entry = coded[n]
        guide_url = guides[n]["guide_url"] or None
        urls = {"page": first_url(tdir / f"{n:02d}.page.txt") or row["source_url"],
                "guide": guide_url, "record": row["source_url"]}
        for item in ITEMS:
            e = entry["items"].get(item)
            if e is None:
                problems.append(f"{n:02d} {item}: missing")
                continue
            code = e["code"]
            if code not in CODES:
                problems.append(f"{n:02d} {item}: bad code {code!r}")
                continue
            quote, source = (e.get("quote") or "").strip(), e.get("source") or ""
            if code != "not_stated":
                path = tdir / f"{n:02d}.{source}.txt"
                if source not in urls or not path.exists() or not quote:
                    problems.append(f"{n:02d} {item}: {code} with source {source!r} and quote {quote[:40]!r}")
                    continue
                if path not in cache:
                    cache[path] = norm(path.read_text())
                if norm(quote) not in cache[path]:
                    misses.append(f"{n:02d} {item} [{source}]: {quote[:120]}")
            value = e.get("value")
            codes.append({"source_connector": row["source_connector"], "source_id": row["source_id"], "item": item,
                          "code": code, "value": "" if value in (None, "") else value,
                          "quote": quote if code != "not_stated" else "",
                          "quote_url": (urls.get(source) or "") if code != "not_stated" else ""})
        programs.append({"source_connector": row["source_connector"], "source_id": row["source_id"],
                         "state": row["state"], "name": row["name"], "read_as": row["read_as"],
                         "funding_source": row["funding_source"], "source_url": row["source_url"],
                         "guide_url": guide_url or "", "read_on": day, "note": entry.get("note", "")})
    for p in problems:
        print("PROBLEM", p)
    for m in misses:
        print("MISS", m)
    found = sum(1 for c in codes if c["code"] != "not_stated") - len(misses)
    print(f"{len(programs)} programs coded; {found} quotes found, {len(misses)} not found; {len(problems)} problems")
    if write:
        if misses:
            print("not written: fix the misses first")
            return 1
        with open(BURDEN_DIR / f"programs_{day}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=PROGRAM_FIELDS)
            w.writeheader()
            w.writerows(programs)
        with open(BURDEN_DIR / f"codes_{day}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=CODE_FIELDS)
            w.writeheader()
            w.writerows(codes)
        print(f"wrote programs_{day}.csv and codes_{day}.csv")
    return 1 if misses else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], "--write" in sys.argv))
