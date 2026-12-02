#!/usr/bin/env python3
"""
P&C insurance-services demo data generator for GoodData Cloud (multitenant).

A fictional Insurance-as-a-Service platform for P&C carriers: quoting &
underwriting, policy administration, billing, claims (incl. virtual inspections) and data/reporting -
plus *embedded services* run by people: call center, policy-service back office, payment posting,
agency appointments and regulatory compliance. Each carrier is a GoodData child workspace.

Two data domains, one consistent simulation:
  1. Insurance platform data  - quotes, policy terms, written / earned premium, claims + payments, billing
  2. Operational services data - calls, service requests, agency appointments + fees, rate/form
                                 filings, contractual SLAs with penalties (computed from the data above)

Story lines baked in (see README): hurricanes Helene / Milton (Sep-Oct 2024) drive claims, call
surges and SLA breaches; Florida litigation rate falls after the reforms; Brightwater grows faster than
its service staffing in 2026 and starts missing call-center SLAs; ~1/3 of appointed agents write
nothing but still cost appointment fees.

Multitenancy: every tenant table carries `wdf__client_id` (= GoodData child workspace client ID).
Global reference tables (states, cities, lines_of_business, tpa_vendors) have none.

Usage:  python3 generate.py      -> ./csv/*.csv and ./ddl/*.sql   (deterministic)
"""
import csv
import datetime as dt
import math
import os
import random
from collections import defaultdict

SEED = 20261201
START = dt.date(2024, 1, 1)            # first day with emitted activity
END = dt.date(2026, 11, 30)            # last day with actuals
BOOK_START = dt.date(2023, 1, 1)       # initial in-force book is written during 2023
NA_DATE = "1900-01-01"                 # "not applicable" date sentinel (no NULLs anywhere)
NA_TS = "1900-01-01 00:00:00"
NA = "N/A"
WDF = "wdf__client_id"

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_CSV = os.path.join(HERE, "csv")
OUT_DDL = os.path.join(HERE, "ddl")

rng = random.Random(SEED)


def poisson(lam):
    if lam <= 0:
        return 0
    if lam > 30:
        return max(0, int(round(rng.gauss(lam, math.sqrt(lam)))))
    L, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= L:
            return k
        k += 1


def wchoice(pairs):
    tot = sum(w for _, w in pairs)
    r = rng.random() * tot
    for v, w in pairs:
        r -= w
        if r <= 0:
            return v
    return pairs[-1][0]


def lognorm(mean, sigma):
    return rng.lognormvariate(math.log(mean) - sigma * sigma / 2, sigma)


def ds(d):
    return d.isoformat()


def ts(d, minutes):
    return (dt.datetime.combine(d, dt.time()) + dt.timedelta(minutes=int(minutes))).strftime("%Y-%m-%d %H:%M:%S")


def r2(x):
    return round(x + 0.0, 2)


def yn(b):
    return "Yes" if b else "No"


def add_months(d, n):
    y, m = divmod(d.month - 1 + n, 12)
    y, m = d.year + y, m + 1
    last = (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)).day
    return dt.date(y, m, min(d.day, last))


def month_start(d):
    return d.replace(day=1)


def rand_date(a, b):
    return a + dt.timedelta(days=rng.randint(0, max(0, (b - a).days)))


def business_days(a, b):
    """business days elapsed from a to b (0 if same day)."""
    if b <= a:
        return 0
    n, d = 0, a
    while d < b:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            n += 1
    return n


def progress(d):
    return min(1.0, max(0.0, (d - START).days / (END - START).days))


# ---------------------------------------------------------------------------
# Schema (column order = CSV order)
# ---------------------------------------------------------------------------
K = "VARCHAR(64)"
T = "VARCHAR(128)"
Y = "VARCHAR(3)"
D = "DATE"
TS = "TIMESTAMP"
M = "NUMERIC(14,2)"
P = "NUMERIC(8,2)"
I = "INTEGER"
GEO = "NUMERIC(9,6)"

SCHEMA = {
    # ---- global reference (no WDF) ----
    "states": [("state_code", "VARCHAR(2)"), ("state_name", T), ("region", T), ("cat_exposure", T),
               ("regulator_name", T), ("appointment_fee_annual", M)],
    "cities": [("city_id", K), ("city_name", T), ("county", T), ("state_code", "VARCHAR(2)"),
               ("city_label", T), ("latitude", GEO), ("longitude", GEO), ("coastal_zone", T)],
    "lines_of_business": [("lob_id", K), ("lob_name", T), ("lob_group", T), ("policy_form", T)],
    "tpa_vendors": [("vendor_id", K), ("vendor_name", T), ("vendor_type", T), ("headquarters_state", "VARCHAR(2)")],
    # ---- tenant dimensions ----
    "carriers": [("carrier_id", K), ("carrier_name", T), ("carrier_short_name", T), ("naic_code", K),
                 ("domicile_state", "VARCHAR(2)"), ("financial_rating", T), ("platform_partner_since", D),
                 ("service_package", T), ("analytics_package", T), (WDF, K)],
    "agencies": [("agency_id", K), ("agency_name", T), ("agency_city", T), ("agency_state", "VARCHAR(2)"),
                 ("agency_type", T), ("agency_tier", T), (WDF, K)],
    "agents": [("agent_id", K), ("npn", K), ("first_name", T), ("last_name", T), ("full_name", T),
               ("agency_id", K), ("carrier_id", K), ("resident_state", "VARCHAR(2)"), ("license_type", T),
               ("license_expiration_date", D), ("first_appointed_date", D), ("agent_status", T),
               ("producer_segment", T), ("last_policy_written_date", D), (WDF, K)],
    # ---- operational services: agency appointments ----
    "appointments": [("appointment_id", K), ("agent_id", K), ("state_code", "VARCHAR(2)"),
                     ("request_received_date", D), ("appointed_date", D), ("processing_days", I),
                     ("appointment_status", T), ("termination_date", D), ("termination_reason", T),
                     ("annual_fee", M), (WDF, K)],
    "appointment_fees": [("fee_id", K), ("appointment_id", K), ("fee_date", D), ("fee_type", T),
                         ("fee_amount", M), (WDF, K)],
    # ---- operational services: regulatory compliance ----
    "regulatory_filings": [("filing_id", K), ("carrier_id", K), ("state_code", "VARCHAR(2)"), ("lob_id", K),
                           ("filing_type", T), ("serff_tracking_number", K), ("submitted_date", D),
                           ("decision_date", D), ("filing_status", T), ("days_to_decision", I),
                           ("requested_rate_change_pct", P), ("approved_rate_change_pct", P),
                           ("rate_effective_date", D), (WDF, K)],
    # ---- insurance platform: underwriting & policy admin ----
    "quotes": [("quote_id", K), ("quote_date", D), ("agent_id", K), ("city_id", K), ("lob_id", K),
               ("quote_channel", T), ("coverage_a", M), ("quoted_premium", M), ("risk_score", I),
               ("quote_status", T), ("decline_reason", T), ("minutes_to_quote", P), ("bound_policy_number", K),
               (WDF, K)],
    "policy_terms": [("policy_term_id", K), ("policy_number", K), ("term_number", I), ("business_type", T),
                     ("agent_id", K), ("city_id", K), ("lob_id", K), ("effective_date", D), ("expiration_date", D),
                     ("term_status", T), ("term_end_reason", T), ("cancellation_date", D),
                     ("annual_premium", M), ("coverage_a", M), ("aop_deductible", M),
                     ("hurricane_deductible_pct", P), ("year_built", I), ("roof_age_years", I),
                     ("construction_type", T), ("distance_to_coast", T), ("flood_zone", T),
                     ("wind_mitigation_credit", Y), ("risk_score", I), ("risk_tier", T), ("payment_plan", T),
                     (WDF, K)],
    "premium_transactions": [("transaction_id", K), ("policy_term_id", K), ("transaction_date", D),
                             ("transaction_type", T), ("written_premium", M), (WDF, K)],
    "premium_earned_monthly": [("earned_id", K), ("policy_term_id", K), ("month_date", D), ("earned_premium", M),
                               ("earned_exposure", "NUMERIC(10,4)"), ("in_force_month_end", I), (WDF, K)],
    # ---- insurance platform: claims ----
    "claims": [("claim_id", K), ("policy_term_id", K), ("vendor_id", K), ("loss_date", D), ("reported_date", D),
               ("report_lag_days", I), ("cause_of_loss", T), ("is_catastrophe", Y), ("cat_event_id", K),
               ("cat_event_name", T), ("fnol_channel", T), ("handling_type", T), ("first_contact_date", D),
               ("first_contact_days", I), ("inspection_method", T), ("claim_status", T), ("closed_date", D),
               ("days_to_close", I), ("litigated", Y), ("siu_referral", Y), ("incurred_loss", M), ("paid_loss", M),
               ("case_reserve", M), ("paid_alae", M), ("recovery_amount", M), (WDF, K)],
    "claim_payments": [("payment_id", K), ("claim_id", K), ("payment_date", D), ("payment_type", T),
                       ("payee_type", T), ("payment_method", T), ("settlement_source", T), ("amount", M), (WDF, K)],
    # ---- insurance platform: billing ----
    "billing_installments": [("installment_id", K), ("policy_term_id", K), ("installment_number", I),
                             ("installments_in_plan", I), ("due_date", D), ("amount_due", M), ("payment_date", D),
                             ("amount_paid", M), ("days_late", I), ("payment_status", T), ("payment_method", T),
                             ("posting_days", I), ("late_fee", M), (WDF, K)],
    # ---- operational services: policy-service back office ----
    "service_requests": [("request_id", K), ("policy_term_id", K), ("request_type", T), ("service_team", T),
                         ("request_channel", T), ("received_date", D), ("completed_date", D),
                         ("turnaround_days", I), ("sla_target_days", I), ("within_sla", T), ("request_status", T),
                         (WDF, K)],
    # ---- operational services: call center ----
    "calls": [("call_id", K), ("carrier_id", K), ("call_start", TS), ("call_date", D), ("queue", T),
              ("caller_type", T), ("channel", T), ("contact_reason", T), ("handled_by", T), ("wait_seconds", I),
              ("handle_seconds", I), ("abandoned", Y), ("answered_within_sla", Y), ("first_contact_resolution", T),
              ("survey_completed", Y), ("csat_score", I), ("cat_surge_period", Y), (WDF, K)],
    # ---- operational services: contractual SLAs ----
    "sla_monthly": [("sla_record_id", K), ("carrier_id", K), ("month_date", D), ("sla_code", K), ("sla_name", T),
                    ("sla_category", T), ("measure_unit", T), ("target_direction", T), ("target_value", P),
                    ("actual_value", P), ("measured_volume", I), ("sla_met", Y), ("at_risk", Y),
                    ("monthly_service_fee", M), ("penalty_pct", P), ("penalty_amount", M), (WDF, K)],
}

