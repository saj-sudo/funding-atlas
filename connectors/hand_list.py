"""The hand-list base: what a connector built on a few hand-listed agency pages shares (milestone 12.1).

Seven connectors grew the same shape one agency at a time (`va_dcr`, `va_vdot`, `de_dnrec`, `de_dema`, `de_deldot`,
`de_dsha`, `md_mdot`): a dict of pages, one GET each with a pause between, a page read into `(kind, text)` blocks, the
lines under an eligibility label plus the sentences that say who may apply, one sentence that states the round, a
status rule over it, and a stored copy as the fallback when a page cannot be read. This module holds the parts that
were byte-identical across them and a class that walks the page dict; the regexes, the status table and the field
mapping stay in each agency's module, because those are what differ from one agency to the next and the gate for
this extraction was that every fixture's `record_hash` stays the same (`docs/connectors/hand_list.md`).

A new agency is a short module: constants, `PAGES`, a `parse_page` (which selector holds the body, which lines to
drop), two regexes (the label that heads the applicant list, the sentence that names an applicant) and `fields`.
The class's own `status_for` and `round_sentence` are the MDOT table (accepting with a date -> open while the date
is ahead; year-round -> open and rolling; awards announced or closed wording -> closed; nothing -> unknown) for an
agency that has not shown a reason to differ.

`va_vdot` (an index crawl) and `de_dema` (two fixed pages, no blocks) are not page dicts and use the helpers only.
"""

from __future__ import annotations

import re
import time
from datetime import date
from typing import Any

import httpx
from bs4 import BeautifulSoup, Comment, Tag

from connectors.grants_gov import parse_date
from connectors.maryland_drupal import NEGATION_RE, sentences
from connectors.sam_assistance_listings import clean
from connectors.text import applicant_types_for, funding_type_for, portal_categories
from pipeline.models import ApplicantTag, CategoryTag, Program, RawRecord

DELAY_S = 0.3
TIMEOUT_S = 30.0
USER_AGENT = "funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)"

_MONTHS = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
# "March 1, 2027"; the second also takes "March 1st, 2027" (DelDOT, MDOT). Which one a page gets is the module's call.
DATE_RE = re.compile(rf"\b{_MONTHS}\s+\d{{1,2}},?\s+\d{{4}}\b")
DATE_ORDINAL_RE = re.compile(rf"\b{_MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b")
_ORDINAL_RE = re.compile(r"(\d)(?:st|nd|rd|th)")

Blocks = list[tuple[str, str]]


# ---------- HTTP ----------

def client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_S, headers={"User-Agent": USER_AGENT}, follow_redirects=True)


def get(client: httpx.Client, url: str) -> str:
    """One page. Tests patch this name (`hand_list.get`); `HandListConnector.fetch` looks it up at call time."""
    r = client.get(url)
    r.raise_for_status()
    return r.text


# ---------- parsing (no I/O) ----------

def soup(page_html: str) -> BeautifulSoup:
    """The page with its HTML comments removed: agencies leave stale banners in them."""
    out = BeautifulSoup(page_html, "html.parser")
    for c in out.find_all(string=lambda s: isinstance(s, Comment)):
        c.extract()
    return out


def li_text(el: Tag) -> str:
    """A list item's own text, so a nested list is read as its own items; the whole item when it has no own text."""
    return clean(" ".join(el.find_all(string=True, recursive=False)) or el.get_text(" "))


BLOCK_TAGS = {"p", "div", "ul", "ol", "li", "table", "section", "nav", "h1", "h2", "h3", "h4", "h5", "h6"}


def own_text(el: Tag) -> str:
    """A block's text minus its nested blocks: SharePoint nests <p> inside <p>, <h2> inside <p> and <div class="row">
    inside <p>, so the outer element's full text would repeat every child and fuse a banner with the paragraphs after
    it."""
    parts = [str(c) if not isinstance(c, Tag) else ("" if c.name in BLOCK_TAGS else c.get_text(" ")) for c in el.children]
    return clean(" ".join(parts))


def is_label(el: Tag, text: str, bold_max: int | None) -> bool:
    """A heading, or (when `bold_max` is set) a short block that is entirely bold: the page's own way of labelling
    a list. `text` is the block's text as the caller read it."""
    if el.name in ("h2", "h3", "h4", "h5", "h6"):
        return True
    if bold_max is None:
        return False
    bold = el.find(["strong", "b"])
    return bool(text) and len(text) <= bold_max and bold is not None and clean(bold.get_text(" ")) == text


def blocks_from(content: Tag, tags: list[str], *, stop_re: re.Pattern[str] | None = None,
                drop_re: re.Pattern[str] | None = None, bold_max: int | None = None) -> Blocks:
    """(kind, text) in document order for the elements named in `tags`: kind `label` for a heading (or a bold-only
    block of at most `bold_max` characters), else the tag name. Empty text is skipped, a line matching `drop_re` is
    dropped (contacts), and a heading matching `stop_re` ends the read (a "Questions?" block)."""
    blocks: Blocks = []
    for el in content.find_all(tags):
        text = li_text(el) if el.name == "li" else clean(el.get_text(" "))
        if stop_re and el.name.startswith("h") and stop_re.match(text):
            break
        if not text or (drop_re and drop_re.search(text)):
            continue
        blocks.append(("label" if is_label(el, text, bold_max) else el.name, text))
    return blocks


def label_lines(blocks: Blocks, label_re: re.Pattern[str], applicant_re: re.Pattern[str], *,
                keep_kinds: tuple[str, ...] | None = None, keep_label: bool = False) -> list[str]:
    """The lines under a label that matches `label_re` (every kind, or only `keep_kinds`; the label itself when
    `keep_label`), and from every other block the sentences that match `applicant_re`, each once."""
    out: list[str] = []
    on = False
    for kind, text in blocks:
        if kind == "label":
            on = bool(label_re.search(text))
            if on and keep_label:
                out.append(text)
            continue
        if on and (keep_kinds is None or kind in keep_kinds):
            out.append(text)
            continue
        on = False
        for s in sentences(text):
            if applicant_re.search(s) and s not in out:
                out.append(s)
    return out


