# 50-state portal census (milestone 8.2), light depth

Census date 2026-10-18. Every state plus DC, one row each, asking the Pennsylvania question 51 times: does the state run
a public central index of its grant programs, and does that index state a status or at least dates, so that one
connector would bring the state onto the navigator? The Mid-Atlantic rows (MD, DE, PA, VA, DC, WV, NJ) carry over from
`docs/surveys/mid_atlantic.md` with their status codes re-checked; everything else is new.

**Light** means three to five fetches a state: the candidate portal's landing page, one listing page, `robots.txt`.
No agency-by-agency work and no raw samples, except for the one vendor question the roadmap carried (8.1, WebGrants),
where one list page and one opportunity page per state were read. Candidate URLs came from web search; every cell comes
from a fetch with `curl`, user agent `funding-atlas-survey/0.1 (+https://github.com/saj-sudo/funding-atlas)`, through
the session's HTTPS proxy. The status code is the final response after redirects. Hosts that refused this client
(Akamai, CloudFront, Cloudflare challenge, DataDome, Radware captcha, Azure WAF, TLS or connection failures through the
proxy) are recorded as `blocked` with the cause and were not worked around. A `JS shell` is a page whose data is loaded
by script and whose endpoint was not visible in the HTML; it was not reverse-engineered.

## The table

Verdicts: **one connector away** (a public index with a labelled status or with dates); **vendor candidate** (a shared
vendor with a public listing); **agency connectors** (no index; the agencies would be surveyed one by one); **seed list**
(a state-run directory of programs with no status or dates: an enumeration aid, not a record source); **blocked**;
**not found**; **built**.

