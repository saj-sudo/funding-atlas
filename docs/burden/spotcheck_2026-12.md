# Burden index spot-check (2026-12-01)

Five of the 44 coded programs, for a person to check against the sources before "What applying takes" goes live.
For each row: open the link, find the quote, and say whether the code is right. For a "not stated" row, the check is
that the page and guide really do not say. Write **ok** or the correction in the last column.

How to record the result: corrections go into `data/burden/codes_2026-12-01.csv` (or tell Claude); then set
`BURDEN_CHECKED` in `scripts/build_site.py` to the date, and the pages say "Checked by a person on ...".

Codes: **yes** the source requires it; **no** the source says it is optional or not required; **not stated** the source does not settle it. Rules: `docs/burden/method.md`.

## NH: CDBG Public Facilities: 2026 - Round 2

*A state portal listing.* Page: https://www.nhcdfagrants.org/viewStorefrontOpportunity.do?OIDString=1792514590224|Opportunity · Guide: https://resources.nhcdfa.org/wp-content/uploads/2025/11/CDFA-CDBG-Application-Program-Guide-2026.pdf

Coder's note: Read the WebGrants listing for Round 2 and the 2026 CDBG Application & Program Guide (covers housing, public facilities, economic development and planning). Match is required only for some public property activities (1:1 of CDBG to non-CDBG), none for water/sewer and access, so value is null; the guide says applicants 'should contact CDFA' first but the listing says the meeting is 'strongly encouraged', coded no. Reviewer: sam_uei recoded not_stated to yes after a keyword sweep of the texts. Reviewer: match recoded yes to not_stated: the 1:1 match applies only to some public-property activities, and a requirement that applies only in a sub-case is not_stated (method rule 6).