def first_sentence(blocks: Blocks, pattern: re.Pattern[str]) -> str | None:
    """The first sentence in the blocks that matches."""
    for _kind, text in blocks:
        for s in sentences(text):
            if pattern.search(s):
                return s
    return None


def first_p(blocks: Blocks) -> str | None:
    return next((t for k, t in blocks if k == "p"), None)


def last_date(text: str | None, date_re: re.Pattern[str] = DATE_RE) -> date | None:
    """The last full date in the text (a deadline sentence names the deadline last), ordinals folded."""
    dates = [parse_date(_ORDINAL_RE.sub(r"\1", m)) for m in date_re.findall(text or "")]
    dates = [d for d in dates if d]
    return dates[-1] if dates else None


def quote_lines(hand_quotes: dict[str, tuple[str, str, list[str]]], slug: str) -> list[str]:
    """Eligibility sentences quoted by hand from a document the page links, dated and attributed, so the record
    says where the words come from (the Illinois NOFO precedent). `slug -> (date read, source, lines)`."""
    read, source, lines = hand_quotes.get(slug, ("", "", []))
    return [f"{source}, read {read}: {line}" for line in lines]


def resolve_missing(source_id: str) -> dict[str, Any] | None:
    """A hand-listed page that could not be read: unknown, no request."""
    return {"status": "unknown"}


def applicant_tags(lines: list[str]) -> list[ApplicantTag]:
    """The shared tagger over every sentence of the lines, negated sentences dropped."""
    kept = [s for line in lines for s in sentences(line) if not NEGATION_RE.search(s)]
    return applicant_types_for(kept or None)


# ---------- the base ----------

class HandListConnector:
    """A dict of hand-listed pages, each read once a run. Subclasses set the constants and `PAGES`, implement
    `parse_page` and `fields`, and override `urls_for` (a slug with several pages) and `records_for` (a page with
    several programs, or a payload that carries more than the page) where the agency needs it."""

    CONNECTOR: str
    BASE: str
    AGENCY: str
    AGENCY_CODE: str
    JURISDICTION: str
    PAGES: dict[str, Any] = {}
    # Seconds between GETs; an agency whose robots.txt asks for a longer `Crawl-delay` (Nebraska DED: 3) sets its own.
    DELAY_S: float = DELAY_S

    # The default status table (MDOT's): a round sentence is picked in this order and judged by these.
    OPEN_RE = re.compile(r"\b(?:now )?accepting\b[^.]*\bapplications\b|\bapplications?\b[^.]*\b(?:are|is|will be|now) (?:open|accepted)\b", re.I)
    ROLLING_RE = re.compile(r"year-round|rolling basis", re.I)
    ANNOUNCED_RE = re.compile(r"\bawards?\b[^.]*\b(?:have|has) (?:now )?been announced\b|\bawards? (?:are|were) announced\b", re.I)
    CLOSED_RE = re.compile(r"\bclosed for applications\b|\b(?:is|are) (?:now )?closed\b|\bno longer accepting\b", re.I)
    DATE_RE = DATE_ORDINAL_RE

    # -- hooks --

    def urls_for(self, slug: str, spec: Any) -> list[str]:
        """The URLs a slug is read from; the default takes `spec` as a path under `BASE`."""
        return [self.BASE + spec]

    def get_page(self, client: httpx.Client, url: str) -> str:
        """One page's HTML; the default is the module's `get`, looked up at call time (tests patch `hand_list.get`)."""
        return get(client, url)

    def parse_page(self, page_html: str) -> dict[str, Any]:
        raise NotImplementedError

    def records_for(self, slug: str, spec: Any, pages: list[dict[str, Any]], count: int) -> list[tuple[str, dict[str, Any]]]:
        """(source_id, payload) for what a slug's pages hold; `count` is how many records the run has so far (a
        program without an id of its own is numbered by it). The default: one record, the page."""
        return [(slug, {"page": pages[0]})]

    def fields(self, raw: RawRecord, today: date) -> dict[str, Any]:
        """Every Program field the agency decides (name, source_url, funding_type, funding_source, match_required,
        status, opens_at, closes_at, closes_at_text, rolling, summary, eligibility_text, eligibility_structured,
        applicant_types, categories)."""
        raise NotImplementedError

    # -- the shared shape --

    def fetch(self, limit: int | None = None, prior: dict[str, dict[str, Any]] | None = None) -> list[RawRecord]:
        """Every page in `PAGES`, in order, a pause between GETs. A slug whose page cannot be read (an error, a timeout, a
        5xx) falls back to every stored record of that slug (`slug` or `slug#...`), or is skipped; a page the site says is
        gone (404, 410) is skipped, so its records go missing. Stops once `limit` records exist."""
        prior = prior or {}
        records: list[RawRecord] = []
        self.last_fallbacks: list[tuple[str, str, int]] = []   # (slug, why, records served from the stored copy)
        first = True
        with client() as c:
            for slug, spec in self.PAGES.items():
                if limit and len(records) >= limit:
                    break
                pages: list[dict[str, Any]] = []
                try:
                    for url in self.urls_for(slug, spec):
                        if not first:
                            time.sleep(self.DELAY_S)
                        first = False
                        pages.append(self.parse_page(self.get_page(c, url)))
                except httpx.HTTPError as e:
                    # A page the site says is gone (404, 410) is not a bad day: its records go missing, so the run
                    # counts them and they read `unknown`, instead of a stored copy passing as read (ct_demhs, 2026-12-01).
                    if isinstance(e, httpx.HTTPStatusError) and e.response.status_code in (404, 410):
                        continue
                    stored = [RawRecord(source_connector=self.CONNECTOR, source_id=sid, payload=p)
                              for sid, p in prior.items() if sid == slug or sid.startswith(slug + "#")]
                    why = str(e.response.status_code) if isinstance(e, httpx.HTTPStatusError) else type(e).__name__
                    self.last_fallbacks.append((slug, why, len(stored)))
                    records += stored
                    continue
                for sid, payload in self.records_for(slug, spec, pages, len(records)):
                    records.append(RawRecord(source_connector=self.CONNECTOR, source_id=sid, payload=payload))
        return records[:limit] if limit else records

    def resolve_missing(self, source_id: str) -> dict[str, Any] | None:
        return resolve_missing(source_id)

    def normalize(self, raw: RawRecord, today: date | None = None) -> Program:
        return Program(
            source_connector=self.CONNECTOR,
            source_id=raw.source_id,
            external_number=None,
            level="state",
            jurisdiction=self.JURISDICTION,
            administering_agency=self.AGENCY,
            agency_code=self.AGENCY_CODE,
            amount_min=None,
            amount_max=None,
            match_pct=None,
            alns=[],
            **self.fields(raw, today or date.today()),
        )

    # -- the default status table --

    def round_sentence(self, blocks: Blocks) -> str | None:
        """The first sentence that states the round: accepting with a date, then accepting at all (year-round
        included), then awards announced, then closed."""
        sents = [s for _, text in blocks for s in sentences(text)]
        for rule in (lambda s: self.OPEN_RE.search(s) and not NEGATION_RE.search(s) and self.DATE_RE.search(s),
                     lambda s: self.OPEN_RE.search(s) and not NEGATION_RE.search(s),
                     lambda s: self.ANNOUNCED_RE.search(s),
                     lambda s: self.CLOSED_RE.search(s)):
            hit = next((s for s in sents if rule(s)), None)
            if hit:
                return hit
        return None

    def closes_at_for(self, sentence: str | None) -> date | None:
        """The last date in the round sentence, read with the class's date regex."""
        return last_date(sentence, self.DATE_RE)

    def status_for(self, sentence: str | None, closes_at: date | None, today: date) -> tuple[str, bool | None]:
        """(status, rolling) from the round sentence."""
        if not sentence:
            return "unknown", None
        if self.OPEN_RE.search(sentence) and not NEGATION_RE.search(sentence):
            if closes_at:
                return ("open" if closes_at >= today else "unknown"), None
            if self.ROLLING_RE.search(sentence):
                return "open", True
            return "open", None
        if self.ANNOUNCED_RE.search(sentence) or self.CLOSED_RE.search(sentence):
            return "closed", None
        return "unknown", None



