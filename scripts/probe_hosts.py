"""Probe the index hosts the census recorded as blocked, from wherever this runs (milestone 12.0).

The 50-state census (docs/surveys/state_portals.md, 2026-10-18) was taken through this project's development proxy,
and ten hosts answered a 403, a bot challenge or a connection reset. The daily runner is GitHub Actions, whose address
range is the one that matters for a connector, so `.github/workflows/probe_hosts.yml` runs this script there on demand.
Each URL and its host's robots.txt is fetched once with the connectors' own User-Agent; the script prints the status,
the server header, the final URL after redirects and the first 300 bytes of the body, and never fails. It writes
nothing unless asked (`--save`). Results are read by a person and recorded in the census: a 200 moves the state to 12.8, a wall is blocked for
good (the GOCPP rule).

A state can carry further URLs (`EXTRA`), and `--tries N` fetches each URL N times, for a host that walls some requests
and not others (Tennessee, 12.6j: an AWS load balancer answered 403 to about half the development proxy's requests).
Each try prints the HTTP version beside the status. `--save DIR` also writes every body to `DIR/<state>-<n>.html` (and
`<state>-robots.txt`), which the workflow uploads as an artifact, for a page whose markup decides a build (12.8: is
Minnesota's search server-rendered, where does New Mexico DFA list grants).

  uv run python scripts/probe_hosts.py            # every host
  uv run python scripts/probe_hosts.py CO ME      # a few
  uv run python scripts/probe_hosts.py --tries 5 TN
  uv run python scripts/probe_hosts.py --save probe-out MN NM
"""

from __future__ import annotations

import re
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

import httpx

USER_AGENT = "funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)"
TIMEOUT_S = 30.0
DELAY_S = 3.0  # the connectors' own pace on a host that may rate-limit (12.6j)
BODY_CHARS = 300

