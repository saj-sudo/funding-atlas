"""Load the hand-coded application burden index (roadmap 14.1, `docs/burden/method.md`) into the database.

The CSVs under `data/burden/` are the record: `programs_<date>.csv` (one row per coded program) and `codes_<date>.csv`
(one row per program and item). The latest pair by date is loaded; the tables are emptied first, so a reload is
idempotent and a corrected CSV replaces the old reading."""

from __future__ import annotations

import csv
from pathlib import Path

BURDEN_DIR = Path(__file__).resolve().parents[1] / "data" / "burden"
SCORED = ("sam_uei", "state_vendor", "portal_account", "audit", "match", "resolution", "letters",
          "pre_application", "plans_reports", "reimbursement")
ITEMS = SCORED + ("required_attachments", "ta_offered")
CODES = ("yes", "no", "not_stated")
PROGRAM_FIELDS = ["source_connector", "source_id", "state", "name", "read_as", "funding_source", "source_url",
                  "guide_url", "read_on", "note"]
CODE_FIELDS = ["source_connector", "source_id", "item", "code", "value", "quote", "quote_url"]


def latest(kind: str, folder: Path = BURDEN_DIR) -> Path | None:
    files = sorted(folder.glob(f"{kind}_*.csv"))
    return files[-1] if files else None


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load(conn, programs_csv: Path | None = None, codes_csv: Path | None = None) -> tuple[int, int]:
    """Replace burden_program and program_burden with the CSVs; returns (programs, codes)."""
    programs_csv = programs_csv or latest("programs")
    codes_csv = codes_csv or latest("codes")
    if programs_csv is None or codes_csv is None:
        return 0, 0
    programs = read_csv(programs_csv)
    codes = read_csv(codes_csv)
    conn.execute("DELETE FROM program_burden")
    conn.execute("DELETE FROM burden_program")
    conn.executemany(
        f"INSERT INTO burden_program ({', '.join(PROGRAM_FIELDS)}) VALUES ({', '.join('?' * len(PROGRAM_FIELDS))})",
        [[r[f] or None for f in PROGRAM_FIELDS] for r in programs])
    conn.executemany(
        f"INSERT INTO program_burden ({', '.join(CODE_FIELDS)}) VALUES ({', '.join('?' * len(CODE_FIELDS))})",
        [[float(r[f]) if f == "value" and r[f] else (r[f] or None) for f in CODE_FIELDS] for r in codes])
    conn.commit()
    return len(programs), len(codes)