| State | Central grants portal | Platform / vendor | Public listing | Access | Code | Verdict | Note |
|---|---|---|---|---|---|---|---|
| **MD** | `https://grants.maryland.gov/` → `/Pages/Grants-Office.aspx` | SharePoint on-prem; agencies Drupal 11, SharePoint, WordPress | none (a link list); status lives on agency pages | robots restricts CMS paths; GOCPP disallows all | 200 | built | 7 connectors, milestones 3 to 7 |
| **AL** | `https://adeca.alabama.gov/about/funding-opportunities/` | WordPress (ADECA) | programs, prose: "currently open opportunities only", a grant calendar | `robots.txt` is one rule: `User-agent: ClaudeBot / Disallow: /`; no rule for other agents | 200 | agency connectors; **ADECA built 2026-12-01** (`al_adeca`) | the only robots file in the census that names an AI crawler; a decision for the operator, not the connector. Settled 2026-12-01 by the robots rule (a `ClaudeBot` group does not bind `funding-atlas/0.1`): see `docs/connectors/alabama.md` |
| **AK** | `https://www.commerce.alaska.gov/web/dcra/` | DataDome | blocked | 403 on every path, `robots.txt` included | 403 | blocked for good | DCCED runs CDBG and the Community Assistance Program; probed from an Actions runner 2026-11-04 (roadmap 12.0): page and robots 403, DataDome |
| **AZ** | `https://grants.az.gov/` → `https://ospb.az.gov/grants-resources` | Drupal 11; eCivis / Euna Grants Network | login only: "Arizona Funding Opportunities" links to `gn.ecivis.com` (login page) | `robots.txt` redirects to the page; no robots served | 200 | agency connectors; State Parks built (`az_parks`), the rest walled, 2026-11-17 | the state pays for Euna Grants Network research access; nothing public. 12.6j survey (`docs/connectors/arizona.md`): Housing, ADOT, DEMA, Commerce and State Parks' WebGrants storefront answer a Cloudflare challenge from the proxy and from Actions, robots included; WIFA disallows `ClaudeBot`; only State Parks' program pages are readable (seven programs, no dates stated) |
| **AR** | none found; AEDC's grants now at `https://www.arkansasedc.com/community-resources/community-development-block-grant` (the census URL 404s, 2026-11-14) | Sitefinity (AEDC); the state's WordPress (Agriculture, Public Safety, Parks) | programs, prose (CDBG pages) | open; ARDOT disallows `ClaudeBot` | 200 | agency connectors: **built 2026-11-14 (12.6h)**, `docs/connectors/arkansas.md` | DFA Intergovernmental Services page 404 at the searched URL |
| **CA** | `https://www.grants.ca.gov/` with the open-data export `california-grants-portal-data.csv` on `data.ca.gov` (CKAN) | WordPress site; CKAN dataset, daily CSV | **programs with labelled status**: 2,023 rows; `Status` active 167, closed 1,853, forecasted 3; `OpenDate`, `ApplicationDeadline`, `ApplicantType`, `FundingSource`, `MatchingFunds`, `EstAmounts`, `LastUpdated`, `GrantURL`, 37 columns | robots allows all, Yoast sitemap; CSV via CKAN redirect to object storage | 200 | **one connector away** | the largest and cheapest source in the census: one file |
| **CO** | `https://dlg.colorado.gov/local-community-funding-guide` | CloudFront | blocked | 403 "request could not be satisfied" on every `colorado.gov` path, robots included | 403 | blocked for good | the Local Community Funding Guide (DOLA) is the index, per search; probed from an Actions runner 2026-11-04 (roadmap 12.0): page and robots 403, CloudFront |
| **CT** | `https://portal.ct.gov/opm/igpp/grants` | Sitecore | programs, prose: three IGPP grants (LoCIP, Mashantucket Pequot/Mohegan Fund, Municipal Grants in Aid); `/grants` 404 | robots restricts Sitecore paths | 200 | **built, the municipal four** (2026-11-05, roadmap 12.6b): `ct_doh`, `ct_dot`, `ct_deep`, `ct_demhs` on `connectors/connecticut_portal.py`, 14 programs | one Sitecore portal, three templates; OPM's formula grants and tax relief left out |
| **DE** | none; UD IPA "Master Grant Portal" is Looker Studio | WordPress agencies | agency prose | allows | 200 | **built, the municipal five** (2026-11-03): `de_dnrec`, `de_dema`, `de_deldot`, `de_dsha` | carried over |
| **DC** | `https://communityaffairs.dc.gov/topic/grants-and-funding` | Drupal 7 | notices only | `Crawl-delay: 10` | 200 | out of scope | carried over; no municipalities |
| **FL** | `https://dosgrants.com/` (Department of State only); FloridaCommerce `floridajobs.org` | ASP.NET (DOS Grants); Azure WAF on FloridaCommerce | an application system for one department's culture, history, library and elections grants; FloridaCommerce 403 | dosgrants robots served as an HTML page | 200 / 403 | agency connectors; FloridaCommerce blocked for good | no statewide index; probed from an Actions runner 2026-11-04 (roadmap 12.0): FloridaCommerce page and robots 403, Azure WAF JS challenge |
| **GA** | none found; `https://dca.georgia.gov/` | Drupal 10 | not found: `/funding-opportunities` 404, home carries no grants link, `grants.georgia.gov` does not resolve | standard Drupal robots | 200 | not found | DCA CDBG awards are announced as news |
| **HI** | `https://grants.hawaii.gov/` → `https://federalawards.hawaii.gov/` | WordPress | none: an Office of Federal Awards Management page, no listing; the Legislature's Grant-in-Aid pages answer a Cloudflare challenge | | 200 / 403 | not found | |
| **ID** | `https://commerce.idaho.gov/incentives-and-financing/grants/` | Cloudflare challenge | blocked ("Just a moment"), robots included | | 403 | blocked for good | Commerce lists CDBG, Gem Grant, RCIF per search; probed from an Actions runner 2026-11-04 (roadmap 12.0): page and robots 403, Cloudflare challenge |
| **IL** | `https://gata.illinois.gov/grants/csfa.html`, an iframe of `https://omb.illinois.gov/public/gata/csfa/` (Catalog of State Financial Assistance) | state-run ASP.NET catalog; applications in AmpliFund (`GMS` prefix) | **programs with dates**: Funding Opportunities list 123 rows (Opportunity Title, Agency, Application Date Range, Award Range); Program list 1,562 rows; agency list; weekly mailing list | GATA robots standard; `omb.illinois.gov/robots.txt` answers a BIG-IP logout page | 200 | **one connector away** | listed on the opportunities page means open; HTML tables |
| **IN** | `https://www.in.gov/sba/grants/state-agency-grant-opportunities/` | Euna Grants (AmpliFund) | "Click Here for Opportunities listed with Euna Grants Powered by AmpliFund"; the link is not in the static HTML; `in.amplifund.com` does not resolve (probed 2026-11-04) | in.gov robots allows, sitemap | 200 / 000 | agency connectors | AmpliFund has no public list anywhere (12.2): a client host's `/Public/Opportunities` is a login redirect (Illinois to the state's ADFS, Nebraska to `account/login.aspx`); only `/Public/Opportunities/Details/<guid>` pages are public, reached from a state's own list |
| **IA** | `https://www.iowagrants.gov/storefrontFOList.do` | **WebGrants** (Dulles Technology) storefront | **programs with labelled status**: 27 opportunities; columns ID, Status (`Posted`), Categorical Area, Agency, Program Area, Title, Posted Date, Pre-Application Due Date, Final-Application Due Date; detail page adds Award Amount Range, Project Dates, Recurring Opportunity, Program Officer, Eligible Applicants (prose) | robots 404 (none) | 200 | **one connector away; WebGrants vendor** | the home page is a login; the storefront is public |
| **KS** | `https://www.kshub.gov/` (Kansas Infrastructure Hub) | Akamai | blocked (403, robots included); Commerce `kansascommerce.gov/program/community-programs/` is WordPress prose | | 403 / 200 | blocked for good (hub); agency connectors | probed from an Actions runner 2026-11-04 (roadmap 12.0): hub page and robots 403, Akamai |
| **KY** | `https://dlg.ky.gov/grants/state/Pages/default.aspx`; `https://www.dlgportal.ky.gov/en-US` (DLG Portal, state grants moved there 2026-09-28) | SharePoint; the portal is a Dynamics-style "EYGA Grants Management Portal" | programs, prose on DLG; the portal has an Opportunities tab (JS shell) | robots restricts SharePoint paths; sitemap | 200 | **built** (2026-11-04, roadmap 12.5): `ky_dlg`, the portal grid's own JSON (`/en-US/Services/GetGrantOpportunities/`, Open and Expired) plus one server-rendered page per opportunity; 4 open DLG state-grant rounds | the census's "JS shell" was a shell over a plain GET; DLG's SharePoint program pages beyond the portal stay 12.6 |
| **LA** | `https://www.doa.la.gov/doa/ocd/` | custom | prose; LGAP page 404; `larc.la.gov` does not resolve | robots 404 | 200 | not found | OCD is disaster recovery and LGAP |
| **ME** | `https://www.maine.gov/moca/funding` | CloudFront | blocked (403 on every `maine.gov` path) | | 403 | blocked for good | MOCA's Maine Community Funding Finder is the index, per search; probed from an Actions runner 2026-11-04 (roadmap 12.0): page and robots 403, CloudFront |
| **MA** | `https://www.mass.gov/info-details/community-one-stop-for-growth` | Drupal 11; One Stop applications in IntelliGrants (Agate) | programs, prose: 14 programs under one NOFA with the round's dates in text (the page says "12"; it lists 14); the Municipal Grant Finder URLs 404 | standard Drupal robots; SemrushBot blocked | 200 | **built** (`ma_onestop`, 2026-11-04) | one round for fourteen records; status from the Key Dates lines |
| **MI** | `https://www.michigan.gov/egrams` | Akamai | blocked (403 on every `michigan.gov` path); `egrams-mi.com` is an IIS default page | | 403 | blocked for good | probed from an Actions runner 2026-11-04 (roadmap 12.0): page and robots 403, Akamai |
| **MN** | `https://mn.gov/grants/` (landing 200); `https://mn.gov/grants/find/` | state-run (Vivisimo search) | blocked at the listing: the find page answers a Radware Bot Manager captcha | robots allows most | 200 / captcha | **stopped (12.8)**: agency state | the captcha was for this proxy's address: probed from an Actions runner 2026-11-04 (roadmap 12.0): the find page answers 200 with the mn.gov markup, robots 200; whether the listing is server-rendered is the next read-only probe 12.8 (2026-11-17, from Actions): `find/` links the listing at `find/find-grants.jsp`, whose HTML holds no list (filled by script) and which, by the site's own words, sorts grant-making *agencies* by topic, not opportunities; a second `mn.gov` request answered the Radware captcha on the runner too; robots ask for visits 00:00 to 12:00 GMT only. The New York stop rule |
| **MS** | `https://mississippi.org/` (MDA) | WordPress | not found: no grants listing at the tried paths | robots allows, sitemap | 200 | not found | the Municipal League publishes a PDF booklet |
| **MO** | `https://ded.mo.gov/cdbg` | Drupal 10 | programs, prose; no portal | standard Drupal robots | 200 | agency connectors | |
| **MT** | `https://funding.mt.gov/index.do` (login and search); agency storefronts `https://mtagr.webgrantscloud.com/storefrontFOList.do` (9) and `https://mtfwp.webgrantscloud.com/storefrontFOList.do` (0 on the day) | **WebGrants**: legacy Tomcat portal plus WebGrants Cloud per agency | **programs with labelled status** on the storefronts, same columns as Iowa | robots 404 (none) | 200 | **WebGrants vendor** | the statewide portal's own list is behind the login; agencies moved to the cloud product |
| **NE** | `https://opportunity.nebraska.gov/programs/` | WordPress; AmpliFund (the AmpliFund page redirects to a Zendesk help center behind a Cloudflare challenge; `ne.amplifund.com/Public/Opportunities` is a login page, probed 2026-11-04) | programs, prose (DED list, 200 on 2026-11-04) | `Crawl-delay: 3`, query strings disallowed | 200 | agency connectors | no public AmpliFund list (12.2); DED's program list is the route |
| **NV** | `https://www.ofa.nv.gov/grant-discovery/`; `https://nevadaepro.com/` | custom; a federal discovery tool (NAVA); state NOFOs in NevadaEPro (Periscope procurement) | a federal grants finder (JS) and a procurement portal; no state program listing | robots served empty | 200 | agency connectors; ePro when grants appear | 12.5 probe (2026-11-04): Grant Discovery is NAVA's federal finder (login). OFA's Grant Opportunities page says every state NOFO is now posted in NEVADA ePro, whose public open-bid search (PrimeFaces, server-rendered) has a "Grant subaward per 2 CFR 200" procurement type; 23 open solicitations on the day, 0 grant subawards |
| **NH** | none; `https://nhcdfa.org/` (CDFA) | WordPress | prose (CDBG); `nh.gov` 403 | | 200 / 403 | agency connectors | |
| **NJ** | DCA SAGE public RFP list | IntelliGrants | RFPs with deadlines | | 200 | small build | carried over |
| **NM** | `https://www.nmdfa.state.nm.us/` | | unreachable: 502 and connection reset through the proxy (`robots.txt` alone answered 200) | | 000 / 200 | **state index (12.8), built 2026-11-20 as `nm_dfa`** | `grants.nm.gov` does not resolve; the resets were this proxy's: probed from an Actions runner 2026-11-04 (roadmap 12.0): 200, WordPress, robots allows all with a sitemap; where DFA's grant listing lives is the next read-only probe 12.8 (2026-11-17, `docs/connectors/nm_dfa.md`): DFA's public Grant Search Dashboard (`platform.dfa.nm.gov`) reads JSON from `/api/CAPS/SearchFundingOpportunities`: 1,450 open rows, mostly Grants.gov copies, with rows New Mexico's agencies post (`source: "agency"`) mixed in. 12.8b (2026-11-20): built as `nm_dfa`, 53 agency programs (the platform answered this proxy too that day) |
| **NY** | `https://grantsmanagement.ny.gov/search-funding-sfs` → the SFS Vendor Portal's Grant Opportunity Portal (`esupplier.sfs.ny.gov`) | PeopleSoft (Statewide Financial System) | **programs with labelled status**: public per the state ("a username and password are not necessary"); the search grid and every abstract are server-rendered, reached by the page's own form posts (not a JS shell, corrected 2026-11-03); the old Grants Gateway host no longer resolves | `esupplier` robots 404 (none); `grantsmanagement` standard | 200 | **built** (`ny_sfs`, 2026-11-03) | 32 open and 227 closed rows on 2026-11-03; eligibility is five labels, `Governmental Entity` the broad one |
| **NC** | `https://www.nc.gov/your-government/all-nc-state-services/grant-opportunities` | Drupal, static hosting | **seed list**: 86 rows (Category, Grant Program, Agency, Description); no status, no dates; `ncgrants.gov` does not resolve | robots allows, sitemap | 200 | **built as a directory** (`nc_grants`, 2026-11-04) | the Maryland Grants Office pattern, done as a table; 75 programs, every one `unknown` with its link and agency |
| **ND** | `https://www.commerce.nd.gov/community-services/community-development-rural-prosperity/cdrp-resources/cdrp-grant-programs` | Drupal | programs, prose (CDRP grants) | standard Drupal robots | 200 | **WebGrants storefront built** (2026-11-05, roadmap 12.6c part 1): `grants.nd.gov` on `webgrants`, the third storefront state; **agency pages built** (2026-11-11, part 2): Commerce CDRP, NDDOT, DES, Parks on `connectors/north_dakota_drupal.py`, 16 programs | `grants.des.nd.gov` serves `Disallow: /`; DPI runs its own storefront (`nddpi.grants.nd.gov`), empty on the day |
| **OH** | `https://grants.ohio.gov/` | static hosting | not found: 404 on the home page, `robots.txt`, and the old portal paths; `obm.ohio.gov` 404 too | | 404 | not found | OBM policy says agencies must post there; the site answered nothing on the day |
| **OK** | `https://ogx.ok.gov/` (Oklahoma Grant Exchange); `https://www.okcommerce.gov/` | | OGX: connection reset through the proxy on two tries; Commerce WordPress CDBG pages, prose | `oklahoma.gov` robots allows | 000 / 200 | blocked for good (OGX); agency connectors | probed from an Actions runner 2026-11-04 (roadmap 12.0): OGX answers 200 but redirects to `IGXLogin/UnsupportedBrowser` (IntelliGrants, login only) and its robots.txt is `Disallow: /` |
| **OR** | `https://www.oregon.gov/biz/programs/` (Business Oregon) | SharePoint | programs, prose: 99 programs on one page in two views (alphabetical, by eight topics), one page each with "Who is Eligible?" and "What is the Application Process?" blocks | robots restricts SharePoint paths | 200 | **built** (`or_biz`, 2026-11-04) | 85 of 99 state no round; the cycle sentence is kept |
| **PA** | `https://www.pa.gov/grants` | Coveo index + JSON per page | labelled status | allows | 200 | built | `pa_grants`, 377 records |
| **RI** | `https://controller.admin.ri.gov/grants-management/grant-management-system-gms/subrecipients/funding-opportunities` | Drupal 11; eCivis / Euna GMS | blocked: Cloudflare challenge on the funding-opportunities page (`robots.txt` 200) | | 403 | blocked for good | the state's own page says it lists state grant programs with eligibility and deadlines; probed from an Actions runner 2026-11-04 (roadmap 12.0): page 403 Cloudflare challenge, robots 200 |
| **SC** | `https://www.sccommerce.com/`; `https://ria.sc.gov/` | Drupal; WordPress | not found at the tried paths | standard | 200 | not found | |
| **SD** | `https://sdgoed.com/` | WordPress (GOED); Umbraco (SDDOT); ASP.NET (DANR, GFP); ServiceNow (DPS) | programs, prose (CDBG, LIIP); the Municipal League's list answers a Cloudflare challenge | robots allows, sitemap; SD Housing disallows `ClaudeBot` | 200 | agency connectors: **built 2026-11-14 (12.6i)**, `docs/connectors/south_dakota.md` | |
| **TN** | `https://www.tn.gov/ecd/rural-development.html` | AEM with Coveo (like pa.gov) | programs, prose; no statewide index (a state commission recommended creating one); `tennessee.thegrantportal.com` is a third-party aggregator | robots `User-agent: *` only | 200 / 403 | agency connectors; walled 2026-11-17 | 12.6j: every `www.tn.gov` request 403 from an AWS load balancer (`awselb/2.0`) from the Actions runner after a survey of about sixty requests, robots included (`docs/connectors/tennessee.md`); one re-probe from Actions no sooner than 2026-11-24 |
| **TX** | `https://egrants.gov.texas.gov/fundingopp` (Office of the Governor only) | custom eGrants | **opportunities with dates**: 8 active on the day (Name, Available, Due Date, Purpose, Eligible Organizations, Total Funds) plus an archive; one office; the statewide `txapps.texas.gov` eGrants search is 404 | robots 404 | 200 | small build | public safety and criminal justice rounds for counties and cities |
| **UT** | Utah Funding Opportunities Portal, `https://lookerstudio.google.com/.../ef90555b-7a4d-4b8e-898e-c427c996bf65` linked from `gopb.utah.gov` | Looker Studio | JS shell | gopb robots `Crawl-delay: 10` | 200 | JS shell, stopped (2026-11-04, 12.5) | the Looker Studio report serves its rows only through Looker's internal batched POST API; no plain endpoint, no headless browser without asking |
| **VT** | `https://accd.vermont.gov/community-development/funding-incentives`; `https://egrants.vermont.gov/` | Drupal; eGrants (connection reset, same host address as Oklahoma's OGX) | programs, prose | standard Drupal robots | 200 / 000 | **built, the municipal four** (2026-11-04, roadmap 12.6a): `vt_accd`, `vt_vtrans`, `vt_fpr`, `vt_vem` on `connectors/vermont_drupal.py`, 17 programs | eGrants (IntelliGrants login) not needed: every round is announced on the agency's own page |
| **VA** | Governor's grant table; agency sites | hand-kept HTML; Drupal 10 agencies | free-text periods on the table; DCJS has a structured view with due dates | | 200 | **built, the municipal five** (2026-11-03): `va_dcjs`, `va_dhcd`, `va_dcr`, `va_vdot`; VDEM unreachable by this client | carried over |
| **WA** | `https://tre.wa.gov/financing-and-debt/other-programs/washington-fund-directory` (Treasurer); `https://www.commerce.wa.gov/` | Drupal 10; WordPress | **seed list** by topic (Treasurer's Fund Directory); Commerce's "Funding" menu leads to the contracting page | allows; Commerce `Crawl-delay: 10` | 200 | **built as a directory** (`wa_fund_directory`, 2026-11-04) | six topic tables, 128 programs with a Type of Program and a Fund Source, every one `unknown` |
| **WV** | `https://grants.wv.gov/grants/Pages/default.aspx` | SharePoint + state JSON API | dates | none published | 200 | build second | carried over |
| **WI** | `https://wigrants.wi.gov/` | | not found: the host does not resolve (WiGrants is cited in 2006 to 2010 state reports) | DOA robots restricts SharePoint paths | 000 | not found | |
| **WY** | `https://sbd.wyo.gov/grants/grants-connect-hub` | Google Sites (ESF) | JS shell: the Grants Connect Hub embeds a dashboard whose source is not in the static HTML | robots 404 | 200 | JS shell, stopped (2026-11-04, 12.5) | the hub is a Google Sites page embedding two Power BI publish-to-web reports (`app.powerbi.com`, `app.powerbigov.us`); no plain endpoint. WYGAP offers free grant help to communities |

## Tallies

| Verdict | States |
|---|---|
| built (a state connector, updated 2026-11-04) | MD, PA, WV, CA, IL, IA, MT, TX, NJ, NY, VA, DE, MA, OR, NC, WA (16; Virginia and Delaware by their municipal five agencies, Massachusetts by its One Stop, Oregon by Business Oregon's index, North Carolina and Washington by their directories, every row `unknown`) |
| agency connectors | AL, AR, AZ, CT, FL, IN, KY, MO, ND, NE, NH, NV, SD, TN, VT (15; DE, VA, MA and OR built; VT, CT and ND built as 12.6) |
| JS shell, not read | UT, WY (2) |
| blocked for good (walls an Actions runner too, 2026-11-04) | AK, CO, ID, KS, ME, MI, RI, plus FL Commerce on an otherwise-readable state (8) |
| reachable from Actions but a login portal | OK (OGX, robots `Disallow: /`), VT eGrants (2; both IntelliGrants) |
| index candidate after the Actions probe (roadmap 12.8) | MN (find page), NM (DFA) (2) |
| not found | GA, HI, LA, MS, OH, SC, WI (7) |
| out of scope | DC (1) |

Vendors with a **public** listing in two or more states: **WebGrants storefront** (Iowa, Montana): same URL shape
(`storefrontFOList.do`, `viewStorefrontOpportunity.do?OIDString=…`), same nine columns, a labelled `Status`. Every
other vendor seen (eCivis / Euna in AZ and RI, AmpliFund in IL, IN and NE, IntelliGrants in NJ, MA and formerly NY,
CGI Advantage in WV, PeopleSoft SFS in NY, custom eGrants in PA and TX) is a login or a JS shell on the public side,
with two single-state exceptions: New Jersey DCA's IntelliGrants RFP page and Texas's Governor's Office eGrants list.
AmpliFund was checked as a platform on 2026-11-04 (roadmap 12.2): the public list every client host would share,
`/Public/Opportunities`, is a login redirect on Illinois's and Nebraska's hosts and Indiana's host does not resolve; only the
per-opportunity `Details/<guid>` pages are public, and a state's own list is the only way to them (which is how `il_csfa` reads
them). No `amplifund` connector; Indiana and Nebraska are agency states.

Blocking causes: Akamai (KS hub, MI), CloudFront (CO, ME), Cloudflare challenge (ID, RI, HI Legislature, SD League,
NE's AmpliFund help page), DataDome (AK), Radware captcha (MN listing), Azure WAF (FL Commerce), connection reset or
502 through the proxy (NM, OK OGX, VT eGrants, GA grants host, LA LARC), hostnames that do not resolve (WI, NC
`ncgrants`, NY Grants Gateway, UT `fundingportal`, NM `grants.nm.gov`). The daily runner's own network was tried on
2026-11-04 (`probe-hosts`, roadmap 12.0): a GitHub Actions runner meets the same walls on eight hosts (AK, CO, ID, KS, ME,
MI, RI, FL Commerce), so those are blocked for good; the resets and the captcha were this proxy's (NM, OK, VT answer 200,
MN's find page too), and of those four only MN and NM have a public side (OK and VT are IntelliGrants logins).

## WebGrants findings (the 8.1 question)

WebGrants is Dulles Technology's grants system. Its public face is the **storefront**: `storefrontFOList.do` lists
posted opportunities as one table (ID, Status, Categorical Area, Agency, Program Area, Title, Posted Date,
Pre-Application Due Date, Final-Application Due Date), and `viewStorefrontOpportunity.do?OIDString=<id>|Opportunity`
gives the detail: deadlines, `Status Posted`, `Posted Date`, `Award Amount Range`, `Project Dates`, `Award Announcement
Date`, `Categorical Area`, `Recurring Opportunity`, a program officer, and prose sections (Description, Purpose,
Eligible Applicants, Eligibility Requirements, Ineligible Projects, Eligible Expenses). Iowa's storefront had 27
opportunities on the day; Montana's statewide portal keeps its list behind the login (`index.do` offers "Search Here"
to logged-in users, and the legacy `.do` list paths answer 400), but its agencies have moved to WebGrants Cloud hosts
(`mtagr.webgrantscloud.com` 9 opportunities, `mtfwp.webgrantscloud.com` 0) that serve the same storefront.

So **one `webgrants` connector fits both states**: the state is a host (or a list of hosts) and a jurisdiction code, the
parser is one table plus one detail page, and `Status` is a labelled field. What it does not give: a program registry.
A storefront lists rounds that are posted now, so a closed round disappears rather than flipping to closed; the diff
pipeline's `missing` path and `resolve_missing` (re-read the detail; 400 or gone → closed with the last known
deadline? or unknown?) would carry the status, and that rule needs the doc before the parser. Eligibility is prose and
goes through the shared keyword tagger. Two states is the bar the roadmap set for a platform connector; the census did
not look for WebGrants in the other 47 (the vendor pass ran only where a state turned up WebGrants), so a third state
may exist.

## What this changes for milestone 9

After `wv_grants`, in order of records unlocked per session:

1. **`ca_grants`** (California): one CSV from `data.ca.gov`, refreshed by the state; 2,023 rows with a labelled `Status`
   (active 167 on the day), open date, deadline, applicant type, funding source, match, amounts, a `LastUpdated`
   stamp per row and a `GrantURL`. No HTML parsing at all. The doc question is the applicant-type vocabulary
   (`Public Agency`, `Nonprofit`, `Tribal Government`, `Business`, `Individual`) and the free-text `ApplicantTypeNotes`
   that names cities and counties.
2. **`il_csfa`** (Illinois): the CSFA opportunity list (123 rows: title, agency, application date range, award range) and
   program list (1,562 rows) as HTML tables on one host. Listed means open; the date range gives `opens_at` and
   `closes_at`; "No end date" is rolling.
3. **`webgrants`** (Iowa, Montana agencies): the storefront connector above, two states as configuration.
4. **`tx_egrants`** (Texas, Governor's Office): 8 active rounds with dates and eligible organizations; small and public
   safety-heavy; the state's criminal-justice pass-throughs for counties and cities.
5. **New York SFS** (built 2026-11-03 as `ny_sfs`): the deeper look found no hidden endpoint and needed none. The
   PeopleSoft page renders its grid and abstracts server-side; the connector posts the page's own form (`ICAction`,
   `ICSID`, `ICStateNum`) to open each abstract, return, and run the closed search. 257 records; see
   `docs/connectors/ny_sfs.md`.

Seed lists (NC, WA) and the Governor's table (VA) tell a future agency-connector session which agencies to read first.
The "agency connectors" states and the 7 "not found" states wait for outreach to name a town or for milestone 12's order to
reach them. The blocked states were settled on 2026-11-04 from the daily runner's own network: 8 wall it too, 2 are login
portals, and MN and NM answer it and move to roadmap 12.8.

## Not found, stated plainly

- A state-run index in GA, HI, LA, MS, OH, SC or WI at the URLs search and guesswork produced. Ohio's portal host
  answers 404 on every path, which may be a migration rather than an absence.
- Any public AmpliFund, eCivis / Euna or SmartSimple listing; Submittable and Fluxx did not appear at all at this depth.
- A plain data endpoint behind Utah's Looker Studio portal, Wyoming's Grants Connect Hub (Power BI) or Delaware's UD
  dashboard (Looker Studio): the 12.5 probes (2026-11-04) found only the tools' internal APIs, and stopped. Kentucky's
  DLG Portal and New York's SFS portal, recorded here as shells, both turned out to be readable without JavaScript
  and are built; Nevada's state NOFOs live in NEVADA ePro, which had no grant rows on the probe day.
- Whether the WebGrants storefront exists in states beyond Iowa, Montana and North Dakota (found 2026-11-05 through an agency
  page's "apply on WebGrants" link); it was looked for only where WebGrants turned up.

## 12.9 update (2026-11-24): the states this census left unbuilt

The rows above are the census as taken on 2026-10-18 with later notes. Milestone 12.9 went back to every state still
without a connector, breadth first (one or two agencies each). Where a row above and this table disagree, this table is
the later reading.

| State | Verdict now | What is read, or why not | Doc |
|---|---|---|---|
| **TN** | built 2026-11-24 | `tn_ecd` (4), `tn_tdot` (1) on `www.tn.gov`; the re-probe from Actions answered 200 on all 20 pages | `connectors/tennessee.md` |
| **NH** | built 2026-11-24 | CDFA's WebGrants storefront `www.nhcdfagrants.org`, a `webgrants` host (8 rounds); `nh.gov` agencies still unprobed from the runner | `connectors/webgrants.md` |
| **AL** | built 2026-11-24; ADECA added 2026-12-01 | `al_adem` (3), `al_dot` (4), `al_adeca` (10, from 2026-12-01 under the robots rule: its file disallows `ClaudeBot` only); EMA has no program pages | `connectors/alabama.md` |
| **MS** | built 2026-11-24 | `ms_mda` (8) from MDA's community incentives page | `connectors/mississippi.md` |
| **LA** | built 2026-11-24 | `la_ocd` (6) on `locd.la.gov`, the office's new host; LGAP and CWEF open to 2027-02-26 | `connectors/louisiana.md` |
| **IN** | built 2026-11-24 | `in_ocra` (7), `in_indot` (1) on `www.in.gov` | `connectors/indiana.md` |
| **GA** | built 2026-11-24 | `ga_dca` (5) on `dca.georgia.gov` | `connectors/georgia.md` |
| **SC** | built 2026-11-24 | `sc_commerce` (9), `sc_ria` (6) | `connectors/south_carolina.md` |
| **WI** | built 2026-11-24 | `wi_doa` (6) on `energyandhousing.wi.gov` | `connectors/wisconsin.md` |
| **FL** | built 2026-11-24 | `fl_dos` (9, the Department of State's grants table), `fl_dep` (7); FloridaCommerce still walled | `connectors/florida.md` |
| **OK** | built 2026-11-24 | `ok_commerce` (8); OGX still login only and unread | `connectors/oklahoma.md` |
| **KS** | built 2026-11-24 | `ks_commerce` (10 CDBG pages, `Crawl-delay: 10`); the Infrastructure Hub still walled | `connectors/kansas.md` |
| **HI** | stopped | DBEDT lists no grant or loan a county applies for; attached agencies not surveyed | `connectors/hawaii.md` |
| **OH** | stopped | `development.ohio.gov` answers 404 (AmazonS3) on every path, from the proxy and the Actions runner | `connectors/ohio.md` |
| **MN** | stopped | DEED's hub answered once, then Radware's challenge | `connectors/minnesota.md` |
| **NV** | waiting | unchanged: build the day NEVADA ePro lists a grant row | roadmap |
| **AK, CO, ID, ME, MI, RI** | blocked for good | unchanged (12.0) | above |
| **UT, WY** | stopped | unchanged (12.5): script-only lists | above |

