"""Fetch the burden sample's pages and guides as text (roadmap 14.1, `docs/burden/method.md`).

One GET per address, the registry's User-Agent, `robots.txt` checked first (our agent and `*`: the 2026-12-01 rule),
at least 3 s between requests to one host. A refusal is recorded, never worked around. Text goes to an output folder
outside the repository (the coding reads it there; only quotes from it are kept).

  uv run python scripts/burden_fetch.py pages  data/burden/sample_2026-12-01.csv OUT
      saves OUT/<n>.page.txt and OUT/<n>.links.json (the page's document and guide links) per sample row
  uv run python scripts/burden_fetch.py guides data/burden/guides_2026-12-01.csv OUT
      reads rows (n, guide_url) and saves OUT/<n>.guide.txt (PDF text through pypdf)
OUT/fetch_log.json records every address, its status and why a fetch was skipped.
"""

from __future__ import annotations

import csv
import io
import json
import re
import sys
import time
import zipfile
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import httpx
from bs4 import BeautifulSoup
from pypdf import PdfReader

USER_AGENT = "funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)"
HOST_DELAY_S = 3.0
DOC_RE = re.compile(r"\.(pdf|docx?)(\?|#|$)", re.I)
GUIDE_WORDS = re.compile(r"guid|manual|nofo|nofa|notice of funding|application|handbook|instructions|rfp|rfa|policy|"
                         r"checklist|program description|eligib|how to apply|solicitation|intended use", re.I)

_robots: dict[str, RobotFileParser | None] = {}
_last_hit: dict[str, float] = {}


def client() -> httpx.Client:
    return httpx.Client(timeout=60, headers={"User-Agent": USER_AGENT}, follow_redirects=True)


def wait(host: str) -> None:
    gap = time.monotonic() - _last_hit.get(host, 0.0)
    if gap < HOST_DELAY_S:
        time.sleep(HOST_DELAY_S - gap)
    _last_hit[host] = time.monotonic()


def allowed(c: httpx.Client, url: str) -> tuple[bool, str]:
    host = urlparse(url).netloc
    if host not in _robots:
        rp = RobotFileParser()
        wait(host)
        try:
            r = c.get(f"{urlparse(url).scheme}://{host}/robots.txt")
            rp.parse(r.text.splitlines() if r.status_code == 200 else [])
            _robots[host] = rp
        except httpx.HTTPError:
            _robots[host] = None
    rp = _robots[host]
    if rp is None:
        return True, "robots.txt unreachable"
    # The 2026-12-01 rule: bound by a group naming us, else by `*`; a group for an AI-training crawler is not ours.
    if not rp.can_fetch("funding-atlas", url):
        return False, "robots.txt disallows funding-atlas or *"
    return True, ""


def to_text(resp: httpx.Response) -> str:
    ctype = resp.headers.get("content-type", "")
    if "pdf" in ctype or resp.content[:5] == b"%PDF-":
        reader = PdfReader(io.BytesIO(resp.content))
        return "\n".join((p.extract_text() or "") for p in reader.pages)
    if resp.content[:2] == b"PK" and ("word" in ctype or str(resp.url).lower().endswith(".docx")):
        xml = zipfile.ZipFile(io.BytesIO(resp.content)).read("word/document.xml").decode("utf8")
        xml = re.sub(r"</w:p>", "\n", xml)
        return re.sub(r"<[^>]+>", "", xml)
    if "json" in ctype:
        return resp.text
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg"]):
        tag.decompose()
    text = soup.get_text("\n")
    return re.sub(r"\n\s*\n+", "\n\n", text)


def links(resp: httpx.Response) -> list[dict]:
    if "html" not in resp.headers.get("content-type", ""):
        return []
    soup = BeautifulSoup(resp.text, "html.parser")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = urljoin(str(resp.url), a["href"].strip())
        label = " ".join(a.get_text(" ").split())
        if href in seen or not href.startswith("http"):
            continue
        if DOC_RE.search(href) or GUIDE_WORDS.search(label):
            seen.add(href)
            out.append({"label": label[:160], "href": href})
    return out


def fetch(c: httpx.Client, url: str, log: list[dict]) -> httpx.Response | None:
    ok, why = allowed(c, url)
    if not ok:
        log.append({"url": url, "status": "skipped", "why": why})
        return None
    wait(urlparse(url).netloc)
    try:
        r = c.get(url)
    except httpx.HTTPError as e:
        log.append({"url": url, "status": "error", "why": type(e).__name__})
        return None
    log.append({"url": url, "status": r.status_code, "final": str(r.url), "why": why})
    return r if r.status_code == 200 else None


def main(mode: str, rows_path: str, out: str) -> None:
    outdir = Path(out)
    outdir.mkdir(parents=True, exist_ok=True)
    log_path = outdir / "fetch_log.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else []
    with open(rows_path) as f:
        rows = list(csv.DictReader(f))
    with client() as c:
        for n, row in enumerate(rows, start=1):
            if mode == "pages":
                key, url, suffix = n, row["source_url"], "page"
            else:
                key, url, suffix = int(row["n"]), row["guide_url"], "guide"
                if not url:
                    continue
            target = outdir / f"{key:02d}.{suffix}.txt"
            if target.exists():
                continue
            r = fetch(c, url, log)
            if r is None:
                continue
            target.write_text(f"URL: {r.url}\n\n{to_text(r)}")
            if mode == "pages":
                (outdir / f"{key:02d}.links.json").write_text(json.dumps(links(r), indent=1))
            print(f"{key:02d} {suffix} {r.status_code} {len(target.read_text())} chars")
    log_path.write_text(json.dumps(log, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