PRIMARY_KEYS = {t: [cols[0][0]] for t, cols in SCHEMA.items()}

# ---------------------------------------------------------------------------
# Tenants
# ---------------------------------------------------------------------------
# GoodData child workspace client IDs. Carrier names are fictional;
# every number below is simulated.
CARRIERS = {
    "gulfstream": dict(name="Gulfstream Home Insurance Company", short="Gulfstream Home", prefix="GH",
                  naic="90101", dom="FL", rating="Demotech A (Exceptional)", since=dt.date(2012, 6, 1),
                  service="Platform + Embedded Services", analytics="View + AI Assistant",
                  lobs=[("HO3", .72), ("HO6", .13), ("DP3", .15)], states=[("FL", 1.0)],
                  init=11000, nb_rate=.20, growth=.02, retention=.87, fee=4.25, staffing=1.03,
                  agencies={"FL": 220}),
    "brightwater": dict(name="Brightwater Insurance Company", short="Brightwater", prefix="BW", naic="90202", dom="FL",
                   rating="Demotech A (Exceptional)", since=dt.date(2016, 9, 1),
                   service="Platform + Embedded Services", analytics="Analyze + AI Assistant",
                   lobs=[("HO3", .76), ("FLOOD", .24)],
                   states=[("FL", .40), ("TX", .10), ("NC", .07), ("GA", .07), ("SC", .06), ("AZ", .05),
                           ("AL", .04), ("CA", .04), ("PA", .04), ("MD", .03), ("NJ", .03), ("VA", .03),
                           ("MA", .02), ("TN", .02)],
                   init=7000, nb_rate=.42, growth=.24, retention=.84, fee=4.75, staffing=1.0,
                   agencies={"FL": 150, "TX": 30, "NC": 22, "GA": 22, "SC": 18, "AZ": 16, "AL": 14, "CA": 14,
                             "PA": 14, "MD": 10, "NJ": 10, "VA": 10, "MA": 8, "TN": 8}),
    "harborview": dict(name="Harborview Condo Reciprocal Exchange", short="Harborview", prefix="HV", naic="90303", dom="FL",
                 rating="Demotech A (Exceptional)", since=dt.date(2024, 2, 1),
                 service="Platform + Embedded Services", analytics="View only",
                 lobs=[("CR", 1.0)], states=[("FL", 1.0)],
                 init=450, nb_rate=.28, growth=.15, retention=.90, fee=55.0, staffing=1.06,
                 agencies={"FL": 40}),
}
FLOOD_STATES = {"FL", "TX", "NC", "GA", "SC", "AL", "NJ"}

STATES = {  # code: name, region, cat exposure, annual appointment fee, rate factor vs FL
    "FL": ("Florida", "Southeast", "Very High", 60, 1.00), "AL": ("Alabama", "Southeast", "High", 30, .75),
    "GA": ("Georgia", "Southeast", "Medium", 25, .55), "SC": ("South Carolina", "Southeast", "High", 25, .65),
    "NC": ("North Carolina", "Southeast", "High", 20, .55), "TN": ("Tennessee", "Southeast", "Medium", 30, .45),
    "TX": ("Texas", "South Central", "High", 50, .80), "AZ": ("Arizona", "Southwest", "Low", 15, .35),
    "CA": ("California", "West", "High", 45, .40), "MD": ("Maryland", "Mid-Atlantic", "Medium", 25, .35),
    "NJ": ("New Jersey", "Mid-Atlantic", "Medium", 30, .45), "PA": ("Pennsylvania", "Mid-Atlantic", "Low", 25, .30),
    "VA": ("Virginia", "Mid-Atlantic", "Medium", 20, .35), "MA": ("Massachusetts", "Northeast", "Medium", 35, .45),
}
REGULATOR = {"FL": "Florida Office of Insurance Regulation", "TX": "Texas Department of Insurance",
             "CA": "California Department of Insurance"}

CITIES = [  # id, city, county, state, lat, lon, coastal, weight within state
    ("FL-TPA", "Tampa", "Hillsborough", "FL", 27.9506, -82.4572, "Coastal", 10),
    ("FL-STP", "St. Petersburg", "Pinellas", "FL", 27.7676, -82.6403, "Coastal", 8),
    ("FL-CLW", "Clearwater", "Pinellas", "FL", 27.9659, -82.8001, "Coastal", 5),
    ("FL-SRQ", "Sarasota", "Sarasota", "FL", 27.3364, -82.5307, "Coastal", 5),
    ("FL-BRD", "Bradenton", "Manatee", "FL", 27.4989, -82.5748, "Coastal", 4),
    ("FL-FMY", "Fort Myers", "Lee", "FL", 26.6406, -81.8723, "Coastal", 5),
    ("FL-CPC", "Cape Coral", "Lee", "FL", 26.5629, -81.9495, "Coastal", 5),
    ("FL-APF", "Naples", "Collier", "FL", 26.1420, -81.7948, "Coastal", 4),
    ("FL-MIA", "Miami", "Miami-Dade", "FL", 25.7617, -80.1918, "Coastal", 7),
    ("FL-FLL", "Fort Lauderdale", "Broward", "FL", 26.1224, -80.1373, "Coastal", 6),
    ("FL-PBI", "West Palm Beach", "Palm Beach", "FL", 26.7153, -80.0534, "Coastal", 5),
    ("FL-PSL", "Port St. Lucie", "St. Lucie", "FL", 27.2730, -80.3582, "Coastal", 4),
    ("FL-ORL", "Orlando", "Orange", "FL", 28.5383, -81.3792, "Inland", 8),
    ("FL-LAL", "Lakeland", "Polk", "FL", 28.0395, -81.9498, "Inland", 4),
    ("FL-JAX", "Jacksonville", "Duval", "FL", 30.3322, -81.6557, "Coastal", 7),
    ("FL-DAB", "Daytona Beach", "Volusia", "FL", 29.2108, -81.0228, "Coastal", 3),
    ("FL-GNV", "Gainesville", "Alachua", "FL", 29.6516, -82.3248, "Inland", 3),
    ("FL-OCF", "Ocala", "Marion", "FL", 29.1872, -82.1401, "Inland", 3),
    ("FL-TLH", "Tallahassee", "Leon", "FL", 30.4383, -84.2807, "Inland", 3),
    ("FL-PNS", "Pensacola", "Escambia", "FL", 30.4213, -87.2169, "Coastal", 3),
    ("FL-PFN", "Panama City", "Bay", "FL", 30.1588, -85.6602, "Coastal", 2),
    ("FL-PRY", "Perry", "Taylor", "FL", 30.1174, -83.5818, "Coastal", 1),
    ("AL-MOB", "Mobile", "Mobile", "AL", 30.6954, -88.0399, "Coastal", 5),
    ("AL-BHM", "Birmingham", "Jefferson", "AL", 33.5186, -86.8104, "Inland", 5),
    ("AZ-PHX", "Phoenix", "Maricopa", "AZ", 33.4484, -112.0740, "Inland", 7),
    ("AZ-TUS", "Tucson", "Pima", "AZ", 32.2226, -110.9747, "Inland", 3),
    ("CA-SAC", "Sacramento", "Sacramento", "CA", 38.5816, -121.4944, "Inland", 5),
    ("CA-SAN", "San Diego", "San Diego", "CA", 32.7157, -117.1611, "Coastal", 5),
    ("GA-ATL", "Atlanta", "Fulton", "GA", 33.7490, -84.3880, "Inland", 6),
    ("GA-SAV", "Savannah", "Chatham", "GA", 32.0809, -81.0912, "Coastal", 3),
    ("GA-AGS", "Augusta", "Richmond", "GA", 33.4735, -82.0105, "Inland", 2),
    ("MA-WOR", "Worcester", "Worcester", "MA", 42.2626, -71.8023, "Inland", 5),
    ("MA-SPR", "Springfield", "Hampden", "MA", 42.1015, -72.5898, "Inland", 4),
    ("MD-BAL", "Baltimore", "Baltimore City", "MD", 39.2904, -76.6122, "Coastal", 5),
    ("NC-CLT", "Charlotte", "Mecklenburg", "NC", 35.2271, -80.8431, "Inland", 6),
    ("NC-AVL", "Asheville", "Buncombe", "NC", 35.5951, -82.5515, "Inland", 2),
    ("NC-ILM", "Wilmington", "New Hanover", "NC", 34.2104, -77.8868, "Coastal", 3),
    ("NJ-TMR", "Toms River", "Ocean", "NJ", 39.9537, -74.1979, "Coastal", 5),
    ("PA-PIT", "Pittsburgh", "Allegheny", "PA", 40.4406, -79.9959, "Inland", 5),
    ("SC-CHS", "Charleston", "Charleston", "SC", 32.7765, -79.9311, "Coastal", 5),
    ("SC-CAE", "Columbia", "Richland", "SC", 34.0007, -81.0348, "Inland", 4),
    ("TX-HOU", "Houston", "Harris", "TX", 29.7604, -95.3698, "Coastal", 6),
    ("TX-DAL", "Dallas", "Dallas", "TX", 32.7767, -96.7970, "Inland", 5),
    ("TX-FTW", "Fort Worth", "Tarrant", "TX", 32.7555, -97.3308, "Inland", 4),
    ("VA-RIC", "Richmond", "Richmond City", "VA", 37.5407, -77.4360, "Inland", 5),
    ("TN-BNA", "Nashville", "Davidson", "TN", 36.1627, -86.7816, "Inland", 5),
]
CITY = {c[0]: c for c in CITIES}
CITIES_BY_STATE = defaultdict(list)
for c in CITIES:
    CITIES_BY_STATE[c[3]].append((c[0], c[7]))

