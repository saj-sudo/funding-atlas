# Page usability scan: method (roadmap 14.2, 2026-12-01)

How hard a state grant program page is to use, read once on a date and compared state by state, on three measures:
automated accessibility checks, the reading level of the page's own text, and whether the page declares its language
and offers another. Nothing here is a judgement of a page by a person; every number comes from a tool run the same way
on every page, and the tools' limits are stated below.

Why it exists: the prior-art re-check of 2026-12-01 (`docs/prior_art.md`) found state website benchmarks newer than
the 11-29 verdict allowed (Recite Me 2025, Adobe's Digital Government Index, the Silktide Index), but all of them look at
state homepages or a general sample of a state's site. None isolates the pages where a town learns about a grant, and
the reading-level work on grant notices (Simpler NOFOs) is federal only. The registry already holds those pages.

The legal frame: the Department of Justice's ADA Title II rule (89 FR 31320, 2024-04-24, doc 2024-07758) makes WCAG 2.1
Level AA the standard for state and local government web content. An interim final rule (91 FR 20902, 2026-04-20,
doc 2026-07663) moved the compliance dates by a year: **April 26, 2027** for public entities of 50,000 or more, which
includes every state government, and **April 26, 2028** for smaller ones and special districts. Checked in the Federal
Register on 2026-12-01; DOJ's regulatory agenda of 2026-08-14 (doc 2026-16606) was found and not read.

## Sample

`scripts/usability_sample.py` on the database restored from `gh-pages`: every state program page a connector reads,
one row per distinct URL, up to ten per connector and state, ordered within each by the first eight characters of
`record_hash` (the burden sample's fixed, arbitrary order). Connectors whose stored URLs are links a portal lists, never
read (`ca_grants`, `nm_dfa`, `nc_grants`, `wa_fund_directory`), are left out, as are `ny_sfs`'s agency links; the
list is `scripts/robots_audit.py`'s. A portal connector's page is the program page the registry links to (an eGrants
or WebGrants opportunity page, a pa.gov program page). On 2026-12-01: 426 pages on 76 hosts in 34 states
(`data/usability/sample_2026-12-01.csv`). The cap keeps one large portal from deciding its state's numbers; a state with
several agencies read has more pages (Maryland 64, Virginia and Delaware 32).

## How each page is read

1. **Robots first.** `scripts/usability_scan.py robots` checks every URL with `scripts/burden_fetch.py`'s `allowed`
   (the 2026-12-01 rule: the registry's agent is bound by `User-agent: *` and by groups naming it). A refused page is
   recorded as `robots` and not loaded.
2. **One load in a browser** (Saj's choice, 2026-12-01, over reading saved HTML offline: colour contrast and
   script-built content need the page as a browser draws it). `scripts/a11y/pages.js` loads each allowed page once in
   Chromium with the registry's own User-Agent (`funding-atlas/0.1 (+repo)`), 1280 by 900, light, at least 3 s between
   pages of one host, four hosts at a time. A page load fetches its stylesheets and scripts; images, media and fonts
   are not fetched (axe reads the document and its styles, not pictures). The number of requests each load made is
   recorded. A 403, 429 or 503, or a bot-check page, is recorded as `blocked`; nothing is retried around.
3. **Accessibility**: axe-core 4.10.2 (the version pinned for the site's own audit, `scripts/a11y/package.json`) with
   the WCAG 2.0, 2.1 and 2.2 A and AA rule tags. A page's measure is the number of **rules** it fails (each rule once,
   however many elements fail it), split by axe's impact (critical, serious, moderate, minor) and by whether the rule
   belongs to WCAG 2.0/2.1 A or AA (the ADA standard) or only to 2.2.
4. **Reading level**: the Flesch-Kincaid grade, 0.39 x words per sentence + 11.8 x syllables per word - 15.59, on the
   page's main text: `<main>` if the page has one, else `role="main"`, else the body less header, nav and footer
   (recorded as `text_from`). A line break between blocks ends a sentence, so headings and list items count as the
   short sentences a reader meets. Syllables are counted by vowel groups with the usual English corrections (silent
   final e, -es, -ed), written out in `pipeline/usability.py` rather than taken from a library. Under 100 words: no
   grade. The line drawn in the summary is grade 10, the target HHS's Simpler NOFOs set for federal notices.
5. **Language**: whether `<html lang>` is present and well formed (WCAG 3.1.1), and whether the page offers another
   language: a link, button, select or option labelled Español, Spanish, Translate, Translation, Language(s) or
   Idioma(s), or a known translation widget's markup (Google Translate, GTranslate, Weglot). The matched text is kept
   as evidence. Prose that mentions language is not an offer.

## Where it lives

- `data/usability/pages_<date>.csv`: one row per sampled URL (outcome, status, requests, words, grade, language,
  rule counts). `data/usability/rules_<date>.csv`: one row per page and failed rule (impact, failing elements, WCAG
  2.1 or not, tags).
- `usability_page` and `usability_rule` (migration 0015), loaded by `cli.py usability-load` on every daily run;
  `v_usability_state` (the state table), `v_usability_rule` (which rules fail where), `v_usability_program` (each
  stored program beside its page's reading).
- `docs/usability/memo_2026-12.md`: what the reading found.
- The saved pages and axe results stay outside the repository; only the scores are kept.

## Limits

- **Automated checks find only part of what WCAG asks.** A page with no failed rule is not shown to conform; a failed
  rule is a real failure on that page on that day. Many criteria (meaningful alt text, logical reading order, keyboard
  traps in widgets, captions) need a person.
- **One reading, one place.** Pages were loaded on 2026-12-01 from a cloud container, not the daily runner; a host
  that answers one network and refuses another is recorded as it answered this one.
- **The grade is a formula.** Flesch-Kincaid counts sentence and word length, not whether the text is clear; long
  program names and agency jargon raise it, short menu lines in a page without `<main>` lower it. Pages without
  `<main>` include sidebars, which is part of what a reader meets.
- **The language check sees offers, not quality.** A Google Translate widget counts as an offer; whether a translated
  page is usable is not measured.
- The sample is the pages the registry reads, capped at ten a connector and state, not every page a state publishes.
