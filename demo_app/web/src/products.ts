/**
 * Exzeo's standard content as the app uses it: the dashboards every carrier inherits from the Exzeo template (pc_insurance),
 * their headline KPIs and the visualizations a number opens (analytics/dashboards, analytics/visualisations).
 * One AI Publisher report (pc_insurance_business_report, "Carrier Performance Report") covers all of them.
 */
export type Format = "money" | "count" | "pct" | "num";

export interface ProductKpi {
  metric: string;
  label: string;
  format: Format;
  goodWhenUp: boolean;
  viz: string;
}

export interface Product {
  name: string;
  dashboard: string;
  dashTitle: string;
  report: string;
  /** headline KPIs, most important first */
  kpis: ProductKpi[];
  /** secondary numbers for the watch list */
  watch: ProductKpi[];
  /** visualizations a key driver (state / line of business) opens */
  byCategory: { viz: string; title: string };
  byCountry: { viz: string; title: string };
}

export const REPORT_ID = "pc_insurance_business_report"; // Carrier Performance Report (gooddata/build_report.py)

const k = (metric: string, label: string, format: Format, goodWhenUp: boolean, viz: string): ProductKpi => ({ metric, label, format, goodWhenUp, viz });

const P = (name: string, dashboard: string, dashTitle: string, kpis: ProductKpi[], watch: ProductKpi[], byCategory: [string, string], byCountry: [string, string]): Product => ({
  name,
  dashboard,
  dashTitle,
  report: REPORT_ID,
  kpis,
  watch,
  byCategory: { viz: byCategory[0], title: byCategory[1] },
  byCountry: { viz: byCountry[0], title: byCountry[1] },
});

export const PRODUCTS: Record<string, Product> = Object.fromEntries(
  [
    P(
      "Executive Command Center",
      "exec_command_center",
      "1. Executive Command Center",
      [k("written_premium", "Written premium", "money", true, "k_written"), k("loss_ratio", "Loss ratio", "pct", false, "k_loss_ratio")],
      [k("sla_compliance", "SLA compliance", "pct", true, "k_sla"), k("sla_penalties", "SLA penalties", "money", false, "k_penalties")],
      ["uw_state_table", "Policy Book by State"],
      ["uw_premium_lob", "Written Premium by Line"],
    ),
    P(
      "Underwriting & Policy",
      "underwriting_policy",
      "2. Underwriting & Policy",
      [k("pif_avg", "Policies in force", "count", true, "k_pif"), k("retention_rate", "Retention rate", "pct", true, "k_retention")],
      [k("bind_rate", "Bind rate", "pct", true, "k_bind"), k("new_policies", "New business policies", "count", true, "k_nb")],
      ["uw_state_table", "Policy Book by State"],
      ["uw_premium_lob", "Written Premium by Line"],
    ),
    P(
      "Claims & Catastrophe",
      "claims_catastrophe",
      "3. Claims & Catastrophe",
      [k("claims", "Claims", "count", false, "k_claims"), k("incurred_loss", "Incurred losses", "money", false, "k_incurred")],
      [k("litigation_rate", "Litigation rate", "pct", false, "k_lit"), k("first_contact_2d", "First contact within 2 days", "pct", true, "k_fc")],
      ["cl_map", "Incurred Losses by Property City"],
      ["cl_cause_bar", "Incurred Losses by Cause"],
    ),
    P(
      "Service Center & SLAs",
      "service_center_sla",
      "4. Service Center & SLAs",
      [k("service_level", "Service level (30s)", "pct", true, "k_sl"), k("sla_penalties", "SLA penalties", "money", false, "k_penalties")],
      [k("abandon_rate", "Abandonment rate", "pct", false, "k_abn"), k("sla_breaches", "SLA breaches", "count", false, "k_breaches")],
      ["svc_sla_heat", "SLA Compliance Heatmap"],
      ["svc_queue", "Contacts by Queue"],
    ),
    P(
      "Agency Network & Appointments",
      "agency_network",
      "5. Agency Network & Appointments",
      [k("nonproducing_agents", "Non-producing agents", "count", false, "k_nonprod"), k("fees_nonproducing", "Fees on non-producers", "money", false, "k_fees_np")],
      [k("agents_writing", "Writing agents", "count", true, "k_writing"), k("appointment_fees", "Appointment fees", "money", false, "k_fees")],
      ["ag_state", "Appointments & Processing by State"],
      ["ag_segment", "Appointed Agents by Producer Segment"],
    ),
    P(
      "Billing & Compliance",
      "billing_compliance",
      "6. Billing & Compliance",
      [k("collection_rate", "Collection rate", "pct", true, "k_collection"), k("past_due", "Past due / unpaid", "money", false, "k_past_due")],
      [k("late_rate", "Late payment rate", "pct", false, "k_late"), k("posted_1d", "Posted within 1 day", "pct", true, "k_posted")],
      ["co_req_vs_appr", "Requested vs Approved Rate Change"],
      ["bi_method", "Payment Method Mix by Quarter"],
    ),
  ].map((p) => [p.name, p]),
);

/** The persona's products that the app knows, in the persona's order. */
export const productsOf = (names: string[] | undefined) => (names || []).map((n) => PRODUCTS[n]).filter(Boolean) as Product[];

/** The AI Publisher report (one for all standard dashboards). */
export const reportOf = (names: string[] | undefined, fallback = REPORT_ID) => productsOf(names)[0]?.report || fallback;