LOBS = {  # id: name, group, form, rate per 1000 coverage (FL), coverage A mean
    "HO3": ("Homeowners", "Personal Residential", "HO-3 Special Form", 9.0, 380000),
    "HO6": ("Condo Unit Owners", "Personal Residential", "HO-6 Unit Owners", 7.0, 120000),
    "DP3": ("Dwelling Fire (Landlord)", "Personal Residential", "DP-3 Special Form", 8.0, 250000),
    "FLOOD": ("Private Flood", "Flood", "Private Flood Policy", 2.5, 250000),
    "CR": ("Commercial Residential (Condo Association)", "Commercial Residential", "Commercial Residential Package",
           5.0, 22000000),
}

TPA_VENDORS = [
    ("VND-INHOUSE", "Platform Claims Services (in-house)", "In-house", "FL"),
    ("VND-GULF", "Gulf Coast Claims Partners", "Third-Party Administrator", "FL"),
    ("VND-SUNST", "Sunstate Adjusting Group", "Independent Adjusting Firm", "FL"),
    ("VND-ATLC", "Atlantic Field Adjusters", "Independent Adjusting Firm", "GA"),
    ("VND-LONE", "Lone Star Claims Administration", "Third-Party Administrator", "TX"),
    ("VND-NATCAT", "National CAT Response Team", "Independent Adjusting Firm", "TX"),
    ("VND-COMRES", "CommRes Claims Administrators", "Third-Party Administrator", "FL"),
]

CATS = [  # id, name, date, peril, {city: severity}
    ("CAT-2024-01", "Hurricane Debby", dt.date(2024, 8, 5), "Hurricane",
     {"FL-PRY": .10, "FL-GNV": .03, "FL-TPA": .02, "FL-TLH": .03, "GA-SAV": .05, "SC-CHS": .04}),
    ("CAT-2024-02", "Hurricane Helene", dt.date(2024, 9, 26), "Hurricane",
     {"FL-PRY": .35, "FL-TLH": .10, "FL-TPA": .12, "FL-STP": .18, "FL-CLW": .20, "FL-SRQ": .08, "FL-BRD": .08,
      "FL-FMY": .05, "FL-GNV": .06, "GA-AGS": .10, "GA-ATL": .02, "NC-AVL": .15, "NC-CLT": .03, "GA-SAV": .04}),
    ("CAT-2024-03", "Hurricane Milton", dt.date(2024, 10, 9), "Hurricane",
     {"FL-SRQ": .32, "FL-BRD": .28, "FL-STP": .22, "FL-TPA": .20, "FL-CLW": .15, "FL-FMY": .15, "FL-CPC": .14,
      "FL-APF": .05, "FL-LAL": .14, "FL-ORL": .10, "FL-PSL": .14, "FL-DAB": .10, "FL-PBI": .04}),
    ("CAT-2025-01", "North Texas Hailstorm", dt.date(2025, 4, 22), "Hail", {"TX-DAL": .18, "TX-FTW": .22}),
    ("CAT-2026-01", "Hurricane 2026-A (Panhandle)", dt.date(2026, 9, 10), "Hurricane",
     {"FL-PNS": .30, "FL-PFN": .35, "AL-MOB": .15, "FL-TLH": .06}),
]
FLOOD_PRONE = {"NC-AVL", "FL-PRY"}

FIRST = ["James", "Maria", "Robert", "Jennifer", "Matthew", "Linda", "David", "Patricia", "Carlos", "Elizabeth",
         "William", "Susan", "Jose", "Emily", "Richard", "Sarah", "Thomas", "Karen", "Daniel", "Nancy",
         "Anthony", "Lisa", "Mark", "Ashley", "Steven", "Kimberly", "Luis", "Amanda", "Kevin", "Melissa",
         "Brian", "Michelle", "Jason", "Laura", "Ryan", "Stephanie", "Eric", "Rebecca", "Juan", "Nicole",
         "Andrew", "Christina", "Joshua", "Angela", "Gregory", "Diana", "Frank", "Rachel", "Raymond", "Monica"]
LAST = ["Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez",
        "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
        "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson",
        "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores", "Green",
        "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts", "Diaz",
        "Morales", "Reyes", "Cruz", "Ortiz", "Patel", "Shah", "Chen", "Kim", "Brooks", "Bennett", "Coleman"]
AGENCY_WORDS = ["Insurance Agency", "Insurance Group", "Insurance Services", "& Associates Insurance",
                "Risk Advisors", "Insurance Partners", "Family Insurance", "Coastal Insurance"]


# ---------------------------------------------------------------------------
# CSV writer that refuses NULL/empty values
# ---------------------------------------------------------------------------
class Writer:
    def __init__(self):
        os.makedirs(OUT_CSV, exist_ok=True)
        self.files, self.writers, self.counts = {}, {}, defaultdict(int)
        for t, cols in SCHEMA.items():
            f = open(os.path.join(OUT_CSV, f"{t}.csv"), "w", newline="")
            w = csv.writer(f)
            w.writerow([c for c, _ in cols])
            self.files[t], self.writers[t] = f, w

    def row(self, table, values):
        if len(values) != len(SCHEMA[table]):
            raise ValueError(f"{table}: expected {len(SCHEMA[table])} cols, got {len(values)}: {values}")
        for v in values:
            if v is None or v == "":
                raise ValueError(f"NULL/empty value in {table}: {values}")
        self.writers[table].writerow(values)
        self.counts[table] += 1

    def close(self):
        for f in self.files.values():
            f.close()


W = Writer()

# ---------------------------------------------------------------------------
# Global reference tables
# ---------------------------------------------------------------------------
for code, (name, region, cat, fee, _) in STATES.items():
    W.row("states", [code, name, region, cat, REGULATOR.get(code, f"{name} Department of Insurance"), r2(fee)])
for cid, city, county, st, lat, lon, coastal, _ in CITIES:
    W.row("cities", [cid, city, county, st, f"{city}, {st}", lat, lon, coastal])
for lid, (name, grp, form, _, _) in LOBS.items():
    W.row("lines_of_business", [lid, name, grp, form])
for v in TPA_VENDORS:
    W.row("tpa_vendors", list(v))

# ---------------------------------------------------------------------------
# Daily accumulators (drive call volumes and SLAs)
# ---------------------------------------------------------------------------
DAY0 = BOOK_START
NDAYS = (END - DAY0).days + 2


def di(d):
    return (d - DAY0).days


inforce_diff = {c: [0] * (NDAYS + 400) for c in CARRIERS}
open_claims_diff = {c: [0] * (NDAYS + 400) for c in CARRIERS}
active_agents_diff = {c: [0] * (NDAYS + 400) for c in CARRIERS}
fnol_phone = {c: defaultdict(int) for c in CARRIERS}
cat_surge_days = {c: set() for c in CARRIERS}
sla = defaultdict(lambda: defaultdict(float))     # (carrier, month) -> counters


def mkey(c, d):
    return (c, month_start(d))


# ---------------------------------------------------------------------------
# Carriers, agencies, agents, appointments
# ---------------------------------------------------------------------------
def person():
    f, l = rng.choice(FIRST), rng.choice(LAST)
    return f, l


