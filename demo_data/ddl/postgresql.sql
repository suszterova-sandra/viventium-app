-- P&C insurance demo schema (GoodData Cloud). WDF column: wdf__client_id
-- Works for PostgreSQL and DuckDB / MotherDuck.
CREATE SCHEMA IF NOT EXISTS pc_insurance;
SET search_path TO pc_insurance;

DROP TABLE IF EXISTS states;
CREATE TABLE states (
  state_code VARCHAR(2) NOT NULL,
  state_name VARCHAR(128) NOT NULL,
  region VARCHAR(128) NOT NULL,
  cat_exposure VARCHAR(128) NOT NULL,
  regulator_name VARCHAR(128) NOT NULL,
  appointment_fee_annual NUMERIC(14,2) NOT NULL,
  PRIMARY KEY (state_code)
);

DROP TABLE IF EXISTS cities;
CREATE TABLE cities (
  city_id VARCHAR(64) NOT NULL,
  city_name VARCHAR(128) NOT NULL,
  county VARCHAR(128) NOT NULL,
  state_code VARCHAR(2) NOT NULL,
  city_label VARCHAR(128) NOT NULL,
  latitude NUMERIC(9,6) NOT NULL,
  longitude NUMERIC(9,6) NOT NULL,
  coastal_zone VARCHAR(128) NOT NULL,
  PRIMARY KEY (city_id)
);

DROP TABLE IF EXISTS lines_of_business;
CREATE TABLE lines_of_business (
  lob_id VARCHAR(64) NOT NULL,
  lob_name VARCHAR(128) NOT NULL,
  lob_group VARCHAR(128) NOT NULL,
  policy_form VARCHAR(128) NOT NULL,
  PRIMARY KEY (lob_id)
);

DROP TABLE IF EXISTS tpa_vendors;
CREATE TABLE tpa_vendors (
  vendor_id VARCHAR(64) NOT NULL,
  vendor_name VARCHAR(128) NOT NULL,
  vendor_type VARCHAR(128) NOT NULL,
  headquarters_state VARCHAR(2) NOT NULL,
  PRIMARY KEY (vendor_id)
);

DROP TABLE IF EXISTS carriers;
CREATE TABLE carriers (
  carrier_id VARCHAR(64) NOT NULL,
  carrier_name VARCHAR(128) NOT NULL,
  carrier_short_name VARCHAR(128) NOT NULL,
  naic_code VARCHAR(64) NOT NULL,
  domicile_state VARCHAR(2) NOT NULL,
  financial_rating VARCHAR(128) NOT NULL,
  platform_partner_since DATE NOT NULL,
  service_package VARCHAR(128) NOT NULL,
  analytics_package VARCHAR(128) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (carrier_id)
);

DROP TABLE IF EXISTS agencies;
CREATE TABLE agencies (
  agency_id VARCHAR(64) NOT NULL,
  agency_name VARCHAR(128) NOT NULL,
  agency_city VARCHAR(128) NOT NULL,
  agency_state VARCHAR(2) NOT NULL,
  agency_type VARCHAR(128) NOT NULL,
  agency_tier VARCHAR(128) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (agency_id)
);

DROP TABLE IF EXISTS agents;
CREATE TABLE agents (
  agent_id VARCHAR(64) NOT NULL,
  npn VARCHAR(64) NOT NULL,
  first_name VARCHAR(128) NOT NULL,
  last_name VARCHAR(128) NOT NULL,
  full_name VARCHAR(128) NOT NULL,
  agency_id VARCHAR(64) NOT NULL,
  carrier_id VARCHAR(64) NOT NULL,
  resident_state VARCHAR(2) NOT NULL,
  license_type VARCHAR(128) NOT NULL,
  license_expiration_date DATE NOT NULL,
  first_appointed_date DATE NOT NULL,
  agent_status VARCHAR(128) NOT NULL,
  producer_segment VARCHAR(128) NOT NULL,
  last_policy_written_date DATE NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (agent_id)
);