# ---------- the agency-page table (Vermont 12.6a, moved here when Connecticut 12.6b reused it) ----------
#
# A state whose agencies share one CMS gets a base of its own (a page reader and constants: `vermont_drupal.py`,
# `connecticut_portal.py`); the status table, the applicant reader and the field mapping below are what two such
# states share. docs/connectors/vermont.md and docs/connectors/connecticut.md give the reasons for each rule.

# Abbreviated months, with or without the period ("Nov. 13, 2026", Missouri State Parks 12.6f), are read too.
_MONTH_ABBR = r"(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)\.?"
AGENCY_DATE_RE = re.compile(rf"\b(?:{_MONTHS}|{_MONTH_ABBR})\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}\b|\b\d{{1,2}}/\d{{1,2}}/\d{{4}}\b")
_ABBR_FULL = {"jan": "January", "feb": "February", "mar": "March", "apr": "April", "jun": "June", "jul": "July", "aug": "August",
              "sep": "September", "sept": "September", "oct": "October", "nov": "November", "dec": "December"}
_ABBR_RE = re.compile(r"\b(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sept|Sep|Oct|Nov|Dec)\.?(?=\s+\d)")
# The words a deadline sits next to: "due", "deadline", "submitted by" (Connecticut DEEP: "Applications must be
# submitted by November 6, 2026"), and "through" only in a sentence that says applications are being accepted
# ("Through December 4, 2026, the Department is currently accepting applications"), never a grant term's "through".
# Missouri State Parks (12.6f): "must be postmarked on or before Nov. 13, 2026" and "must be submitted to the Division ... by
# June 30, 2027" (the second needs an application in its sentence, like "submitted by").
DUE_RE = re.compile(r"\b(?:due|deadline|submitted by|postmarked)\b|\bsubmitted\s+to\b[^.]{0,80}?\bby\b|\bthrough\b(?=[^.]*\baccepting\b)"
                    # Nebraska DED (12.6g): CCCFF's "Pre-Application Period Closes: 1/15/2027", HOME's "Close Date: 6/1/2026"
                    r"|\bcloses?\s*:|\bclose date\b", re.I)
NOT_DEADLINE_RE = re.compile(r"\b(?:closeout|close-out|report(?:s|ing)?|grant term|implementation period|reimbursement)\b", re.I)
OPENS_RE = re.compile(r"\bapplications?\s+opens?\b|\bpre-applications?\s+open\b|\bopen(?:s)?\s+(?:on|by)\b"
                     # Nebraska DED (12.6g): "Pre-Application Period Opens: 1/1/2027", "Open Date: 10/27/2025"
                     r"|\bperiod\s+opens?\b|\bopen date\b"
                     # Arkansas Outdoor Recreation (12.6h): "Opens: May 1, 2026 Due: August 28, 2026"
                     r"|\bopens\s*:", re.I)
