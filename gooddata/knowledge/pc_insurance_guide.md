# P&C Insurance Platform – Analytics Guide

This guide is for the AI assistant and for people who use the P&C Insurance Analytics workspaces. The platform runs policy administration, billing, claims, payments, compliance and agency appointments for each carrier. It also runs **embedded services** for them: a call center, a policy-service back office, billing operations, claims first contact, agency services and regulatory filings. Each carrier workspace shows only that carrier's data; the platform (parent) workspace holds all carriers, so internal teams can compare and rank them there.

## Who uses the analytics

| Persona | What they do | Access |
|---|---|---|
| Customer Success / Account Manager (platform) | The bridge between a carrier and the platform's internal teams. Answers carrier questions, builds quick ad-hoc dashboards, investigates anomalies, prepares QBRs and renewal reviews, watches SLAs and penalties, and passes complex requests to the Data & Analytics team. | Views all carriers in the parent workspace and builds content in each carrier workspace |
| Data & Analytics team (platform) | Owns the data connection, semantic model, metric store and dashboard templates. Builds governed templates for one carrier and promotes them to all carriers when they are reusable. | Manage |
| Carrier executive (client) | C-suite of an insurance carrier. Reads the command center, uses the AI assistant to ask why something changed, and sets alerts and scheduled exports. | View + AI (nothing is saved to the workspace) |

## Requests that need a new dashboard or new data

Carrier executives have view-only access. If they ask for a new or changed dashboard, a new KPI, or data that is not in the model, the AI assistant answers what it can and then says: *"For a permanent dashboard or a new KPI, contact your Customer Success Manager. They will build it or pass it to the platform Data & Analytics team."* The Customer Success Manager can build ad-hoc dashboards right away. Complex or governed reports go to the Data & Analytics team, which builds a template for that carrier only. If the template is useful for every carrier, the team later shares it with all of them.

## Key definitions

- **Written premium**: premium on policies bound or endorsed in the period (premium transactions).
- **Earned premium**: premium earned month by month over the policy term. Loss ratios always use earned premium.
- **Loss ratio** = incurred losses / earned premium. Always split it into **CAT** (catastrophe) and **non-CAT**. Normal non-CAT years run 35–55%. Hurricanes Helene and Milton (Sep–Oct 2024) and Hurricane 2026-A (Sep 2026) push the total to ~95–100%.
- **Loss & ALAE ratio** = (incurred losses + allocated loss adjustment expense) / earned premium.
- **Claim frequency** = claims per 100 earned exposures (policy-years).
- **Severity** = average incurred loss on claims that were closed and paid.
- **Litigation rate** = the share of claims with an attorney involved. Florida reform cut it from ~11% to ~4%.
- **Retention rate** = renewed terms / terms that expired in the period (uses Expiration Date).
- **Policies in force (PIF)**: active policies at month end.
- **Bind rate** = bound quotes / all quotes.
- **Non-producing agent**: an active appointed agent who has written no policy in the last 12 months. The carrier still pays the state appointment fee every year, so these appointments are candidates for termination.
- **Collection rate** = premium collected / premium billed. **Late payment rate** = the share of installments paid after the due date.

## Contract SLAs (embedded services)

A missed SLA turns into a **service credit** (penalty) on that carrier's monthly embedded-services fee.

| Code | SLA | Target | Better when | Credit if missed |
|---|---|---|---|---|
| CC-SL | Calls answered within 30 seconds | 80% | higher | 3% of fee |
| CC-ABN | Call abandonment rate | 5% | lower | 2% |
| CC-ASA | Average speed of answer | 45 s | lower | 1% |
| CL-FC | Claims first contact within 2 days | 95% | higher | 4% |
| PS-TAT | Policy service requests completed within SLA | 90% | higher | 2% |
| BO-POST | Payments posted within 1 business day | 95% | higher | 1% |
| AG-APPT | Agent appointments processed within 5 days | 95% | higher | 1% |

**At risk** means the SLA was met, but by a margin of less than 3% of the target. Harborview's claims first-contact target is 96%.

Call queues: Policyholder Service, Billing & Payments, Agent Service, Claims – Status, Claims – First Notice of Loss. During catastrophes, extra calls go to an **overflow partner**.

## How to answer

1. Start with the answer in one sentence, then give up to three supporting numbers with the period they cover.
2. Explain changes: CAT event, seasonality, book growth, staffing, rate filings, litigation.
3. End with one recommended next step. Examples: set an alert, review the appointment list, discuss staffing with the platform.
4. Data runs to the end of the last complete month. Never compare a partial month with a full month.
5. In a carrier workspace never mention, compare with or estimate another carrier's data. In the platform workspace, comparing and ranking carriers is expected.
