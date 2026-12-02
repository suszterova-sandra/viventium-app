#!/usr/bin/env python3
"""
Build the P&C insurance GoodData workspace as code (gd CLI / analytics-as-code YAML).

    python3 gooddata/build_analytics.py      -> analytics/{datasets,metrics,visualisations,dashboards}/*.yaml

Logical data model rules
  * one shared date dimension `activity_date` ("Date") is the main date of every fact table, so one dashboard
    date filter works across insurance and operational data (effective / loss / call / received / month date)
  * single join path to every dimension (no ambiguity):
        policy facts -> policy_terms -> agents -> carriers / agencies;  policy_terms -> cities -> states
        claim_payments -> claims -> policy_terms;  claims -> tpa_vendors
        calls, sla_monthly, regulatory_filings -> carriers;  appointment_fees -> appointments -> agents, states
  * every tenant table carries the workspace data filter `client_id` on column wdf__client_id
"""
import os
import re
import shutil

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
OUT = os.path.join(ROOT, "analytics")
WDF = [{"filter_id": "client_id", "source_column": "wdf__client_id", "data_type": "STRING"}]
DATE = "activity_date"
GRAN = ["DAY", "DAY_OF_WEEK", "DAY_OF_MONTH", "DAY_OF_YEAR", "WEEK", "WEEK_OF_YEAR", "MONTH", "MONTH_OF_YEAR",
        "QUARTER", "QUARTER_OF_YEAR", "YEAR"]
DATES = {
    DATE: ("Date", "Main date of every dataset: policy effective date, transaction date, earned month, loss date, "
                   "payment date, installment due date, quote date, call date, service request received date, "
                   "SLA month, appointment date, fee date, filing submitted date."),
    "expiration_date": ("Expiration Date", "Policy term expiration date."),
    "reported_date": ("Reported Date", "Date the claim was reported (FNOL)."),
    "first_appointed_date": ("First Appointed Date", "Date the agent was first appointed with the carrier."),
    "last_policy_written_date": ("Last Policy Written Date",
                                 "Most recent policy effective date written by the agent (1900-01-01 = never)."),
}
S, I, N, D = "STRING", "INT", "NUMERIC", "DATE"


def _load_schema():
    src = open(os.path.join(ROOT, "demo_data", "generate.py")).read()
    head = src.split("# ---------------------------------------------------------------------------\n# Tenants")[0]
    ns = {"__file__": os.path.join(ROOT, "demo_data", "generate.py"), "__name__": "schema"}
    exec(compile(head, "generate.py", "exec"), ns)
    return ns["SCHEMA"]


PHYS = {t: dict(cols) for t, cols in _load_schema().items()}


def gd_type(table, col):
    t = PHYS[table][col].upper()
    for prefix, g in (("VARCHAR", S), ("INT", I), ("NUMERIC", N), ("DATE", D)):
        if t.startswith(prefix):
            return g
    raise ValueError((table, col, t))


# table: title, desc, pk (col, title), labels [(col, title, value_type)], attrs [(col, title)], facts [(col, title)],
#        refs [(dataset, fk col, target attr)], dates [(date dataset, col)], wdf
MODEL = {
    # ---- shared dimensions -------------------------------------------------------------------------------------
    "carriers": dict(
        title="Carriers", desc="Insurance carriers on the platform (tenants). Each child workspace sees only "
                               "its own carrier.",
        pk=("carrier_id", "Carrier"), labels=[("carrier_name", "Carrier Name", "TEXT")],
        attrs=[("carrier_short_name", "Carrier Short Name"), ("naic_code", "NAIC Code"),
               ("domicile_state", "Domicile State"), ("financial_rating", "Financial Rating"),
               ("service_package", "Service Package"), ("analytics_package", "Analytics Package")]),
    "states": dict(
        title="States", desc="US states with their regulator and appointment fee (global reference).",
        pk=("state_code", "State Code"), labels=[("state_name", "State", "TEXT")],
        attrs=[("region", "Region"), ("cat_exposure", "Catastrophe Exposure"), ("regulator_name", "Regulator")],
        facts=[("appointment_fee_annual", "State Appointment Fee")], wdf=False),
    "cities": dict(
        title="Property Locations", desc="Cities / counties of insured properties with map coordinates (global).",
        pk=("city_id", "Property City"),
        labels=[("city_label", "City", "TEXT"), ("latitude", "Latitude", "GEO_LATITUDE"),
                ("longitude", "Longitude", "GEO_LONGITUDE")],
        attrs=[("city_name", "City Name"), ("county", "County"), ("coastal_zone", "Coastal Zone")],
        refs=[("states", "state_code", "states.state_code")], wdf=False),
    "lines_of_business": dict(
        title="Lines of Business", desc="Lines of business (global): HO-3, HO-6, DP-3, private flood, commercial "
                                        "residential.",
        pk=("lob_id", "Line of Business Code"), labels=[("lob_name", "Line of Business", "TEXT")],
        attrs=[("lob_group", "Line of Business Group"), ("policy_form", "Policy Form")], wdf=False),
    "tpa_vendors": dict(
        title="Claims Vendors", desc="In-house claims team, third-party administrators and independent adjusting "
                                     "firms (global).",
        pk=("vendor_id", "Claims Vendor ID"), labels=[("vendor_name", "Claims Vendor", "TEXT")],
        attrs=[("vendor_type", "Claims Vendor Type"), ("headquarters_state", "Vendor HQ State")], wdf=False),
    "agencies": dict(
        title="Agencies", desc="Independent agencies appointed with the carrier.",
        pk=("agency_id", "Agency ID"), labels=[("agency_name", "Agency", "TEXT")],
        attrs=[("agency_city", "Agency City"), ("agency_state", "Agency State"), ("agency_type", "Agency Type"),
               ("agency_tier", "Agency Tier")]),
    "agents": dict(
        title="Agents", desc="Appointed producers (one row per agent per carrier; the same person keeps the NPN "
                             "across carriers). Producer segment = policies written in the last 12 months.",
        pk=("agent_id", "Agent ID"), labels=[("full_name", "Agent", "TEXT")],
        attrs=[("npn", "NPN"), ("resident_state", "Agent Resident State"), ("license_type", "License Type"),
               ("agent_status", "Agent Status"), ("producer_segment", "Producer Segment")],
        refs=[("agencies", "agency_id", "agencies.agency_id"), ("carriers", "carrier_id", "carriers.carrier_id")],
        dates=[("first_appointed_date", "first_appointed_date"),
               ("last_policy_written_date", "last_policy_written_date")]),
    # ---- insurance platform ------------------------------------------------------------------------------------
    "quotes": dict(
        title="Quotes", desc="Quotes from the agent portal, comparative raters and API (Date = quote date).",
        pk=("quote_id", "Quote"),
        attrs=[("quote_channel", "Quote Channel"), ("quote_status", "Quote Status"),
               ("decline_reason", "Quote Outcome Reason"), ("bound_policy_number", "Bound Policy Number")],
        facts=[("coverage_a", "Quoted Coverage A"), ("quoted_premium", "Quoted Premium"),
               ("risk_score", "Quote Risk Score"), ("minutes_to_quote", "Minutes to Quote")],
        refs=[("agents", "agent_id", "agents.agent_id"), ("cities", "city_id", "cities.city_id"),
              ("lines_of_business", "lob_id", "lines_of_business.lob_id")],
        dates=[(DATE, "quote_date")]),
    "policy_terms": dict(
        title="Policy Terms", desc="One row per policy term (new business or renewal). Date = effective date.",
        pk=("policy_term_id", "Policy Term"),
        attrs=[("policy_number", "Policy Number"), ("term_number", "Term Number"), ("business_type", "Business Type"),
               ("term_status", "Term Status"), ("term_end_reason", "Term End Reason"),
               ("construction_type", "Construction Type"), ("distance_to_coast", "Distance to Coast"),
               ("flood_zone", "Flood Zone"), ("wind_mitigation_credit", "Wind Mitigation Credit"),
               ("risk_tier", "Risk Tier"), ("payment_plan", "Payment Plan"), ("year_built", "Year Built")],
        facts=[("annual_premium", "Annual Premium"), ("coverage_a", "Coverage A"),
               ("aop_deductible", "AOP Deductible"), ("hurricane_deductible_pct", "Hurricane Deductible %"),
               ("roof_age_years", "Roof Age (years)"), ("risk_score", "Risk Score")],
        refs=[("agents", "agent_id", "agents.agent_id"), ("cities", "city_id", "cities.city_id"),
              ("lines_of_business", "lob_id", "lines_of_business.lob_id")],
        dates=[(DATE, "effective_date"), ("expiration_date", "expiration_date")]),
    "premium_transactions": dict(
        title="Premium Transactions", desc="Written premium: new business, renewal, endorsement, cancellation "
                                           "(return premium). Date = transaction date.",
        pk=("transaction_id", "Premium Transaction"), attrs=[("transaction_type", "Transaction Type")],
        facts=[("written_premium", "Written Premium Amount")],
        refs=[("policy_terms", "policy_term_id", "policy_terms.policy_term_id")], dates=[(DATE, "transaction_date")]),
    "premium_earned_monthly": dict(
        title="Earned Premium (Monthly)", desc="Earned premium and exposure per policy term and month; in-force flag "
                                               "at month end. Date = month.",
        pk=("earned_id", "Earned Premium Row"),
        facts=[("earned_premium", "Earned Premium Amount"), ("earned_exposure", "Earned Exposure (policy-years)"),
               ("in_force_month_end", "In Force at Month End")],
        refs=[("policy_terms", "policy_term_id", "policy_terms.policy_term_id")], dates=[(DATE, "month_date")]),
    "claims": dict(
        title="Claims", desc="Claims incl. catastrophe events, handling, litigation and financials. "
                             "Date = loss date.",
        pk=("claim_id", "Claim"),
        attrs=[("cause_of_loss", "Cause of Loss"), ("is_catastrophe", "Catastrophe Claim"),
               ("cat_event_name", "Catastrophe Event"), ("fnol_channel", "FNOL Channel"),
               ("handling_type", "Handling Type"), ("inspection_method", "Inspection Method"),
               ("claim_status", "Claim Status"), ("litigated", "Litigated"), ("siu_referral", "SIU Referral")],
        facts=[("report_lag_days", "Report Lag (days)"), ("first_contact_days", "Days to First Contact"),
               ("days_to_close", "Days to Close"), ("incurred_loss", "Incurred Loss Amount"),
               ("paid_loss", "Paid Loss Amount"), ("case_reserve", "Case Reserve Amount"),
               ("paid_alae", "Paid ALAE Amount"), ("recovery_amount", "Recovery Amount")],
        refs=[("policy_terms", "policy_term_id", "policy_terms.policy_term_id"),
              ("tpa_vendors", "vendor_id", "tpa_vendors.vendor_id")],
        dates=[(DATE, "loss_date"), ("reported_date", "reported_date")]),
    "claim_payments": dict(
        title="Claim Payments", desc="Indemnity, expense and recovery payments (checks cut after TPA / adjuster "
                                     "settlement). Date = payment date.",
        pk=("payment_id", "Claim Payment"),
        attrs=[("payment_type", "Payment Type"), ("payee_type", "Payee Type"), ("payment_method", "Payment Method"),
               ("settlement_source", "Settlement Source")],
        facts=[("amount", "Payment Amount")],
        refs=[("claims", "claim_id", "claims.claim_id")], dates=[(DATE, "payment_date")]),
    "billing_installments": dict(
        title="Billing Installments", desc="Premium installments billed and collected. Date = due date.",
        pk=("installment_id", "Installment"),
        attrs=[("installment_number", "Installment Number"), ("payment_status", "Payment Status"),
               ("payment_method", "Billing Payment Method")],
        facts=[("amount_due", "Amount Due"), ("amount_paid", "Amount Paid"), ("days_late", "Days Late"),
               ("posting_days", "Posting Days"), ("late_fee", "Late Fee")],
        refs=[("policy_terms", "policy_term_id", "policy_terms.policy_term_id")], dates=[(DATE, "due_date")]),
    # ---- operational services (embedded services) ------------------------------------------------------------
    "service_requests": dict(
        title="Service Requests", desc="Policy-service and underwriting back-office work items. Date = received "
                                       "date.",
        pk=("request_id", "Service Request"),
        attrs=[("request_type", "Request Type"), ("service_team", "Service Team"),
               ("request_channel", "Request Channel"), ("within_sla", "Request Within SLA"),
               ("request_status", "Request Status")],
        facts=[("turnaround_days", "Turnaround Days"), ("sla_target_days", "SLA Target Days")],
        refs=[("policy_terms", "policy_term_id", "policy_terms.policy_term_id")], dates=[(DATE, "received_date")]),
    "calls": dict(
        title="Calls", desc="Platform service-center contacts (phone, chat, callback) for policyholders, agents and "
                            "claimants. Date = call date.",
        pk=("call_id", "Call"),
        attrs=[("queue", "Queue"), ("caller_type", "Caller Type"), ("channel", "Contact Channel"),
               ("contact_reason", "Contact Reason"), ("handled_by", "Handled By"), ("abandoned", "Abandoned"),
               ("answered_within_sla", "Answered Within 30s"), ("first_contact_resolution", "First Contact Resolution"),
               ("survey_completed", "Survey Completed"), ("cat_surge_period", "CAT Surge Period")],
        facts=[("wait_seconds", "Wait Seconds"), ("handle_seconds", "Handle Seconds"), ("csat_score", "CSAT Score")],
        refs=[("carriers", "carrier_id", "carriers.carrier_id")], dates=[(DATE, "call_date")]),
    "sla_monthly": dict(
        title="SLA Results (Monthly)", desc="Contractual service levels per carrier and month with target, actual, "
                                            "breach and penalty. Date = month.",
        pk=("sla_record_id", "SLA Record"),
        attrs=[("sla_code", "SLA Code"), ("sla_name", "SLA"), ("sla_category", "SLA Category"),
               ("measure_unit", "SLA Unit"), ("target_direction", "Target Direction"), ("sla_met", "SLA Met"),
               ("at_risk", "SLA At Risk")],
        facts=[("target_value", "SLA Target"), ("actual_value", "SLA Actual"), ("measured_volume", "SLA Volume"),
               ("monthly_service_fee", "Monthly Service Fee"), ("penalty_pct", "Penalty %"),
               ("penalty_amount", "Penalty Amount")],
        refs=[("carriers", "carrier_id", "carriers.carrier_id")], dates=[(DATE, "month_date")]),
    "appointments": dict(
        title="Appointments", desc="Agent appointments per state, processed by the platform agency services. "
                                   "Date = appointed date.",
        pk=("appointment_id", "Appointment"),
        attrs=[("appointment_status", "Appointment Status"), ("termination_reason", "Appointment Termination Reason")],
        facts=[("processing_days", "Appointment Processing Days"), ("annual_fee", "Annual Appointment Fee")],
        refs=[("agents", "agent_id", "agents.agent_id"), ("states", "state_code", "states.state_code")],
        dates=[(DATE, "appointed_date")]),
    "appointment_fees": dict(
        title="Appointment Fees", desc="Appointment fees paid to state regulators (initial, annual renewal, "
                                       "termination). Date = fee date.",
        pk=("fee_id", "Appointment Fee"), attrs=[("fee_type", "Fee Type")], facts=[("fee_amount", "Fee Amount")],
        refs=[("appointments", "appointment_id", "appointments.appointment_id")], dates=[(DATE, "fee_date")]),
    "regulatory_filings": dict(
        title="Regulatory Filings", desc="Rate, form and rule filings per state and line (SERFF). Date = submitted "
                                         "date.",
        pk=("filing_id", "Filing"),
        attrs=[("filing_type", "Filing Type"), ("serff_tracking_number", "SERFF Tracking Number"),
               ("filing_status", "Filing Status")],
        facts=[("days_to_decision", "Days to Decision"), ("requested_rate_change_pct", "Requested Rate Change %"),
               ("approved_rate_change_pct", "Approved Rate Change %")],
        refs=[("carriers", "carrier_id", "carriers.carrier_id"), ("states", "state_code", "states.state_code"),
              ("lines_of_business", "lob_id", "lines_of_business.lob_id")],
        dates=[(DATE, "submitted_date")]),
}

