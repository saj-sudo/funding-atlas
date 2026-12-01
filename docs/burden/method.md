# Application burden index: method (roadmap 14.1, 2026-12-01)

What a local government must have in hand, or do first, before it can apply to a state funding program, coded
item by item from the program's own page and the one guide that page links to. Nothing is inferred: every `yes` and `no`
carries a verbatim quote, the address it came from and the date it was read; anything the source does not say is
`not_stated`.

Why it exists: the prior-art check (`docs/prior_art.md`, 2026-11-29, re-checked 2026-12-01) found burden described
(GAO) and communities scored on their capacity to apply (Headwaters Economics' Rural Capacity Index), and one study
measuring match burden alone, but no one scoring individual state programs on what applying takes. A town with no
grants staff decides what to chase partly on this.

## The ten items

Each is coded `yes`, `no` or `not_stated` for the program as of the reading date.

| key | `yes` when the source says | `no` when the source says |
|---|---|---|
| `sam_uei` | the applicant must be registered in SAM.gov or hold a Unique Entity ID (UEI) to apply or to be awarded | registration is not needed, or only "encouraged" |
| `state_vendor` | the applicant must be registered as a state vendor, supplier or payee (eMMA, eVA, a state vendor number, W-9 on file as a condition) | it is not needed |
| `portal_account` | the application is submitted only through an online system that needs a user account or registration | paper, e-mail or an open form is accepted, with no account |
| `audit` | an audit (single audit, audited financial statements, an audit report or a current audit) must be submitted or be current to apply, or must be done and sent to the agency as a condition of the award | no audit is asked for ("may require" is `no`) |
| `match` | a cash or in-kind match or cost share is required | no match is required (an optional match that earns points is `no`, with the quote) |
| `resolution` | a resolution, ordinance or other formal authorization by the governing body must accompany the application or be in hand before award | it is not needed |
| `letters` | letters of support, commitment or partnership are required | they are optional or "encouraged" |
| `pre_application` | a pre-application, letter of intent, required consultation, eligibility check or required workshop comes before the full application | the source says there is none |
| `plans_reports` | a plan, engineering or feasibility report, environmental review, site control, cost estimate by a professional, or similar study must exist when applying | it is not needed |
| `reimbursement` | grant funds are paid as reimbursement of costs already incurred (the applicant fronts the cash) | funds are advanced |

Two more fields, not scored:

- `required_attachments`: the number of required attachments, only where the guide gives a list or checklist of them.
  `value` holds the count; the quote is the list's heading or first line.
- `ta_offered`: the source offers application help (a workshop, office hours, a named contact for pre-application
  review). Mitigating, not a burden; `yes`, `no` or `not_stated`.

## Rules

1. **Read the page, then one guide.** The guide is the application guide, NOFO, guidelines or program manual for the
   current or latest round, linked from the page. One document, chosen by hand and recorded as `guide_url`. Where the
   page links none, the program is coded from the page alone and the note says so.
2. **Quotes are verbatim** and short (one sentence or a list line), whitespace aside. `scripts/burden_check.py`
   checks every quote against the saved text it names; a quote not found is re-read or recoded `not_stated`.
3. **"Must", "required", "shall" are `yes`.** "Encouraged", "may", "preferred", "recommended", "strongly
   recommended" are `no` for that item, with the quote, because the source chose not to require it. "May" counts as
   `no` only when the choice is the applicant's: an agency's "the State may require" is `not_stated`. A `no` needs
   words that say so; "up to 100% financing" or "submit your application online" settles nothing and is `not_stated`.
4. **Law not cited is not read.** A requirement that applies through a statute or federal rule the source does not
   state (federal pass-through money usually carries a single-audit rule) is `not_stated`. This understates the
   burden of pass-through programs on purpose: the index measures what the applicant is told.
5. **A past round counts** when it is the latest the page links; the note names the round.
6. **A sub-case is not the program.** A requirement that applies only to some applicants or activities (a resolution
   for a slum-and-blight application only, a match for some activities only, a single audit above a spending
   threshold) is `not_stated`, with the case in the note.
7. **A refusal is not worked around.** A guide on a host whose `robots.txt` disallows the registry, or that answers 403,
   is recorded and the program is coded from what could be read.

## Score

- `burden_count`: the number of the ten items coded `yes`.
- `stated_count`: the number coded `yes` or `no`.

No weights: weighting a resolution against an audit would be a judgement the sources do not make. The two numbers are
always reported together, so a low count from a page that says little reads as "says little", not "easy".

## Sample

`scripts/burden_sample.py` on the database restored from `gh-pages`: state programs on a state page
(`v_navigator_program`, open or announced, deadline not past) with municipal tier `likely`. Within each state the
candidates are ordered by the first eight characters of `record_hash` (a fixed, arbitrary order), and up to two are
taken: the first, then one read the other way (state portal or agency page) if the state has both, else one from
another connector, else the next. On 2026-12-01: 227 programs in 28 states qualify; 47 are drawn, 19 read from
state portals and 28 from agency pages. The draw is written to `data/burden/sample_2026-12-01.csv`.

One drawn program could not be read and is not coded, so the index holds **46 programs in 27 states** (19 portal,
27 agency pages): Oregon's Levee Project Grant Fund (`www.oregon.gov/robots.txt` disallows `/biz` for every agent). It
is not replaced: Oregon has no other qualifying program. Vermont's VOREC and Municipal Planning Grant were skipped in
the first reading (the Vermont agency hosts disallow `ClaudeBot`, which the fetch script then honoured) and were read
and coded later on 2026-12-01 under the robots rule of that day, by which a training-crawler group does not bind the
registry.

## How the coding was done (2026-12-01)

`scripts/burden_fetch.py` saved each page and chosen guide as text (one GET each, robots checked, 3 s a host); the
guide for each program is in `data/burden/guides_2026-12-01.csv` with the reason when there is none. 46 pages or portal
records and 33 guides were read (one Alabama PDF has no text layer and counts as no guide). Five Claude agents coded eight
or nine programs each from the saved texts with this method and no network; `scripts/burden_check.py` then found all quotes in
the files they cite. A keyword sweep (SAM, UEI, vendor, W-9, audit, resolution, ordinance, reimburse) over every
`not_stated` item, and a full read of ten programs, led to seven recodes, each named in its program's note: six to
`yes` with a quote, and one `yes` to `not_stated` under rule 6. Three more (`no` to `not_stated` under rule 3) came
while building the program pages' display, when each `no` was read as a reader would read it. That review was also done by Claude. Then a separate agent re-coded five programs blind
(without the first codes) from the same texts: 57 of 60 items agreed, two of the three that differed were corrected
and one kept (`docs/burden/spotcheck_2026-12.md`). **No person has checked the codes.** The pages show only the reading
date and a link here (Saj, 2026-12-01); this section is where how it was coded is said. The two Vermont programs were
fetched and coded later the same day by one more Claude agent, with the same script, method and quote check, and their
texts got the same keyword sweep; they were not in the full read of ten or the blind re-code.

## Where it lives

- `data/burden/sample_<date>.csv`: the draw. `data/burden/codes_<date>.csv`: one row per program and item
  (connector, source id, item, code, value, quote, quote URL, date read, note).
- `program_burden` (migration 0014), loaded by `cli.py burden-load`; `v_burden` (one row per program) and
  `v_burden_summary` (counts by how the state is read, by funding source and by item).
- `docs/burden/memo_<date>.md`: what the reading found.

## Limits

Coded by AI agents and reviewed by AI, not yet by a person; 46 programs; one reading date. The quote check catches a quote that is not in the source; it cannot
catch a requirement that was missed. The sample is municipal-likely state programs open on the day, not every state
program. A guide for a past round may differ from the next one.