AGENCY_OPEN_RE = re.compile(r"\b(?:is|are)\s+now\s+open\b|\bnow\s+accepting\b|\baccepting\s+applications\b"
                            r"|\b(?:is|are)\s+(?:now\s+)?being\s+accepted\b"   # Kentucky ARC: "Pre-applications ... are being accepted"
                            r"|\b(?:is|are)\s+currently\s+open\b"   # Missouri DED (12.6e): "The Emergency Cycle is currently open."
                            r"|\bapplication period is open\b"   # Missouri DNR's banner heading on every program page
                            # Nebraska DWEE (12.6g): the energy pages' labelled status line, "Status: Program open."
                            r"|\bstatus:\s*(?:program\s+)?open\b", re.I)
AGENCY_CLOSED_RE = re.compile(r"\b(?:is|are)\s+(?:now\s+|currently\s+)?closed\b|\bclosed\s+for\s+applications\b|\bno\s+longer\s+accepting\b"
                              # Missouri State Parks (12.6f): "We are not accepting applications for ... grants at this time."
                              r"|\bnot\s+(?:currently\s+)?accepting\s+"
                              # Arkansas HSGP (12.6h): "At this time, the AR HSGP is not accepting additional applications."
                              r"(?:(?:additional|new)\s+)?applications\b", re.I)
# "submitted by" is a deadline only in a sentence about applications: NDDOT's TA page has "final plans, permits,
# certifications, etc., need to be completed and submitted by January 1, 2028" (a construction milestone, 12.6c).
# Arkansas ADEM (12.6h): the state's Hazard Mitigation Grant Program takes "Notices of Intent (NOI's) May 26, 2026 through
# June 15, 2026", its application stage.
APPLICATION_RE = re.compile(r"\bapplications?\b|\bnotices?\s+of\s+intent\b", re.I)
# A deadline's date sits next to its word; a date further off in the sentence is another fact.
NEAR_CHARS = 40

ELIGIBILITY_LABEL_RE = re.compile(r"\bapplicant eligibility\b|\bwho (?:is|are|may be) eligible\b|\bwho (?:can|may) apply\b"
                                  r"|\beligible applicants\b"
                                  # North Dakota (12.6c): NDDOT's "Eligible Project Applicants"; Parks' "The following
                                  # entities are eligible to apply:" over a list.
                                  r"|\beligible project applicants\b|\bentities are eligible\b"
                                  # Kentucky (12.6d): KIA's bare "Eligibility:" label over the loan fund's conditions.
                                  r"|^eligibility:?$"
                                  # Missouri (12.6e): DED's "Do I Qualify?" tab is its eligibility section.
                                  r"|^do i qualify\??$"
                                  # Nebraska DWEE (12.6g): "Who's Eligible" heads the waste pages' answer, "What communities are
                                  # considered for these grants?" the drinking water planning grants'.
                                  r"|\bwho['\u2019]s eligible\b|\bwhat communities are considered\b", re.I)
APPLICANT_SENTENCE_RE = re.compile(
    r"\beligible applicants?\b|\beligibility\b[^.]*\blimited to\b|\b(?:funds?|funding|grants?)\b[^.]*\bavailable to\b"
    r"|\bloans?\s+(?:are|is)\s+made\s+available\s+to\b"
    r"|\b(?:grant|grants|grant funding|funding)\s+to\s+municipalit|\bmay apply\b|\beligible to (?:apply|submit)\b"
    r"|\b(?:is|are) eligible for funding\b|\bfor local municipalities\b"
    # Connecticut (12.6b): "accepting applications from municipalities", "Applicants must be a municipality",
    # "only available to Connecticut towns and cities", "State funds to urbanized area municipal governments",
    # "grants-in-aid to towns", "enables municipalities ... to apply", "sub-entities able to apply".
    r"|\baccept(?:s|ing) applications from\b|\bapplicants? must be\b|\b(?:is|are) (?:only )?available to\b"
    # 12.10: loans as well as grants (Mississippi MDA's "provides loans to municipalities", Florida DEP's "loans to local
    # governments", South Carolina RIA's "loans are made available to"; three 12.9 modules carried a copy)
    r"|\b(?:funds?|funding|grants?(?:-in-aid)?|loans?)\s+to\s+(?:[\w-]+\s+){0,3}"
    r"(?:municipal\w*|towns?|cities|count(?:y|ies)|local governments?)\b"
    r"|\benables?\b[^.]*\bto apply\b|\bable to apply\b|\bserves? as the sub-?applicant\b"   # FEMA: a town is the sub-applicant
    # North Dakota (12.6c): Commerce's "Eligible Entities – City, County, ..." (a line that starts with it: SLCGP quotes a
    # statute's "award grants to eligible entities"), NDDOT's "This program is open to non-oil
    # townships", "projects identified by political subdivisions" and "an opportunity for cities with a population of
    # over 5,000", DES's "FEMA provides supplemental aid to state, local, tribal ...".
    r"|^eligible entities\b|\bprogram is open to\b|\bprojects identified by\b"
    r"|\bopportunity for (?:[\w-]+\s+){0,2}(?:cities|counties|towns|townships|municipal\w*)\b"
    r"|\bprovides?\s+(?:\w+\s+)?(?:aid|resources) to\b"   # Missouri SEMA's EMPG: "provides resources to the State ... and local government emergency management agencies"
    r"|\beligible jurisdictions\b[^.]*\bmay submit\b"   # ND HMGP: "All eligible jurisdictions ... may submit" (10.6)
    # Kentucky (12.6d): DLG's "Who can Apply: ..." line on every CDBG, DRA and ARC page.
    r"|^who (?:can|may) apply\b"
    # Missouri State Parks (12.6f): LWCF's "Grants can be awarded to any local government, city, county or public school district."
    r"|\bgrants?\s+can be awarded to\b"
    # Missouri (12.6e): DNR's "Eligible recipients include the following:" over the list of who may apply (EECBG, Energy Loans).
    r"|\beligible recipients\b"
    # Nebraska DED (12.6g): SBDF's "Local governments and Nebraska nonprofits are eligible." (a sentence that names a kind of
    # local government and ends on "are eligible", no "to apply" after it).
    r"|\b(?:governments?|municipalit(?:y|ies)|cities|towns|villages|count(?:y|ies))\b[^.]*\b(?:is|are) eligible\s*\.?\s*$"
    # Nebraska DWEE (12.6g): Section 319's "Funding is distributed to local governments, educational institutions, ..." and
    # the school energy loans' "K-12 public schools can now apply for low-interest loans".
    r"|\b(?:funds?|funding|grants?)\b[^.]*\bdistributed to\b|\bcan now apply\b"
    # Arkansas ADEM (12.6h): "All NOI's must be submitted by local governments or non-profit organizations."
    r"|\bsubmitted by\s+(?:[\w-]+\s+){0,2}(?:local governments?|municipal\w*|cities|towns|count(?:y|ies)|political subdivisions)\b"
    # Arkansas Rural Services (12.6h): "Applicants from incorporated towns of less than 3,000 in population and unincorporated
    # rural areas are eligible for up to $15,000 in matching funds"
    r"|^applicants from\s+(?:[\w-]+\s+){0,2}(?:towns?|cities|municipal\w*|count(?:y|ies)|communities)\b"
    # South Dakota DOT (12.6i): "The Industrial Park grants will be made to any local unit of government ..."
    r"|\b(?:grants?|funds?|loans?)\s+(?:will|shall|may|are)\s+be\s+(?:made|awarded|given)\s+to\b"
    # South Dakota GOED (12.6i): "Local governments interested in funding through this program should work with ..."
    r"|^(?:local governments?|municipalities|cities|towns|counties)\s+interested in\b"
    # South Dakota DOT (12.6i): "Community Access Grants are state funds for towns less than 5,000 in population"
    r"|\b(?:funds?|grants?)\s+for\s+(?:towns?|cities|municipalities|counties)\b"
    # South Dakota DOT (12.6i): "in order to be eligible for a BIG grant, a county must impose a wheel tax"
    r"|\bto be eligible\b[^.]*,\s*(?:a|the|each)\s+(?:county|city|town|township|municipality)\s+must\b"
    # South Dakota DANR (12.6i): "Be sponsored by one of the following entities: a special purpose district ...; a
    # municipality, county, or township; ..."
    r"|\bsponsored by one of the following\b", re.I)