# global pool of agency "masters" and their producers - the same real-world agency/agent can be
# appointed with several platform carriers (different agent_id per carrier, same NPN)
agency_pool = defaultdict(list)     # state -> [master]
_used_names = set()
for st in STATES:
    n = 340 if st == "FL" else 40
    for i in range(n):
        city = wchoice(CITIES_BY_STATE[st])
        while True:
            nm = (f"{rng.choice(LAST)} {rng.choice(AGENCY_WORDS)}" if rng.random() < .6
                  else f"{CITY[city][1]} {rng.choice(AGENCY_WORDS)}")
            if (st, nm) not in _used_names:
                _used_names.add((st, nm))
                break
            if rng.random() < .3:
                nm = f"{rng.choice(LAST)} & {rng.choice(LAST)} {rng.choice(AGENCY_WORDS)}"
                if (st, nm) not in _used_names:
                    _used_names.add((st, nm))
                    break
        producers = []
        for _ in range(max(1, int(lognorm(3.6, .6)))):
            f, l = person()
            producers.append(dict(npn=str(rng.randint(10000000, 20999999)), first=f, last=l))
        agency_pool[st].append(dict(mid=f"{st}{i + 1:04d}", name=nm, city=city, state=st, producers=producers,
                                    type=wchoice([("Independent Agency", .78), ("Agency Network Member", .15),
                                                  ("Captive-to-Independent Hybrid", .07)])))

agents_by_carrier = defaultdict(list)          # carrier -> [agent dict]
agents_by_cs = defaultdict(list)               # (carrier, state) -> [(agent, appt_start, appt_end)]
appt_seq = 0
fee_seq = 0

for cid, c in CARRIERS.items():
    W.row("carriers", [cid, c["name"], c["short"], c["naic"], c["dom"], c["rating"], ds(c["since"]),
                       c["service"], c["analytics"], cid])
    for st, n_ag in c["agencies"].items():
        for m in rng.sample(agency_pool[st], min(n_ag, len(agency_pool[st]))):
            aid = f"{cid}-AGY-{m['mid']}"
            tier = wchoice([("Platinum", .08), ("Gold", .22), ("Silver", .35), ("Standard", .35)])
            W.row("agencies", [aid, m["name"], CITY[m["city"]][1], st, m["type"], tier, cid])
            tier_mult = {"Platinum": 3.0, "Gold": 1.8, "Silver": 1.0, "Standard": .6}[tier]
            for p in m["producers"]:
                if rng.random() > .8:     # not every producer of the agency is appointed with this carrier
                    continue
                agent_id = f"{cid}-{p['npn']}"
                pre = rng.random() < .66
                if pre:
                    appointed = rand_date(dt.date(2014, 1, 1), dt.date(2023, 12, 20))
                else:   # Brightwater recruits heavily in 2026 (expansion)
                    hi = dt.date(2026, 11, 15)
                    lo = dt.date(2025, 9, 1) if (cid == "brightwater" and rng.random() < .5) else START
                    appointed = rand_date(lo, hi)
                appointed = max(appointed, c["since"]) if cid == "harborview" else appointed
                zero = rng.random() < (.30 if pre else .45)
                weight = 0.0 if zero else lognorm(1.0, 1.1) * tier_mult
                terminated = NA_DATE
                status, reason = "Active", NA
                end = dt.date(2099, 1, 1)
                if rng.random() < (.22 if zero else .07):
                    t_lo = max(START, appointed + dt.timedelta(days=200))
                    if t_lo < END - dt.timedelta(days=10):
                        end = rand_date(t_lo, END - dt.timedelta(days=5))
                        terminated = ds(end)
                        status = "Terminated"
                        reason = ("No production - appointment not renewed" if zero else
                                  wchoice([("Agency request", .45), ("License lapsed", .25),
                                           ("Moved to another agency", .2), ("For cause", .1)]))
                agent = dict(id=agent_id, npn=p["npn"], first=p["first"], last=p["last"], agency=aid, state=st,
                             city=m["city"], weight=weight, appointed=appointed, end=end, status=status,
                             quoter=zero and rng.random() < .35, written12=0, last_written=None, cid=cid)
                agents_by_carrier[cid].append(agent)
                # appointments: home state + (Brightwater) sometimes a neighbouring state
                appt_states = [st]
                if cid == "brightwater" and rng.random() < .15:
                    others = [s for s, _ in c["states"] if s != st]
                    appt_states.append(rng.choice(others))
                for k, ast in enumerate(appt_states):
                    a_start = appointed if k == 0 else rand_date(appointed, min(END, appointed + dt.timedelta(days=400)))
                    if a_start > END:
                        continue
                    appt_seq += 1
                    apid = f"APT-{appt_seq:06d}"
                    slow = cid == "brightwater" and a_start >= dt.date(2025, 10, 1)
                    proc = max(1, int(round(lognorm(5.5 if slow else 2.2, .4))))
                    received = a_start - dt.timedelta(days=proc)
                    fee = STATES[ast][3]
                    W.row("appointments", [apid, agent_id, ast, ds(received), ds(a_start), proc, status, terminated,
                                           reason, r2(fee), cid])
                    if a_start >= START:
                        s = sla[mkey(cid, a_start)]
                        s["appt_n"] += 1
                        s["appt_ok"] += proc <= 5
                    # fees: initial appointment, annual renewal on anniversary, termination filing
                    fees = []
                    if a_start >= START:
                        fees.append((a_start, "Initial appointment", fee + 25))   # + background check
                    y = 1
                    while True:
                        ann = add_months(a_start, 12 * y)
                        if ann > END or ann >= end:
                            break
                        if ann >= START:
                            fees.append((ann, "Annual renewal", fee))
                        y += 1
                    if end <= END:
                        fees.append((end, "Termination filing", 5))
                    for fd, ft, amt in fees:
                        fee_seq += 1
                        W.row("appointment_fees", [f"FEE-{fee_seq:07d}", apid, ds(fd), ft, r2(amt), cid])
                    agents_by_cs[(cid, ast)].append((agent, a_start, end))
                    active_agents_diff[cid][max(0, di(a_start))] += 1
                    if end <= END:
                        active_agents_diff[cid][di(end)] -= 1

# weighted picker per (carrier, state)
pickers = {}
for key, lst in agents_by_cs.items():
    prod = [(a, s, e) for a, s, e in lst if a["weight"] > 0]
    cum, tot = [], 0.0
    for a, s, e in prod:
        tot += a["weight"]
        cum.append(tot)
    pickers[key] = (prod, cum, tot)


def pick_agent(cid, st, d):
    prod, cum, tot = pickers.get((cid, st), ([], [], 0))
    if not prod:
        prod = [x for x in agents_by_cs[(cid, st)]] or agents_by_cs[(cid, "FL")]
        return rng.choice(prod)[0]
    import bisect
    for _ in range(25):
        a, s, e = prod[min(len(prod) - 1, bisect.bisect_left(cum, rng.random() * tot))]
        if s <= d < e:
            return a
    return a


# ---------------------------------------------------------------------------
# Regulatory filings (drive rate changes)
# ---------------------------------------------------------------------------
rate_steps = defaultdict(list)     # (carrier, state, lob) -> [(effective_date, factor)]
filing_seq = 0
for cid, c in CARRIERS.items():
    for st, _ in c["states"]:
        for lob, _ in c["lobs"]:
            if lob == "FLOOD" and st not in FLOOD_STATES:
                continue
            factor = 1.0
            for yr in (2024, 2025, 2026):
                types = [("Rate", 1.0), ("Form", .3), ("Rule", .2)]
                for ftype, p in types:
                    if rng.random() > p:
                        continue
                    filing_seq += 1
                    sub = rand_date(dt.date(yr, 1, 15), dt.date(yr, 7, 31))
                    if st == "FL":
                        req = rng.gauss({2024: 4.0, 2025: -3.0, 2026: 1.5}[yr], 2.5)
                    else:
                        req = rng.gauss(8.0 if st in ("CA", "TX") else 5.5, 3.0)
                    req = r2(req) if ftype == "Rate" else 0.0
                    lag = int(lognorm(220 if st == "CA" else (75 if st == "FL" else 50), .35))
                    dec = sub + dt.timedelta(days=lag)
                    if dec > END:
                        status, dec_s, appr, eff_s, days = "Pending", NA_DATE, 0.0, NA_DATE, (END - sub).days
                    else:
                        status = wchoice([("Approved", .74), ("Approved with Modification", .17),
                                          ("Disapproved", .04), ("Withdrawn", .05)])
                        appr = {"Approved": req, "Approved with Modification": r2(req * rng.uniform(.4, .85))}.get(status, 0.0)
                        dec_s, days = ds(dec), lag
                        eff = dec + dt.timedelta(days=rng.choice([45, 60, 90]))
                        eff_s = ds(eff) if ftype == "Rate" and appr != 0 else NA_DATE
                        if ftype == "Rate" and appr != 0:
                            factor *= 1 + appr / 100
                            rate_steps[(cid, st, lob)].append((eff, factor))
                    W.row("regulatory_filings", [f"FIL-{filing_seq:05d}", cid, st, lob, ftype,
                                                 f"PCIS-{yr}-{filing_seq:05d}", ds(sub), dec_s, status, days,
                                                 r2(req), r2(appr), eff_s, cid])


def rate_factor(cid, st, lob, d):
    f = 1.0
    for eff, fac in rate_steps[(cid, st, lob)]:
        if eff <= d:
            f = fac
    return f


# ---------------------------------------------------------------------------
# Policy simulation
# ---------------------------------------------------------------------------
seq = defaultdict(int)


def nid(prefix, width=7):
    seq[prefix] += 1
    return f"{prefix}-{seq[prefix]:0{width}d}"


