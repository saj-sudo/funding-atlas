"""The page usability scan (roadmap 14.2, `docs/usability/method.md`): how a page is scored, and the loader.

The CSVs under `data/usability/` are the record: `pages_<date>.csv` (one row per scanned URL) and `rules_<date>.csv`
(one row per page and failed axe rule). The latest pair by date is loaded; the tables are emptied first, so a reload is
idempotent.

Scoring reads the HTML the browser held after the page loaded (`page.content()`):
- reading level: the Flesch-Kincaid grade of the page's main text, written out below rather than taken from a library
  (textstat 0.7 now downloads a dictionary at run time); syllables by a vowel-group count with the usual English
  corrections. Fewer than 100 words: no grade.
- language: the `<html lang>` value, and whether the page offers another language (a link or control labelled
  Español, Spanish, Translate, Language or Idiomas, or a Google Translate element or script); the matched text is
  kept as evidence.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from bs4 import BeautifulSoup

USABILITY_DIR = Path(__file__).resolve().parents[1] / "data" / "usability"
OUTCOMES = ("scanned", "robots", "blocked", "http_error", "error")
IMPACTS = ("critical", "serious", "moderate", "minor")
MIN_WORDS = 100
PAGE_FIELDS = ["url", "state", "source_connector", "source_id", "host", "read_on", "outcome", "http_status",
               "final_url", "requests", "text_from", "words", "sentences", "fk_grade", "html_lang", "lang_valid",
               "translation_offer", "translation_evidence", "axe_version", "rules_failed", "critical", "serious",
               "moderate", "minor", "wcag21_rules_failed", "wcag21_serious_critical", "note"]
RULE_FIELDS = ["url", "rule", "impact", "nodes", "wcag21", "tags"]
# WCAG 2.0 and 2.1 A and AA: the ADA Title II standard (WCAG 2.1 AA). `wcag22aa` alone is 2.2's addition.
WCAG21_TAGS = {"wcag2a", "wcag2aa", "wcag21a", "wcag21aa"}

LANG_RE = re.compile(r"^[a-zA-Z]{2,3}(-[a-zA-Z0-9]{2,8})*$")
TRANSLATE_LABEL = re.compile(r"\b(espa[ñn]ol|spanish|translate|translation|language|languages|idiomas?)\b", re.I)
TRANSLATE_MARKUP = re.compile(r"google_translate_element|translate\.google\.com/translate_a|goog-te-|"
                              r"gtranslate|weglot|localizejs|userway.*translat", re.I)
NOT_AN_OFFER = re.compile(r"disclaimer|\bplan\b|\bpolicy\b", re.I)   # a translation disclaimer, a language access plan
WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’-]*")
SENTENCE_END = re.compile(r"[.!?]+(?=\s|$)|\n\s*\n")


def syllables(word: str) -> int:
    w = word.lower().strip("'’-")
    if len(w) <= 3:
        return 1
    w = re.sub(r"(?:[^laeiouy]es|[^laeiouy]ed|[^laeiouy]e)$", "", w)   # silent final e, -es, -ed
    w = re.sub(r"^y", "", w)
    return max(1, len(re.findall(r"[aeiouy]{1,2}", w)))


def counts(text: str) -> tuple[int, int, int]:
    """(words, sentences, syllables). A line break between blocks ends a sentence, so list items and headings count
    as sentences the way a reader meets them."""
    words = WORD_RE.findall(text)
    chunks = [c for c in SENTENCE_END.split(text) if WORD_RE.search(c)]
    return len(words), max(1, len(chunks)), sum(syllables(w) for w in words)


def fk_grade(text: str) -> float | None:
    """Flesch-Kincaid grade: 0.39 (words/sentences) + 11.8 (syllables/words) - 15.59. None under MIN_WORDS."""
    w, s, syl = counts(text)
    if w < MIN_WORDS:
        return None
    return round(0.39 * w / s + 11.8 * syl / w - 15.59, 1)


def main_text(html: str) -> tuple[str, str]:
    """The page's main text and where it came from: `main`, `role=main`, or `body` less header, nav and footer."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "template"]):
        tag.decompose()
    node, where = soup.find("main"), "main"
    if node is None:
        node, where = soup.find(attrs={"role": "main"}), "role=main"
    if node is None:
        node, where = soup.body or soup, "body"
        for tag in node(["header", "nav", "footer"]):
            tag.decompose()
    blocks = [" ".join(t.split()) for t in node.get_text("\n").split("\n")]
    return "\n\n".join(b for b in blocks if b), where