SHORT_ITEM = 160
YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")
FEDERAL_RE = re.compile(
    r"\bFederal Highway Administration\b|\bFHWA\b|\bFEMA\b|\bFederal Emergency Management Agency\b|\bHUD\b"
    r"|\bHousing and Urban Development\b|\bNational Park Service\b|\bfederally[- ]funded\b"
    r"|\bfunded with federal aid\b", re.I)   # NDDOT's Urban Grant Program (12.6c)
FUNDING_SOURCE_RE = re.compile(r"^funding source:", re.I)
FEDERAL_LINE_RE = re.compile(r"\bfederal\b|\bFHWA\b|\bFEMA\b|\bHUD\b|\bNational Park Service\b|\bEnvironmental Protection Agency\b|\bEPA\b", re.I)
# "serve as the sub-applicant on behalf of homeowners or businesses" (Connecticut HMGP): whoever an applicant applies on
# behalf of benefits, and does not apply; the clause is cut before tagging (the stored text keeps it).
ON_BEHALF_RE = re.compile(r"\bon behalf of\b[^.;]*", re.I)
# Missouri DNR (12.6e): "Counties, incorporated cities and towns, ... and political subdivisions that are not owned by the
# federal government" defines the applicants, and its "not" would drop the whole line; and "...a plan to provide safe
# drinking water to a group of households" names who the project serves, not who applies. Both clauses are cut before
# tagging (the stored text keeps them).
NOT_FEDERAL_RE = re.compile(r"\b(?:that|which) are not owned by (?:the )?federal government\b", re.I)
BENEFICIARY_RE = re.compile(r"\bprovide\b[^.;]*?\bto (?:a group of )?(?:households|homeowners|residents)\b[^.;]*", re.I)
# "governmental organizations other than state agencies are eligible" (Missouri scrap tire grants) excludes the state; it
# does not name it.
OTHER_THAN_STATE_RE = re.compile(r"\bother than (?:the )?state\b[^.;,]*", re.I)
# "Every Nebraska county or incorporated municipality not designated as a CDBG Entitlement Community is eligible to
# apply" (Nebraska DED, 12.6g): the carve-out defines the applicants and its "not" would drop the whole line. Cut
# before tagging; the stored text keeps it.
NOT_DESIGNATED_RE = re.compile(r"\bnot designated as\b[^.;]*?(?=\s+(?:is|are)\b|[.;]|$)", re.I)
# "cities and counties may apply for projects that will benefit non-profit groups, for-profit companies, or LMI persons"
# (Arkansas CDBG, 12.6h): who a project benefits does not apply. Cut before tagging; the stored text keeps it.
BENEFITS_RE = re.compile(r"\bprojects?\s+(?:that|which)\s+(?:will\s+)?benefit\b[^.;]*", re.I)
# "grants will be made to any local unit of government for the development of new or expanded agri-business industries",
# "state funds for towns ... and are for the construction or reconstruction of major streets ... schools, hospitals"
# (South Dakota DOT, 12.6i): what the money builds is not who applies. Cut before tagging; the stored text keeps it.
# "The Agri-Business grants will be made to any local unit of government" (South Dakota DOT, 12.6i): the program's name as
# the subject is not an applicant. Cut before tagging.
SUBJECT_NAME_RE = re.compile(r"^the\s+(?:[\w-]+\s+){1,3}?grants?\s+(?=(?:will|shall|may|are|is)\s+(?:be\s+)?(?:made|awarded|given|available)\b)", re.I)
PURPOSE_RE = re.compile(r"\b(?:(?:and\s+)?(?:are|is)\s+)?for\s+the\s+(?:development|construction|reconstruction|purchase|renovation)(?:\s+or\s+\w+)?\s+of\b[^.;]*", re.I)
# "Non-profits and private sector entities may partner with an eligible applicant" (Kentucky CMAQ): a partner, not an
# applicant; the sentence stays in the stored text and is not tagged.
PARTNER_LINE_RE = re.compile(r"\bmay partner with\b", re.I)
MATCH_RE = re.compile(r"\bmatch(?:ing)?\b[^.]*\brequired\b|\brequire[sd]?\b[^.]*\bmatch\b", re.I)
# Georgia DCA (12.10, lifted from `ga_dca`): "Grants up to $500,000 ... - no matching funds required." Any such line
# leaves the field unknown, since a page that says it once usually requires a match above some size.
MATCH_NOT_RE = re.compile(r"\bno match(?:ing)?\b|\bmatch (?:is )?not required\b", re.I)