ATTR_CAUSES = {
    "HO3": [("Water Damage", .40), ("Wind (non-CAT)", .14), ("Hail", .06), ("Fire & Smoke", .06),
            ("Theft & Vandalism", .09), ("Liability", .06), ("Lightning", .05), ("Sinkhole", .02), ("Other", .12)],
    "DP3": [("Water Damage", .42), ("Wind (non-CAT)", .15), ("Hail", .05), ("Fire & Smoke", .08),
            ("Theft & Vandalism", .12), ("Liability", .06), ("Other", .12)],
    "HO6": [("Water Damage", .55), ("Theft & Vandalism", .10), ("Fire & Smoke", .05), ("Liability", .10),
            ("Other", .20)],
    "FLOOD": [("Flood", 1.0)],
    "CR": [("Water Damage", .45), ("Wind (non-CAT)", .20), ("Fire & Smoke", .05), ("Liability", .15), ("Other", .15)],
}
SEVERITY = {"Water Damage": 16000, "Wind (non-CAT)": 11000, "Hail": 13000, "Fire & Smoke": 70000,
            "Theft & Vandalism": 5000, "Liability": 22000, "Lightning": 6000, "Sinkhole": 60000, "Other": 8000,
            "Flood": 35000, "Hurricane Wind": 24000, "Storm Surge / Flood": 55000}
FREQ = {"HO3": .085, "HO6": .06, "DP3": .08, "FLOOD": .008, "CR": .55}


def emit_claim(cid, term, loss, cause, cat):
    lob, city, cov = term["lob"], term["city"], term["cov"]
    if cat:
        lag = int(min(120, lognorm(9, 1.0)))
    else:
        lag = int(min(90, lognorm(4, .9)))
    reported = loss + dt.timedelta(days=lag)
    if reported > END:
        return                      # IBNR - not reported yet
    st = CITY[city][3]
    claim_id = nid(f"CLM-{CARRIERS[cid]['prefix']}")
    mean = SEVERITY[cause]
    if lob == "HO6":
        mean *= .5
    if lob == "CR":
        mean *= 8 if cat else 9
    elif not cat:
        mean *= 1.8
    incurred = min(cov, lognorm(mean, .95))
    # FL litigation fell sharply after the 2022/2023 reforms
    lit_p = (.11 - .07 * progress(reported)) if st == "FL" else .03
    litigated = rng.random() < lit_p * (1.2 if cat else 1.0)
    no_pay = rng.random() < (.30 if cat else .24) and not litigated
    if litigated:
        incurred *= 1.5
    if no_pay:
        incurred = 0.0
    if lob == "CR":
        handling = wchoice([("Third-Party Administrator", .6), ("Independent Adjuster", .25), ("Staff Adjuster", .15)])
    elif cat:
        handling = wchoice([("Staff Adjuster", .25), ("Independent Adjuster", .40), ("Third-Party Administrator", .35)])
    else:
        handling = wchoice([("Staff Adjuster", .70), ("Independent Adjuster", .20), ("Third-Party Administrator", .10)])
    if handling == "Staff Adjuster":
        vendor = "VND-INHOUSE"
    elif handling == "Third-Party Administrator":
        vendor = "VND-COMRES" if lob == "CR" else ("VND-LONE" if st == "TX" else "VND-GULF")
    else:
        vendor = ("VND-NATCAT" if cat and rng.random() < .5 else
                  ("VND-ATLC" if st in ("GA", "SC", "NC", "VA", "MD") else "VND-SUNST"))
    fc_days = poisson(2.4) if cat else min(poisson(.3), 6)
    first_contact = reported + dt.timedelta(days=fc_days)
    p = progress(reported)
    inspection = "Desk Adjustment" if no_pay and rng.random() < .5 else wchoice(
        [("Virtual Inspection", .15 + .30 * p), ("Field Inspection", .70 - .25 * p), ("Desk Adjustment", .15)])
    base_close = 55 if cat else 25
    close_days = int(lognorm(base_close if not no_pay else 18, .6)) + (rng.randint(180, 520) if litigated else 0)
    closed = reported + dt.timedelta(days=close_days)
    adj_fee = 0 if handling == "Staff Adjuster" else 400 + incurred * rng.uniform(.04, .08)
    legal = rng.uniform(15000, 45000) if litigated else 0
    alae = adj_fee + legal
    recovery = 0.0
    if not no_pay and cause in ("Water Damage", "Fire & Smoke") and rng.random() < .08:
        recovery = incurred * rng.uniform(.2, .6)
    if closed <= END:
        status = "Closed - No Payment" if no_pay else "Closed - Paid"
        paid, reserve, closed_s = incurred, 0.0, ds(closed)
        if rng.random() < .02 and not no_pay:
            status, closed_s, close_days = "Re-opened", NA_DATE, 0
            reserve = incurred * .2
            incurred *= 1.2
    else:
        status, closed_s, close_days = "Open", NA_DATE, 0
        frac = min(.85, (END - reported).days / max(1, (closed - reported).days))
        paid = incurred * frac * rng.uniform(.5, 1.0)
        reserve = incurred - paid
        adj_fee, legal = adj_fee * frac, legal * frac
        alae = adj_fee + legal
        recovery = 0.0
    fnol = wchoice([("Phone", .52 if cat else .45), ("Agent Portal", .22), ("Policyholder Portal", .18),
                    ("Email", .08)])
    ev_id, ev_name = (cat[0], cat[1]) if cat else (NA, NA)
    W.row("claims", [claim_id, term["id"], vendor, ds(loss), ds(reported), lag, cause, yn(bool(cat)), ev_id,
                     ev_name, fnol, handling, ds(first_contact), fc_days, inspection, status, closed_s, close_days,
                     yn(litigated), yn(rng.random() < .03), r2(incurred), r2(paid), r2(reserve), r2(alae),
                     r2(recovery), cid])
    # accumulators
    if fnol == "Phone":
        fnol_phone[cid][di(reported)] += 1
    open_claims_diff[cid][di(reported)] += 1
    if status.startswith("Closed"):
        open_claims_diff[cid][di(closed)] -= 1
    s = sla[mkey(cid, reported)]
    s["clm_n"] += 1
    s["clm_ok"] += fc_days <= 2
    if cat:
        for k in range(21):
            cat_surge_days[cid].add(di(reported) + k)
    # payments
    pay_end = closed if closed <= END else END
    src = {"Third-Party Administrator": "TPA settlement", "Independent Adjuster": "Independent adjuster estimate",
           "Staff Adjuster": "Staff adjuster estimate"}[handling]
    if litigated:
        src = "Litigation settlement"
    if paid > 0:
        n = 1 if paid < 8000 else rng.choice([1, 2, 2, 3])
        parts = sorted(rng.random() for _ in range(n - 1))
        shares = [b - a for a, b in zip([0] + parts, parts + [1])]
        for k, sh in enumerate(shares):
            pd_ = rand_date(min(first_contact, pay_end), pay_end) if k < n - 1 else pay_end
            payee = "Attorney" if litigated and k == n - 1 else wchoice(
                [("Policyholder", .55), ("Contractor", .20), ("Mortgagee (joint payee)", .15), ("Public Adjuster", .10)])
            meth = "Wire" if lob == "CR" else ("ACH" if rng.random() < .45 + .3 * progress(pd_) else "Check")
            W.row("claim_payments", [nid("PAY"), claim_id, ds(pd_), "Indemnity", payee, meth, src, r2(paid * sh), cid])
    if adj_fee > 0:
        W.row("claim_payments", [nid("PAY"), claim_id, ds(pay_end), "Expense - Adjusting",
                                 "Adjusting firm / TPA", "ACH", src, r2(adj_fee), cid])
    if legal > 0:
        W.row("claim_payments", [nid("PAY"), claim_id, ds(pay_end), "Expense - Legal", "Defense counsel", "ACH",
                                 src, r2(legal), cid])
    if recovery > 0:
        W.row("claim_payments", [nid("PAY"), claim_id, ds(pay_end), "Recovery - Subrogation", "Responsible party",
                                 "Check", src, r2(recovery), cid])


