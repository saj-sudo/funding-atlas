"""Alabama Department of Economic and Community Affairs connector: the programs a city or county applies to (2026-12-01).

Source: https://adeca.alabama.gov, WordPress on Pantheon; one GET per page in `PAGES`, 3 s apart. Its robots.txt has one group,
`User-agent: ClaudeBot` / `Disallow: /`, and nothing for `*`: under the robots rule of 2026-12-01 (the registry's reader is bound
by `*` and by groups that name it, not by a group for an AI-training crawler) the pages are read. A program page is the `h1`
(in `header.entry-header`) and `div.entry-content`; the read stops at "Contact" and at the headings after which a page lists
vendor forms, grant administration or dated memos. Ten records from six pages: CDBG as its four funds (`SPLITS` at the `h3`
headings), LWCF, RTP, the State Energy Program's two FY27 retrofit rounds (`SPLITS` at the paragraphs that name them), ESG and
STOP VAWA. Status table and field mapping are the agency-page table in `connectors/hand_list.py`; three readings are local:
the sentences in which ADECA names an applicant in words the shared reader has no rule for (`OWN_APPLICANT_RE`), CDBG's
"Large City, Small City and County categories" read as kinds of applicant (`CITY_CATEGORY_RE`), and the Economic Development
Fund's "continuous funding cycle" as open and rolling (`CONTINUOUS_RE`). See docs/connectors/alabama.md, "ADECA (2026-12-01)".
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from connectors.hand_list import (
    PARTNER_LINE_RE,
    AgencyPageConnector,
    all_sentences,
    applicant_tags,
    blocks_from,
    clause_cut,
    soup,
    summary_for,
)
from connectors.sam_assistance_listings import clean
from pipeline.models import RawRecord

CONNECTOR = "al_adeca"
BASE = "https://adeca.alabama.gov"
AGENCY = "Alabama Department of Economic and Community Affairs"
AGENCY_CODE = "AL-ADECA"
CATEGORY_LABEL = "community development"
LABEL_MAX_CHARS = 90

PAGES: dict[str, str] = {
    "cdbg": "/cdbg/",
    "lwcf": "/lwcf/",
    "trails": "/trails/",
    "sep": "/sep/",
    "esg": "/esg/",
    "vawa": "/vawa/",
}
SPLITS = {
    # "Types of Program Funds": the four funds, each an `h3` (the list above them names the same four as `li`, not labels)
    "cdbg": [
        ("cdbg", "CDBG Competitive Fund", re.compile(r"^Competitive Fund$", re.I)),
        ("community-enhancement", "CDBG Community Enhancement Fund", re.compile(r"^Community Enhancement Fund$", re.I)),
        ("planning", "CDBG Planning Fund", re.compile(r"^Planning Fund$", re.I)),
        ("economic-development", "CDBG Economic Development Fund", re.compile(r"^Economic Development Fund\b", re.I)),
    ],
    # the FY27 rounds are named in paragraphs ("SEP FY27 Energy-Efficient Retrofits – deadline: ..."); the year is left out
    # of the names so that next year's round is the same record
    "sep": [
        ("sep", "SEP Energy-Efficient Retrofits", re.compile(r"^SEP FY\s?\d+ Energy-Efficient Retrofits(?! of Wastewater)", re.I)),
        ("wastewater", "SEP Energy-Efficient Retrofits of Wastewater Treatment Facilities",
         re.compile(r"^SEP FY\s?\d+ Energy-Efficient Retrofits of Wastewater", re.I)),
    ],
}
SPLIT_KINDS = {"sep": ("label", "p")}
# SEP: "SEP is federally funded by the U.S. Department of Energy" (the shared rule names FHWA, FEMA, HUD and NPS, not DOE);
# VAWA: a STOP formula grant under the federal Violence Against Women Act.
FUNDING_SOURCES = {"sep": "pass_through", "sep#wastewater": "pass_through", "vawa": "pass_through"}
CATEGORY_LABELS = {"lwcf": "parks and recreation", "trails": "parks and recreation", "sep": "energy",
                   "sep#wastewater": "energy", "esg": "housing", "vawa": "public safety"}
# A round's timing with no date: CDBG's "Applications deadlines are announced during the annual workshop in the first quarter
# of the year", VAWA's "A Request for Applications will usually be issued mid-summer". Kept as `closes_at_text`, status unknown.
YEARLESS_RE = re.compile(r"\bannounced during the annual workshop\b|\bRequest for Applications will usually be issued\b", re.I)
INLINE = ["strong", "b", "em", "i", "a", "span", "u"]
# telephone numbers and e-mail addresses; ESG's lines for people who need help ("call 211", the Continuum of Care list);
# SEP's "Rating Criteria" links
DROP_RE = re.compile(r"\(\d{3}\)\s?\d{3}-\d{4}|\b\d{3}-\d{3}-\d{4}\b|@adeca\.alabama\.gov|\bcall 211\b|^Continuums of Care Contacts$"
                     r"|^Rating Criteria$", re.I)
# "Contact" on every page; SEP's vendor forms and grant administration; ESG's memo list, whose first heading is the PY2026
# compliance workshop and whose dates are past rounds'
STOP_RE = re.compile(r"^(?:contact|documents required\b.*|grant administration|PY\d{4}\b.*)$", re.I)
# "Eligible Applicants (in Alabama only):", "Competitive categories are:": a short paragraph that ends in a colon heads a list
COLON_LABEL_RE = re.compile(r"^[^.]{3,60}:$")
# CDBG: "ADECA annually awards CDBG money for the Large City, Small City and County categories."
# RTP: "The RTP provides grant assistance to State and Federal agencies and local units of government for ..."
OWN_APPLICANT_RE = re.compile(r"\bawards CDBG money for the\b|\bprovides grant assistance to\b", re.I)
# "the Large City, Small City and County categories" are kinds of applicant, not a city named "Large City" (the shared tagger
# reads a capitalized word before "City" as one named city). Lower-cased before tagging; the stored text keeps the page's words.
CITY_CATEGORY_RE = re.compile(r"\b(Large|Small) City\b")
# A fund's ceiling line ("Grant Ceiling: $400,000") is not its summary.
NOT_SUMMARY_RE = re.compile(r"^(?:Grant Ceiling|Typical activities)\b", re.I)
# CDBG Economic Development Fund: "The program is available on a continuous funding cycle."
CONTINUOUS_RE = re.compile(r"\bavailable on a continuous funding cycle\b", re.I)


def parse_page(page_html: str) -> dict[str, Any]:
    """title (the `h1`) and the blocks of `div.entry-content`, up to the first heading in `STOP_RE`."""
    doc = soup(page_html)
    h1 = doc.find("h1")
    title = clean(h1.get_text(" ")) if h1 else ""
    body = doc.select_one("div.entry-content")
    if body is None:
        return {"title": title, "blocks": []}
    for li in body.find_all("li"):
        if not li.find(["ul", "ol"]):
            for tag in li.find_all(INLINE):
                tag.unwrap()
    blocks = blocks_from(body, ["h2", "h3", "h4", "p", "li"], stop_re=STOP_RE, drop_re=DROP_RE, bold_max=LABEL_MAX_CHARS)
    blocks = [("label" if kind == "p" and COLON_LABEL_RE.match(text) else kind, text) for kind, text in blocks]
    return {"title": title, "blocks": blocks}


class AlAdeca(AgencyPageConnector):
    CONNECTOR = CONNECTOR
    BASE = BASE
    AGENCY = AGENCY
    AGENCY_CODE = AGENCY_CODE
    JURISDICTION = "AL"
    CATEGORY_LABEL = CATEGORY_LABEL
    PAGES = PAGES
    DELAY_S = 3.0
    SPLITS = SPLITS
    SPLIT_KINDS = SPLIT_KINDS
    FUNDING_SOURCES = FUNDING_SOURCES
    CATEGORY_LABELS = CATEGORY_LABELS
    YEARLESS_RE = YEARLESS_RE

    def parse_page(self, page_html: str) -> dict[str, Any]:
        return parse_page(page_html)

    def fields(self, raw: RawRecord, today: date) -> dict[str, Any]:
        """The agency-page table, plus the sentences in which ADECA names the applicant in words the shared reader has no
        rule for, and the Economic Development Fund's continuous cycle."""
        out = super().fields(raw, today)
        blocks = [tuple(b) for b in raw.payload["page"].get("blocks", [])]
        sents = all_sentences(blocks)
        lines = out["eligibility_text"].split("\n") if out["eligibility_text"] else []
        lines += [s for s in sents if OWN_APPLICANT_RE.search(s) and s not in lines]
        out["eligibility_text"] = "\n".join(lines) or None
        out["applicant_types"] = applicant_tags([clause_cut(CITY_CATEGORY_RE.sub(r"\1 city", line)) for line in lines
                                                 if not PARTNER_LINE_RE.search(line)])
        if out["summary"] and NOT_SUMMARY_RE.search(out["summary"]):
            out["summary"] = next((text for kind, text in blocks if kind == "p" and text != out["summary"]
                                   and not NOT_SUMMARY_RE.search(text) and summary_for([(kind, text)])), None)
        if out["status"] == "unknown" and out["closes_at"] is None and not out["closes_at_text"]:
            s = next((s for s in sents if CONTINUOUS_RE.search(s)), None)
            if s:
                out.update(status="open", closes_at_text=s, rolling=True)
        return out


SITE = AlAdeca()
fetch = SITE.fetch
normalize = SITE.normalize
resolve_missing = SITE.resolve_missing