def clause_cut(line: str) -> str:
    """The line with the clauses that name a beneficiary, or define an applicant by what it is not, cut before tagging."""
    line = SUBJECT_NAME_RE.sub("", PURPOSE_RE.sub("", BENEFITS_RE.sub("", line)))
    return NOT_DESIGNATED_RE.sub("", OTHER_THAN_STATE_RE.sub("", BENEFICIARY_RE.sub("", NOT_FEDERAL_RE.sub("", ON_BEHALF_RE.sub("", line)))))


def all_sentences(blocks: Blocks) -> list[str]:
    return [s for _, text in blocks for s in sentences(text)]


def _date(text: str) -> date | None:
    return parse_date(_ABBR_RE.sub(lambda m: _ABBR_FULL[m.group(1).lower()], _ORDINAL_RE.sub(r"\1", text)))


def first_date(text: str) -> date | None:
    for m in AGENCY_DATE_RE.finditer(text):
        d = _date(m.group(0))
        if d:
            return d
    return None


_FULL_DATE = rf"{_MONTHS}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}"
# "Applications Accepted: Dates are April 1, 2026 - September 1, 2026" (Kentucky DLG, every CDBG page): a window with no
# deadline word, read only when the sentence is about applications and no deadline word was found anywhere.
# Louisiana OCD (12.10, lifted from `la_ocd`): "open from November 2, 2026, through February 26, 2027", a comma after the
# first year.
RANGE_RE = re.compile(rf"({_FULL_DATE}),?\s*(?:-|\u2013|\u2014|to|through)\s*({_FULL_DATE})", re.I)


def application_range(sents: list[str]) -> tuple[str, date, date] | None:
    """The first application window in the sentences. A range inside parentheses qualifies something else: Missouri
    State Parks' bus grant is due "by May 14, 2027, for field trips planned for the 2026-2027 school year (July 1,
    2026, to June 30, 2027)" (12.10, when the window began to allow a comma after the first year)."""
    for s in sents:
        m = RANGE_RE.search(s)
        if m and s[:m.start()].count("(") > s[:m.start()].count(")"):
            continue
        if m and APPLICATION_RE.search(s) and not NOT_DEADLINE_RE.search(s):
            start, end = _date(m.group(1)), _date(m.group(2))
            if start and end:
                return s, start, end
    return None


# "Fiscal Year 2027 Deadlines are: Cycle I - August 13, 2026 Cycle II - March 11, 2027" (Arkansas Rural Services, 12.6h):
# a plural deadline word over a list of cycles. The cycle still ahead is the deadline; once every cycle has passed, the last.
CYCLES_RE = re.compile(r"\bdeadlines\s+(?:are|is)?\s*:?", re.I)


def cycle_deadline(s: str, today: date | None) -> date | None:
    m = CYCLES_RE.search(s)
    if not m or today is None:
        return None
    dates = [d for d in (_date(x.group(0)) for x in AGENCY_DATE_RE.finditer(s, m.end())) if d]
    if len(dates) < 2:
        return None
    return next((d for d in dates if d >= today), dates[-1])


def deadline(sents: list[str], today: date | None = None) -> tuple[str | None, date | None]:
    """The first sentence with a deadline word and a date next to it (not a closeout, report or grant-term date); a
    sentence that lists cycles under "Deadlines are:" gives the cycle still ahead (`cycle_deadline`)."""
    for s in sents:
        if NOT_DEADLINE_RE.search(s):
            continue
        cycle = cycle_deadline(s, today)
        if cycle:
            return s, cycle
        for due in DUE_RE.finditer(s):
            if due.group(0).lower().startswith("submitted") and not APPLICATION_RE.search(s):
                continue
            # a date after the word first ("Opens: 1/1/2027 ... Closes: 1/15/2027" is due the 15th), then one before it
            dates = sorted(AGENCY_DATE_RE.finditer(s), key=lambda m: m.start() < due.end())
            for m in dates:
                gap = m.start() - due.end() if m.start() >= due.end() else due.start() - m.end()
                d = _date(m.group(0)) if gap <= NEAR_CHARS else None
                if d:
                    return s, d
    window = application_range(sents)
    return (window[0], window[2]) if window else (None, None)


def opening(sents: list[str]) -> date | None:
    for s in sents:
        m = OPENS_RE.search(s)
        if not m:
            continue
        if not DUE_RE.search(s):
            d = first_date(s)
        else:
            # one sentence that gives both ("Opens: 1/1/2027 8:00 AM (CST) Closes: 1/15/2027"): the date between the two words
            due = DUE_RE.search(s, m.end())
            d = first_date(s[m.end(): due.start() if due else len(s)])
        if d:
            return d
    window = application_range(sents)
    return window[1] if window else None