def emit_term(cid, chain, term_no, eff, business_type):
    """Writes one policy term with premium, earned premium, billing, claims and service requests.
    Returns (end_date, renewed?)."""
    c = CARRIERS[cid]
    lob, city, st = chain["lob"], chain["city"], CITY[chain["city"]][3]
    exp = add_months(eff, 12)
    term_id = f"{chain['policy']}-{term_no:02d}"
    coastal = CITY[city][6] == "Coastal"
    years = term_no - 1
    cov = chain["cov"] * (1.05 ** years)
    roof = chain["roof"] + years
    risk = max(5, min(99, chain["risk"] + rng.randint(-3, 3)))
    rate = LOBS[lob][3] * STATES[st][4] * rate_factor(cid, st, lob, eff)
    prem = cov / 1000 * rate * (1.35 if coastal else .85) * (.7 + risk / 125) * \
        (1 + max(0, roof - 10) * .03) * (.85 if chain["wind_mit"] else 1.0)
    if lob == "FLOOD":
        prem *= 1.8 if coastal else .7
    prem = r2(max(350, prem * rng.uniform(.93, 1.07)))
    # payment plan
    plan = chain["plan"]
    # cancellation / renewal decision
    cancel, end_reason = None, None
    if rng.random() < .05:
        reason = wchoice([("Non-payment", .35), ("Insured request", .30), ("Property sold", .25),
                          ("Underwriting", .10)])
        if reason == "Non-payment" and plan == "Mortgagee Escrow":
            reason = "Insured request"
        cancel_day = rng.randint(20, 330)
        if reason == "Non-payment":
            if plan in ("2-Pay", "4-Pay"):
                k = rng.randint(1, 1 if plan == "2-Pay" else 3)
                due = add_months(eff, (6 if plan == "2-Pay" else 3) * k)
                cancel_day = (due - eff).days + 25
                chain["np_inst"] = k
            else:
                cancel_day = 30
                chain["np_inst"] = 0
        cancel = eff + dt.timedelta(days=cancel_day)
        end_reason = f"Cancelled - {reason.lower()}"
    end = cancel or exp
    renewed = False
    if cancel:
        status = "Cancelled"
    elif exp > END:
        status, end_reason = "In Force", "In force"
    else:
        r = c["retention"] - (.08 if roof >= 18 else 0)
        renewed = rng.random() < r
        if renewed:
            status, end_reason = "Expired - Renewed", "Renewed"
        else:
            status = "Expired - Not Renewed"
            end_reason = ("Not renewed - underwriting (roof age)" if roof >= 18 and rng.random() < .5 else
                          "Not renewed - insured moved to another carrier")
    risk_tier = "Preferred" if risk < 35 else ("Standard" if risk < 70 else "High Risk")
    W.row("policy_terms", [term_id, chain["policy"], term_no, business_type, chain["agent"]["id"], city, lob, ds(eff),
                           ds(exp), status, end_reason, ds(cancel) if cancel else NA_DATE, prem, r2(cov),
                           r2(chain["aop"]), chain["hur_ded"], chain["year_built"], roof, chain["construction"],
                           chain["coast_band"], chain["flood_zone"], yn(chain["wind_mit"]), risk, risk_tier, plan, cid])
    term = dict(id=term_id, lob=lob, city=city, cov=cov)
    # in-force tracking
    inforce_diff[cid][max(0, di(eff))] += 1
    if end <= END:
        inforce_diff[cid][di(end)] -= 1
    # agent production
    ag = chain["agent"]
    if END - dt.timedelta(days=365) < eff <= END:
        ag["written12"] += 1
    if eff <= END and (ag["last_written"] is None or eff > ag["last_written"]):
        ag["last_written"] = eff
    # written premium
    term_days = (exp - eff).days
    if eff >= START:
        W.row("premium_transactions", [nid("TRX", 8), term_id, ds(eff), business_type, prem, cid])
    if cancel and START <= cancel <= END:
        ret = -prem * (exp - cancel).days / term_days
        W.row("premium_transactions", [nid("TRX", 8), term_id, ds(cancel), "Cancellation", r2(ret), cid])
    # earned premium by month
    m = month_start(max(eff, START))
    while m <= END and m < end:
        m_next = add_months(m, 1)
        a, b = max(m, eff, START), min(m_next, end, END + dt.timedelta(days=1))
        if b > a:
            days = (b - a).days
            month_end = m_next - dt.timedelta(days=1)
            in_force = 1 if eff <= month_end < end and month_end <= END else 0
            W.row("premium_earned_monthly", [nid("ERN", 8), term_id, ds(m), r2(prem * days / term_days),
                                             round(days / 365, 4), in_force, cid])
        m = m_next
    # billing installments
    sched = {"Full Pay": [0], "2-Pay": [0, 6], "4-Pay": [0, 3, 6, 9], "Mortgagee Escrow": [0]}[plan]
    fee = 0 if len(sched) == 1 else 3
    np_k = chain.pop("np_inst", None) if cancel and end_reason == "Cancelled - non-payment" else None
    for k, off in enumerate(sched):
        due = add_months(eff, off)
        if due < START or due > END or (cancel and due >= cancel):
            continue
        amt = r2(prem / len(sched) + fee)
        meth = "Mortgagee Check" if plan == "Mortgagee Escrow" else wchoice(
            [("ACH", .35 + .15 * progress(due)), ("Credit Card", .30), ("Check (Lockbox)", .25 - .15 * progress(due)),
             ("eCheck", .10)])
        if np_k is not None and k == np_k:
            W.row("billing_installments", [nid("INS", 8), term_id, k + 1, len(sched), ds(due), amt, NA_DATE, 0.0,
                                           min(25, (END - due).days), "Unpaid - Cancelled for non-payment", meth,
                                           0, 0.0, cid])
            continue
        late_p = .20 if plan == "Mortgagee Escrow" else .12
        r = rng.random()
        if r < late_p:
            late, status_b = rng.randint(1, 28), "Paid late"
        elif r < late_p + .015:
            late, status_b = rng.randint(5, 15), "Returned (NSF) - repaid"
        else:
            late, status_b = 0, "Paid on time"
        paid_on = due + dt.timedelta(days=late) - (dt.timedelta(days=rng.randint(0, 12)) if late == 0 else dt.timedelta())
        if paid_on > END:
            W.row("billing_installments", [nid("INS", 8), term_id, k + 1, len(sched), ds(due), amt, NA_DATE, 0.0,
                                           (END - due).days, "Past due", meth, 0, 0.0, cid])
            continue
        backlog = 1 if any(0 <= (paid_on - ev[2]).days <= 30 and CITY[city][3] == "FL" for ev in CATS if ev[3] == "Hurricane") else 0
        post = ((1 if rng.random() < .93 else rng.choice([2, 3])) if "Check" in meth else (0 if rng.random() < .85 else 1)) + \
            (rng.choice([0, 0, 1, 2]) if backlog else 0)
        lf = 15.0 if late > 10 else 0.0
        W.row("billing_installments", [nid("INS", 8), term_id, k + 1, len(sched), ds(due), amt, ds(paid_on), amt,
                                       late, status_b, meth, post, lf, cid])
        s = sla[mkey(cid, paid_on)]
        s["pay_n"] += 1
        s["pay_ok"] += post <= 1
    # claims: attritional
    a, b = max(eff, START), min(end, END)
    if b > a:
        lam = FREQ[lob] * (b - a).days / 365 * math.sqrt(risk / 50) * (1 + max(0, roof - 12) * .03)
        for _ in range(poisson(lam)):
            causes = ATTR_CAUSES[lob]
            if st != "FL":
                causes = [(x, w) for x, w in causes if x != "Sinkhole"]
            emit_claim(cid, term, rand_date(a, b), wchoice(causes), None)
    # claims: catastrophes
    for ev in CATS:
        sev = ev[4].get(city)
        if not sev or not (eff <= ev[2] < end) or ev[2] > END:
            continue
        if lob == "FLOOD":
            p = sev * .8 if (coastal or city in FLOOD_PRONE) and ev[3] == "Hurricane" else 0
            cause = "Storm Surge / Flood"
        else:
            p = sev * {"HO3": 1.0, "DP3": 1.0, "HO6": .5, "CR": 2.2}[lob]
            cause = "Hail" if ev[3] == "Hail" else "Hurricane Wind"
        if rng.random() < min(.9, p):
            emit_claim(cid, term, ev[2] + dt.timedelta(days=rng.choice([0, 0, 1])), cause, ev)
    # service requests (policy-service back office)
    reqs = []
    if business_type == "New Business":
        reqs.append(("New Business Underwriting Review", "Underwriting", 5, eff - dt.timedelta(days=rng.randint(0, 3))))
        if rng.random() < .35:
            reqs.append(("Property Inspection", "Underwriting", 10, eff + dt.timedelta(days=rng.randint(5, 40))))
    elif rng.random() < .30:
        reqs.append(("Renewal Underwriting Review", "Underwriting", 10, eff - dt.timedelta(days=rng.randint(45, 60))))
    for rtype, p, tgt in (("Endorsement", .12, 3), ("Mortgagee Change", .07, 3), ("Proof of Insurance", .15, 1)):
        if rng.random() < p:
            rd = eff + dt.timedelta(days=rng.randint(10, max(11, (end - eff).days - 5)))
            reqs.append((rtype, "Policy Services", tgt, rd))
            if rtype == "Endorsement" and START <= rd <= END and rd < end:
                W.row("premium_transactions", [nid("TRX", 8), term_id, ds(rd), "Endorsement",
                                               r2(prem * rng.uniform(-.03, .06)), cid])
    if cancel:
        reqs.append(("Cancellation Processing", "Policy Services", 2, cancel - dt.timedelta(days=rng.randint(0, 5))))
    for rtype, team, tgt, rd in reqs:
        if rd < START or rd > END:
            continue
        load = 1.0
        if any(0 <= (rd - ev[2]).days <= 45 for ev in CATS if ev[3] == "Hurricane" and ev[2].year == 2024) and cid != "harborview":
            load = 2.0
        if cid == "brightwater" and rd >= dt.date(2026, 6, 1):
            load *= 1.35
        days = max(0, int(round(lognorm(max(.6, tgt * .55) * load, .55))))
        done = rd + dt.timedelta(days=days)
        if done > END:
            W.row("service_requests", [nid("SR", 8), term_id, rtype, team, wchoice(
                [("Agent Portal", .55), ("Email", .20), ("Phone", .15), ("Policyholder Portal", .10)]),
                ds(rd), NA_DATE, (END - rd).days, tgt, "Pending", "Open", cid])
            continue
        ok = days <= tgt
        W.row("service_requests", [nid("SR", 8), term_id, rtype, team, wchoice(
            [("Agent Portal", .55), ("Email", .20), ("Phone", .15), ("Policyholder Portal", .10)]),
            ds(rd), ds(done), days, tgt, yn(ok), "Completed", cid])
        s = sla[mkey(cid, done)]
        s["sr_n"] += 1
        s["sr_ok"] += ok
    return end, renewed


