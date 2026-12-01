# What 81 connectors taught me about state grant data

> **Draft for Saj, not published; every number traces to docs/findings/queries.sql** (Q1 to Q15, run 2026-12-01 on a
> copy of the database restored from `gh-pages`, last run 2026-11-30) or to the doc and line named beside it.
> Roadmap 14.6.

*Saj Chandoo, draft of 2026-12-01*

## What I built

Since mid-October I have been building funding-atlas, a registry of public funding programs indexed by place. Each
source gets a small program I call a connector: it reads one portal or one agency's pages once a day, turns what it
finds into records, and logs what changed. There are 81 in the code. Eighty have stored data (Alabama's ADECA reader
was built today), and 78 of those read state sources: 38 states, 4,120 state program records (Q1). The daily runs go
from 2026-10-16 to 2026-11-30, 1,976 runs, 13 of them failed (Q2). This is what that data says about how states
publish grant programs, from one registry built by one person.

## Rows, prose, or nothing

States publish in three ways I can read, and the way decides almost everything after it.

| How the state is read | States | Live records | Status I cannot read | No date and not rolling |
|---|---|---|---|---|
| A portal with rows | 13 | 3,192 | 1.1% | 2.0% |
| Agency web pages | 25 | 682 | 54.3% | 64.2% |
| A directory (no status, no dates) | 2 | 202 | 100% | 100% |

Q5 and Q6. "Live" means the record was in its connector's last good run. Kentucky and North Dakota are read both ways.

California is 2,036 of the portal records (Q4), so that row leans on one very good CSV, but the pattern holds state by
state. In nine of the eleven portal-only states, the share of records with a date or a rolling window rounds to 100%;
West Virginia (73%) and New Mexico (57%) are the exceptions, and West Virginia's 35 rows are the only portal records
whose status I cannot read (Q4). Of the 23 states I read only through agency pages, 16 give a date or a rolling window
for under half their records, and Indiana, Kansas and Mississippi for none (Q7). Business Oregon lists 102 programs; 7
give a date or a rolling window (Q4).

Rows are rare. In my October survey of every state, WebGrants storefronts were the only vendor with a public listing
in more than one state; every other system was a login or a script-only page on the public side, bar two single-state
exceptions (`docs/surveys/state_portals.md`, lines 91 to 95). Even the CommonGrants feeds listed for California,
Maryland, Pennsylvania and Washington are not the states' own: each is a reference proxy a company, Agile Six, runs on its own
host (`docs/commongrants_states.md`, lines 16 to 22), and California's had not synced a record since 2026-10-06 (lines
61 to 62). Twelve states have no state connector at all (`docs/ROADMAP.md`, lines 125 to 128); why is below.

## No deadline, no status

Of 4,076 live state records, 607 (14.9%) carry a status I cannot read and 704 (17.3%) give neither a deadline nor a
rolling window (Q6). Most of that is agency pages: 438 of their 682 records give no date and are not rolling, and 287
of those have no sentence about timing my reader could find (Q6). The other 151 say things like "Applications for 2026
are closed", which a person can use and a calendar cannot.

Some of the `unknown` is my strictness. Status is what the source says on the day, `unknown` beats a guess, and a month
and a day with no year stays `unknown` (`docs/ROADMAP.md`, line 616). I would rather show a gap than invent a deadline.

Open-ended programs are common: 324 live state records are marked rolling, and 211 carry a portal's open-ended label,
"Ongoing" in California or "No end date" in Illinois (Q8). I wanted to count "contact the agency" wording and could not
do it honestly: my readers drop contact lines before storing text, so the 25 records where the phrase survives are a
floor, not a count (Q8).

## How often records change, and who changed them

This surprised me most. After each connector's first read, 566 of the logged changes to state records (a field moved,
or a record left its source) came in a run that followed a release of my own code for that connector: 83.7% (Q14).
Only 110 came from runs with nothing of mine in between, touching 101 programs, 2.5% of the 4,120 (Q14). Per 1,000
daily reads of a record, sources changed agency-page records 1.78 times and portal records 0.65 times; my releases
moved them 3.4 and 4.25 times (Q10).

| Field (Q11) | Changed by sources | Changed after my releases |
|---|---|---|
| Status | 49 | 26 |
| Deadline date | 29 | 22 |
| Deadline sentence | 23 | 19 |
| Opening date | 16 | 4 |
| Applicant types | 5 | 377 |
| Funding source | 2 | 120 |

When an agency changes a record, it changes the timing. When I change one, it is mostly how I read who can apply and
where the money comes from. The commonest status move from a source was open to closed (25, Q12). Records also just
vanish: 28 left their source's list, 23 of them Illinois CSFA rows and WebGrants storefront rounds, which disappear
when a round closes instead of turning to closed (Q15).

Two cautions. A change after a release may still be the agency's, since the log knows only that my release landed
between two runs (`db/migrations/0010_code_release.sql`, lines 14 to 15); 566 is an upper bound on my share. And
nothing here says how often programs changed before I started reading them.

## Who blocks a reader