# state -> (what the census calls it, the index URL recorded there)
HOSTS: dict[str, tuple[str, str]] = {
    "AK": ("DCCED (DataDome 403)", "https://www.commerce.alaska.gov/web/dcra/"),
    "CO": ("DOLA Local Community Funding Guide (CloudFront 403)", "https://dlg.colorado.gov/local-community-funding-guide"),
    "ID": ("Commerce grants (Cloudflare challenge)", "https://commerce.idaho.gov/incentives-and-financing/grants/"),
    "KS": ("Kansas Infrastructure Hub (Akamai 403)", "https://www.kshub.gov/"),
    "ME": ("MOCA Community Funding Finder (CloudFront 403)", "https://www.maine.gov/moca/funding"),
    "MI": ("eGrams (Akamai 403)", "https://www.michigan.gov/egrams"),
    "MN": ("mn.gov/grants/find (Radware captcha)", "https://mn.gov/grants/find/"),
    "NM": ("DFA (502 / reset through the proxy)", "https://www.nmdfa.state.nm.us/"),
    "RI": ("GMS funding opportunities (Cloudflare challenge)",
           "https://controller.admin.ri.gov/grants-management/grant-management-system-gms/subrecipients/funding-opportunities"),
    "OK": ("OGX, Oklahoma Grant Exchange (reset through the proxy)", "https://ogx.ok.gov/"),
    "FL": ("FloridaCommerce (Azure WAF 403)", "https://floridajobs.org/"),
    "VT": ("eGrants (reset through the proxy)", "https://egrants.vermont.gov/"),
    "TN": ("tn.gov agency pages (AWS ELB 403 on some requests, 12.6j)", "https://www.tn.gov/ecd/grants.html"),
    # Arizona's agencies (12.6j, 2026-11-17): Cloudflare challenges through the development proxy, robots included
    "AZ-ADOH": ("Department of Housing (Cloudflare challenge)", "https://housing.az.gov/"),
    "AZ-ADOT": ("ADOT (Cloudflare challenge)", "https://azdot.gov/"),
    "AZ-DEMA": ("Emergency and Military Affairs (Cloudflare challenge)", "https://dema.az.gov/"),
    "AZ-ACA": ("Commerce Authority (Cloudflare challenge)", "https://www.azcommerce.com/"),
    "AZ-PARKS": ("State Parks' WebGrants storefront (Cloudflare challenge)", "https://www.azparkgrants.com/storefrontFOList.do"),
    # 2026-12-02: the pages `az_parks` reads answered 403 on the runner's first run with fallback counts (0017), 200 from
    # the cloud container (nginx)
    "AZ-PARKSPAGES": ("State Parks' grant pages (read by az_parks)", "https://azstateparks.com/lwcf-grants"),
    # 2026-12-09: DHCD's Cloudflare challenges the cloud container; the 14.3 gaps (LGIF, HOME) surveyed from the runner
    # 2026-12-09: every Maryland agency host the registry reads answered a Cloudflare challenge to the cloud container;
    # one page per connector, to see which the runner can still read
    "MD-ALL": ("DNR's grants and loans index (md_dnr)", "https://dnr.maryland.gov/pages/grantsandloans.aspx"),
    "MD-DHCD-GAPS": ("DHCD's Local Government Infrastructure Financing page",
                     "https://dhcd.maryland.gov/infrastructure/local-government-infrastructure-financing"),
    # 12.8 (2026-11-17), the pages the first MN/NM probe pointed at: Minnesota's listing (the find section links it; a
    # second mn.gov request answered the Radware captcha on the runner too), DFA's Grant Search Dashboard and LGD's page
    "MN-FIND": ("Find a Grant Opportunity (the listing)", "https://mn.gov/grants/find/find-grants.jsp"),
    "NM-GS": ("DFA Grant Search Dashboard", "https://platform.dfa.nm.gov/grant-search.html"),
    "NM-LGD": ("DFA Local Government Division grants page", "https://www.nmdfa.state.nm.us/local-government/grants/"),
    # the dashboard is a Kendo grid filled by script: where its data comes from, and whether it needs the CAPS session
    "NM-GSJS": ("DFA Grant Search Dashboard's script", "https://platform.dfa.nm.gov/js/grant-search.js"),
    # the JSON the public dashboard reads (session.js lists grant-search and grant-profile as public pages; no token is
    # sent when none is stored): one search page as the grid asks for it, and the form's metadata
    "NM-API": ("DFA Grant Search Dashboard's data",
               "https://platform.dfa.nm.gov/api/CAPS/SearchFundingOpportunities?page=1&pageSize=50"
               "&sortField=lastUpdatedDate&sortDir=desc&excludeClosed=1"),
    "NM-ALL": ("DFA Grant Search Dashboard's data, every open row",
               "https://platform.dfa.nm.gov/api/CAPS/SearchFundingOpportunities?page=1&pageSize=2000"
               "&sortField=lastUpdatedDate&sortDir=desc&excludeClosed=1"),
    # 12.9 (2026-11-24): Ohio Development answered 404 from AmazonS3 on every path through the development network
    "OH": ("Ohio Department of Development (404 from S3 through the proxy)", "https://development.ohio.gov/"),
    # 2026-12-01: ADECA reopened by the robots rule (its file names only `ClaudeBot`); WordPress on Pantheon
    "AL-ADECA": ("ADECA Funding Opportunities (open rounds only)", "https://adeca.alabama.gov/about/funding-opportunities/"),
    # 2026-12-01, the robots rule: ARDOT (behind Cloudflare; robots disallows ClaudeBot, allows `*`, Crawl-delay 10) is read
    # by `ar_ardot`; its Local Funding Opportunities hub, to see that the runner is not walled
    "AR-ARDOT": ("ARDOT Local Funding Opportunities (Cloudflare; read by ar_ardot)",
                 "https://ardot.gov/divisions/local-programs/local-funding-opportunities/"),
    # 2026-12-01, the robots rule: WIFA's robots.txt allows `*` (Cloudflare's managed file: `ClaudeBot` and 30 other
    # training crawlers disallowed, Content-Signal `ai-train=no`); its pages answered a Cloudflare challenge through the
    # development proxy on 2026-12-01 (robots.txt itself served), so the runner decides whether `az_wifa` can be built
    "AZ-WIFA": ("Water Infrastructure Finance Authority (Cloudflare challenge on pages, 2026-12-01)", "https://www.azwifa.gov/"),
    # 2026-12-01, the robots rule: Nebraska Game and Parks (robots allows `*`, disallows ClaudeBot and thirty other training
    # crawlers); every page answered a Cloudflare challenge through the development proxy, so the runner is asked once
    "NE-NGPC": ("Nebraska Game and Parks (Cloudflare challenge through the proxy)", "https://outdoornebraska.gov/"),
    # 2026-12-01, the robots rule: NIFA (robots disallows ClaudeBot and Amazonbot; `*` only `/archive/*`), read by `ne_nifa`;
    # the page it reads, to see that the runner is served
    "NE-NIFA": ("NIFA Communities for Housing (read by ne_nifa)", "https://www.nifa.org/community-collaboration/c4h"),
}

