"""fundhub.wa.gov connector: Washington FundHub's state funding posts, read through WordPress's public REST route.

Source: `GET https://fundhub.wa.gov/wp-json/wp/v2/funding?per_page=100&page=N` (555 posts in 6 pages on 2026-12-01)
plus the three term lists that name a post's audience, sector and type. Posts FundHub marks `state` are read, and a
post with the field blank only when its funder is a Washington state body; federal posts are left to `grants_gov`.
Status is FundHub's own label held to the post's own dates on the run date. See docs/connectors/wa_fundhub.md.
"""

from __future__ import annotations

import html
import re
import time
from datetime import date, datetime
from typing import Any

import httpx

from connectors.grants_gov import strip_html
from connectors.sam_assistance_listings import clean
from connectors.text import applicant_types_for, funding_type_for, portal_categories
from pipeline.models import CategoryTag, Program, RawRecord

CONNECTOR = "wa_fundhub"
BASE = "https://fundhub.wa.gov/wp-json/wp/v2"
PER_PAGE = 100
DELAY_S = 1.0
TIMEOUT_S = 60.0
USER_AGENT = "funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)"
JURISDICTION = "WA"
TAXONOMIES = ("funding-audience", "funding-sector", "funding-type")
# A blank federal_or_state is read only when the funder is a Washington state body.
STATE_BODY_RE = re.compile(r"^(?:WA|Washington)\b(?! Sea Grant)|Public Works Board", re.I)
TYPE_MAP = {"grant": "grant", "loan": "loan", "rebate": "rebate", "cooperative agreement": "cooperative_agreement"}
# Fields saved with each post: everything mapped, never the contact people.
KEEP_ACF = ("federal_or_state", "funding_status", "application_open_date", "application_close_date", "source",
            "award_start", "ending_amount", "total_amount", "cost_share", "pre_application", "description",
            "eligibility")


def _client() -> httpx.Client:
    return httpx.Client(timeout=TIMEOUT_S, headers={"User-Agent": USER_AGENT})


def fetch_terms(client: httpx.Client) -> dict[str, dict[int, str]]:
    out = {}
    for tax in TAXONOMIES:
        time.sleep(DELAY_S)
        r = client.get(f"{BASE}/{tax}", params={"per_page": 100})
        r.raise_for_status()
        out[tax] = {t["id"]: html.unescape(t["name"]) for t in r.json()}
    return out


def fetch_posts(client: httpx.Client) -> list[dict[str, Any]]:
    posts, page, pages = [], 1, 1
    while page <= pages:
        if page > 1:
            time.sleep(DELAY_S)
        r = client.get(f"{BASE}/funding", params={"per_page": PER_PAGE, "page": page})
        r.raise_for_status()
        pages = int(r.headers.get("X-WP-TotalPages", "1"))
        posts.extend(r.json())
        page += 1
    return posts


def in_scope(post: dict[str, Any]) -> bool:
    acf = post.get("acf") or {}
    kind = clean(acf.get("federal_or_state")).lower()
    if kind == "state":
        return True
    return kind == "" and bool(STATE_BODY_RE.search(clean(acf.get("source"))))


def slim(post: dict[str, Any], terms: dict[str, dict[int, str]]) -> dict[str, Any]:
    """What is stored: the mapped fields and the post's term labels, not the contacts or the SEO block."""
    acf = post.get("acf") or {}
    return {
        "id": post["id"], "link": post.get("link"), "title": (post.get("title") or {}).get("rendered", ""),
        "modified_gmt": post.get("modified_gmt"),
        "acf": {k: acf.get(k) for k in KEEP_ACF},
        **{tax: [terms[tax].get(i, str(i)) for i in post.get(tax) or []] for tax in TAXONOMIES},
    }


