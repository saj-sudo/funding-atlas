"""Arkansas Department of Transportation connector: the Local Programs Division's programs a city or county applies to
(2026-12-01).

Source: https://ardot.gov, the state's WordPress build (Hello Elementor, the child theme Agriculture and Outdoor Recreation
run), behind Cloudflare; one GET per page in `PAGES`, 10 s apart (the robots file's `Crawl-delay: 10`). Its robots.txt
disallows `ClaudeBot` and thirty other training crawlers and allows `*` (only site search and `/wp-json/` refused): under the
robots rule of 2026-12-01 (the registry's reader is bound by `*` and by groups that name it, not by a group for an
AI-training crawler) the pages are read. Page reader in `connectors/arkansas_wordpress.py`; status table and field mapping
are the agency-page table in `connectors/hand_list.py`. Four records, one page each: the Transportation Alternatives
Program (Safe Routes to School is folded into it on ARDOT's page), the Recreational Trails Program, the Local Bridge Program
and the Intersection Improvement Program. Local readings: the news block's links and the winners' kickoff meeting dropped,
the summary taken under "Program Information", TAP's "Eligible Sponsors" list, the sentences in which the bridge and
intersection pages name their applicants, "application cycle closed on <date>" as the past round's deadline and "can request
this funding at any time" as open and rolling. Left out: FLAP (applied for at FHWA), Economic Development Funding (not
applied for), ACTSEP, TRWD and NEVI (no local applicant), State Aid (formula), the transit pages (a call for Saj).
See docs/connectors/arkansas.md, "ARDOT (2026-12-01)".
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from connectors import arkansas_wordpress as aw
from connectors.hand_list import (
    PARTNER_LINE_RE,
    YEAR_RE,
    all_sentences,
    applicant_tags,
    clause_cut,
    first_date,
    summary_for,
)
from pipeline.models import RawRecord

CONNECTOR = "ar_ardot"
BASE = "https://ardot.gov"
AGENCY = "Arkansas Department of Transportation"
AGENCY_CODE = "AR-ARDOT"
CATEGORY_LABEL = "transportation"
_LOCAL = "/divisions/local-programs/local-funding-opportunities"
PAGES: dict[str, str] = {
    "tap": f"{_LOCAL}/transportation-alternatives-program-tap/",
    "rtp": f"{_LOCAL}/recreational-trails-program/",
    "local-bridge": f"{_LOCAL}/local-bridge-program-lbp/",
    "iip": f"{_LOCAL}/iip/",
}
CATEGORY_LABELS = {"rtp": "parks and recreation"}
# TAP: "The program provides for an 80 percent federal share" (its page names FHWA only on the "FHWA Guidance" link, which
# is dropped); Local Bridge: "provides Federal-aid funding", "ARDOT will provide 90% Federal-aid funding"; IIP: "Projects are
# typically 80% Federal-aid, 10% State, and 10% Local match". The shared rule knows "funded with federal aid", not these. RTP
# names the Federal Highway Administration in its text and needs nothing here.
FUNDING_SOURCES = {"tap": "pass_through", "local-bridge": "pass_through", "iip": "pass_through"}

# The base's contact drops, plus the news block's lines that are not program text: the kickoff meeting for last round's
# winners ("2026 Awarded Projects Kickoff Meeting Registration Below", "Virtual – Tuesday, December 8, 2026 at 10:00 a.m."),
# the documents and links ("Sample Resolution", "2026 PowerPoint Presentation", "2015 Award List", RTP's "2023 Award Lis t",
# "FHWA Guidance", "To access and download forms, please click here .", "Link to Safe Routes to School Information"), and the
# bold "TAP Flyer" / "RTP Flyer" line that ends TAP's and RTP's pages (a PDF). The read stops at "Resources" (the base).
DROP_RE = re.compile(aw.DROP_RE.pattern
                     + r"|\bKickoff Meeting\b|^(?:Virtual|In Person)\s*[–-]|^Sample Resolution$|^Example Map$"
                     r"|^\d{4} (?:Application Information Webinar|PowerPoint Presentation|Questions and Answers)$"
                     r"|^\d{4} Award Lis\s?t$|^(?:ARDOT|FHWA) Guidance$|^To access and download forms\b|^Link to\b"
                     r"|^\w+ Flyer$", re.I)
# Every program page has a "Program Information" heading; the news block above it carries the cycle sentence and links.
SUMMARY_LABEL_RE = re.compile(r"^program information$", re.I)
# TAP: "Eligible Sponsors" heads its list of applicants (the shared label regex knows "Eligible Applicants").
SPONSORS_LABEL_RE = re.compile(r"^eligible sponsors$", re.I)
# Local Bridge: "A Local Public Agency (LPA) must make the funding request via letter to the ARDOT Director." and the
# ownership item "Owned by a county, town, township, city, municipality or other local agency, or federally recognized
# tribe." (the LPA that asks owns the bridge). IIP: "ARDOT's Intersection Improvement Program provides funds for projects in
# unincorporated areas and cities with less than 200,000 populations."
# IIP's next sentence, "Municipalities within the urbanized boundary of a federally designated Transportation Management Area
# must seek funding availabilities from the corresponding Metropolitan Planning Organization.", is kept with them for the
# reader but not tagged: it says who goes elsewhere. The shared tagger reads "projects in ... cities" as a place, not an
# applicant, so IIP carries no applicant tag (docs/connectors/arkansas.md).
OWN_APPLICANT_RE = re.compile(r"\bmust make the funding request\b|^Owned by a county\b|\bprovides funds for projects in\b"
                              r"|\bmust seek funding availabilities from\b", re.I)
NOT_TAGGED_RE = re.compile(r"\bmust seek funding availabilities from\b", re.I)
# TAP, RTP: "The 2026 TAP application cycle closed on Thursday, April 30, 2026 at 4:00 p.m. CDT."
CYCLE_CLOSED_RE = re.compile(r"\bapplication cycle closed on\b", re.I)
# IIP: "Eligible sponsors can request this funding at any time."
ANY_TIME_RE = re.compile(r"\bcan request this funding at any time\b", re.I)


class ArArdot(aw.ArAgency):
    CONNECTOR = CONNECTOR
    BASE = BASE
    AGENCY = AGENCY
    AGENCY_CODE = AGENCY_CODE
    CATEGORY_LABEL = CATEGORY_LABEL
    PAGES = PAGES
    DELAY_S = 10.0
    CATEGORY_LABELS = CATEGORY_LABELS
    FUNDING_SOURCES = FUNDING_SOURCES
    DROP_RE = DROP_RE

    def fields(self, raw: RawRecord, today: date) -> dict[str, Any]:
        """The agency-page table, plus ARDOT's summary, sponsor list, applicant sentences and two timing sentences."""
        out = super().fields(raw, today)
        blocks = [tuple(b) for b in raw.payload["page"].get("blocks", [])]
        sents = all_sentences(blocks)
        start = next((i + 1 for i, (kind, text) in enumerate(blocks) if kind == "label" and SUMMARY_LABEL_RE.search(text)), None)
        if start is not None:
            out["summary"] = summary_for(blocks[start:]) or out["summary"]
        sponsors = [text for kind, text in self.under(blocks, SPONSORS_LABEL_RE) if kind == "li"]
        lines = sponsors + (out["eligibility_text"].split("\n") if out["eligibility_text"] else [])
        lines += [s for s in sents if OWN_APPLICANT_RE.search(s) and s not in lines]
        out["eligibility_text"] = "\n".join(lines) or None
        out["applicant_types"] = applicant_tags([clause_cut(line) for line in lines
                                                 if not (PARTNER_LINE_RE.search(line) or NOT_TAGGED_RE.search(line))])
        if out["status"] == "unknown" and out["closes_at"] is None and not out["closes_at_text"]:
            closed = next((s for s in sents if CYCLE_CLOSED_RE.search(s) and YEAR_RE.search(s) and first_date(s)), None)
            any_time = next((s for s in sents if ANY_TIME_RE.search(s)), None)
            if closed:
                out.update(closes_at=first_date(closed), closes_at_text=closed)
            elif any_time:
                out.update(status="open", closes_at_text=any_time, rolling=True)
        return out

    @staticmethod
    def under(blocks: list[tuple[str, str]], label_re: re.Pattern[str]) -> list[tuple[str, str]]:
        """The blocks under the first label matching `label_re`, up to the next label."""
        out: list[tuple[str, str]] = []
        on = False
        for kind, text in blocks:
            if kind == "label":
                if on:
                    break
                on = bool(label_re.search(text))
            elif on:
                out.append((kind, text))
        return out


SITE = ArArdot()
fetch = SITE.fetch
normalize = SITE.normalize
resolve_missing = SITE.resolve_missing