TAG = {  # dataset -> tag (AI / catalog grouping)
    "quotes": "Underwriting", "policy_terms": "Policy & Premium", "premium_transactions": "Policy & Premium",
    "premium_earned_monthly": "Policy & Premium", "claims": "Claims", "claim_payments": "Claims",
    "billing_installments": "Billing", "service_requests": "Policy Services", "calls": "Service Center",
    "sla_monthly": "SLAs", "appointments": "Agency Services", "appointment_fees": "Agency Services",
    "agents": "Agency Services", "agencies": "Agency Services", "regulatory_filings": "Compliance",
}


def build_datasets():
    out = {}
    for t, m in MODEL.items():
        tags = [TAG.get(t, "Shared Dimensions")]
        pk_col, pk_title = m["pk"]
        pk_id = f"{t}.{pk_col}"
        pk = {"type": "attribute", "source_column": pk_col, "data_type": S, "title": pk_title,
              "description": f"{pk_title} ID", "tags": tags}
        if m.get("labels"):
            pk["labels"] = {f"{pk_id}.{col}": {"source_column": col, "data_type": gd_type(t, col), "title": title,
                                               "description": title, "tags": tags, "value_type": vt}
                            for col, title, vt in m["labels"]}
            pk["default_view"] = f"{pk_id}.{m['labels'][0][0]}"
        fields = {pk_id: pk}
        for col, title in m.get("attrs", []):
            fields[f"{t}.{col}"] = {"type": "attribute", "source_column": col, "data_type": gd_type(t, col),
                                    "title": title, "description": title, "tags": tags}
        for col, title in m.get("facts", []):
            fields[f"{t}.{col}"] = {"type": "fact", "source_column": col, "data_type": gd_type(t, col),
                                    "title": title, "description": title, "tags": tags}
        refs = [{"dataset": ds, "sources": [{"source_column": fk, "data_type": S, "target": tgt}]}
                for ds, fk, tgt in m.get("refs", [])]
        refs += [{"dataset": ds, "sources": [{"source_column": col, "data_type": D, "target": ds}]}
                 for ds, col in m.get("dates", [])]
        doc = {"type": "dataset", "id": t, "table_path": f"main/{t}", "title": m["title"], "description": m["desc"],
               "tags": tags, "primary_key": pk_id, "fields": fields}
        if refs:
            doc["references"] = refs
        if m.get("wdf", True):
            doc["workspace_data_filters"] = WDF
        out[t] = doc
    for d, (title, desc) in DATES.items():
        out[d] = {"type": "date", "id": d, "title": title, "description": desc, "tags": ["Shared Dimensions"],
                  "granularities": GRAN, "title_base": "" if d == DATE else title,
                  "title_pattern": "%titleBase - %granularityTitle" if d != DATE else "%granularityTitle"}
    return out


# ---------------------------------------------------------------------------
# Metrics
# ---------------------------------------------------------------------------
PCT, NUM, NUM1, NUM2, USD, USDK = "#,##0.0%", "#,##0", "#,##0.0", "#,##0.00", "$#,##0", "$#,##0.0,,\"M\""
METRICS = []


def metric(mid, title, maql, fmt, desc, tag):
    maql = re.sub(r"(^|[\s/*+-])\((COUNT|SUM|AVG)\(", r"\1(SELECT \2(", maql)
    METRICS.append((mid, title, maql, fmt, desc, tag))


def L(x):
    return "{label/" + x + "}"


def F(x):
    return "{fact/" + x + "}"


def M(x):
    return "{metric/" + x + "}"


def A(x):
    return "{attribute/" + x + "}"


def cnt(t, pk):
    return f"COUNT({A(t + '.' + pk)})"