DROP TABLE IF EXISTS appointments;
CREATE TABLE appointments (
  appointment_id VARCHAR(64) NOT NULL,
  agent_id VARCHAR(64) NOT NULL,
  state_code VARCHAR(2) NOT NULL,
  request_received_date DATE NOT NULL,
  appointed_date DATE NOT NULL,
  processing_days INTEGER NOT NULL,
  appointment_status VARCHAR(128) NOT NULL,
  termination_date DATE NOT NULL,
  termination_reason VARCHAR(128) NOT NULL,
  annual_fee NUMERIC(14,2) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (appointment_id)
);

DROP TABLE IF EXISTS appointment_fees;
CREATE TABLE appointment_fees (
  fee_id VARCHAR(64) NOT NULL,
  appointment_id VARCHAR(64) NOT NULL,
  fee_date DATE NOT NULL,
  fee_type VARCHAR(128) NOT NULL,
  fee_amount NUMERIC(14,2) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (fee_id)
);

DROP TABLE IF EXISTS regulatory_filings;
CREATE TABLE regulatory_filings (
  filing_id VARCHAR(64) NOT NULL,
  carrier_id VARCHAR(64) NOT NULL,
  state_code VARCHAR(2) NOT NULL,
  lob_id VARCHAR(64) NOT NULL,
  filing_type VARCHAR(128) NOT NULL,
  serff_tracking_number VARCHAR(64) NOT NULL,
  submitted_date DATE NOT NULL,
  decision_date DATE NOT NULL,
  filing_status VARCHAR(128) NOT NULL,
  days_to_decision INTEGER NOT NULL,
  requested_rate_change_pct NUMERIC(8,2) NOT NULL,
  approved_rate_change_pct NUMERIC(8,2) NOT NULL,
  rate_effective_date DATE NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (filing_id)
);

DROP TABLE IF EXISTS quotes;
CREATE TABLE quotes (
  quote_id VARCHAR(64) NOT NULL,
  quote_date DATE NOT NULL,
  agent_id VARCHAR(64) NOT NULL,
  city_id VARCHAR(64) NOT NULL,
  lob_id VARCHAR(64) NOT NULL,
  quote_channel VARCHAR(128) NOT NULL,
  coverage_a NUMERIC(14,2) NOT NULL,
  quoted_premium NUMERIC(14,2) NOT NULL,
  risk_score INTEGER NOT NULL,
  quote_status VARCHAR(128) NOT NULL,
  decline_reason VARCHAR(128) NOT NULL,
  minutes_to_quote NUMERIC(8,2) NOT NULL,
  bound_policy_number VARCHAR(64) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (quote_id)
);

DROP TABLE IF EXISTS policy_terms;
CREATE TABLE policy_terms (
  policy_term_id VARCHAR(64) NOT NULL,
  policy_number VARCHAR(64) NOT NULL,
  term_number INTEGER NOT NULL,
  business_type VARCHAR(128) NOT NULL,
  agent_id VARCHAR(64) NOT NULL,
  city_id VARCHAR(64) NOT NULL,
  lob_id VARCHAR(64) NOT NULL,
  effective_date DATE NOT NULL,
  expiration_date DATE NOT NULL,
  term_status VARCHAR(128) NOT NULL,
  term_end_reason VARCHAR(128) NOT NULL,
  cancellation_date DATE NOT NULL,
  annual_premium NUMERIC(14,2) NOT NULL,
  coverage_a NUMERIC(14,2) NOT NULL,
  aop_deductible NUMERIC(14,2) NOT NULL,
  hurricane_deductible_pct NUMERIC(8,2) NOT NULL,
  year_built INTEGER NOT NULL,
  roof_age_years INTEGER NOT NULL,
  construction_type VARCHAR(128) NOT NULL,
  distance_to_coast VARCHAR(128) NOT NULL,
  flood_zone VARCHAR(128) NOT NULL,
  wind_mitigation_credit VARCHAR(3) NOT NULL,
  risk_score INTEGER NOT NULL,
  risk_tier VARCHAR(128) NOT NULL,
  payment_plan VARCHAR(128) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (policy_term_id)
);

DROP TABLE IF EXISTS premium_transactions;
CREATE TABLE premium_transactions (
  transaction_id VARCHAR(64) NOT NULL,
  policy_term_id VARCHAR(64) NOT NULL,
  transaction_date DATE NOT NULL,
  transaction_type VARCHAR(128) NOT NULL,
  written_premium NUMERIC(14,2) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (transaction_id)
);