def html_lang(html: str) -> tuple[str | None, bool]:
    soup = BeautifulSoup(html, "html.parser")
    tag = soup.find("html")
    lang = (tag.get("lang") or tag.get("xml:lang") or "").strip() if tag else ""
    return (lang or None), bool(lang and LANG_RE.match(lang))


def translation_offer(html: str) -> tuple[bool, str | None]:
    """True and the evidence when the page offers another language; a page's own prose about 'language' in a
    paragraph is not an offer, nor is a link to a disclaimer or a language access plan, so only links, buttons, selects and options are read, plus known widget markup."""
    soup = BeautifulSoup(html, "html.parser")
    for el in soup.find_all(["a", "button", "select", "option"]):
        label = " ".join(el.get_text(" ").split()) or el.get("aria-label", "") or el.get("title", "")
        m = TRANSLATE_LABEL.search(label)
        if m and len(label) <= 60 and not NOT_AN_OFFER.search(label):
            return True, f"{el.name}: {label}"
    m = TRANSLATE_MARKUP.search(html)
    if m:
        return True, f"markup: {m.group(0)}"
    return False, None


def score(html: str) -> dict:
    text, where = main_text(html)
    words, sentences, _ = counts(text)
    lang, valid = html_lang(html)
    offered, evidence = translation_offer(html)
    return {"text_from": where, "words": words, "sentences": sentences, "fk_grade": fk_grade(text),
            "html_lang": lang, "lang_valid": int(valid), "translation_offer": int(offered),
            "translation_evidence": evidence}


def rule_rows(url: str, violations: list[dict]) -> list[dict]:
    rows = []
    for v in violations:
        tags = set(v.get("tags", []))
        rows.append({"url": url, "rule": v["id"], "impact": v.get("impact") or "minor", "nodes": v.get("nodes", 0),
                     "wcag21": int(bool(tags & WCAG21_TAGS)),
                     "tags": " ".join(sorted(t for t in tags if t.startswith("wcag")))})
    return rows


def tally(rules: list[dict]) -> dict:
    out = {i: sum(1 for r in rules if r["impact"] == i) for i in IMPACTS}
    out["rules_failed"] = len(rules)
    out["wcag21_rules_failed"] = sum(1 for r in rules if r["wcag21"])
    out["wcag21_serious_critical"] = sum(1 for r in rules if r["wcag21"] and r["impact"] in ("serious", "critical"))
    return out


# --- loading -----------------------------------------------------------------------------------------------------

def latest(kind: str, folder: Path = USABILITY_DIR) -> Path | None:
    files = sorted(folder.glob(f"{kind}_*.csv"))
    return files[-1] if files else None


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


NUMERIC = {"http_status", "requests", "words", "sentences", "lang_valid", "translation_offer", "rules_failed",
           "critical", "serious", "moderate", "minor", "wcag21_rules_failed", "wcag21_serious_critical", "nodes",
           "wcag21"}


def _value(field: str, raw: str):
    if raw == "":
        return None
    if field == "fk_grade":
        return float(raw)
    return int(raw) if field in NUMERIC else raw


def load(conn, pages_csv: Path | None = None, rules_csv: Path | None = None) -> tuple[int, int]:
    """Replace usability_page and usability_rule with the CSVs; returns (pages, rules)."""
    pages_csv = pages_csv or latest("pages")
    rules_csv = rules_csv or latest("rules")
    if pages_csv is None or rules_csv is None:
        return 0, 0
    pages, rules = read_csv(pages_csv), read_csv(rules_csv)
    conn.execute("DELETE FROM usability_rule")
    conn.execute("DELETE FROM usability_page")
    conn.executemany(
        f"INSERT INTO usability_page ({', '.join(PAGE_FIELDS)}) VALUES ({', '.join('?' * len(PAGE_FIELDS))})",
        [[_value(f, r[f]) for f in PAGE_FIELDS] for r in pages])
    conn.executemany(
        f"INSERT INTO usability_rule ({', '.join(RULE_FIELDS)}) VALUES ({', '.join('?' * len(RULE_FIELDS))})",
        [[_value(f, r[f]) for f in RULE_FIELDS] for r in rules])
    conn.commit()
    return len(pages), len(rules)