def build_metrics():
    t = "Policy & Premium"
    metric("written_premium", "Written Premium", f"SELECT SUM({F('premium_transactions.written_premium')})", USD,
           "Gross written premium net of cancellations (new business + renewal + endorsements - return premium).", t)
    metric("nb_written_premium", "New Business Written Premium",
           f"SELECT SUM({F('premium_transactions.written_premium')}) WHERE "
           f"{L('premium_transactions.transaction_type')} = \"New Business\"", USD, "Written premium from new business.", t)
    metric("earned_premium", "Earned Premium", f"SELECT SUM({F('premium_earned_monthly.earned_premium')})", USD,
           "Premium earned in the period (pro-rata by day).", t)
    metric("earned_exposure", "Earned Exposure", f"SELECT SUM({F('premium_earned_monthly.earned_exposure')})", NUM,
           "Earned policy-years.", t)
    metric("pif_month_end", "Policies In Force (month end)",
           f"SELECT SUM({F('premium_earned_monthly.in_force_month_end')})", NUM,
           "Policies in force at month end - use by month.", t)
    metric("pif_avg", "Avg Policies In Force",
           f"SELECT SUM({F('premium_earned_monthly.in_force_month_end')}) / "
           f"COUNT({A(DATE + '.month')}, {A('premium_earned_monthly.earned_id')})", NUM,
           "Average month-end policies in force over the selected months.", t)
    metric("new_policies", "New Business Policies",
           f"SELECT {cnt('policy_terms', 'policy_term_id')} WHERE {L('policy_terms.business_type')} = \"New Business\"",
           NUM, "New business policies effective in the period.", t)
    metric("renewed_terms", "Renewed Terms",
           f"SELECT {cnt('policy_terms', 'policy_term_id')} WHERE {L('policy_terms.term_status')} = \"Expired - Renewed\"",
           NUM, "Expired terms that renewed.", t)
    metric("retention_rate", "Retention Rate",
           f"SELECT {M('renewed_terms')} / ({cnt('policy_terms', 'policy_term_id')} WHERE {L('policy_terms.term_status')} "
           f"IN (\"Expired - Renewed\", \"Expired - Not Renewed\"))", PCT,
           "Share of expiring terms that renewed (by effective date of the expiring term).", t)
    metric("cancelled_terms", "Cancelled Policies",
           f"SELECT {cnt('policy_terms', 'policy_term_id')} WHERE {L('policy_terms.term_status')} = \"Cancelled\"", NUM,
           "Policy terms cancelled mid-term.", t)
    metric("avg_premium", "Average Annual Premium", f"SELECT AVG({F('policy_terms.annual_premium')})", USD,
           "Average annual premium per policy term.", t)
    metric("tiv", "Total Insured Value (Coverage A)", f"SELECT SUM({F('policy_terms.coverage_a')})", USD,
           "Coverage A of policy terms effective in the period.", t)

    t = "Underwriting"
    metric("quotes", "Quotes", f"SELECT {cnt('quotes', 'quote_id')}", NUM, "Quotes issued.", t)
    metric("bound_quotes", "Bound Quotes",
           f"SELECT {cnt('quotes', 'quote_id')} WHERE {L('quotes.quote_status')} = \"Bound\"", NUM, "Quotes bound.", t)
    metric("bind_rate", "Bind Rate", f"SELECT {M('bound_quotes')} / {M('quotes')}", PCT, "Bound quotes / quotes.", t)
    metric("declined_quotes", "Declined Quotes",
           f"SELECT {cnt('quotes', 'quote_id')} WHERE {L('quotes.quote_status')} = \"Declined\"", NUM,
           "Quotes declined by underwriting rules.", t)
    metric("eligible_quotes", "Eligible Quotes",
           f"SELECT {M('quotes')} - ({cnt('quotes', 'quote_id')} WHERE {L('quotes.quote_status')} IN "
           f"(\"Declined\", \"Referred\"))", NUM, "Quotes that passed underwriting rules (not declined or referred).", t)
    metric("offered_quotes", "Offered Quotes",
           f"SELECT {cnt('quotes', 'quote_id')} WHERE {L('quotes.quote_status')} IN (\"Bound\", \"Not Taken\")", NUM,
           "Eligible quotes presented to the customer before expiry.", t)
    metric("minutes_to_quote", "Avg Minutes to Quote", f"SELECT AVG({F('quotes.minutes_to_quote')})", NUM1,
           "Average time from start to quote.", t)

    t = "Claims"
    metric("claims", "Claims", f"SELECT {cnt('claims', 'claim_id')}", NUM, "Claims by loss date.", t)
    metric("cat_claims", "Catastrophe Claims",
           f"SELECT {cnt('claims', 'claim_id')} WHERE {L('claims.is_catastrophe')} = \"Yes\"", NUM, "CAT claims.", t)
    metric("open_claims", "Open Claims",
           f"SELECT {cnt('claims', 'claim_id')} WHERE {L('claims.claim_status')} IN (\"Open\", \"Re-opened\")", NUM,
           "Claims currently open (incl. re-opened).", t)
    metric("incurred_loss", "Incurred Losses", f"SELECT SUM({F('claims.incurred_loss')})", USD,
           "Paid + case reserves.", t)
    metric("cat_incurred", "CAT Incurred Losses",
           f"SELECT SUM({F('claims.incurred_loss')}) WHERE {L('claims.is_catastrophe')} = \"Yes\"", USD,
           "Incurred losses from catastrophe events.", t)
    metric("noncat_incurred", "Non-CAT Incurred Losses",
           f"SELECT SUM({F('claims.incurred_loss')}) WHERE {L('claims.is_catastrophe')} = \"No\"", USD,
           "Attritional incurred losses.", t)
    metric("paid_loss", "Paid Losses", f"SELECT SUM({F('claims.paid_loss')})", USD, "Indemnity paid.", t)
    metric("case_reserve", "Case Reserves", f"SELECT SUM({F('claims.case_reserve')})", USD,
           "Outstanding case reserves.", t)
    metric("alae", "Paid ALAE", f"SELECT SUM({F('claims.paid_alae')})", USD,
           "Allocated loss adjustment expense (adjusting / TPA / legal).", t)
    metric("loss_ratio", "Loss Ratio", f"SELECT {M('incurred_loss')} / {M('earned_premium')}", PCT,
           "Incurred losses / earned premium (accident period).", t)
    metric("cat_loss_ratio", "CAT Loss Ratio", f"SELECT IFNULL({M('cat_incurred')}, 0) / {M('earned_premium')}", PCT,
           "CAT incurred / earned premium.", t)
    metric("noncat_loss_ratio", "Non-CAT Loss Ratio", f"SELECT {M('noncat_incurred')} / {M('earned_premium')}", PCT,
           "Attritional incurred / earned premium.", t)
    metric("loss_lae_ratio", "Loss & ALAE Ratio",
           f"SELECT ({M('incurred_loss')} + {M('alae')}) / {M('earned_premium')}", PCT,
           "(Incurred + ALAE) / earned premium.", t)
    metric("claim_frequency", "Claim Frequency (per 100 policies)",
           f"SELECT {M('claims')} / {M('earned_exposure')} * 100", NUM2, "Claims per 100 earned policy-years.", t)
    metric("avg_severity", "Average Severity",
           f"SELECT AVG({F('claims.incurred_loss')}) WHERE {L('claims.claim_status')} = \"Closed - Paid\"", USD,
           "Average incurred of claims closed with payment.", t)
    metric("litigation_rate", "Litigation Rate",
           f"SELECT ({cnt('claims', 'claim_id')} WHERE {L('claims.litigated')} = \"Yes\") / {M('claims')}", PCT,
           "Share of claims in litigation.", t)
    metric("days_to_close", "Avg Days to Close",
           f"SELECT AVG({F('claims.days_to_close')}) WHERE {L('claims.claim_status')} IN "
           f"(\"Closed - Paid\", \"Closed - No Payment\")", NUM1, "Average days from report to closure.", t)
    metric("first_contact_2d", "First Contact Within 2 Days",
           f"SELECT ({cnt('claims', 'claim_id')} WHERE {F('claims.first_contact_days')} <= 2) / {M('claims')}", PCT,
           "Claims contacted within 2 days of FNOL.", t)
    metric("claim_payments", "Claim Payments", f"SELECT SUM({F('claim_payments.amount')}) WHERE "
           f"{L('claim_payments.payment_type')} <> \"Recovery - Subrogation\"", USD,
           "Indemnity + expense payments issued.", t)

    t = "Billing"
    metric("billed", "Premium Billed", f"SELECT SUM({F('billing_installments.amount_due')})", USD,
           "Installments due in the period.", t)
    metric("collected", "Premium Collected", f"SELECT SUM({F('billing_installments.amount_paid')})", USD,
           "Installments paid.", t)
    metric("collection_rate", "Collection Rate", f"SELECT {M('collected')} / {M('billed')}", PCT,
           "Collected / billed.", t)
    metric("late_rate", "Late Payment Rate",
           f"SELECT ({cnt('billing_installments', 'installment_id')} WHERE {F('billing_installments.days_late')} > 0) "
           f"/ {cnt('billing_installments', 'installment_id')}", PCT, "Installments paid late or unpaid.", t)
    metric("past_due", "Past Due / Unpaid",
           f"SELECT SUM({F('billing_installments.amount_due')}) WHERE {L('billing_installments.payment_status')} IN "
           f"(\"Past due\", \"Unpaid - Cancelled for non-payment\")", USD, "Premium not collected.", t)
    metric("posted_1d", "Payments Posted Within 1 Day",
           f"SELECT ({cnt('billing_installments', 'installment_id')} WHERE {F('billing_installments.posting_days')} <= 1"
           f" AND {F('billing_installments.amount_paid')} > 0) / ({cnt('billing_installments', 'installment_id')} "
           f"WHERE {F('billing_installments.amount_paid')} > 0)", PCT, "Payments posted within 1 business day.", t)

    t = "Service Center"
    metric("calls", "Calls", f"SELECT {cnt('calls', 'call_id')}", NUM, "Contacts offered to the service center.", t)
    metric("calls_answered", "Calls Answered",
           f"SELECT {cnt('calls', 'call_id')} WHERE {L('calls.abandoned')} = \"No\"", NUM, "Contacts answered.", t)
    metric("service_level", "Service Level (30s)",
           f"SELECT ({cnt('calls', 'call_id')} WHERE {L('calls.answered_within_sla')} = \"Yes\") / {M('calls')}", PCT,
           "Contacts answered within 30 seconds / offered.", t)
    metric("abandon_rate", "Abandonment Rate",
           f"SELECT ({cnt('calls', 'call_id')} WHERE {L('calls.abandoned')} = \"Yes\") / {M('calls')}", PCT,
           "Contacts abandoned before answer.", t)
    metric("asa", "Avg Speed of Answer (s)",
           f"SELECT AVG({F('calls.wait_seconds')}) WHERE {L('calls.abandoned')} = \"No\"", NUM,
           "Average wait of answered contacts in seconds.", t)
    metric("aht", "Avg Handle Time (min)",
           f"SELECT AVG({F('calls.handle_seconds')}) / 60 WHERE {L('calls.abandoned')} = \"No\"", NUM1,
           "Average handle time in minutes.", t)
    metric("fcr", "First Contact Resolution",
           f"SELECT ({cnt('calls', 'call_id')} WHERE {L('calls.first_contact_resolution')} = \"Yes\") / "
           f"{M('calls_answered')}", PCT, "Answered contacts resolved on first contact.", t)
    metric("csat", "CSAT", f"SELECT AVG({F('calls.csat_score')}) WHERE {L('calls.survey_completed')} = \"Yes\"", NUM2,
           "Average post-call survey score (1-5).", t)
    metric("overflow_share", "Overflow Partner Share",
           f"SELECT ({cnt('calls', 'call_id')} WHERE {L('calls.handled_by')} = \"Overflow Partner\") / "
           f"{M('calls_answered')}", PCT, "Answered contacts handled by the overflow partner (CAT surge).", t)

    t = "Policy Services"
    metric("service_requests", "Service Requests", f"SELECT {cnt('service_requests', 'request_id')}", NUM,
           "Back-office requests received.", t)
    metric("sr_within_sla", "Requests Within SLA",
           f"SELECT ({cnt('service_requests', 'request_id')} WHERE {L('service_requests.within_sla')} = \"Yes\") / "
           f"({cnt('service_requests', 'request_id')} WHERE {L('service_requests.request_status')} = \"Completed\")",
           PCT, "Completed requests within their SLA target.", t)
    metric("sr_turnaround", "Avg Turnaround (days)",
           f"SELECT AVG({F('service_requests.turnaround_days')}) WHERE {L('service_requests.request_status')} = "
           f"\"Completed\"", NUM1, "Average days to complete a request.", t)
    metric("sr_open", "Open Requests",
           f"SELECT {cnt('service_requests', 'request_id')} WHERE {L('service_requests.request_status')} = \"Open\"",
           NUM, "Requests not completed yet.", t)

    t = "SLAs"
    metric("sla_measured", "SLA Measurements", f"SELECT {cnt('sla_monthly', 'sla_record_id')}", NUM,
           "Carrier-month SLA results.", t)
    metric("sla_breaches", "SLA Breaches",
           f"SELECT {M('sla_measured')} - ({cnt('sla_monthly', 'sla_record_id')} WHERE {L('sla_monthly.sla_met')} <> \"No\")", NUM,
           "Carrier-month SLA results that missed target.", t)
    metric("sla_at_risk", "SLAs At Risk",
           f"SELECT {cnt('sla_monthly', 'sla_record_id')} WHERE {L('sla_monthly.at_risk')} = \"Yes\"", NUM,
           "Met, but within 3% of target.", t)
    metric("sla_compliance", "SLA Compliance", f"SELECT ({cnt('sla_monthly', 'sla_record_id')} WHERE {L('sla_monthly.sla_met')} = \"Yes\") / {M('sla_measured')}", PCT,
           "Share of SLA results meeting target.", t)
    metric("sla_penalties", "SLA Penalties", f"SELECT SUM({F('sla_monthly.penalty_amount')})", USD,
           "Service credits owed to carriers for missed SLAs.", t)
    metric("sla_actual", "SLA Actual", f"SELECT AVG({F('sla_monthly.actual_value')})", NUM1,
           "Actual value (use per SLA).", t)
    metric("sla_target", "SLA Target", f"SELECT AVG({F('sla_monthly.target_value')})", NUM1,
           "Contract target (use per SLA).", t)
    metric("service_fees", "Embedded Services Fees",
           f"SELECT SUM({F('sla_monthly.monthly_service_fee')}) WHERE {L('sla_monthly.sla_code')} = \"CC-SL\"", USD,
           "Monthly embedded-services fees billed to carriers.", t)

    t = "Agency Services"
    metric("active_agents", "Appointed Agents",
           f"SELECT {cnt('agents', 'agent_id')} WHERE {L('agents.agent_status')} = \"Active\"", NUM,
           "Agents with an active appointment.", t)
    metric("nonproducing_agents", "Non-Producing Agents",
           f"SELECT {cnt('agents', 'agent_id')} WHERE {L('agents.agent_status')} = \"Active\" AND "
           f"{L('agents.producer_segment')} = \"Non-producing\"", NUM,
           "Active agents with no policy written in the last 12 months.", t)
    metric("nonproducing_share", "Non-Producing Share",
           f"SELECT {M('nonproducing_agents')} / {M('active_agents')}", PCT, "Non-producing / appointed agents.", t)
    metric("new_appointments", "New Appointments", f"SELECT {cnt('appointments', 'appointment_id')}", NUM,
           "Appointments processed.", t)
    metric("appt_processing", "Avg Appointment Processing (days)",
           f"SELECT AVG({F('appointments.processing_days')})", NUM1, "Days from request to appointment.", t)
    metric("appointment_fees", "Appointment Fees", f"SELECT SUM({F('appointment_fees.fee_amount')})", USD,
           "Appointment fees paid to state regulators.", t)
    metric("fees_nonproducing", "Fees on Non-Producing Agents",
           f"SELECT SUM({F('appointment_fees.fee_amount')}) WHERE {L('agents.producer_segment')} = \"Non-producing\"",
           USD, "Appointment fees paid for agents who wrote nothing in the last 12 months.", t)
    metric("agents_writing", "Writing Agents",
           f"SELECT COUNT({A('agents.agent_id')}, {A('policy_terms.policy_term_id')}) WHERE "
           f"{L('policy_terms.business_type')} = \"New Business\"", NUM,
           "Agents with at least one new business policy in the period.", t)

    t = "Compliance"
    metric("filings", "Filings", f"SELECT {cnt('regulatory_filings', 'filing_id')}", NUM, "Filings submitted.", t)
    metric("filings_pending", "Pending Filings",
           f"SELECT {M('filings')} - ({cnt('regulatory_filings', 'filing_id')} WHERE {L('regulatory_filings.filing_status')} <> \"Pending\")",
           NUM, "Filings awaiting a regulator decision.", t)
    metric("days_to_decision", "Avg Days to Decision",
           f"SELECT AVG({F('regulatory_filings.days_to_decision')}) WHERE {L('regulatory_filings.filing_status')} <> "
           f"\"Pending\"", NUM1, "Average regulator turnaround.", t)
    metric("requested_rate", "Avg Requested Rate Change",
           f"SELECT AVG({F('regulatory_filings.requested_rate_change_pct')}) / 100 WHERE "
           f"{L('regulatory_filings.filing_type')} = \"Rate\"", PCT, "Average requested rate change.", t)
    metric("approved_rate", "Avg Approved Rate Change",
           f"SELECT AVG({F('regulatory_filings.approved_rate_change_pct')}) / 100 WHERE "
           f"{L('regulatory_filings.filing_type')} = \"Rate\" AND {L('regulatory_filings.filing_status')} IN "
           f"(\"Approved\", \"Approved with Modification\")", PCT, "Average approved rate change.", t)


