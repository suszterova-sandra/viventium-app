import type { IconName } from "./icons";
import type { Theme } from "./types";

export const AGENT_STYLE: Record<string, { ico: IconName; bg: string; fg: string; short: string }> = {
  "exzeo-briefing-agent": { ico: "summary", bg: "#E3F4E3", fg: "#2E6B2C", short: "Briefing" },
  "exzeo-sla-agent": { ico: "shield", bg: "#E3ECF7", fg: "#1B3554", short: "SLA watch" },
  "exzeo-account-review-agent": { ico: "compass", bg: "#FEF3C7", fg: "#B45309", short: "Account review" },
};

export const agentStyle = (id: string) => AGENT_STYLE[id] || { ico: "bot" as IconName, bg: "#F1F5F9", fg: "#334155", short: "Assistant" };

/** Exzeo's own agents (AI Hub) carry this id prefix. */
export const isExzeoAgent = (id: string) => id.startsWith("exzeo-");

export const PLAYBOOK = [
  {
    agent: "exzeo-briefing-agent",
    title: "Executive briefing",
    sub: "What happened and why",
    prompt: "Summarize last quarter for me: premium, losses (CAT vs non-CAT), service levels and what needs attention.",
  },
  {
    agent: "exzeo-sla-agent",
    title: "SLA watch",
    sub: "Breaches and service credits",
    prompt: "Which contractual SLAs did we miss or nearly miss in the last 6 months, what did they cost in service credits, and which call queues are slipping?",
  },
  {
    agent: "exzeo-account-review-agent",
    title: "Account review",
    sub: "QBR preparation",
    prompt: "Prepare a quarterly business review for this carrier: book growth, loss ratio, SLAs and penalties, non-producing agent appointments and open filings.",
  },
];

/** Exzeo's shell brand (internal personas): logo and colours of the Exzeo website. */
export const EXZEO_THEME: Theme = {
  id: "exzeo",
  name: "Exzeo",
  palette: {
    primary: { base: "#3B8639", contrast: "#FFFFFF" },
    complementary: { c0: "#FFFFFF", c1: "#F3F6F9", c2: "#F3F6F9", c3: "#DCE3EC", c4: "#DCE3EC", c5: "#9A98A8", c6: "#6E6C80", c7: "#4F4D63", c8: "#1B3554", c9: "#0F1F33" },
  },
  logo: "https://cdn.prod.website-files.com/6797a6b5c734c8a068c27fc9/67b64b69a480c154b99565cc_Exzeo_logo_light_bg.svg",
  cover: null,
  accent: "#44D541",
  header: { backgroundColor: "#1B3554", color: "#FFFFFF", activeColor: "#44D541" },
};

export const SKILL_LABEL: Record<string, string> = {
  visualization: "Visualization",
  key_driver_analysis: "Key drivers",
  alert: "Alerts",
  knowledge: "Knowledge",
  schedule_export: "Scheduled exports",
  anomaly_detection: "Anomalies",
  what_if_analysis: "What-if",
  forecasting: "Forecasting",
  metric: "Metrics",
  clustering: "Clustering",
  dashboard_builder: "Dashboard builder",
  dashboard_editor: "Dashboard editor",
  visualization_summary: "Viz summary",
  dashboard_summary: "Dashboard summary",
  report_builder: "Report builder",
  document_builder: "Document builder",
};

export const KEY_PERMS = ["MANAGE", "ANALYZE", "VIEW"];