# state -> further URLs on the same host, probed after the first
EXTRA: dict[str, list[str]] = {
    "OH": ["https://development.ohio.gov/community"],
    "AZ-PARKSPAGES": ["https://azstateparks.com/recreational-trails-program-grants"],
    "MD-ALL": ["https://dhcd.maryland.gov/sitemap.xml", "https://commerce.maryland.gov/sitemap.xml",
               "https://mht.maryland.gov/funding/how-apply-grant", "https://energy.maryland.gov/Pages/default.aspx",
               "https://mdem.maryland.gov/pages/grants.aspx",
               "https://mde.maryland.gov/programs/water/wqfa/pages/index.aspx", "https://www.mdot.maryland.gov/"],
    "MD-DHCD-GAPS": ["https://dhcd.maryland.gov/housing/multifamily-financing-programs/home-investment-partnerships-program",
                     "https://dhcd.maryland.gov/infrastructure", "https://dhcd.maryland.gov/housing/multifamily-financing-programs"],
    # the grants hub and the two federal pass-throughs Game and Parks is expected to administer (paths guessed: the sitemap
    # was walled too)
    "NE-NGPC": ["https://outdoornebraska.gov/grants/", "https://outdoornebraska.gov/recreational-trails-program/"],
    # the program list, the season calendar and the six program pages `al_adeca` reads
    "AL-ADECA": ["https://adeca.alabama.gov/programs-a-z/", "https://adeca.alabama.gov/grant-calendar/",
                 "https://adeca.alabama.gov/cdbg/", "https://adeca.alabama.gov/lwcf/", "https://adeca.alabama.gov/trails/",
                 "https://adeca.alabama.gov/sep/", "https://adeca.alabama.gov/esg/", "https://adeca.alabama.gov/vawa/"],
    # 12.8 (2026-11-17): the landing page and the find page's markup; DFA's sitemap (WordPress core or Yoast), to find
    # where it lists grants. Under a dozen requests a host (the Tennessee lesson).
    "MN": ["https://mn.gov/grants/"],
    "NM": ["https://www.nmdfa.state.nm.us/wp-sitemap.xml", "https://www.nmdfa.state.nm.us/sitemap_index.xml"],
    "NM-GSJS": ["https://platform.dfa.nm.gov/js/session.js", "https://platform.dfa.nm.gov/js/utils.js"],
    "NM-API": ["https://platform.dfa.nm.gov/api/CAPS/GetFundingNavigationFormMeta"],
    # the whole open set in one request (the grid's own call, a larger page), to count the rows New Mexico's agencies
    # post (`agencyId`, a `source` other than grants.gov), and the featured list
    "NM-ALL": ["https://platform.dfa.nm.gov/api/CAPS/GetFeaturedOpportunities"],
    "TN": [
        # 12.11: TDEC's and TEMA's program pages, for fixtures of `tn_tdec` and `tn_tema` (links read off the hubs probe run 10
        # saved on 2026-11-24; the survey list of 12.6j and 12.9 is in git history). Thirteen pages, 3 s apart: the load
        # balancer walled about sixty requests in fifteen minutes (12.6j).
        "https://www.tn.gov/environment/about-tdec/grants/recreation/lprf.html",
        "https://www.tn.gov/environment/about-tdec/grants/recreation/rtp.html",
        "https://www.tn.gov/environment/about-tdec/grants/recreation/trip.html",
        "https://www.tn.gov/environment/about-tdec/grants/water/srf.html",
        "https://www.tn.gov/environment/about-tdec/grants/water/swig.html",
        "https://www.tn.gov/environment/about-tdec/grants/water/stream-wetland-restoration.html",
        "https://www.tn.gov/environment/about-tdec/grants/materials-management/convenience-center.html",
        "https://www.tn.gov/environment/about-tdec/grants/materials-management/recycling-equipment.html",
        "https://www.tn.gov/environment/about-tdec/grants/materials-management/hhw-collection-facility.html",
        "https://www.tn.gov/environment/about-tdec/grants/materials-management/organics-management.html",
        "https://www.tn.gov/tema/ready-communities/grants/empg.html",
        "https://www.tn.gov/tema/ready-communities/grants/homeland-security-grant-program.html",
        "https://www.tn.gov/tema/ready-communities/grants/mitigation-grants/hazard-mitigation-grant-program.html",
    ],
}


