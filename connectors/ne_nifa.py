"""Nebraska Investment Finance Authority connector: Communities for Housing (C4H), the one NIFA program a local government
applies to (2026-12-01).

Source: https://www.nifa.org, Apache, a hosted CMS with no generator tag; one GET per page in `PAGES`, 3 s apart. Its
robots.txt disallows `ClaudeBot` and `Amazonbot` and, for `*`, only `/archive/*`: under the robots rule of 2026-12-01 (the
registry's reader is bound by `*` and by groups that name it, not by a group for an AI-training crawler) the page is read.
The title is the `h1` in the hero banner; the text is `div#column2 .text` (the contact and the reservation-of-rights notice
are `address` elements, which are not read). Status table and field mapping are the agency-page table in
`connectors/hand_list.py`; three readings are local: the list of lead organizations under the "Eligible Applicant:"
paragraph (`ELIGIBLE_RE`), "APPLICATION CYCLE CLOSED AUGUST 15, 2025" as the past cycle's deadline (`CYCLE_CLOSED_RE`, the
ARDOT reading) and "Matching Requirement: 1:1 match" as a required match (`MATCH_LINE_RE`). Left out: the closed Housing
Study and Outreach Partnership grants, the Native American Community Impact Grant (tribal housing entities and nonprofits),
the Workforce Housing Match Programs (nonprofits), LIHTC, AHTC and CRANE (developers), bonds, mortgages and the Beginning
Farmer loan. See docs/connectors/nebraska.md, "NIFA (2026-12-01)".
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from connectors.hand_list import (
    PARTNER_LINE_RE,
    YEAR_RE,
    AgencyPageConnector,
    all_sentences,
    applicant_tags,
    blocks_from,
    clause_cut,
    first_date,
    sentences,
    soup,
)
from connectors.sam_assistance_listings import clean
from pipeline.models import RawRecord

CONNECTOR = "ne_nifa"
BASE = "https://www.nifa.org"
AGENCY = "Nebraska Investment Finance Authority"
AGENCY_CODE = "NE-NIFA"
CATEGORY_LABEL = "housing"
BODY_SELECTOR = "div#column2 .text"     # a `div` on C4H, an `article` on the older program pages
LABEL_MAX_CHARS = 90

PAGES: dict[str, str] = {
    "c4h": "/community-collaboration/c4h",
}
# telephone numbers and e-mail addresses; the guidelines button ("2025 Program Guidelines", a PDF)
DROP_RE = re.compile(r"\(\d{3}\)\s?\d{3}-\d{4}|\b\d{3}[-.]\d{3}[-.]\d{4}\b|@nifa\.org|^\d{4} Program Guidelines$", re.I)
# "Eligible Applicant: A Nebraska community with an identified lead organization. The lead organization can be one of the
# following:" heads the list of lead organizations (the shared label regex knows "Eligible Applicants", and a heading, not
# this paragraph).
ELIGIBLE_RE = re.compile(r"^Eligible Applicants?:", re.I)
# "APPLICATION CYCLE CLOSED AUGUST 15, 2025": the past cycle's deadline (ARDOT's "application cycle closed on <date>").
CYCLE_CLOSED_RE = re.compile(r"\bapplication cycle closed\b", re.I)
# The shared date reader wants "August", not "AUGUST": the date is read from a copy with capitalised words title-cased; the
# stored sentence keeps the page's own words.
CAPS_RE = re.compile(r"\b[A-Z]{3,9}\b")
# "Matching Requirement: 1:1 match"
MATCH_LINE_RE = re.compile(r"^Matching Requirement:\s*\d+\s*:\s*\d+\s+match\b", re.I)


def parse_page(page_html: str) -> dict[str, Any]:
    """title (the hero's `h1`) and the blocks of `div#column2 .text`."""
    doc = soup(page_html)
    h1 = doc.find("h1")
    title = clean(h1.get_text(" ")) if h1 else ""
    body = doc.select_one(BODY_SELECTOR)
    if body is None:
        return {"title": title, "blocks": []}
    return {"title": title, "blocks": blocks_from(body, ["h2", "h3", "h4", "h5", "p", "li"], drop_re=DROP_RE,
                                                  bold_max=LABEL_MAX_CHARS)}


def closed_date(sentence: str) -> date | None:
    return first_date(CAPS_RE.sub(lambda m: m.group(0).title(), sentence))


def eligible_lines(blocks: list[tuple[str, str]]) -> list[str]:
    """The "Eligible Applicant:" paragraph's sentences and the list items right after it."""
    for i, (kind, text) in enumerate(blocks):
        if kind == "p" and ELIGIBLE_RE.search(text):
            items = []
            for k, t in blocks[i + 1:]:
                if k != "li":
                    break
                items.append(t)
            return sentences(text) + items
    return []


class NeNifa(AgencyPageConnector):
    CONNECTOR = CONNECTOR
    BASE = BASE
    AGENCY = AGENCY
    AGENCY_CODE = AGENCY_CODE
    JURISDICTION = "NE"
    CATEGORY_LABEL = CATEGORY_LABEL
    PAGES = PAGES
    DELAY_S = 3.0

    def parse_page(self, page_html: str) -> dict[str, Any]:
        return parse_page(page_html)

    def fields(self, raw: RawRecord, today: date) -> dict[str, Any]:
        """The agency-page table, plus the lead-organization list, the closed cycle's date and the match line."""
        out = super().fields(raw, today)
        blocks = [tuple(b) for b in raw.payload["page"].get("blocks", [])]
        sents = all_sentences(blocks)
        lines = eligible_lines(blocks)
        lines += [s for s in (out["eligibility_text"].split("\n") if out["eligibility_text"] else []) if s not in lines]
        out["eligibility_text"] = "\n".join(lines) or None
        out["applicant_types"] = applicant_tags([clause_cut(line) for line in lines if not PARTNER_LINE_RE.search(line)])
        if out["status"] == "unknown" and out["closes_at"] is None and not out["closes_at_text"]:
            closed = next((s for s in sents if CYCLE_CLOSED_RE.search(s) and YEAR_RE.search(s) and closed_date(s)), None)
            if closed:
                out.update(closes_at=closed_date(closed), closes_at_text=closed)
        if out["match_required"] is None and any(MATCH_LINE_RE.search(t) for _, t in blocks):
            out["match_required"] = True
        return out


SITE = NeNifa()
fetch = SITE.fetch
normalize = SITE.normalize
resolve_missing = SITE.resolve_missing