def fetch(limit: int | None = None, prior: dict[str, dict[str, Any]] | None = None) -> list[RawRecord]:
    """`prior` is accepted for interface parity and ignored: the route is read whole each run."""
    with _client() as client:
        terms = fetch_terms(client)
        posts = [p for p in fetch_posts(client) if in_scope(p)]
    if limit:
        posts = posts[:limit]
    return [RawRecord(source_connector=CONNECTOR, source_id=str(p["id"]), payload=slim(p, terms)) for p in posts]


def resolve_missing(source_id: str) -> dict[str, Any] | None:
    """A post that left the route: re-read it. Still there -> the usual rules; gone -> unknown (FundHub removing a post
    is not a closure it stated); unreachable -> None."""
    try:
        with _client() as client:
            r = client.get(f"{BASE}/funding/{source_id}")
    except httpx.HTTPError:
        return None
    if r.status_code == 404:
        return {"status": "unknown"}
    if r.status_code != 200:
        return None
    fields = status_fields(r.json(), date.today())
    return {"status": fields["status"], "closes_at": fields["closes_at"]}


# ---------- normalize ----------

def ymd(value: Any) -> date | None:
    text = clean(value)
    if not re.fullmatch(r"\d{8}", text):
        return None
    try:
        return datetime.strptime(text, "%Y%m%d").date()
    except ValueError:
        return None


def status_fields(post: dict[str, Any], today: date) -> dict[str, Any]:
    acf = post.get("acf") or {}
    label = clean(acf.get("funding_status")).lower()
    opens, closes = ymd(acf.get("application_open_date")), ymd(acf.get("application_close_date"))
    if opens and opens > today:
        status = "forecasted"
    elif label == "active":
        status = "unknown" if closes and closes < today else "open"
    elif label in ("closed", "expired"):
        status = "closed"
    else:
        status = "unknown"
    return {"status": status, "opens_at": opens, "closes_at": closes}


def amount(value: Any, floor: int) -> int | None:
    digits = re.sub(r"[,$\s]", "", clean(value))
    if not digits.isdigit():
        return None
    n = int(digits)
    return n if n > floor else None


def yes_no(value: Any) -> bool | None:
    return {"yes": True, "no": False}.get(clean(value).lower())


def funding_type(payload: dict[str, Any], name: str) -> str | None:
    for label in payload.get("funding-type") or []:
        mapped = TYPE_MAP.get(label.lower())
        if mapped:
            return mapped
    return funding_type_for(name)


def category_tags(sectors: list[str]) -> list[CategoryTag]:
    tags, seen = [], set()
    for label in sectors:
        for value in portal_categories(label):
            if value != "other" and value not in seen:
                seen.add(value)
                tags.append(CategoryTag(value=value, source_code=label))
    return tags


def normalize(raw: RawRecord, today: date | None = None) -> Program:
    p = raw.payload
    acf = p.get("acf") or {}
    today = today or date.today()
    status = status_fields(p, today)
    name = clean(html.unescape(p.get("title") or ""))
    audience = p.get("funding-audience") or []
    structured = {k: v for k, v in (("audience", audience), ("pre_application", yes_no(acf.get("pre_application"))),
                                    ("total_amount", clean(acf.get("total_amount")) or None)) if v not in (None, [])}
    return Program(
        source_connector=CONNECTOR,
        source_id=raw.source_id,
        source_url=p.get("link") or f"https://fundhub.wa.gov/?p={raw.source_id}",
        name=name,
        level="state",
        jurisdiction=JURISDICTION,
        administering_agency=clean(acf.get("source")) or None,
        funding_type=funding_type(p, name),
        funding_source="direct",
        amount_min=amount(acf.get("award_start"), 1),
        amount_max=amount(acf.get("ending_amount"), 0),
        match_required=yes_no(acf.get("cost_share")),
        status=status["status"],
        opens_at=status["opens_at"],
        closes_at=status["closes_at"],
        summary=strip_html(acf.get("description")) or None,
        eligibility_text=strip_html(acf.get("eligibility")) or None,
        eligibility_structured=structured or None,
        applicant_types=applicant_types_for(audience or None),
        categories=category_tags(p.get("funding-sector") or []),
        alns=[],
    )