def new_chain(cid, eff, initial):
    c = CARRIERS[cid]
    lob = wchoice(c["lobs"])
    states = c["states"] if lob != "FLOOD" else [(s, w) for s, w in c["states"] if s in FLOOD_STATES]
    st = wchoice(states)
    agent = pick_agent(cid, st, eff if not initial else START)
    city = agent["city"] if (CITY[agent["city"]][3] == st and rng.random() < .6) else wchoice(CITIES_BY_STATE[st])
    coastal = CITY[city][6] == "Coastal"
    cov = lognorm(LOBS[lob][4] * (1.15 if coastal else 1.0) * (1.0 if st == "FL" else .9), .35)
    year_built = int(min(2025, max(1950, rng.gauss(1996, 16))))
    roof = min(2026 - year_built, max(0, int(rng.gauss(9, 5))))
    if lob == "CR":
        year_built = int(min(2024, max(1965, rng.gauss(1990, 14))))
        roof = max(0, int(rng.gauss(12, 6)))
    plan = wchoice([("Full Pay", .38), ("2-Pay", .12), ("4-Pay", .15), ("Mortgagee Escrow", .35)]) if lob != "CR" \
        else wchoice([("Full Pay", .45), ("4-Pay", .55)])
    policy = f"{c['prefix']}-{lob}-{nid('POL-' + cid, 7)[-7:]}"
    chain = dict(policy=policy, lob=lob, city=city, agent=agent, cov=cov, roof=roof, year_built=year_built,
                 risk=int(min(99, max(5, rng.gauss(58 if coastal else 45, 18)))),
                 wind_mit=rng.random() < (.55 if st == "FL" else .15),
                 construction=wchoice([("Masonry", .55 if st == "FL" else .2), ("Frame", .35 if st == "FL" else .7),
                                       ("Superior / Fire Resistive", .10)]) if lob != "CR" else "Superior / Fire Resistive",
                 coast_band=(wchoice([("< 1 mile", .3), ("1-5 miles", .45), ("5-10 miles", .25)]) if coastal
                             else wchoice([("10-25 miles", .5), ("> 25 miles", .5)])),
                 flood_zone=(wchoice([("AE", .35), ("VE", .08), ("X", .57)]) if coastal else
                             wchoice([("X", .85), ("AE", .15)])) if lob == "FLOOD" else NA,
                 aop=rng.choice([1000, 2500, 2500, 5000]) if lob != "CR" else rng.choice([10000, 25000, 50000]),
                 hur_ded=(rng.choice([2.0, 2.0, 5.0, 10.0]) if st in ("FL", "AL", "SC", "NC", "TX", "GA") else 0.0)
                 if lob != "FLOOD" else 0.0, plan=plan)
    return chain


def run_chain(cid, chain, eff, term_no, first_type, initial):
    btype = first_type
    while eff <= END:
        end, renewed = emit_term(cid, chain, term_no, eff, btype)
        if not renewed:
            break
        eff, term_no, btype = end, term_no + 1, "Renewal"


QUOTE_DECLINES = [("Not Taken - price", .42), ("Declined - roof age", .14), ("Declined - coastal wind exposure", .10),
                  ("Declined - prior losses", .08), ("Referred - inspection not completed", .08), ("Expired", .18)]


def emit_quote(cid, d, agent, city, lob, cov, prem, risk, bound_policy):
    p = progress(d)
    channel = wchoice([("Agent Portal (Harmony)", .55), ("Comparative Rater", .35 + .1 * p), ("Partner API", .10)])
    mins = r2(max(1.5, lognorm(12 - 6 * p, .5)))
    if bound_policy:
        status, reason = "Bound", NA
    else:
        reason = wchoice(QUOTE_DECLINES)
        status = reason.split(" - ")[0] if " - " in reason else reason
    W.row("quotes", [nid("Q-" + CARRIERS[cid]["prefix"], 8), ds(d), agent["id"], city, lob, channel, r2(cov),
                     r2(prem * rng.uniform(.9, 1.1)), risk, status, reason, mins, bound_policy or NA, cid])


for cid, c in CARRIERS.items():
    # initial in-force book, written during 2023 (first term numbers vary: long-tenured policies)
    for _ in range(c["init"]):
        eff = rand_date(max(BOOK_START, c["since"] - dt.timedelta(days=400)) if cid == "harborview" else BOOK_START,
                        dt.date(2023, 12, 31))
        chain = new_chain(cid, eff, True)
        tn = 1 if rng.random() < .3 else rng.randint(2, 8)
        run_chain(cid, chain, eff, tn, "New Business" if tn == 1 else "Renewal", True)
    # new business
    m = START
    while m <= END:
        yrs = (m - BOOK_START).days / 365
        season = 1 + .18 * math.sin((m.month - 2) / 12 * 2 * math.pi)
        n = poisson(c["init"] * c["nb_rate"] / 12 * (1 + c["growth"]) ** yrs * season)
        m_next = add_months(m, 1)
        for _ in range(n):
            eff = rand_date(m, min(END, m_next - dt.timedelta(days=1)))
            chain = new_chain(cid, eff, False)
            qd = eff - dt.timedelta(days=rng.randint(0, 21))
            # quote that became this policy + quotes that did not bind
            prem_est = chain["cov"] / 1000 * LOBS[chain["lob"]][3] * STATES[CITY[chain["city"]][3]][4]
            if qd >= START:
                emit_quote(cid, qd, chain["agent"], chain["city"], chain["lob"], chain["cov"], prem_est, chain["risk"],
                           chain["policy"])
            for _ in range(poisson(1.5 if chain["lob"] != "CR" else .8)):
                d = rand_date(max(START, eff - dt.timedelta(days=60)), min(END, eff + dt.timedelta(days=60)))
                ag = chain["agent"] if rng.random() < .6 else pick_agent(cid, CITY[chain["city"]][3], d)
                emit_quote(cid, d, ag, chain["city"], chain["lob"], chain["cov"] * rng.uniform(.7, 1.3),
                           prem_est * rng.uniform(.8, 1.4), min(99, chain["risk"] + rng.randint(-5, 25)), None)
            run_chain(cid, chain, eff, 1, "New Business", False)
        m = m_next
    # non-producing agents who quote but never bind
    for ag in agents_by_carrier[cid]:
        if not ag["quoter"]:
            continue
        a, b = max(START, ag["appointed"]), min(END, ag["end"])
        for _ in range(poisson(.35 * max(0, (b - a).days) / 30)):
            st = ag["state"]
            lob = wchoice([(l, w) for l, w in c["lobs"] if l != "FLOOD" or st in FLOOD_STATES])
            city = wchoice(CITIES_BY_STATE[st])
            cov = lognorm(LOBS[lob][4], .35)
            emit_quote(cid, rand_date(a, b), ag, city, lob, cov, cov / 1000 * LOBS[lob][3] * STATES[st][4],
                       int(min(99, max(5, rng.gauss(70, 15)))), None)

# agents (written after production is known)
for cid, lst in agents_by_carrier.items():
    for ag in lst:
        n = ag["written12"]
        seg = ("Non-producing" if n == 0 else "Low producer" if n <= 5 else "Active producer" if n <= 40
               else "Top producer")
        lic_exp = add_months(dt.date(2027, 1, 31), rng.randint(-14, 22))
        W.row("agents", [ag["id"], ag["npn"], ag["first"], ag["last"], f"{ag['first']} {ag['last']}", ag["agency"],
                         cid, ag["state"], rng.choice(["2-20 General Lines (P&C)", "2-20 General Lines (P&C)",
                                                       "Personal Lines (4-40)"]) if ag["state"] == "FL"
                         else "Property & Casualty Producer", ds(lic_exp), ds(ag["appointed"]), ag["status"], seg,
                         ds(ag["last_written"]) if ag["last_written"] else NA_DATE, cid])

# ---------------------------------------------------------------------------
# Call center (embedded service) - volume from in-force book, agents, open claims and FNOL
# ---------------------------------------------------------------------------
QUEUES = {
    "Policyholder Service": (7, ["Coverage question", "Policy change", "ID card / declarations", "Cancellation request",
                                 "Renewal question"]),
    "Billing & Payments": (5, ["Payment question", "Make a payment", "Escrow / mortgagee", "Refund status"]),
    "Claims - First Notice of Loss": (14, ["Report a new claim"]),
    "Claims - Status": (6, ["Claim status", "Adjuster contact", "Claim payment status", "Supplement / re-inspection"]),
    "Agent Service": (8, ["Quote / underwriting question", "Binding authority", "Commission question",
                          "Appointment / licensing", "Portal support"]),
}
HOUR_W = [(h, w) for h, w in zip(range(8, 20), [6, 10, 11, 10, 8, 8, 9, 9, 8, 6, 4, 3])]
WKDAY = [1.0, 1.0, .97, .95, .9, .28, .12]


def staffing_factor(cid, d):
    f = CARRIERS[cid]["staffing"]
    if cid == "brightwater" and d >= dt.date(2026, 5, 1):       # growth outpaces hiring
        f *= 1 - .24 * min(1.0, (d - dt.date(2026, 5, 1)).days / 200)
    return f