def robots_url(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}/robots.txt"


def describe(client: httpx.Client, url: str, save: Path | None = None) -> str:
    try:
        resp = client.get(url)
    except httpx.HTTPError as e:
        return f"{type(e).__name__}: {str(e)[:120]}"
    if save is not None:
        save.parent.mkdir(parents=True, exist_ok=True)
        save.write_text(resp.text, encoding="utf-8")
    body = re.sub(r"\s+", " ", resp.text[:4000]).strip()[:BODY_CHARS]
    server = resp.headers.get("server", "-")
    final = str(resp.url) if str(resp.url) != url else "-"
    return f"{resp.status_code} | {resp.http_version} | server={server} | final={final} | {body}"


def parse_args(argv: list[str]) -> tuple[int, Path | None, list[str]]:
    tries, save, states, rest = 1, None, [], iter(argv)
    for arg in rest:
        if arg == "--tries":
            tries = max(1, int(next(rest, "1")))
        elif arg == "--save":
            save = Path(next(rest, "probe-out"))
        else:
            states.append(arg.upper())
    return tries, save, states


def main(states: list[str], tries: int = 1, save: Path | None = None) -> None:
    chosen = {s: HOSTS[s] for s in (states or HOSTS) if s in HOSTS}
    unknown = [s for s in states if s not in HOSTS]
    if unknown:
        print(f"not in the list: {' '.join(unknown)} (known: {' '.join(HOSTS)})")
    with httpx.Client(timeout=TIMEOUT_S, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as client:
        for i, (state, (label, url)) in enumerate(chosen.items()):
            if i:
                time.sleep(DELAY_S)
            print(f"\n== {state}: {label}")
            print(f"   robots: {describe(client, robots_url(url), save and save / f'{state}-robots.txt')}")
            for k, page in enumerate([url, *EXTRA.get(state, [])]):
                print(f"   {page}")
                for n in range(tries):
                    time.sleep(DELAY_S)
                    print(f"   page {n + 1}: {describe(client, page, save and save / f'{state}-{k}-{n + 1}.html')}")


if __name__ == "__main__":
    tries, save, states = parse_args(sys.argv[1:])
    main(states, tries, save)