DROP TABLE IF EXISTS premium_earned_monthly;
CREATE TABLE premium_earned_monthly (
  earned_id VARCHAR(64) NOT NULL,
  policy_term_id VARCHAR(64) NOT NULL,
  month_date DATE NOT NULL,
  earned_premium NUMERIC(14,2) NOT NULL,
  earned_exposure NUMERIC(10,4) NOT NULL,
  in_force_month_end INTEGER NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (earned_id)
);

DROP TABLE IF EXISTS claims;
CREATE TABLE claims (
  claim_id VARCHAR(64) NOT NULL,
  policy_term_id VARCHAR(64) NOT NULL,
  vendor_id VARCHAR(64) NOT NULL,
  loss_date DATE NOT NULL,
  reported_date DATE NOT NULL,
  report_lag_days INTEGER NOT NULL,
  cause_of_loss VARCHAR(128) NOT NULL,
  is_catastrophe VARCHAR(3) NOT NULL,
  cat_event_id VARCHAR(64) NOT NULL,
  cat_event_name VARCHAR(128) NOT NULL,
  fnol_channel VARCHAR(128) NOT NULL,
  handling_type VARCHAR(128) NOT NULL,
  first_contact_date DATE NOT NULL,
  first_contact_days INTEGER NOT NULL,
  inspection_method VARCHAR(128) NOT NULL,
  claim_status VARCHAR(128) NOT NULL,
  closed_date DATE NOT NULL,
  days_to_close INTEGER NOT NULL,
  litigated VARCHAR(3) NOT NULL,
  siu_referral VARCHAR(3) NOT NULL,
  incurred_loss NUMERIC(14,2) NOT NULL,
  paid_loss NUMERIC(14,2) NOT NULL,
  case_reserve NUMERIC(14,2) NOT NULL,
  paid_alae NUMERIC(14,2) NOT NULL,
  recovery_amount NUMERIC(14,2) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (claim_id)
);

DROP TABLE IF EXISTS claim_payments;
CREATE TABLE claim_payments (
  payment_id VARCHAR(64) NOT NULL,
  claim_id VARCHAR(64) NOT NULL,
  payment_date DATE NOT NULL,
  payment_type VARCHAR(128) NOT NULL,
  payee_type VARCHAR(128) NOT NULL,
  payment_method VARCHAR(128) NOT NULL,
  settlement_source VARCHAR(128) NOT NULL,
  amount NUMERIC(14,2) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (payment_id)
);

DROP TABLE IF EXISTS billing_installments;
CREATE TABLE billing_installments (
  installment_id VARCHAR(64) NOT NULL,
  policy_term_id VARCHAR(64) NOT NULL,
  installment_number INTEGER NOT NULL,
  installments_in_plan INTEGER NOT NULL,
  due_date DATE NOT NULL,
  amount_due NUMERIC(14,2) NOT NULL,
  payment_date DATE NOT NULL,
  amount_paid NUMERIC(14,2) NOT NULL,
  days_late INTEGER NOT NULL,
  payment_status VARCHAR(128) NOT NULL,
  payment_method VARCHAR(128) NOT NULL,
  posting_days INTEGER NOT NULL,
  late_fee NUMERIC(14,2) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (installment_id)
);

DROP TABLE IF EXISTS service_requests;
CREATE TABLE service_requests (
  request_id VARCHAR(64) NOT NULL,
  policy_term_id VARCHAR(64) NOT NULL,
  request_type VARCHAR(128) NOT NULL,
  service_team VARCHAR(128) NOT NULL,
  request_channel VARCHAR(128) NOT NULL,
  received_date DATE NOT NULL,
  completed_date DATE NOT NULL,
  turnaround_days INTEGER NOT NULL,
  sla_target_days INTEGER NOT NULL,
  within_sla VARCHAR(128) NOT NULL,
  request_status VARCHAR(128) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (request_id)
);