# ---------------------------------------------------------------------------
# Visualisations & dashboards
# ---------------------------------------------------------------------------
VIS = {}
CARRIER = "label/carriers.carrier_id.carrier_name"
STATE = "label/states.state_code.state_name"
LOB = "label/lines_of_business.lob_id.lob_name"
CITY_ATTR = "attribute/cities.city_id"
CITY = "label/cities.city_id.city_label"
MONTH = f"label/{DATE}.month"
QUARTER = f"label/{DATE}.quarter"
BOTTOM = {"legend_position": "bottom"}

# Brand palette (theme `pc_insurance`: primary teal #0E7C86, navy #14324A)
NAVY, GREEN, SKY, TEAL = "rgb(20,50,74)", "rgb(14,124,134)", "rgb(86,140,196)", "rgb(47,158,122)"
AMBER, RED, GREY, LIGHT = "rgb(232,163,23)", "rgb(209,67,91)", "rgb(154,152,168)", "rgb(170,206,160)"
CARRIER_COLORS = {"Gulfstream Home Insurance Company": NAVY, "Brightwater Insurance Company": GREEN,
                  "Harborview Condo Reciprocal Exchange": SKY}
CAT_COLORS = {"Yes": RED, "No": NAVY}

# Trend charts ignore the dashboard Period filter and carry their own window.
T12 = {"trend_window": {"type": "date_filter", "granularity": "MONTH", "from": -12, "to": -1, "using": DATE}}
T24 = {"trend_window": {"type": "date_filter", "granularity": "MONTH", "from": -24, "to": -1, "using": DATE}}
T35 = {"trend_window": {"type": "date_filter", "granularity": "MONTH", "from": -35, "to": -1, "using": DATE}}
Q12 = {"trend_window": {"type": "date_filter", "granularity": "QUARTER", "from": -12, "to": -1, "using": DATE}}


def fid(ref):
    return ref.split("/", 1)[1].replace(".", "_")


def headline(vid, title, m, desc, compare=True, date=DATE, inverse=False):
    q = {"fields": {"primary": f"metric/{m}"}}
    v = {"type": "headline_chart", "id": vid, "title": title, "description": desc, "query": q}
    if compare:
        q["fields"]["secondary"] = {"title": "Previous period", "type": "PREVIOUS_PERIOD", "date_filter": date,
                                    "using": "primary"}
        q["filter_by"] = {f"{date}_period": {"type": "date_filter", "granularity": "QUARTER", "from": -1, "to": -1,
                                             "using": date}}
        v["metrics"] = ["primary", "secondary"]
        v["config"] = {"comparison_type": "change", "indicator_arrow": True, "indicator_colors": True,
                       "label_default": "vs previous period", "label_conditional": False}
        if inverse:  # lower is better: an increase is shown red
            v["config"].update(indicator_color_positive=-1, indicator_color_negative=1)
    else:
        v["metrics"] = ["primary"]
    VIS[vid] = v


def chart(vid, typ, title, desc, metrics, view=None, segment=None, sort=True, filters=None, config=None, axes=None,
          formats=None, totals=None):
    """metrics: metric ids, or (local_id, metric_id, title) tuples for aliased copies of one metric."""
    fields, mkeys = {}, []
    for m in metrics:
        if isinstance(m, tuple):
            fields[m[0]] = {"using": f"metric/{m[1]}", "title": m[2]}
            mkeys.append(m[0])
        else:
            fields[m] = f"metric/{m}"
            mkeys.append(m)
    v = {"type": typ, "id": vid, "title": title, "description": desc, "query": {"fields": fields}}
    for ref in (view or []) + (segment or []):
        fields[fid(ref)] = ref
    if filters:
        v["query"]["filter_by"] = filters
    if sort and view and typ in ("bar_chart", "table", "column_chart") and not view[0].startswith(f"label/{DATE}"):
        v["query"]["sort_by"] = [{"type": "metric_sort", "direction": "DESC", "metrics": [mkeys[0]]}]
    items = []
    for i, k in enumerate(mkeys):
        it = {"field": k}
        if axes:
            it["axis"] = axes[i]
        if formats and k in formats:
            it["format"] = formats[k]
        if totals and k in totals:
            it["totals"] = [{"type": totals[k], "using": k}]
        items.append(it if len(it) > 1 else k)
    v["metrics"] = items
    if view:
        v["view_by"] = [fid(x) for x in view]
    if segment:
        v["segment_by"] = [fid(x) for x in segment]
    if config:
        v["config"] = config
    VIS[vid] = v
    return v


def incl(label, *values):
    return {fid(label) + "_f": {"type": "attribute_filter", "using": label, "state": {"include": list(values)}}}


def excl(label, *values):
    return {fid(label) + "_x": {"type": "attribute_filter", "using": label, "state": {"exclude": list(values)}}}


# ---- conditional formatting (tables) ------------------------------------------------------------------------
BAD = {"fill": "#FBE3E7", "text": "#9F1D35", "scope": "cell"}
WARN = {"fill": "#FFF4D6", "text": "#7A4F00", "scope": "cell"}
GOOD = {"fill": "#E3F4EC", "text": "#1E6B4F", "scope": "cell"}


def cf(*rules):
    out = []
    for i, (measure, conds) in enumerate(rules):
        out.append({"id": f"r{i}", "target": {"measure": measure},
                    "conditions": [{"id": f"r{i}c{j}", "operator": op, "value": val, "format": fmt}
                                   for j, (op, val, fmt) in enumerate(conds)]})
    return {"conditional_formatting": {"enabled": True, "rules": out}}


def low_bad(measure, bad, warn):  # higher is better
    return measure, [("less_than", bad, BAD), ("less_than", warn, WARN), ("greater_than_or_equal_to", warn, GOOD)]


def high_bad(measure, bad, warn):  # lower is better
    return measure, [("greater_than", bad, BAD), ("greater_than", warn, WARN)]


# ---- dashboard layout helpers ---------------------------------------------------------------------------------
DASHBOARDS = []
_TAB = {"id": ""}