| Item | Code | Value | Quote (where it says so) | Saj |
|---|---|---|---|---|
| SAM.gov / UEI | yes |  | “The Grantee shall comply with requirements established by the Office of Management and Budget (OMB) concerning the System for Award Management (SAM.gov.)” ([source](https://resources.nhcdfa.org/wp-content/uploads/2025/11/CDFA-CDBG-Application-Program-Guide-2026.pdf)) | |
| State vendor registration | not stated |  |  | |
| Online grants-system account | yes |  | “All applications must be received by CDFA through its online grants management system (https://nhcdfagrants.org).” ([source](https://www.nhcdfagrants.org/viewStorefrontOpportunity.do?OIDString=1792514590224|Opportunity)) | |
| Audit | not stated |  |  | |
| Match | not stated |  |  | |
| Governing-body resolution | yes |  | “Evidence of authorization by the relevant governing body to its Authorized Official to apply; and” ([source](https://resources.nhcdfa.org/wp-content/uploads/2025/11/CDFA-CDBG-Application-Program-Guide-2026.pdf)) | |
| Letters of support | not stated |  |  | |
| Pre-application or first step | no |  | “All CDBG applicants are strongly encouraged to schedule a pre-application meeting with all involved parties and CDFA staff.” ([source](https://www.nhcdfagrants.org/viewStorefrontOpportunity.do?OIDString=1792514590224|Opportunity)) | |
| Plan, report or study in hand | yes |  | “5. All applicants shall submit a housing and community development plan which shall:” ([source](https://resources.nhcdfa.org/wp-content/uploads/2025/11/CDFA-CDBG-Application-Program-Guide-2026.pdf)) | |
| Paid by reimbursement | not stated |  |  | |
| Required attachments (count) | not stated |  |  | |
| Help offered (not scored) | yes |  | “CDFA is available to provide technical assistance to municipalities and nonprofit organizations regarding the CDBG program.” ([source](https://resources.nhcdfa.org/wp-content/uploads/2025/11/CDFA-CDBG-Application-Program-Guide-2026.pdf)) | |

## WI: CDBG - Economic Development Program (ED)

*A CDBG round.* Page: https://energyandhousing.wi.gov/Pages/AgencyResources/CDBG-ED.aspx · Guide: https://energyandhousing.wi.gov/Documents/CDBG/ED/Application%20CDBG-ED.pdf

Coder's note: Read the DEHCR CDBG-ED page and the CDBG-ED application packet (form v.2024-11-22). The 50% match is the assisted business's investment; the checklist has 8 form sections and 32 exhibit lines, of which 25 exhibits are required (umbrella lines 14 and 16 and the six 'if applicable' lines not counted); the W-9 is the business's, so state vendor is not coded; the single audit is stated only for entities spending $750,000 or more in federal funds.

| Item | Code | Value | Quote (where it says so) | Saj |
|---|---|---|---|---|
| SAM.gov / UEI | yes |  | “A UEI # must be provided. The UEI # is obtained by registering on SAM.gov at:” ([source](https://energyandhousing.wi.gov/Documents/CDBG/ED/Application%20CDBG-ED.pdf)) | |
| State vendor registration | not stated |  |  | |
| Online grants-system account | no |  | “CDBG-ED Applications must be emailed. Mailed applications will not be accepted.” ([source](https://energyandhousing.wi.gov/Documents/CDBG/ED/Application%20CDBG-ED.pdf)) | |
| Audit | not stated |  |  | |
| Match | yes | 50 | “The assisted business must demonstrate a match investment of at least 50 percent of the total project cost (i.e. a minimum 1:1 leverage ratio).” ([source](https://energyandhousing.wi.gov/Documents/CDBG/ED/Application%20CDBG-ED.pdf)) | |
| Governing-body resolution | yes |  | “all CDBG–ED applicants must submit an Authorizing Resolution to Submit the CDBG Application and Certification of Matching Funds form” ([source](https://energyandhousing.wi.gov/Documents/CDBG/ED/Application%20CDBG-ED.pdf)) | |
| Letters of support | yes |  | “Exhibit 10 Business / Developer Investment and Job Creation Commitment Letter” ([source](https://energyandhousing.wi.gov/Documents/CDBG/ED/Application%20CDBG-ED.pdf)) | |
| Pre-application or first step | yes |  | “A pre-application meeting with DEHCR is required.” ([source](https://energyandhousing.wi.gov/Pages/AgencyResources/CDBG-ED.aspx)) | |
| Plan, report or study in hand | yes |  | “Exhibit 15 Evidence of Site Control” ([source](https://energyandhousing.wi.gov/Documents/CDBG/ED/Application%20CDBG-ED.pdf)) | |
| Paid by reimbursement | not stated |  |  | |
| Required attachments (count) | yes | 25 | “Please use this checklist to ensure that each section/exhibit is included.” ([source](https://energyandhousing.wi.gov/Documents/CDBG/ED/Application%20CDBG-ED.pdf)) | |
| Help offered (not scored) | yes |  | “A pre-application meeting involving DEHCR staff, community officials, and representatives of the company is required so that all parties are informed about the project” ([source](https://energyandhousing.wi.gov/Documents/CDBG/ED/Application%20CDBG-ED.pdf)) | |

## MD: Water Supply Assistance Grant Program

*Read from the page alone (no guide).* Page: https://mde.maryland.gov/programs/water/WQFA/Pages/wqfa_ws.aspx · No guide read

Coder's note: Coded from the page alone (no guide linked); the record's banner says MWIFA's solicitation reopens December 2026. The required 'water audit' is a water-system audit, coded under plans_reports, not as a financial audit.

| Item | Code | Value | Quote (where it says so) | Saj |
|---|---|---|---|---|
| SAM.gov / UEI | not stated |  |  | |
| State vendor registration | not stated |  |  | |
| Online grants-system account | not stated |  |  | |
| Audit | not stated |  |  | |
| Match | yes | 12.5 | “There is a 12.5% local match requirement, which may be funded through the Drinking Water Revolving Loan Fund (DWRLF) Program.” ([source](https://mde.maryland.gov/programs/water/WQFA/Pages/wqfa_ws.aspx)) | |
| Governing-body resolution | not stated |  |  | |
| Letters of support | not stated |  |  | |
| Pre-application or first step | not stated |  |  | |
| Plan, report or study in hand | yes |  | “In addition, projects must submit a water audit and water systems that serve a population greater than 10,000 must submit a water conservation plan.” ([source](https://mde.maryland.gov/programs/water/WQFA/Pages/wqfa_ws.aspx)) | |
| Paid by reimbursement | not stated |  |  | |
| Required attachments (count) | not stated |  |  | |
| Help offered (not scored) | not stated |  |  | |

## SC: Community Development Block Grant (CDBG): Ready to Go

*The most requirements coded.* Page: https://www.sccommerce.com/incentives-grants/grants/community-development-block-grant-cdbg · Guide: https://s3.amazonaws.com/cdn.sccommerce.com/sccommerce-prod-public/2026-09/FINAL-2026-Application-Guidelines-with-attachments.pdf?VersionId=JaWQEBqIADzjb2SLCZpTbcXPEvuC7yIz

Coder's note: Read the SC Commerce CDBG page and the 2026 Application Guidelines, which cover every State CDBG category; coded for Ready to Go (a Community Development program with the same submission requirements, rolling). The match is 10% of the CDBG request, entered as 9.1% of project cost; the guide also asks for a council resolution committing local match funds; the application request form lists three attachments (maps, cost estimate or PER) but there is no application checklist; the only reimbursement language is for pre-agreement costs, so reimbursement is not coded. Reviewer: audit recoded no to not_stated (the State may require is the agency's discretion, not a statement that no audit is needed; method rule 3).

| Item | Code | Value | Quote (where it says so) | Saj |
|---|---|---|---|---|
| SAM.gov / UEI | yes |  | “Registrations in SAM and with a UEI  are therefore both required.” ([source](https://s3.amazonaws.com/cdn.sccommerce.com/sccommerce-prod-public/2026-09/FINAL-2026-Application-Guidelines-with-attachments.pdf?VersionId=JaWQEBqIADzjb2SLCZpTbcXPEvuC7yIz)) | |
| State vendor registration | not stated |  |  | |
| Online grants-system account | no |  | “The required number of copies of applications should be sent to the following address:” ([source](https://s3.amazonaws.com/cdn.sccommerce.com/sccommerce-prod-public/2026-09/FINAL-2026-Application-Guidelines-with-attachments.pdf?VersionId=JaWQEBqIADzjb2SLCZpTbcXPEvuC7yIz)) | |
| Audit | not stated |  |  | |
| Match | yes | 9.1 | “There must be a 10% match of the total CDBG request, unless otherwise approved” ([source](https://s3.amazonaws.com/cdn.sccommerce.com/sccommerce-prod-public/2026-09/FINAL-2026-Application-Guidelines-with-attachments.pdf?VersionId=JaWQEBqIADzjb2SLCZpTbcXPEvuC7yIz)) | |
| Governing-body resolution | yes |  | “since the submission of any CDBG application requires approval by the governing body of the community.” ([source](https://s3.amazonaws.com/cdn.sccommerce.com/sccommerce-prod-public/2026-09/FINAL-2026-Application-Guidelines-with-attachments.pdf?VersionId=JaWQEBqIADzjb2SLCZpTbcXPEvuC7yIz)) | |
| Letters of support | yes |  | “When other funds are committed to the project, either to meet the m inimum match requirement or as additional leveraging, a letter of commitment must be submitted with the application.” ([source](https://s3.amazonaws.com/cdn.sccommerce.com/sccommerce-prod-public/2026-09/FINAL-2026-Application-Guidelines-with-attachments.pdf?VersionId=JaWQEBqIADzjb2SLCZpTbcXPEvuC7yIz)) | |
| Pre-application or first step | yes |  | “Units of local government that are interested in applying for Community Development Programs must request an application from the State CDBG Program prior to the deadlines indicated below.” ([source](https://s3.amazonaws.com/cdn.sccommerce.com/sccommerce-prod-public/2026-09/FINAL-2026-Application-Guidelines-with-attachments.pdf?VersionId=JaWQEBqIADzjb2SLCZpTbcXPEvuC7yIz)) | |
| Plan, report or study in hand | yes |  | “All required project activities leading up to bidding must be complete prior to submission of the application including but not limited to project design, environmental review, acquisition and permits.” ([source](https://s3.amazonaws.com/cdn.sccommerce.com/sccommerce-prod-public/2026-09/FINAL-2026-Application-Guidelines-with-attachments.pdf?VersionId=JaWQEBqIADzjb2SLCZpTbcXPEvuC7yIz)) | |
| Paid by reimbursement | not stated |  |  | |
| Required attachments (count) | not stated |  |  | |
| Help offered (not scored) | yes |  | “The State will conduct workshops to assist local governments and other interested parties in the preparation of grant applications” ([source](https://s3.amazonaws.com/cdn.sccommerce.com/sccommerce-prod-public/2026-09/FINAL-2026-Application-Guidelines-with-attachments.pdf?VersionId=JaWQEBqIADzjb2SLCZpTbcXPEvuC7yIz)) | |

## IL: FFY 25 Homeland Security Grant Program

*Drawn at random (first by record hash).* Page: https://il.amplifund.com/Public/Opportunities/Details/d0e57dda-c91f-4b43-b28d-69e9180e2c52 · No guide read

Coder's note: Coded from the AmpliFund (Euna Grants) public listing and the stored record; no guide. The listing sits on AmpliFund with Log In and Apply buttons but does not say the application must go through it, so portal_account is not_stated; it says audit certifications are required annually through the GATA portal, which does not say an audit must be submitted to apply or be awarded, so audit is not_stated.

| Item | Code | Value | Quote (where it says so) | Saj |
|---|---|---|---|---|
| SAM.gov / UEI | not stated |  |  | |
| State vendor registration | not stated |  |  | |
| Online grants-system account | not stated |  |  | |
| Audit | not stated |  |  | |
| Match | not stated |  |  | |
| Governing-body resolution | not stated |  |  | |
| Letters of support | not stated |  |  | |
| Pre-application or first step | not stated |  |  | |
| Plan, report or study in hand | not stated |  |  | |
| Paid by reimbursement | not stated |  |  | |
| Required attachments (count) | not stated |  |  | |
| Help offered (not scored) | no |  | “"Technical Assistance Session": "No"” ([source](https://il.amplifund.com/Public/Opportunities/Details/d0e57dda-c91f-4b43-b28d-69e9180e2c52)) | |