for cid in CARRIERS:
    inforce = agents = open_c = 0
    run = [0] * NDAYS
    for i in range(NDAYS):
        inforce += inforce_diff[cid][i]
        agents += active_agents_diff[cid][i]
        open_c += open_claims_diff[cid][i]
        run[i] = (inforce, agents, open_c)
    hist = []
    for i in range(di(START), di(END) + 1):
        d = DAY0 + dt.timedelta(days=i)
        inforce, agents, open_c = run[i]
        wk = WKDAY[d.weekday()]
        exp_q = {
            "Policyholder Service": inforce * .0026,
            "Billing & Payments": inforce * .0016 * (1.3 if d.day <= 5 else 1.0),
            "Claims - Status": open_c * .045,
            "Agent Service": agents * .022,
        }
        e_norm = sum(exp_q.values()) + fnol_phone[cid].get(i, 0) / max(wk, .12)
        base = sum(hist[-60:]) / len(hist[-60:]) if hist else e_norm
        recent = hist[-7:-2] if len(hist) >= 7 else [base]
        overflow = .75 * max(0.0, sum(recent) / len(recent) - base)
        cap = max(base / .68 * staffing_factor(cid, d) + overflow, 14.0) * wk
        hist.append(e_norm)
        vols = {q: poisson(v * wk) for q, v in exp_q.items()}
        vols["Claims - First Notice of Loss"] = fnol_phone[cid].get(i, 0)
        total = sum(vols.values())
        if total == 0:
            continue
        u = total / max(cap, .5)
        asa = min(900.0, 8 + 16 * (u / .85) ** 6)
        p_overflow = overflow * wk / cap if cap > 0 else 0
        surge = i in cat_surge_days[cid]
        s = sla[mkey(cid, d)]
        for q, n in vols.items():
            mean_h, reasons = QUEUES[q]
            for _ in range(n):
                wait = rng.expovariate(1 / asa)
                patience = rng.expovariate(1 / 520)
                abandoned = wait > patience
                if abandoned:
                    wait = patience
                caller = ("Agent" if q == "Agent Service" else
                          wchoice([("Policyholder", .82), ("Agent", .10), ("Mortgagee", .08)]) if q == "Billing & Payments"
                          else wchoice([("Policyholder", .80), ("Agent", .08), ("Contractor / Public Adjuster", .12)])
                          if q.startswith("Claims") else wchoice([("Policyholder", .88), ("Agent", .12)]))
                channel = wchoice([("Phone", .80), ("Chat", .15), ("Scheduled Callback", .05)])
                within = (not abandoned) and wait <= 30
                if abandoned:
                    handled, handle, fcr, survey, csat = "Abandoned before answer", 0, NA, False, 0
                else:
                    handled = "Overflow Partner" if rng.random() < p_overflow else "Platform Service Center"
                    handle = int(lognorm(mean_h * 60, .45))
                    fcr_ok = rng.random() < (.78 - (.12 if u > 1 else 0) - (.08 if handled == "Overflow Partner" else 0))
                    fcr = yn(fcr_ok)
                    survey = rng.random() < .18
                    csat = int(max(1, min(5, round(4.6 - wait / 120 - (0 if fcr_ok else .8) + rng.gauss(0, .6))))) \
                        if survey else 0
                minute = wchoice(HOUR_W) * 60 + rng.randint(0, 59)
                W.row("calls", [nid("CALL-" + CARRIERS[cid]["prefix"], 8), cid, ts(d, minute), ds(d), q, caller,
                                channel, rng.choice(reasons), handled, int(wait), handle, yn(abandoned), yn(within),
                                fcr, yn(survey), csat, yn(surge), cid])
                s["call_n"] += 1
                s["call_sl"] += within
                s["call_ab"] += abandoned
                if not abandoned:
                    s["call_ans"] += 1
                    s["call_wait"] += wait

# ---------------------------------------------------------------------------
# Contractual SLAs (monthly), with penalties
# ---------------------------------------------------------------------------
SLAS = [  # code, name, category, unit, direction, target(gulfstream/brightwater), target harborview, penalty pct, (num, den) or special
    ("CC-SL", "Calls answered within 30 seconds", "Call Center", "%", "Higher is better", 80, 80, 3.0),
    ("CC-ABN", "Call abandonment rate", "Call Center", "%", "Lower is better", 5, 5, 2.0),
    ("CC-ASA", "Average speed of answer", "Call Center", "seconds", "Lower is better", 45, 45, 1.0),
    ("CL-FC", "Claims first contact within 2 days", "Claims", "%", "Higher is better", 95, 96, 4.0),
    ("PS-TAT", "Policy service requests completed within SLA", "Policy Services", "%", "Higher is better", 90, 90, 2.0),
    ("BO-POST", "Payments posted within 1 business day", "Billing Operations", "%", "Higher is better", 95, 95, 1.0),
    ("AG-APPT", "Agent appointments processed within 5 days", "Agency Services", "%", "Higher is better", 95, 95, 1.0),
]
for cid, c in CARRIERS.items():
    inforce = 0
    m = START
    i_last = 0
    while m <= END:
        m_next = add_months(m, 1)
        month_end_i = di(min(END, m_next - dt.timedelta(days=1)))
        for i in range(i_last, month_end_i + 1):
            inforce += inforce_diff[cid][i]
        i_last = month_end_i + 1
        fee = r2(inforce * c["fee"])
        s = sla[(cid, m)]
        vals = {
            "CC-SL": (100 * s["call_sl"] / s["call_n"], s["call_n"]) if s["call_n"] else None,
            "CC-ABN": (100 * s["call_ab"] / s["call_n"], s["call_n"]) if s["call_n"] else None,
            "CC-ASA": (s["call_wait"] / s["call_ans"], s["call_ans"]) if s["call_ans"] else None,
            "CL-FC": (100 * s["clm_ok"] / s["clm_n"], s["clm_n"]) if s["clm_n"] else None,
            "PS-TAT": (100 * s["sr_ok"] / s["sr_n"], s["sr_n"]) if s["sr_n"] else None,
            "BO-POST": (100 * s["pay_ok"] / s["pay_n"], s["pay_n"]) if s["pay_n"] else None,
            "AG-APPT": (100 * s["appt_ok"] / s["appt_n"], s["appt_n"]) if s["appt_n"] else None,
        }
        for code, name, cat, unit, direction, tgt, tgt_core, pen in SLAS:
            v = vals[code]
            if v is None:
                continue
            actual, vol = v
            target = tgt_core if cid == "harborview" else tgt
            higher = direction.startswith("Higher")
            met = actual >= target if higher else actual <= target
            margin = (actual - target) / target if higher else (target - actual) / target
            at_risk = met and margin < .03
            W.row("sla_monthly", [f"SLA-{cid}-{m:%Y%m}-{code}", cid, ds(m), code, name, cat, unit, direction,
                                  r2(target), r2(actual), int(vol), yn(met), yn(at_risk), fee, pen,
                                  r2(0 if met else fee * pen / 100), cid])
        m = m_next

W.close()


# ---------------------------------------------------------------------------
# DDL
# ---------------------------------------------------------------------------
def write_ddl():
    os.makedirs(OUT_DDL, exist_ok=True)
    with open(os.path.join(OUT_DDL, "postgresql.sql"), "w") as f:
        f.write("-- P&C insurance demo schema (GoodData Cloud). WDF column: wdf__client_id\n"
                "-- Works for PostgreSQL and DuckDB / MotherDuck.\n")
        f.write("CREATE SCHEMA IF NOT EXISTS pc_insurance;\nSET search_path TO pc_insurance;\n\n")
        for t, cols in SCHEMA.items():
            body = ",\n".join(f"  {c} {typ} NOT NULL" for c, typ in cols)
            body += f",\n  PRIMARY KEY ({', '.join(PRIMARY_KEYS[t])})"
            f.write(f"DROP TABLE IF EXISTS {t};\nCREATE TABLE {t} (\n{body}\n);\n\n")
        f.write("-- load (psql, run from demo_data/):\n")
        for t in SCHEMA:
            f.write(f"\\copy {t} FROM 'csv/{t}.csv' WITH (FORMAT csv, HEADER true)\n")
    with open(os.path.join(OUT_DDL, "snowflake.sql"), "w") as f:
        f.write("-- P&C insurance demo schema (GoodData Cloud). WDF column: WDF__CLIENT_ID\n")
        f.write("CREATE SCHEMA IF NOT EXISTS PC_INSURANCE;\nUSE SCHEMA PC_INSURANCE;\n"
                "CREATE OR REPLACE FILE FORMAT INS_CSV TYPE = CSV SKIP_HEADER = 1 "
                "FIELD_OPTIONALLY_ENCLOSED_BY = '\"';\n"
                "CREATE OR REPLACE STAGE INS_STAGE FILE_FORMAT = INS_CSV;\n\n")
        for t, cols in SCHEMA.items():
            body = ",\n".join(f"  {c.upper()} {typ} NOT NULL" for c, typ in cols)
            f.write(f"CREATE OR REPLACE TABLE {t.upper()} (\n{body}\n);\n\n")
        f.write("-- PUT file://<path>/demo_data/csv/*.csv @INS_STAGE;  then:\n")
        for t in SCHEMA:
            f.write(f"COPY INTO {t.upper()} FROM @INS_STAGE/{t}.csv.gz;\n")


write_ddl()
print("Row counts:")
for t in SCHEMA:
    print(f"  {t:<24}{W.counts[t]:>10,}")