def W(vid, cols, rows, date=True, drill=None, title=None):
    """Insight widget. date=True -> Date, str -> that date dataset, False -> ignores the Period filter."""
    w = {"id": f"w_{_TAB['id']}_{vid}", "visualization": vid, "title": title or VIS[vid]["title"],
         "columns": cols, "rows": rows}
    if date:
        w["date"] = date if isinstance(date, str) else DATE
    if drill:
        w["interactions"] = [{"click_on": drill[0], "open_dashboard": drill[1]}]
    return w


def TXT(key, md, cols=12, rows=4):
    return {"id": f"t_{_TAB['id']}_{key}", "content": md, "columns": cols, "rows": rows}


def SW(key, items, cols, rows):
    """Visualization switcher: items = [(vid, date)]."""
    return {"id": f"s_{_TAB['id']}_{key}", "columns": cols, "rows": rows,
            "visualizations": [{"id": f"w_{_TAB['id']}_{key}_{vid}", "visualization": vid,
                                "title": VIS[vid]["title"], **({"date": DATE} if d else {})} for vid, d in items]}


def BOX(key, cols, rows, widgets, direction="column"):
    return {"container": f"c_{_TAB['id']}_{key}", "columns": cols, "rows": rows, "layout_direction": direction,
            "enable_section_headers": False, "sections": [{"widgets": widgets}]}


def SEC(title, widgets, desc=None):
    s = {"widgets": widgets}
    if title:
        s["title"] = title
    if desc:
        s["description"] = desc
    return s