My reader names itself (`funding-atlas/0.1`, with the project's address), reads public pages once a day, and never
uses a headless browser to get past anything. This is what stopped it.

| What stopped the reader | Count | Source |
|---|---|---|
| A bot wall on the state's grant source, from the daily runner too | 7 states (AK, CO, ID, ME, MI, RI, MN) | `docs/ROADMAP.md` 125 to 127 |
| A bot wall on one agency in a state I otherwise read | 7 hosts (Kansas's Infrastructure Hub, FloridaCommerce, five Arizona agencies) | `state_portals.md` 101 to 107; `docs/connectors/arizona.md` 10 to 15 |
| A list only a browser script can draw | 2 states (UT, WY) | `state_portals.md` 192 |
| `robots.txt` refusing every reader | 2 of 76 page hosts on 2026-12-01 (VDOT; Business Oregon's `/biz`); earlier, Maryland's GOCPP | `docs/ROADMAP.md` 106 to 108, 514 |
| `robots.txt` groups for AI crawlers only | 10 hosts in 6 states | connector docs, below |

Bot walls are the main reason a state is missing: 7 of the 12 with no connector. They are not always steady.
Tennessee's site answered 403 to 21 of 21 requests from the runner one afternoon (`docs/connectors/tennessee.md`, line
20) and has read cleanly on the daily runs since (`docs/ROADMAP.md`, lines 99 to 100). Inside the states I read,
failures are rare: 8 of the 13 failed runs were Pennsylvania's search vendor answering 401 between 2026-10-29 and
11-04, until my reader followed pa.gov's move to its own search proxy (Q3; `docs/connectors/pa_grants.md`, lines 9 to
14).

The AI-crawler groups are new. In the October survey, ADECA's was the only robots file naming an AI crawler
(`state_portals.md`, line 27). Since then I have met them at Arkansas DOT, Arizona's water finance authority, Nebraska
Game and Parks, NIFA and South Dakota Housing (`arkansas.md` 16, `arizona.md` 14, `nebraska.md` 16 to 17,
`south_dakota.md` 17), and on all four Vermont agency hosts, which added theirs after I first surveyed them
(`vermont.md`, lines 42 to 44). Until today I skipped every host with such a group. Today I settled the rule: my reader
is bound by the `*` group and by any group naming it, and a group for an AI-training crawler is about training, which
this is not (`docs/ROADMAP.md`, lines 103 to 105 and 728). The two hosts whose `*` group refuses everyone get asked
first; a no, or no answer by 2026-12-15, and I stop (lines 109 to 111).

## What applying takes

In a separate reading of 46 state programs in 27 states, the page and one linked guide settled on average 3.0 of ten
things a town might need before applying; six programs settled none, and the page alone settled 1.2
(`docs/burden/memo_2026-12.md`, lines 9 to 11, 67 to 68). Most often stated: a match (16 programs), a grants-system
account (16) and a governing-body resolution (15); 33 of 46 named someone to ask for help (lines 12 to 16). Agency
pages did better than portals here, 3.6 items to 2.1, mostly because they link a guide (lines 22 to 25). AI agents
coded these and no person has checked the codes yet (lines 72 to 80).

## How usable the pages are

An automated scan of 401 grant pages in 34 states found 52% failing at least one serious or critical WCAG 2.1 check a
machine can find (`docs/usability/memo_2026-12.md`, lines 1 and 8 to 9): low contrast and unnamed links on 29% of pages
each, missing image text on 14% (lines 11 to 13). The median page reads at grade 10.0 (line 14). Portal pages did worse,
64% failing against 50% of agency pages (lines 18 to 20). States must meet WCAG 2.1 AA by April 26, 2027 under the ADA
Title II rule (line 13). Machine checks find only part of what fails, so these are floors (lines 8 to 10).

## What this means

**For a town with no grants staff.** If your state publishes through agency pages, the page often will not say
whether a program is open: more than half the agency-page records I hold have no status I can read (Q6). Not stated
is not closed. Pick the few programs that fit your town, watch those pages (the registry keeps a feed for each), and
call the program contact in the quiet months. Start the slow parts before a round opens: a council resolution, SAM.gov
registration, a grants-system account and a current plan take weeks to months, and most pages never mention them
(`docs/burden/memo_2026-12.md`, lines 59 to 62). And when you read a change log, mine included, ask who made the change.

**For state agencies.** One dated line on each program page would do more than anything else here: "Next round opens
March 2 and closes April 15", or "Rolling: apply any time", or "Not accepting applications; next round expected fall
2027". Today 438 agency-page records have neither a date nor a rolling window (Q6). If you can, publish programs as
rows: California's whole portal costs my reader one request a day (`docs/commongrants_states.md`, line 73). Say on the
page what applying takes, above all the resolution, the match and whether you pay by reimbursement. If your robots
file is meant for AI training crawlers, name them in their own group and leave `*` open to readers that send residents
your way. And check your page template: on Maryland's SharePoint agencies and Georgia DCA, one template fix would clear
an accessibility failure from many pages (`docs/usability/memo_2026-12.md`, lines 89 to 90).

## Limits

- **One registry's view.** I read one to eight agencies a state, one or two in 14 of the 23 agency-only states (Q4),
  so a state's numbers describe the pages I read, not everything it publishes.
- **A short window.** 7 to 52 good runs a connector (Q2). Nothing before a first read is in the log, and a change to a
  field I do not store is not counted.
- **Ours or theirs is a timing rule**, not a diagnosis (Q9).
- **My rules shape the unknowns.** A reader that guessed more would report fewer.
- **The burden and usability readings** are one day each, by AI agents or machine checks, unchecked by a person.
- **Blocks are counted from the hosts I tried.**