DROP TABLE IF EXISTS calls;
CREATE TABLE calls (
  call_id VARCHAR(64) NOT NULL,
  carrier_id VARCHAR(64) NOT NULL,
  call_start TIMESTAMP NOT NULL,
  call_date DATE NOT NULL,
  queue VARCHAR(128) NOT NULL,
  caller_type VARCHAR(128) NOT NULL,
  channel VARCHAR(128) NOT NULL,
  contact_reason VARCHAR(128) NOT NULL,
  handled_by VARCHAR(128) NOT NULL,
  wait_seconds INTEGER NOT NULL,
  handle_seconds INTEGER NOT NULL,
  abandoned VARCHAR(3) NOT NULL,
  answered_within_sla VARCHAR(3) NOT NULL,
  first_contact_resolution VARCHAR(128) NOT NULL,
  survey_completed VARCHAR(3) NOT NULL,
  csat_score INTEGER NOT NULL,
  cat_surge_period VARCHAR(3) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (call_id)
);

DROP TABLE IF EXISTS sla_monthly;
CREATE TABLE sla_monthly (
  sla_record_id VARCHAR(64) NOT NULL,
  carrier_id VARCHAR(64) NOT NULL,
  month_date DATE NOT NULL,
  sla_code VARCHAR(64) NOT NULL,
  sla_name VARCHAR(128) NOT NULL,
  sla_category VARCHAR(128) NOT NULL,
  measure_unit VARCHAR(128) NOT NULL,
  target_direction VARCHAR(128) NOT NULL,
  target_value NUMERIC(8,2) NOT NULL,
  actual_value NUMERIC(8,2) NOT NULL,
  measured_volume INTEGER NOT NULL,
  sla_met VARCHAR(3) NOT NULL,
  at_risk VARCHAR(3) NOT NULL,
  monthly_service_fee NUMERIC(14,2) NOT NULL,
  penalty_pct NUMERIC(8,2) NOT NULL,
  penalty_amount NUMERIC(14,2) NOT NULL,
  wdf__client_id VARCHAR(64) NOT NULL,
  PRIMARY KEY (sla_record_id)
);

-- load (psql, run from demo_data/):
\copy states FROM 'csv/states.csv' WITH (FORMAT csv, HEADER true)
\copy cities FROM 'csv/cities.csv' WITH (FORMAT csv, HEADER true)
\copy lines_of_business FROM 'csv/lines_of_business.csv' WITH (FORMAT csv, HEADER true)
\copy tpa_vendors FROM 'csv/tpa_vendors.csv' WITH (FORMAT csv, HEADER true)
\copy carriers FROM 'csv/carriers.csv' WITH (FORMAT csv, HEADER true)
\copy agencies FROM 'csv/agencies.csv' WITH (FORMAT csv, HEADER true)
\copy agents FROM 'csv/agents.csv' WITH (FORMAT csv, HEADER true)
\copy appointments FROM 'csv/appointments.csv' WITH (FORMAT csv, HEADER true)
\copy appointment_fees FROM 'csv/appointment_fees.csv' WITH (FORMAT csv, HEADER true)
\copy regulatory_filings FROM 'csv/regulatory_filings.csv' WITH (FORMAT csv, HEADER true)
\copy quotes FROM 'csv/quotes.csv' WITH (FORMAT csv, HEADER true)
\copy policy_terms FROM 'csv/policy_terms.csv' WITH (FORMAT csv, HEADER true)
\copy premium_transactions FROM 'csv/premium_transactions.csv' WITH (FORMAT csv, HEADER true)
\copy premium_earned_monthly FROM 'csv/premium_earned_monthly.csv' WITH (FORMAT csv, HEADER true)
\copy claims FROM 'csv/claims.csv' WITH (FORMAT csv, HEADER true)
\copy claim_payments FROM 'csv/claim_payments.csv' WITH (FORMAT csv, HEADER true)
\copy billing_installments FROM 'csv/billing_installments.csv' WITH (FORMAT csv, HEADER true)
\copy service_requests FROM 'csv/service_requests.csv' WITH (FORMAT csv, HEADER true)
\copy calls FROM 'csv/calls.csv' WITH (FORMAT csv, HEADER true)
\copy sla_monthly FROM 'csv/sla_monthly.csv' WITH (FORMAT csv, HEADER true)