# Applications taken whenever they come (12.10, lifted from four 12.9 modules): South Carolina Commerce's "may be
# submitted at any time", RIA's "may be submitted at any time for Tier 3 & 4 counties", Wisconsin DOA's "accepted on a
# continuous basis", Florida DEP's "can be submitted any time during the year". Open and rolling, with no deadline; read
# only when the page dates nothing and says neither open nor closed.
ROLLING_OPEN_RE = re.compile(r"\bsubmitted\b[^.]{0,60}?\b(?:at\s+)?any\s?time\b|\baccepted\s+on\s+a\s+continuous\s+basis\b", re.I)
NOI_RE = re.compile(r"\bNOIs?\b|\bnotices?\s+of\s+intent\b", re.I)


def round_for(blocks: Blocks, today: date) -> dict[str, Any]:
    """status, opens_at, closes_at, closes_at_text, rolling: a deadline still ahead (forecasted while the opening is
    ahead), then closed wording, then a past deadline (unknown: it outranks a stale "now open"), then undated open
    wording. `rolling` is always None here: `rolling_round` reads it last, after the yearless hook."""
    sents = all_sentences(blocks)
    due_s, due = deadline(sents, today)
    opens = opening(sents)
    closed_s = next((s for s in sents if AGENCY_CLOSED_RE.search(s)), None)
    open_s = next((s for s in sents if AGENCY_OPEN_RE.search(s) and not NEGATION_RE.search(s)), None)
    if due and due >= today:
        status, text = ("forecasted" if opens and opens > today else "open"), due_s
    elif closed_s:
        status, text = "closed", closed_s
    elif due:
        status, text = "unknown", due_s
    elif open_s:
        status, text = "open", open_s
    else:
        status, text = "unknown", None
    return {"status": status, "opens_at": opens, "closes_at": due, "closes_at_text": text, "rolling": None}


def rolling_round(blocks: Blocks, out: dict[str, Any]) -> dict[str, Any]:
    """`out` turned open and rolling when the page dates nothing, says nothing of its timing (no open, closed or
    yearless-cycle sentence was kept) and says applications are taken at any time. A notice of intent taken at any
    time is not a round (Missouri SEMA's mitigation page: the application cycle follows a disaster)."""
    if out["status"] != "unknown" or out["closes_at"] is not None or out["closes_at_text"]:
        return out
    s = next((s for s in all_sentences(blocks) if ROLLING_OPEN_RE.search(s) and not NEGATION_RE.search(s)
              and not NOI_RE.search(s)), None)
    return {**out, "status": "open", "closes_at_text": s, "rolling": True} if s else out


# The labelled lines a page prints under a program's heading (Kentucky's Energy and Environment Cabinet).
META_LINE_RE = re.compile(r"^(?:administering agency|type of funding|funding source|eligible entities)\s*:", re.I)


def summary_for(blocks: Blocks) -> str | None:
    """The first paragraph that is not a status line or a labelled metadata line."""
    for kind, text in blocks:
        if kind == "p" and not (AGENCY_OPEN_RE.search(text) or AGENCY_CLOSED_RE.search(text) or DUE_RE.search(text)
                                or META_LINE_RE.search(text)):
            return text
    return None


def applicant_lines(blocks: Blocks, short_item: int = SHORT_ITEM) -> list[str]:
    """List items under an applicant label (up to `short_item` characters), kept whole; from every block (bold labels
    included) the sentences that say who may apply. A paragraph that says neither ends the label's list."""
    out: list[str] = []
    on = False
    for kind, text in blocks:
        if kind == "label":
            on = bool(ELIGIBILITY_LABEL_RE.search(text))
        elif on and kind == "li" and len(text) <= short_item:
            if text not in out:
                out.append(text)
            continue
        hits = [s for s in sentences(text) if APPLICANT_SENTENCE_RE.search(s)]
        if kind == "p" and not hits:
            on = False
        out += [s for s in hits if s not in out]
    return out


# A program named for HUD's Community Development Block Grant is a pass-through of HUD's money whether or not its page
# names HUD (12.10: six 12.9 modules set it by hand; Tennessee's, Louisiana's and Georgia's CDBG pages never say "HUD").
# The name, not the page text: a page that mentions CDBG only to exclude its entitlement cities is not one.
CDBG_NAME_RE = re.compile(r"\bCDBG\b|\bCommunity Development Block Grants?\b", re.I)


def funding_source_for(blocks: Blocks, text: str, name: str = "") -> str:
    """A page's own "Funding source:" line decides; else a CDBG program's name, or the page naming the federal source."""
    line = next((t for _, t in blocks if FUNDING_SOURCE_RE.search(t)), None)
    if line is not None:
        return "pass_through" if FEDERAL_LINE_RE.search(line) else "direct"
    return "pass_through" if CDBG_NAME_RE.search(name) or FEDERAL_RE.search(text) else "direct"


Split = tuple[str, str | None, re.Pattern[str] | None]


