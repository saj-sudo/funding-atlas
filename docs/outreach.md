# Outreach: routes, the note, the log

The registry is live (https://saj-sudo.github.io/funding-atlas/) and Maryland has eight agencies, so the next action
on the roadmap is a conversation, not a connector. This file holds what that takes: who to write to, what to say, and
who has been written to. Answers decide what gets built next (the roadmap's "the town names the next agency").

## Routes, in order (decision 2026-10-15, restated 2026-11-03)

1. Five small-town administrators whose towns recently received a DHCD or MHT award (the award lists on
   dhcd.maryland.gov and mht.maryland.gov name them).
2. Maryland Municipal League staff.
3. Rural councils of governments: Tri-County Council for Western Maryland, Tri-County Council for Southern Maryland,
   Tri-County Council for the Lower Eastern Shore, Mid-Shore Regional Council, Upper Shore Regional Council.
4. Grant Professionals Association, Maryland chapter; ELGL (Engaging Local Government Leaders).
5. The Governor's Grants Office.

Then Virginia and Delaware by the same routes once a Maryland conversation has happened.

## The four questions (the page footer, `scripts/build_site.py` `READER_QUESTIONS`)

1. What is open right now that is not on this page?
2. Which rows should not be here, and why?
3. Which columns do you actually use when deciding whether to apply? Which are noise?
4. Where do you look for this today, and what does that source get right that this one does not?

## The links to send

- Maryland page: https://saj-sudo.github.io/funding-atlas/md/
- Subscribe (Atom, works in Outlook, a feed reader, or Slack's RSS app): https://saj-sudo.github.io/funding-atlas/md/feed.xml
- The same as JSON: https://saj-sudo.github.io/funding-atlas/md/changes.json
- Every state: https://saj-sudo.github.io/funding-atlas/ and https://saj-sudo.github.io/funding-atlas/feed.xml
- Code and rules: https://github.com/saj-sudo/funding-atlas

## The note (route 1, a town administrator; drafted 2026-11-03, not yet sent)

Fill in the three brackets. Keep it under a screen; the ask is five minutes and one answer.

```
Subject: A page that lists what your town can apply for, and a way to be told when it changes

Hi [name],

I'm Saj, a data manager in Maryland building a small open tool on my own time, and [Town] came up because of your
recent [DHCD/MHT] award. I'd like five minutes of your reaction, not a meeting.

The tool reads state agency and federal grant pages every day and keeps one list of what a Maryland town can apply to
right now, with the deadline and who's eligible, as the agency states it. Maryland's page:
https://saj-sudo.github.io/funding-atlas/md/

It also publishes a change log you can subscribe to, so instead of checking agency sites you get told when a round
opens, closes or reopens: https://saj-sudo.github.io/funding-atlas/md/feed.xml (works in Outlook, any feed reader, or
Slack's RSS app).

If you look at it once, I'd want to know:
1. What is open right now that is not on this page?
2. Which rows should not be here, and why?
3. Which columns do you actually use when deciding whether to apply? Which are noise?
4. Where do you look for this today, and what does that source get right that this one does not?

Even one answer helps. The code and every rule are public, so if something is wrong I can fix it the same week.

Thanks,
Saj
```

Variants for routes 2 to 5 are the same note with the second paragraph's opener changed: "the League's members",
"the Council's towns", "your members", "the agencies the Office points towns to". Write them when route 1 has produced
one reply, so the reply shapes them.

## What to expect them to find (so the reply is not a surprise)

- The Maryland page shows the open and forecasted rows a town can apply to, federal rows included, and a collapsed
  "between rounds" group of recent closed state programs. Blank fields mean the agency's page did not say.
- Known gaps a reader may name first: GOCPP's law-enforcement rounds (the office blocks crawlers; ask them for a
  feed), Main Street Improvement Grant (tagged nothing because the page never says "municipality"), MDOT's SHA
  programs on roads.maryland.gov (not read), MDEM's HMGP/BRIC/EMPG (not on its roster yet).

## Permission asks: robots.txt (drafted 2026-12-01, not sent)

Two agencies' `robots.txt` files refuse every general reader, ours included (decision 2026-12-01: ask first, keep
reading while asking, drop on a refusal or no answer by **2026-12-15**). Saj picks the recipient from each agency's
contact page and sends. No individual staff address is kept here.

### VDOT, Local Assistance Division

To: [VDOT Local Assistance Division, from its contact page]
Subject: Permission to read the Local Assistance program pages once a day

> Hello,
>
> I run Funding Atlas (https://saj-sudo.github.io/funding-atlas/), a free, open registry that lists the state and
> federal funding programs a town or county can apply for, state by state, with deadlines and a log of what changed.
> For Virginia it lists the Local Assistance programs, among them the Access Roads programs, each linking back to your
> pages.
>
> To keep those entries current, a small script reads the Local Assistance page and the six program pages it links,
> once a day, a few seconds apart. It identifies itself as `funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)`. I
> found that www.vdot.virginia.gov/robots.txt asks general crawlers not to read the site, so I am writing to ask
> whether that reading is acceptable to VDOT, or whether you would prefer another source (a feed, a list, or a person
> to check with).
>
> If you would rather it stop, it will stop and the entries will point readers to your pages instead. I'll take no
> answer by December 15 as a no.
>
> Thank you,
> Saj Chandoo
> Funding Atlas

### Business Oregon

To: [Business Oregon, from its contact page]
Subject: Permission to read the Programs index once a day

> Hello,
>
> I run Funding Atlas (https://saj-sudo.github.io/funding-atlas/), a free, open registry that lists the state and
> federal funding programs a town or county can apply for, state by state, with deadlines and a log of what changed.
> For Oregon it lists the programs on Business Oregon's Programs index, each linking back to your pages.
>
> To keep those entries current, a small script reads the Programs index and the program pages it links once a day,
> a few seconds apart. It identifies itself as `funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)`. I
> found that www.oregon.gov/robots.txt asks general crawlers not to read pages under /biz, so I am writing to ask
> whether that reading is acceptable to Business Oregon, or whether you would prefer another source (a feed, a list,
> or a person to check with).
>
> If you would rather it stop, it will stop and the entries will point readers to your pages instead. I'll take no
> answer by December 15 as a no.
>
> Thank you,
> Saj Chandoo
> Funding Atlas

### Pennsylvania eGrants (drafted 2026-12-01, not sent)

To: [the pa.gov grants team, from https://www.pa.gov/grants contact or feedback link]
Subject: Is the eGrants beta API at egrants-apibeta.azurewebsites.net yours to rely on?

> Hello,
>
> I run Funding Atlas (https://saj-sudo.github.io/funding-atlas/), a free, open registry that lists the state and
> federal funding programs a town or county can apply for, state by state, with deadlines and a log of what changed.
> For Pennsylvania it lists the grants on pa.gov's grant search, each linking back to its pa.gov page.
>
> Today it reads each grant page once a day (about 380 pages, a few tenths of a second apart). A public JSON route,
> https://egrants-apibeta.azurewebsites.net/api/grants/, returns the same records in one request, and a CommonGrants
> demo project names it as "Pennsylvania's eGrants Beta API". Before I read from it instead, two questions:
>
> 1. Is it the Commonwealth's, and is it meant for public use, or is it a test deployment?
> 2. If it is yours, it is answering with Django's debug pages switched on (any unknown address shows the debug 404
>    page). You may want to turn that off.
>
> If you would rather I keep reading pa.gov's pages, nothing changes.
>
> Thank you,
> Saj Chandoo
> Funding Atlas

### Maryland DoIT, the state web platform (drafted 2026-12-09, not sent)

To: [Maryland Department of Information Technology, from its contact or web services page]
Subject: Automated reads of agency funding pages now blocked by a Cloudflare challenge

> Hello,
>
> I run Funding Atlas (https://saj-sudo.github.io/funding-atlas/), a free, open registry that lists the state and
> federal funding programs a town or county can apply for, state by state, with deadlines and a log of what changed.
> Maryland was its first state: it lists about 150 programs from DHCD, Commerce, MHT, MEA, DNR, MDEM, MDE and MDOT,
> each linking back to the agency's own page.
>
> To keep those entries current, a small script reads each program page once a day, a few seconds apart, and
> identifies itself as `funding-atlas/0.1 (+https://github.com/saj-sudo/funding-atlas)`. It follows each site's
> robots.txt. Since December 9, every maryland.gov agency site answers it with a Cloudflare challenge, robots.txt
> included, so the registry can no longer see changes to Maryland's programs.
>
> Could the reader be allowed (for example by its User-Agent), or is there a feed or list you would rather it use? If
> you would rather it stop, it will, and the entries will point readers to the agencies' pages instead.
>
> Thank you,
> Saj Chandoo
> Funding Atlas

## Log

| Date | Route | Who | Sent | Reply | What it changes |
|---|---|---|---|---|---|
| 2026-12-01 | Permission ask (robots.txt) | VDOT Local Assistance Division | drafted, not sent | | keep or drop `va_vdot` on 2026-12-15 |
| 2026-12-01 | Permission ask (robots.txt) | Business Oregon | drafted, not sent | | keep or drop `or_biz` on 2026-12-15 |