def KPIS(*items):
    """items: (vid, date, drill) with drill = target dashboard id or None."""
    n = len(items)
    widths = [12 // n + (1 if i >= n - 12 % n else 0) for i in range(n)]
    return [W(v, c, 8, d, ("primary", dr) if dr else None) for (v, d, dr), c in zip(items, widths)]


def base_filters(extra=None, group=None):
    f = {"period": {"type": "date_filter", "granularity": "QUARTER", "from": -1, "to": -1, "title": "Period"},
         "carrier": {"type": "attribute_filter", "title": "Carrier", "using": CARRIER}}
    f.update(extra or {})
    if group:
        f[group[0]] = {"type": "filter_group", "title": group[1], "filters": group[2]}
    return f


def tab(tid, title, build, filters):
    _TAB["id"] = tid
    return {"id": tid, "title": title, "filters": filters, "sections": build()}


def dashboard(did, title, desc, tabs):
    DASHBOARDS.append({"type": "dashboard", "id": did, "version": "2", "title": title, "description": desc,
                       "enable_section_headers": True, "tabs": tabs})


def walk(node):
    """Yield every insight widget in a dashboard / tab / section / container / switcher."""
    if isinstance(node, dict):
        if "visualization" in node:
            yield node
        for k in ("tabs", "sections", "widgets", "visualizations"):
            for x in node.get(k, []):
                yield from walk(x)


AF = lambda title, using, **kw: {"type": "attribute_filter", "title": title, "using": using, **kw}  # noqa: E731
POLICY_GROUP = ("policy_filters", "State & Line", {"state": AF("State", STATE), "lob": AF("Line of Business", LOB)})


def build_visuals():
    # ---- KPIs -----------------------------------------------------------------------------------------------------
    for vid, title, m, desc, cmp, inv in [
        ("k_written", "Written Premium", "written_premium", "Written premium in the period.", True, False),
        ("k_earned", "Earned Premium", "earned_premium", "Earned premium in the period.", True, False),
        ("k_pif", "Policies In Force", "pif_avg", "Average month-end policies in force.", True, False),
        ("k_loss_ratio", "Loss Ratio", "loss_ratio", "Incurred / earned.", True, True),
        ("k_cat_lr", "CAT Loss Ratio", "cat_loss_ratio", "Catastrophe incurred / earned.", True, True),
        ("k_noncat_lr", "Non-CAT Loss Ratio", "noncat_loss_ratio", "Attritional incurred / earned.", True, True),
        ("k_sla", "SLA Compliance", "sla_compliance", "Share of contractual SLA results met.", True, False),
        ("k_breaches", "SLA Breaches", "sla_breaches", "Carrier-month SLA results that missed.", True, True),
        ("k_at_risk", "SLAs At Risk", "sla_at_risk", "Met, but within 3% of target.", True, True),
        ("k_penalties", "SLA Penalties", "sla_penalties", "Service credits owed for missed SLAs.", True, True),
        ("k_fees_svc", "Embedded Services Fees", "service_fees", "Monthly service fees billed.", True, False),
        ("k_quotes", "Quotes", "quotes", "Quotes issued.", True, False),
        ("k_bind", "Bind Rate", "bind_rate", "Bound / quoted.", True, False),
        ("k_nb", "New Business Policies", "new_policies", "New policies written.", True, False),
        ("k_avg_prem", "Avg Annual Premium", "avg_premium", "Average premium per term.", True, False),
        ("k_tiv", "Insured Value (Cov A)", "tiv", "Coverage A of terms effective in the period.", True, False),
        ("k_minutes", "Minutes to Quote", "minutes_to_quote", "Quote speed.", True, True),
        ("k_claims", "Claims", "claims", "Claims by loss date.", True, True),
        ("k_incurred", "Incurred Losses", "incurred_loss", "Paid + reserves.", True, True),
        ("k_severity", "Average Severity", "avg_severity", "Incurred per paid claim.", True, True),
        ("k_open", "Open Claims", "open_claims", "Claims open now.", False, False),
        ("k_lit", "Litigation Rate", "litigation_rate", "Claims in litigation.", True, True),
        ("k_close", "Days to Close", "days_to_close", "Report to closure.", True, True),
        ("k_fc", "First Contact ≤ 2 Days", "first_contact_2d", "Claims contacted within 2 days.", True, False),
        ("k_calls", "Calls", "calls", "Contacts offered.", True, False),
        ("k_sl", "Service Level (30s)", "service_level", "Answered within 30 seconds.", True, False),
        ("k_abn", "Abandonment", "abandon_rate", "Abandoned before answer.", True, True),
        ("k_asa", "Speed of Answer (s)", "asa", "Seconds to answer.", True, True),
        ("k_csat", "CSAT", "csat", "Post-call survey (1-5).", True, False),
        ("k_fcr", "First Contact Resolution", "fcr", "Resolved on first contact.", True, False),
        ("k_sr", "Service Requests", "service_requests", "Back-office requests received.", True, False),
        ("k_sr_sla", "Requests Within SLA", "sr_within_sla", "Back-office requests on time.", True, False),
        ("k_sr_tat", "Turnaround (days)", "sr_turnaround", "Days to complete a request.", True, True),
        ("k_sr_open", "Open Requests", "sr_open", "Requests not completed yet.", False, False),
        ("k_agents", "Appointed Agents", "active_agents", "Agents with an active appointment.", False, False),
        ("k_writing", "Writing Agents", "agents_writing", "Agents with new business in the period.", True, False),
        ("k_nonprod", "Non-Producing Agents", "nonproducing_agents", "No policy in the last 12 months.", False, False),
        ("k_nonprod_share", "Non-Producing Share", "nonproducing_share", "Share of appointed agents.", False, False),
        ("k_fees", "Appointment Fees", "appointment_fees", "Fees paid to regulators.", True, True),
        ("k_fees_np", "Fees on Non-Producers", "fees_nonproducing", "Fees with no production.", True, True),
        ("k_appt_days", "Appointment Processing (days)", "appt_processing", "Request to appointment.", True, True),
        ("k_billed", "Premium Billed", "billed", "Installments due.", True, False),
        ("k_collection", "Collection Rate", "collection_rate", "Collected / billed.", True, False),
        ("k_late", "Late Payment Rate", "late_rate", "Paid late or unpaid.", True, True),
        ("k_past_due", "Past Due / Unpaid", "past_due", "Premium not collected.", True, True),
        ("k_posted", "Posted Within 1 Day", "posted_1d", "Posting speed.", True, False),
        ("k_filings", "Filings (all time)", "filings", "Rate, rule and form filings submitted.", False, False),
        ("k_filings_pending", "Pending Filings", "filings_pending", "Awaiting regulator decision.", False, False),
        ("k_req_rate", "Avg Requested Rate", "requested_rate", "Requested rate change.", False, False),
        ("k_appr_rate", "Avg Approved Rate", "approved_rate", "Approved rate change.", False, False),
        ("k_decision", "Days to Decision", "days_to_decision", "Regulator turnaround.", False, False),
    ]:
        headline(vid, title, m, desc, cmp, inverse=inv)
    VIS["k_fees_np_12m"] = {"type": "headline_chart", "id": "k_fees_np_12m", "title": "Fees on Non-Producers (12 mo)",
                            "description": "Appointment fees for non-producing agents, trailing 12 months.",
                            "query": {"fields": {"primary": "metric/fees_nonproducing"}, "filter_by": T12},
                            "metrics": ["primary"]}
    headline("k_retention", "Retention Rate", "retention_rate", "Terms expiring in the period that renewed.",
             date="expiration_date")

    # ---- shared / cross-domain visuals ------------------------------------------------------------------------------
    chart("x_carrier_scorecard", "repeater_chart", "Carrier Scorecard",
          "One row per carrier: premium, loss ratio and service level with 12-month trend lines.",
          [("written_premium", "written_premium", "Written Premium"),
           ("premium_trend", "written_premium", "Premium Trend"),
           ("loss_ratio", "loss_ratio", "Loss Ratio"),
           ("sl_trend", "service_level", "Service Level Trend"),
           ("sla_penalties", "sla_penalties", "SLA Penalties")], filters=T12, sort=False)
    r = VIS["x_carrier_scorecard"]
    r["query"]["fields"]["carrier"] = CARRIER
    r["query"]["fields"]["carrier_col"] = {"using": CARRIER, "title": "Carrier"}
    r["query"]["fields"]["month"] = MONTH
    r["metrics"] = ["carrier_col", "written_premium", {"field": "premium_trend", "display_as": "line"},
                    "loss_ratio", {"field": "sl_trend", "display_as": "line"}, "sla_penalties"]
    r["view_by"], r["segment_by"] = ["month"], ["carrier"]
    r["config"] = {"row_height": "large", "cell_vertical_align": "middle"}

    chart("x_claims_vs_sl", "combo_chart", "Claims Volume vs Call Service Level",
          "Cross-domain: insurance claims (columns) against the 30-second service level (line). "
          "Hurricane months drive both.", ["claims", "service_level"], view=[MONTH], axes=["primary", "secondary"],
          filters=T35, config={**BOTTOM, "colors": {"claims": SKY, "service_level": RED}})
    chart("x_premium_map", "geo_chart", "Written Premium & Loss Ratio by Property City",
          "Bubble size = written premium, color = loss ratio.", ["written_premium", "loss_ratio"])
    g = VIS["x_premium_map"]
    g["query"]["fields"]["city"] = CITY_ATTR
    g["view_by"] = ["city"]
    g["config"] = {"tooltip_text": "cities.city_id.city_label", "group_nearby_points": False}
    chart("x_premium_state_bar", "bar_chart", "Written Premium by State", "Where premium is written.",
          ["written_premium"], view=[STATE], config={"data_labels": True, "colors": {"written_premium": NAVY}})
    chart("x_premium_state_tree", "treemap_chart", "Premium Mix by State & Line", "State x line-of-business mix.",
          ["written_premium"], view=[STATE], segment=[LOB], config={**BOTTOM, "data_labels": True})

    # ==== 1. Executive Command Center ================================================================================
    chart("exec_lr_carrier", "bar_chart", "Loss Ratio by Carrier — CAT vs Non-CAT",
          "Attritional and catastrophe loss ratio per carrier.", ["noncat_loss_ratio", "cat_loss_ratio"],
          view=[CARRIER], config={**BOTTOM, "stack_measures": True, "data_labels": True,
                                  "colors": {"noncat_loss_ratio": NAVY, "cat_loss_ratio": RED}})
    chart("exec_sla_carrier", "table", "SLA Scorecard by Carrier", "Compliance, breaches, at-risk SLAs and penalties.",
          ["sla_compliance", "sla_breaches", "sla_at_risk", "sla_penalties"], view=[CARRIER],
          config=cf(low_bad("sla_compliance", 0.85, 0.95), high_bad("sla_breaches", 2, 0),
                    high_bad("sla_penalties", 25000, 0)), totals={"sla_breaches": "SUM", "sla_penalties": "SUM"})
    chart("exec_lr_trend", "combo_chart", "Earned Premium & Loss Ratio — since 2024",
          "Earned premium (columns) vs loss ratio (line). Helene/Milton (2024) and Hurricane 2026-A stand out.",
          ["earned_premium", "loss_ratio"], view=[MONTH], axes=["primary", "secondary"], filters=T35,
          config={**BOTTOM, "colors": {"earned_premium": NAVY, "loss_ratio": RED}})
    chart("exec_premium_bridge", "waterfall_chart", "Written Premium Bridge",
          "New business + renewals + endorsements - cancellations = net written premium.",
          ["written_premium"], view=["label/premium_transactions.transaction_type"], sort=False,
          config={"total_enabled": True, "total_name": "Net Written Premium", "data_labels": True,
                  "color": {"positive": GREEN, "negative": RED, "total": NAVY}})
    chart("exec_lob_state_heat", "heatmap_chart", "Loss Ratio Heatmap — State x Line",
          "Where losses outrun premium.", ["loss_ratio"], view=[STATE], segment=[LOB], sort=False,
          config={"data_labels": True})
    chart("exec_pif_forecast", "line_chart", "Policies In Force — Trend & Forecast",
          "Month-end policies in force with a 3-month forecast.", ["pif_month_end"], view=[MONTH], filters=T24,
          config={**BOTTOM, "forecast_enabled": True, "forecast_period": 3, "forecast_confidence": 0.95,
                  "forecast_seasonal": False, "colors": {"pif_month_end": GREEN}})
    chart("exec_sla_bullet", "bullet_chart", "SLA Actual vs Contract Target",
          "Percent-based SLAs: actual (bar) vs target (marker).", ["sla_actual", "sla_target"],
          view=["label/sla_monthly.sla_name"], sort=False,
          filters=excl("label/sla_monthly.sla_code", "CC-ABN", "CC-ASA"))
    chart("exec_penalties_trend", "column_chart", "SLA Penalties by Month",
          "Service credits owed per carrier.", ["sla_penalties"], view=[MONTH], segment=[CARRIER], filters=T12,
          config={**BOTTOM, "stack_measures": True, "colors": CARRIER_COLORS})

    D_CLAIMS, D_SVC, D_UW, D_AG = "claims_catastrophe", "service_center_sla", "underwriting_policy", "agency_network"
    dashboard("exec_command_center", "1. Executive Command Center",
              "One view of insurance performance and embedded-service delivery for carrier executives.", [
                  tab("overview", "Overview", lambda: [
                      SEC(None, [TXT("intro",
                                   "### Executive Command Center\n"
                                   "Insurance results and embedded-service delivery in one place. **Period** defaults "
                                   "to the last full quarter, compared with the quarter before; trend charts show the "
                                   "trailing 12 months. Click a KPI to open its dashboard.")]),
                      SEC(None, KPIS(("k_written", True, D_UW), ("k_earned", True, None), ("k_pif", True, D_UW),
                                   ("k_loss_ratio", True, D_CLAIMS), ("k_sla", True, D_SVC),
                                   ("k_penalties", True, D_SVC))),
                      SEC("Carrier Scorecard", [W("x_carrier_scorecard", 12, 22, False)],
                        "Trailing 12 months per carrier — open a carrier workspace for its own view."),
                      SEC("Profitability & Service", [W("exec_lr_carrier", 6, 16),
                                                    W("exec_sla_carrier", 6, 16, drill=("sla_compliance", D_SVC))]),
                      SEC("Where We Write", [W("x_premium_map", 7, 22),
                                           SW("state", [("x_premium_state_bar", True),
                                                        ("x_premium_state_tree", True)], 5, 22)]),
                  ], base_filters()),
                  tab("insurance", "Insurance Performance", lambda: [
                      SEC(None, [BOX("lr", 3, 24, [W("k_loss_ratio", 3, 8), W("k_cat_lr", 3, 8), W("k_noncat_lr", 3, 8)]),
                               W("exec_lr_trend", 9, 24, False)]),
                      SEC("Premium", [W("exec_premium_bridge", 6, 18), W("exec_pif_forecast", 6, 18, False)]),
                      SEC("Loss Hot Spots", [W("exec_lob_state_heat", 12, 18)]),
                  ], base_filters(group=POLICY_GROUP)),
                  tab("services", "Service Delivery", lambda: [
                      SEC(None, KPIS(("k_sla", True, None), ("k_breaches", True, None), ("k_penalties", True, None),
                                   ("k_sl", True, D_SVC), ("k_fc", True, D_CLAIMS), ("k_posted", True, None))),
                      SEC("Contract SLAs", [W("exec_sla_bullet", 7, 18), W("exec_penalties_trend", 5, 18, False)]),
                      SEC("Cross-Domain: Claims vs Service", [W("x_claims_vs_sl", 12, 18, False)],
                        "Combines insurance platform data with service-center data on one Date dimension."),
                  ], base_filters()),
              ])

    # ==== 2. Underwriting & Policy =====================================================================================
    chart("uw_funnel", "funnel_chart", "Quote-to-Bind Funnel", "Quotes → eligible → offered → bound.",
          [("quotes", "quotes", "Quotes"), ("eligible_quotes", "eligible_quotes", "Eligible"),
           ("offered_quotes", "offered_quotes", "Offered"), ("bound_quotes", "bound_quotes", "Bound")],
          config={"data_labels": True, "legend_position": "right"})
    chart("uw_quotes_trend", "combo_chart", "Quotes & Bind Rate", "Monthly quote volume and bind rate.",
          ["quotes", "bind_rate"], view=[MONTH], axes=["primary", "secondary"], filters=T12,
          config={**BOTTOM, "colors": {"quotes": NAVY, "bind_rate": GREEN}})
    chart("uw_quote_outcome", "donut_chart", "Why Quotes Don't Bind", "Outcome of quotes that did not bind.",
          ["quotes"], view=["label/quotes.decline_reason"], filters=excl("label/quotes.decline_reason", "N/A"),
          config={**BOTTOM, "data_labels": True})
    chart("uw_channel", "bar_chart", "Quotes & Speed by Channel", "Quote volume and minutes to quote per channel.",
          ["quotes", "minutes_to_quote"], view=["label/quotes.quote_channel"], axes=["primary", "secondary"],
          config={**BOTTOM, "colors": {"quotes": NAVY, "minutes_to_quote": AMBER}})
    chart("uw_pif_trend", "line_chart", "Policies In Force by Carrier", "Month-end policies in force per carrier.",
          ["pif_month_end"], view=[MONTH], segment=[CARRIER], filters=T24,
          config={**BOTTOM, "colors": CARRIER_COLORS})
    chart("uw_retention_trend", "line_chart", "Retention by Expiration Quarter", "Share of expiring terms renewed.",
          ["retention_rate"], view=["label/expiration_date.quarter"], segment=[CARRIER],
          filters={"trend_window": {"type": "date_filter", "granularity": "QUARTER", "from": -8, "to": -1,
                                    "using": "expiration_date"}},
          config={**BOTTOM, "colors": CARRIER_COLORS, "data_points": True})
    chart("uw_premium_lob", "column_chart", "Written Premium by Line", "Mix by line and transaction type.",
          ["written_premium"], view=[LOB], segment=["label/premium_transactions.transaction_type"],
          config={**BOTTOM, "stack_measures": True, "colors": {"New Business": GREEN, "Renewal": NAVY,
                                                                 "Endorsement": SKY, "Cancellation": RED}})
    chart("uw_risk_tier", "column_chart", "New Business by Risk Tier & Coast Distance",
          "New policies by risk tier and distance to coast.", ["new_policies"],
          view=["label/policy_terms.risk_tier"], segment=["label/policy_terms.distance_to_coast"],
          config={**BOTTOM, "stack_measures": True})
    chart("uw_state_table", "table", "Policy Book by State", "Premium, policies, retention, average premium, loss ratio.",
          ["written_premium", "pif_avg", "new_policies", "retention_rate", "avg_premium", "loss_ratio"], view=[STATE],
          config=cf(high_bad("loss_ratio", 0.7, 0.55), low_bad("retention_rate", 0.75, 0.85)),
          totals={"written_premium": "SUM", "new_policies": "SUM"})
    chart("uw_tiv_map", "geo_chart", "Insured Value & New Business by City",
          "Bubble size = Coverage A written, color = new policies.", ["tiv", "new_policies"])
    g = VIS["uw_tiv_map"]
    g["query"]["fields"]["city"] = CITY_ATTR
    g["view_by"] = ["city"]
    g["config"] = {"tooltip_text": "cities.city_id.city_label", "group_nearby_points": False}

    dashboard("underwriting_policy", "2. Underwriting & Policy",
              "Quote-to-bind funnel, new business, retention and the policy book by state, line and risk.", [
                  tab("quoting", "Quoting", lambda: [
                      SEC(None, [TXT("intro", "### Underwriting & Quoting\nHow many quotes turn into policies, why the "
                                            "rest don't, and how fast each channel quotes.")]),
                      SEC(None, KPIS(("k_quotes", True, None), ("k_bind", True, None), ("k_minutes", True, None),
                                   ("k_nb", True, None))),
                      SEC("Funnel", [W("uw_funnel", 5, 18), W("uw_quotes_trend", 7, 18, False)]),
                      SEC("Outcomes & Channels", [W("uw_quote_outcome", 5, 16), W("uw_channel", 7, 16)]),
                  ], base_filters(group=POLICY_GROUP)),
                  tab("book", "Book of Business", lambda: [
                      SEC(None, KPIS(("k_pif", True, None), ("k_retention", "expiration_date", None),
                                   ("k_avg_prem", True, None), ("k_tiv", True, None))),
                      SEC("Growth & Retention", [W("uw_pif_trend", 6, 18, False),
                                               W("uw_retention_trend", 6, 18, False)]),
                      SEC("Mix", [W("uw_premium_lob", 6, 16), W("uw_risk_tier", 6, 16)]),
                  ], base_filters(group=POLICY_GROUP)),
                  tab("geo", "Geography", lambda: [
                      SEC(None, [W("uw_tiv_map", 7, 26),
                               SW("state", [("x_premium_state_bar", True), ("x_premium_state_tree", True)], 5, 26)]),
                      SEC("Policy Book by State", [W("uw_state_table", 12, 18)],
                        "Red: loss ratio above 70% or retention below 75%."),
                  ], base_filters(group=POLICY_GROUP)),
              ])

    # ==== 3. Claims & Catastrophe ======================================================================================
    chart("cl_trend", "column_chart", "Claims by Month — CAT vs Non-CAT", "Claims by loss month since 2024.",
          ["claims"], view=[MONTH], segment=["label/claims.is_catastrophe"], filters=T35,
          config={**BOTTOM, "stack_measures": True, "colors": CAT_COLORS})
    chart("cl_cause_bar", "bar_chart", "Incurred Losses by Cause", "Incurred losses per cause of loss.",
          ["incurred_loss"], view=["label/claims.cause_of_loss"], config={"data_labels": True,
                                                                          "colors": {"incurred_loss": NAVY}})
    chart("cl_cause_tree", "treemap_chart", "Incurred Losses by Cause (treemap)", "Share of incurred by cause.",
          ["incurred_loss"], view=["label/claims.cause_of_loss"], config={**BOTTOM, "data_labels": True})
    chart("cl_map", "geo_chart", "Incurred Losses by Property City", "Bubble size = incurred, color = claims.",
          ["incurred_loss", "claims"])
    g = VIS["cl_map"]
    g["query"]["fields"]["city"] = CITY_ATTR
    g["view_by"] = ["city"]
    g["config"] = {"tooltip_text": "cities.city_id.city_label", "group_nearby_points": False}
    chart("cl_cat_events", "table", "Catastrophe Events", "Claims, losses and response speed per named event.",
          ["claims", "incurred_loss", "paid_loss", "case_reserve", "first_contact_2d", "days_to_close"],
          view=["label/claims.cat_event_name"], filters=incl("label/claims.is_catastrophe", "Yes"),
          config=cf(low_bad("first_contact_2d", 0.8, 0.95)), totals={"claims": "SUM", "incurred_loss": "SUM"})
    chart("cl_cat_flow", "sankey_chart", "CAT Claims Flow — Event → Handling",
          "Who handled each event's claims: staff, independent adjusters or TPAs.", ["claims"],
          view=["label/claims.cat_event_name", "label/claims.handling_type"],
          filters=incl("label/claims.is_catastrophe", "Yes"), sort=False, config={"data_labels": True})
    chart("cl_fc_trend", "combo_chart", "Claims & First Contact Within 2 Days",
          "Surges push first contact below the 95% SLA.", ["claims", "first_contact_2d"], view=[MONTH],
          axes=["primary", "secondary"], filters=T35, config={**BOTTOM, "colors": {"claims": SKY,
                                                                                     "first_contact_2d": RED}})
    chart("cl_vendor", "table", "Claims Vendor Performance", "In-house vs TPA vs independent adjusters.",
          ["claims", "incurred_loss", "alae", "days_to_close", "first_contact_2d", "litigation_rate"],
          view=["label/tpa_vendors.vendor_id.vendor_name"],
          config=cf(low_bad("first_contact_2d", 0.85, 0.95), high_bad("litigation_rate", 0.1, 0.06)))
    chart("cl_lit_trend", "line_chart", "Litigation Rate by Quarter", "Florida reforms drive litigation down.",
          ["litigation_rate"], view=[QUARTER], segment=[CARRIER], filters=Q12,
          config={**BOTTOM, "colors": CARRIER_COLORS, "data_points": True})
    chart("cl_inspection", "donut_chart", "Inspection Method", "Share of virtual inspections.", ["claims"],
          view=["label/claims.inspection_method"], config={**BOTTOM, "data_labels": True,
                                                            "colors": {"Virtual Inspection": GREEN,
                                                                       "Field Inspection": NAVY,
                                                                       "Desk Adjustment": SKY}})
    chart("cl_fnol", "donut_chart", "FNOL Channel", "How claims are reported.", ["claims"],
          view=["label/claims.fnol_channel"], config={**BOTTOM, "data_labels": True})
    CL_FILTERS = {"cat": AF("Catastrophe", "label/claims.is_catastrophe")}
    dashboard("claims_catastrophe", "3. Claims & Catastrophe",
              "Claims volume, severity, CAT events (Helene, Milton, 2026-A), litigation and vendor performance.", [
                  tab("claims", "Claims Overview", lambda: [
                      SEC(None, [TXT("intro", "### Claims & Catastrophe\nClaims by loss date. The **Catastrophe** filter "
                                            "splits CAT from attritional losses; the trend shows every month since "
                                            "2024.")]),
                      SEC(None, KPIS(("k_claims", True, None), ("k_incurred", True, None), ("k_loss_ratio", True, None),
                                   ("k_severity", True, None), ("k_open", False, None), ("k_close", True, None))),
                      SEC("Trend & Causes", [W("cl_trend", 7, 18, False),
                                           SW("cause", [("cl_cause_bar", True), ("cl_cause_tree", True)], 5, 18)]),
                      SEC("Where Losses Happen", [W("cl_map", 12, 24)]),
                  ], base_filters(CL_FILTERS, POLICY_GROUP)),
                  tab("cat", "Catastrophe Events", lambda: [
                      SEC(None, [TXT("cat", "**Named events:** Debby (Aug 2024) · Helene (Sep 2024) · Milton (Oct 2024) · "
                                          "North Texas Hailstorm (Apr 2025) · Hurricane 2026-A (Sep 2026). "
                                          "Tables on this tab cover all events regardless of Period.", rows=3)]),
                      SEC("Event Results", [W("cl_cat_events", 12, 12, False)]),
                      SEC("Response", [W("cl_cat_flow", 6, 20, False), W("cl_fc_trend", 6, 20, False)]),
                  ], base_filters(group=POLICY_GROUP)),
                  tab("handling", "Handling & Litigation", lambda: [
                      SEC(None, KPIS(("k_fc", True, None), ("k_close", True, None), ("k_lit", True, None),
                                   ("k_open", False, None))),
                      SEC("Vendors", [W("cl_vendor", 12, 14)], "Red: first contact below 85% or litigation above 10%."),
                      SEC("Litigation & Channels", [W("cl_lit_trend", 6, 16, False), W("cl_inspection", 3, 16),
                                                  W("cl_fnol", 3, 16)]),
                  ], base_filters(CL_FILTERS, POLICY_GROUP)),
              ])

    # ==== 4. Service Center & SLAs =====================================================================================
    chart("svc_sla_heat", "heatmap_chart", "SLA Compliance Heatmap — SLA x Month",
          "Share of carriers meeting each SLA by month. Red cells are breaches.", ["sla_compliance"],
          view=["label/sla_monthly.sla_name"], segment=[MONTH], filters=T12, sort=False,
          config={"data_labels": True})
    chart("svc_sla_table", "table", "Contractual SLA Results", "Target vs actual, breaches and penalties per SLA.",
          ["sla_target", "sla_actual", "sla_compliance", "sla_breaches", "sla_at_risk", "sla_penalties"],
          view=["label/sla_monthly.sla_category", "label/sla_monthly.sla_name"],
          config=cf(low_bad("sla_compliance", 0.85, 0.95), high_bad("sla_breaches", 1, 0),
                    high_bad("sla_at_risk", 1, 0)), totals={"sla_breaches": "SUM", "sla_penalties": "SUM"})
    chart("svc_sl_carrier", "line_chart", "Service Level by Carrier", "30-second service level per month (target 80%).",
          ["service_level"], view=[MONTH], segment=[CARRIER], filters=T12,
          config={**BOTTOM, "colors": CARRIER_COLORS, "data_points": True})
    chart("svc_overflow", "combo_chart", "CAT Surge: Calls & Overflow Partner",
          "The overflow partner absorbs surges after hurricanes.", ["calls", "overflow_share"], view=[MONTH],
          axes=["primary", "secondary"], filters=T35, config={**BOTTOM, "colors": {"calls": NAVY,
                                                                                    "overflow_share": AMBER}})
    chart("svc_calls_anom", "line_chart", "Calls by Month — Anomaly Detection",
          "Monthly contacts; anomalies flag CAT surges automatically.", ["calls"], view=[MONTH], filters=T35,
          config={**BOTTOM, "anomaly_detection_enabled": True, "anomaly_detection_sensitivity": "medium",
                  "colors": {"calls": NAVY}})
    chart("svc_queue", "table", "Contacts by Queue", "Volume and quality per queue.",
          ["calls", "service_level", "abandon_rate", "asa", "aht", "fcr", "csat"], view=["label/calls.queue"],
          config=cf(low_bad("service_level", 0.7, 0.8), high_bad("abandon_rate", 0.07, 0.05),
                    high_bad("asa", 60, 45)), totals={"calls": "SUM"})
    chart("svc_reason", "bar_chart", "Top Contact Reasons", "Why policyholders and agents call.", ["calls"],
          view=["label/calls.contact_reason"], config={"data_labels": True, "colors": {"calls": SKY}})
    chart("svc_sr_type", "bar_chart", "Service Requests by Type", "Volume and on-time rate per request type.",
          ["service_requests", "sr_within_sla"], view=["label/service_requests.request_type"],
          axes=["primary", "secondary"], config={**BOTTOM, "colors": {"service_requests": NAVY,
                                                                       "sr_within_sla": GREEN}})
    chart("svc_sr_trend", "combo_chart", "Back-Office Volume & On-Time Rate", "Requests and within-SLA share.",
          ["service_requests", "sr_within_sla"], view=[MONTH], axes=["primary", "secondary"], filters=T12,
          config={**BOTTOM, "colors": {"service_requests": SKY, "sr_within_sla": GREEN}})
    SVC_FILTERS = {"queue": AF("Queue", "label/calls.queue")}
    dashboard("service_center_sla", "4. Service Center & SLAs",
              "Embedded services: call center, policy-service back office and contractual SLAs with penalties.", [
                  tab("sla", "SLA Scorecard", lambda: [
                      SEC(None, [TXT("intro", "### Embedded Services & Contract SLAs\nThe platform runs the call center, back "
                                            "office, billing and agency services for each carrier. Missed SLAs turn "
                                            "into **service credits** (penalties) on the monthly fee.")]),
                      SEC(None, KPIS(("k_sla", True, None), ("k_breaches", True, None), ("k_at_risk", True, None),
                                   ("k_penalties", True, None), ("k_fees_svc", True, None), ("k_sl", True, None))),
                      SEC("Where SLAs Break", [W("svc_sla_heat", 12, 16, False)]),
                      SEC("Contract Detail", [W("svc_sla_table", 7, 18), W("exec_sla_bullet", 5, 18)]),
                  ], base_filters()),
                  tab("callcenter", "Call Center", lambda: [
                      SEC(None, KPIS(("k_calls", True, None), ("k_sl", True, None), ("k_abn", True, None),
                                   ("k_asa", True, None), ("k_fcr", True, None), ("k_csat", True, None))),
                      SEC("Service Level", [W("svc_sl_carrier", 6, 16, False), W("svc_overflow", 6, 16, False)]),
                      SEC("Queues", [W("svc_queue", 8, 14), W("svc_reason", 4, 14)],
                        "Red: service level under 70%, abandonment over 7%, ASA over 60 s."),
                      SEC("Surge Detection", [W("svc_calls_anom", 12, 14, False)]),
                  ], base_filters(SVC_FILTERS)),
                  tab("backoffice", "Back Office", lambda: [
                      SEC(None, KPIS(("k_sr", True, None), ("k_sr_sla", True, None), ("k_sr_tat", True, None),
                                   ("k_sr_open", False, None))),
                      SEC("Requests", [W("svc_sr_type", 6, 18), W("svc_sr_trend", 6, 18, False)]),
                  ], base_filters()),
              ])

    # ==== 5. Agency Network & Appointments =============================================================================
    SEG_COLORS = {"Top producer": GREEN, "Active producer": TEAL, "Low producer": AMBER, "Non-producing": RED}
    chart("ag_segment", "column_chart", "Appointed Agents by Producer Segment", "Production in the last 12 months.",
          ["active_agents"], view=[CARRIER], segment=["label/agents.producer_segment"],
          config={**BOTTOM, "stack_measures_to_100": True, "data_labels": True, "colors": SEG_COLORS})
    chart("ag_segment_donut", "donut_chart", "Agents by Producer Segment", "Share of appointed agents.",
          ["active_agents"], view=["label/agents.producer_segment"],
          config={**BOTTOM, "data_labels": True, "colors": SEG_COLORS})
    chart("ag_fees_trend", "column_chart", "Appointment Fees by Month", "Fees by producer segment.",
          ["appointment_fees"], view=[MONTH], segment=["label/agents.producer_segment"], filters=T12,
          config={**BOTTOM, "stack_measures": True, "colors": SEG_COLORS})
    chart("ag_top_agencies", "table", "Top Agencies by Written Premium", "Production and profitability per agency.",
          ["written_premium", "new_policies", "loss_ratio"], view=["label/agencies.agency_id.agency_name"],
          config=cf(high_bad("loss_ratio", 0.8, 0.6)))
    chart("ag_scatter", "scatter_chart", "Agency Premium vs Loss Ratio",
          "Each dot is an agency (trailing 12 months): big and profitable bottom-right.",
          ["written_premium", "loss_ratio"], view=["label/agencies.agency_id.agency_name"], sort=False, filters=T12)
    chart("ag_state", "bar_chart", "Appointments & Processing by State", "New appointments and processing days.",
          ["new_appointments", "appt_processing"], view=[STATE], axes=["primary", "secondary"],
          config={**BOTTOM, "colors": {"new_appointments": NAVY, "appt_processing": AMBER}})
    chart("ag_nonproducing", "table", "Non-Producing Agents — Appointment Review",
          "Active agents with no policy in 12 months and the fees they cost.", ["fees_nonproducing"],
          view=["label/agents.agent_id.full_name", "label/agencies.agency_id.agency_name", "label/agents.resident_state",
                "label/first_appointed_date.day", "label/last_policy_written_date.day"],
          filters={**incl("label/agents.producer_segment", "Non-producing"),
                   **incl("label/agents.agent_status", "Active"), **T12},
          totals={"fees_nonproducing": "SUM"})
    chart("ag_np_state", "bar_chart", "Fees on Non-Producers by State", "Where unused appointments cost the most.",
          ["fees_nonproducing"], view=[STATE], filters=T12, config={"data_labels": True,
                                                                     "colors": {"fees_nonproducing": RED}})
    AG_FILTERS = {"segment": AF("Producer Segment", "label/agents.producer_segment")}
    dashboard("agency_network", "5. Agency Network & Appointments",
              "Who produces, who does not, and what appointments cost — agency services run by the platform.", [
                  tab("producers", "Producer Performance", lambda: [
                      SEC(None, [TXT("intro", "### Agency Network\nEvery appointed agent costs an annual state "
                                            "appointment fee. Producer segments are based on policies written in "
                                            "the last 12 months.")]),
                      SEC(None, KPIS(("k_agents", False, None), ("k_writing", True, None), ("k_nonprod", False, None),
                                   ("k_nonprod_share", False, None), ("k_fees", True, None), ("k_fees_np", True, None))),
                      SEC("Segments", [SW("segment", [("ag_segment", False), ("ag_segment_donut", False)], 5, 18),
                                     W("ag_fees_trend", 7, 18, False)]),
                      SEC("Agencies", [W("ag_top_agencies", 6, 20), W("ag_scatter", 6, 20, False)]),
                  ], base_filters(AG_FILTERS)),
                  tab("review", "Appointment Review", lambda: [
                      SEC(None, [TXT("review", "**Appointment review list** — active agents with no policy written in "
                                             "12 months and the appointment fees paid for them over the trailing 12 "
                                             "months. Candidates for non-renewal of the appointment.", rows=3)]),
                      SEC(None, [W("ag_nonproducing", 8, 26, False),
                               BOX("side", 4, 26, [W("k_fees_np_12m", 4, 8, False), W("ag_np_state", 4, 18, False)])]),
                      SEC("Appointments", [W("ag_state", 12, 16)]),
                  ], base_filters()),
              ])

    # ==== 6. Billing & Compliance =====================================================================================
    chart("bi_trend", "combo_chart", "Premium Billed & Collection Rate", "Installments billed and share collected.",
          ["billed", "collection_rate"], view=[MONTH], axes=["primary", "secondary"], filters=T12,
          config={**BOTTOM, "colors": {"billed": NAVY, "collection_rate": GREEN}})
    chart("bi_status", "donut_chart", "Installments by Payment Status", "Paid on time, late, NSF, unpaid.",
          ["billed"], view=["label/billing_installments.payment_status"],
          config={**BOTTOM, "data_labels": True, "colors": {
              "Paid on time": GREEN, "Paid late": AMBER, "Returned (NSF) - repaid": SKY,
              "Past due": RED, "Unpaid - Cancelled for non-payment": "rgb(120,30,50)"}})
    chart("bi_method", "column_chart", "Payment Method Mix by Quarter", "Shift from checks to electronic payments.",
          ["collected"], view=[QUARTER], segment=["label/billing_installments.payment_method"], filters=Q12,
          config={**BOTTOM, "stack_measures_to_100": True, "colors": {
              "ACH": GREEN, "Credit Card": TEAL, "eCheck": SKY, "Mortgagee Check": GREY, "Check (Lockbox)": NAVY}})
    chart("co_filings", "table", "Rate Filings by State & Line", "Requested vs approved rate change, regulator speed.",
          ["filings", "requested_rate", "approved_rate", "days_to_decision", "filings_pending"], view=[STATE, LOB],
          config=cf(high_bad("days_to_decision", 90, 60), high_bad("filings_pending", 0, 0)))
    chart("co_req_vs_appr", "bar_chart", "Requested vs Approved Rate Change", "Rate filings by state.",
          ["requested_rate", "approved_rate"], view=[STATE], sort=False,
          config={**BOTTOM, "colors": {"requested_rate": GREY, "approved_rate": GREEN}})
    chart("co_status", "pie_chart", "Filings by Status", "Filing outcomes.", ["filings"],
          view=["label/regulatory_filings.filing_status"],
          config={**BOTTOM, "data_labels": True, "colors": {"Approved": GREEN, "Approved with Modification": TEAL,
                                                             "Pending": AMBER, "Withdrawn": GREY, "Disapproved": RED}})
    dashboard("billing_compliance", "6. Billing & Compliance",
              "Premium billing and collections plus regulatory rate / form filings across states.", [
                  tab("billing", "Billing & Collections", lambda: [
                      SEC(None, [TXT("intro", "### Billing & Collections\nInstallments billed by due date, how they were "
                                            "paid and how fast the platform billing operations posted them.")]),
                      SEC(None, KPIS(("k_billed", True, None), ("k_collection", True, None), ("k_late", True, None),
                                   ("k_past_due", True, None), ("k_posted", True, None))),
                      SEC("Collections", [W("bi_trend", 7, 18, False), W("bi_status", 5, 18)]),
                      SEC("Payment Methods", [W("bi_method", 12, 16, False)]),
                  ], base_filters(group=POLICY_GROUP)),
                  tab("filings", "Regulatory Filings", lambda: [
                      SEC(None, [TXT("filings", "**Regulatory compliance** — rate, rule and form filings the platform manages "
                                              "with state regulators for each carrier (all filings, regardless of "
                                              "Period).", rows=3)]),
                      SEC(None, KPIS(("k_filings", False, None), ("k_filings_pending", False, None),
                                   ("k_req_rate", False, None), ("k_appr_rate", False, None),
                                   ("k_decision", False, None))),
                      SEC("By State", [W("co_req_vs_appr", 7, 18, False), W("co_status", 5, 18, False)]),
                      SEC("Filing Detail", [W("co_filings", 12, 18, False)]),
                  ], base_filters()),
              ])



# ---------------------------------------------------------------------------
def dump(folder, name, doc):
    with open(os.path.join(OUT, folder, f"{name}.yaml"), "w") as f:
        f.write("# Generated by gooddata/build_analytics.py - edit the generator, not this file.\n\n")
        yaml.safe_dump(doc, f, sort_keys=False, allow_unicode=True, width=120)


def main():
    for folder in ("datasets", "metrics", "visualisations", "dashboards"):
        p = os.path.join(OUT, folder)
        if os.path.isdir(p):
            shutil.rmtree(p)
        os.makedirs(p)
    for name, doc in build_datasets().items():
        dump("datasets", name, doc)
    build_metrics()
    for mid, title, maql, fmt, desc, tag in METRICS:
        dump("metrics", mid, {"type": "metric", "id": mid, "title": title, "description": desc, "tags": [tag],
                              "maql": maql, "format": fmt})
    build_visuals()
    used = {w["visualization"] for d in DASHBOARDS for w in walk(d)}
    for vid, doc in VIS.items():
        if vid in used:
            dump("visualisations", vid, doc)
    for d in DASHBOARDS:
        dump("dashboards", d["id"], d)
    print(f"datasets {len(MODEL) + len(DATES)}, metrics {len(METRICS)}, visualisations {len(used)}, "
          f"dashboards {len(DASHBOARDS)}")


if __name__ == "__main__":
    main()