def split_sections(blocks: Blocks, splits: list[Split], kinds: tuple[str, ...] = ("label",)) -> list[tuple[str, str, Blocks]]:
    """A page that holds several programs, cut into one `(sub_slug, name, blocks)` per program (Saj's rule,
    2026-11-11: a page with three programs is three records). A section starts at the first block of a kind in `kinds`
    (headings; a page that names its programs only in paragraphs adds `p`) that matches a split's pattern and runs to
    the next such block that matches any split's pattern; a split whose name is `None` is a tail (a funding note, a "for
    more information" link): its blocks belong to no program. What sits above the first section is shared and follows
    every section, so a page-wide deadline or applicant sentence is never lost, and the section's own first paragraph
    stays the summary. **A first split with no pattern is the page's head**: the blocks above the first match are its
    program (HMGP is the body of Vermont's page, the others are paragraphs at the end) and nothing is shared. A split that
    matches no block yields no section."""
    head = bool(splits) and splits[0][2] is None
    starts = [(i, idx) for i, (kind, text) in enumerate(blocks) if kind in kinds
              for idx, (_, _, pattern) in enumerate(splits) if pattern is not None and pattern.search(text)]
    if not starts:
        return []
    shared: Blocks = [] if head else blocks[: starts[0][0]]
    out: list[tuple[str, str, Blocks]] = []
    if head and splits[0][1] is not None:
        out.append((splits[0][0], splits[0][1], blocks[: starts[0][0]]))
    for n, (begin, idx) in enumerate(starts):
        end = starts[n + 1][0] if n + 1 < len(starts) else len(blocks)
        sub_slug, name, _ = splits[idx]
        if name is not None:
            out.append((sub_slug, name, blocks[begin:end] + shared))
    return out


class AgencyPageConnector(HandListConnector):
    """An agency on a state CMS: set CONNECTOR, BASE, AGENCY, AGENCY_CODE, JURISDICTION, CATEGORY_LABEL and PAGES
    (slug -> path); the state's base supplies `parse_page` (title and blocks)."""

    CATEGORY_LABEL: str = ""
    # The longest list item kept whole under an eligibility label (Missouri DNR lists whole sentences of applicants).
    APPLICANT_ITEM_MAX: int = SHORT_ITEM
    # slug -> (date read, source, lines): who may apply, quoted by hand from a document the page links when the page
    # itself names no applicant (the MDOT and Illinois precedent).
    HAND_QUOTES: dict[str, tuple[str, str, list[str]]] = {}
    # slug -> [(sub_slug, name, heading pattern)] for a page with several programs, in page order (see
    # `split_sections`). The first declared program keeps the page's own `source_id`, so a record that was one before
    # the split keeps its history; the others are `slug#sub_slug`.
    SPLITS: dict[str, list[Split]] = {}
    # slug -> the block kinds a split heading may be (default: labels only; a page that names its programs in paragraphs
    # says ("label", "p")).
    SPLIT_KINDS: dict[str, tuple[str, ...]] = {}
    # source_id -> value, for an agency whose pages mix kinds: the funding type when the name carries no keyword
    # ("Fund A - Wastewater" is a loan fund), and the portal-style category label when one agency covers several topics.
    FUNDING_TYPES: dict[str, str] = {}
    # source_id -> "direct" | "pass_through" where the page mentions a federal agency without being federally funded.
    FUNDING_SOURCES: dict[str, str] = {}
    CATEGORY_LABELS: dict[str, str] = {}
    # A round stated with a month and a day and no year ("Applications are due April 15, July 15, or October 15") is not a
    # date: the status stays `unknown` and `closes_at` null, but the first sentence this matches (and that names no year)
    # is kept as `closes_at_text`. Off by default; Nebraska's DED and NDOT carry their own copies (12.6g), South Dakota's
    # agencies (12.6i) set this.
    YEARLESS_RE: re.Pattern[str] | None = None

    def records_for(self, slug: str, spec: str, pages: list[dict[str, Any]], count: int) -> list[tuple[str, dict[str, Any]]]:
        page = pages[0]
        splits = self.SPLITS.get(slug)
        sections = split_sections([tuple(b) for b in page.get("blocks", [])], splits, self.SPLIT_KINDS.get(slug, ("label",))) if splits else []
        if not sections:
            return [(slug, {"path": spec, "page": page})]
        first = splits[0][0]
        return [(slug if sub == first else f"{slug}#{sub}",
                 {"path": spec, "name": name, "page": {"title": page.get("title", ""), "blocks": blocks}})
                for sub, name, blocks in sections]

    def fields(self, raw: RawRecord, today: date) -> dict[str, Any]:
        page = raw.payload["page"]
        path = raw.payload.get("path") or self.PAGES.get(raw.source_id, "/" + raw.source_id)
        blocks = [tuple(b) for b in page.get("blocks", [])]
        text = " ".join(t for _, t in blocks)
        name = raw.payload.get("name") or clean(page.get("title", "")) or raw.source_id
        label = self.CATEGORY_LABELS.get(raw.source_id, self.CATEGORY_LABEL)
        lines = applicant_lines(blocks, self.APPLICANT_ITEM_MAX) + quote_lines(self.HAND_QUOTES, raw.source_id)
        match = None if MATCH_NOT_RE.search(text) else (True if MATCH_RE.search(text) else None)
        return dict(
            source_url=self.BASE + path,
            name=name,
            funding_type=self.FUNDING_TYPES.get(raw.source_id) or funding_type_for(name) or "grant",
            funding_source=self.FUNDING_SOURCES.get(raw.source_id) or funding_source_for(blocks, text, name),
            match_required=match,
            summary=summary_for(blocks),
            eligibility_text="\n".join(lines) or None,
            eligibility_structured=None,
            applicant_types=applicant_tags([clause_cut(line) for line in lines if not PARTNER_LINE_RE.search(line)]),
            categories=[CategoryTag(value=v, source_code=label) for v in portal_categories(label)],
            **self.round_with_yearless(blocks, today),
        )

    def round_with_yearless(self, blocks: Blocks, today: date) -> dict[str, Any]:
        out = round_for(blocks, today)
        if self.YEARLESS_RE is not None and out["status"] == "unknown" and not out["closes_at_text"]:
            out["closes_at_text"] = next((s for s in all_sentences(blocks)
                                          if self.YEARLESS_RE.search(s) and not YEAR_RE.search(s)), None)
        return rolling_round(blocks, out)
