# P&C Insurance Services – GoodData demo

This is demo data and a GoodData workspace for a fictional insurance-as-a-service platform that serves P&C carriers. It covers two data domains:

1. **Insurance platform data:** quotes, policy terms, written and earned premium, claims and claim payments, billing.
2. **Operational (embedded) services data:** call center, policy-service back office, agency appointments and fees, regulatory filings, and contractual SLAs with penalties.

All numbers are simulated, and all company and carrier names are fictional.

```bash
cd pc_insurance
set -a; . ./.env; set +a                              # motherduck_token, GOODDATA_HOST, GOODDATA_API_TOKEN (gitignored)
export PATH=~/.nvm/versions/node/v22.14.0/bin:$PATH   # gd CLI

python3 demo_data/generate.py                 # deterministic, ~10 s → demo_data/csv (~1.6 M rows, 133 MB) + ddl/
.venv/bin/python demo_data/load_motherduck.py # → MotherDuck database `pc_insurance`, schema main
.venv/bin/python gooddata/build_analytics.py  # → analytics/*.yaml (edit the generator, not the YAML)
gd deploy                                     # parent workspace `pc_insurance`
.venv/bin/python gooddata/provision.py        # WDF client_id + carrier child workspaces
.venv/bin/python gooddata/themes.py           # generic platform + carrier themes and color palettes
.venv/bin/python gooddata/personas.py         # 3 personas: user groups + permissions (no users created)
.venv/bin/python gooddata/client_template.py  # data-team template, Brightwater only (--promote = share with all)
.venv/bin/python gooddata/ai_context.py       # AI memory rules + knowledge guide (gooddata/knowledge/)
.venv/bin/python gooddata/check_dashboards.py # replay every widget in the parent and all children (+ client-only dashboards)
```

**Demo flow with the three personas (Customer Success Manager, Data & Analytics team, carrier executive):** see [DEMO_FLOW.md](DEMO_FLOW.md).

After a MotherDuck reload, clear the GoodData cache:
`curl -X POST -H "Authorization: Bearer $GOODDATA_API_TOKEN" $GOODDATA_HOST/api/v1/actions/dataSources/pc-insurance-motherduck/uploadNotification`

## GoodData

| Object | ID |
|---|---|
| Org | sandrasuszterova.demo.cloud.gooddata.com |
| Data source | `pc-insurance-motherduck` (MotherDuck `pc_insurance`, schema `main`) |
| Parent workspace | `pc_insurance` – P&C Insurance Analytics (theme `pc_insurance`) |
| Children (WDF `client_id` = `wdf__client_id`) | `pc_insurance_gulfstream` Gulfstream Home · `pc_insurance_brightwater` Brightwater · `pc_insurance_harborview` Harborview (each with its own carrier theme) |

Each dashboard has tabs. Every tab has a **Period** filter (default: last full quarter, KPIs compared with the quarter before) and a **Carrier** filter; policy-based tabs add a "State & Line" filter group, and some tabs add Queue, Catastrophe or Producer Segment filters. Trend charts ignore Period and show their own window (trailing 12 months, or since 2024 for CAT stories).

| Dashboard | Tabs |
|---|---|
| 1. Executive Command Center | Overview (KPIs that drill to dashboards, carrier scorecard repeater with sparklines, premium map) · Insurance Performance (loss-ratio trend since 2024, premium waterfall, PIF forecast, state × line heatmap) · Service Delivery (SLA bullet vs target, penalties, claims vs service level) |
| 2. Underwriting & Policy | Quoting (quote-to-bind funnel, outcomes, channels) · Book of Business (PIF, retention, mix) · Geography (insured-value map, state switcher, formatted state table) |
| 3. Claims & Catastrophe | Claims Overview (CAT vs non-CAT trend, cause switcher, loss map) · Catastrophe Events (event table, event → handling sankey, first-contact trend) · Handling & Litigation (vendor table, litigation, inspections, FNOL) |
| 4. Service Center & SLAs | SLA Scorecard (SLA × month heatmap, contract table, bullet) · Call Center (service level, overflow, queues, anomaly detection) · Back Office |
| 5. Agency Network & Appointments | Producer Performance (segments, fees, agencies, premium vs loss-ratio scatter) · Appointment Review (non-producing agents list) |
| 6. Billing & Compliance | Billing & Collections · Regulatory Filings |

Look and feel: rich-text headers, visualization switchers, containers, platform colors (CAT = red, carriers = navy / teal / blue), conditional formatting on tables (red = breach), totals, data labels, and forecast / anomaly detection on trend lines.

## Data model

```
carriers ◄── agents ──► agencies                 states ◄── cities
   ▲           ▲  ▲                                 ▲         ▲
   │           │  └── appointments ──► states        │         │
   │           │          ▲                          │         │
   │           │    appointment_fees                 │         │
   │      policy_terms ─────────────────────────────────────── ┘ (property city)
   │       ▲  ▲  ▲  ▲  ▲  └──► lines_of_business
   │       │  │  │  │  └ service_requests
   │       │  │  │  └ billing_installments
   │       │  │  └ premium_earned_monthly
   │       │  └ premium_transactions
   │     claims ──► tpa_vendors ;  claim_payments ──► claims
   ├── calls
   ├── sla_monthly
   └── regulatory_filings ──► states, lines_of_business
quotes ──► agents, cities, lines_of_business
```

Every fact table has exactly one path to each dimension. For example, a claim reaches its carrier via `claims → policy_terms → agents → carriers`. All facts share one date dimension, **Date**, so a single filter works across insurance and operational data. That is what makes cross-domain questions work, such as "claims volume vs. SLA breaches". There are also role-playing dates: Expiration Date (used for retention), Reported Date, First Appointed Date and Last Policy Written Date.

The global tables `states`, `cities`, `lines_of_business` and `tpa_vendors` have no WDF. All other tables carry `wdf__client_id`. The data runs 2024-01-01 → 2026-11-30, with no NULLs; `1900-01-01` and `N/A` mean "not applicable".

## Story lines in the data

| Story | Where it shows |
|---|---|
| Hurricanes Helene and Milton (Sep–Oct 2024) and Hurricane 2026-A (Sep 2026) | Claims spike, the 2024 loss ratio reaches ~95–100% (normal years 35–55%), calls surge and go to the overflow partner, and every SLA area breaches (claims first contact, back office, payment posting) |
| Florida litigation reform | The litigation rate falls from ~11% to ~4% |
| Brightwater grows ~25%/yr while service hiring lags | The 30-second call service level misses every month from Aug 2026, abandonment rises, back-office turnaround and appointment processing miss SLA, and penalties grow |
| ~35% of appointed agents write nothing | Non-producing agents still pay annual appointment fees, which shows what unproductive appointments cost |
| Moving off checks | ACH and card payments grow, checks shrink, and virtual inspections rise |
| Harborview: commercial residential (condo associations) | Few, large policies (~$250k premium) and a small call volume, so its SLAs are volatile |

## AI prompts for the demo

- Which appointed agents have not written a policy in the last 12 months, and how much did their appointments cost us?
- Which states and lines of business drove the increase in our loss ratio in 2024?
- Which carriers are at risk of missing their contractual SLAs, and what penalties have we paid?
- Is there a relationship between claims volume and the call-center service level?
- How did Hurricane Milton affect claims, calls and first-contact times?
- Prepare a monthly executive summary covering premium, losses, service levels and areas that need attention.
