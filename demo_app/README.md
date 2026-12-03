# Exzeo demo app

React (Vite + TypeScript) portal around the P&C insurance workspaces on `sandrasuszterova.demo.cloud.gooddata.com`:
the Exzeo template (`pc_insurance`, P&C Insurance Analytics) and one workspace per carrier (Gulfstream Home,
Brightwater, Harborview; fictional carriers, simulated data). Switch between the three personas in one click. Every
number, dashboard and AI answer comes back with that user's own GoodData permissions and data filter.

**Live (GitHub Pages):** https://suszterova-sandra.github.io/viventium-app/

## Personas (`personas.csv`)

| Persona | User | Access | What to show |
|---|---|---|---|
| Data engineer (Exzeo Data & Analytics) | you, the organization admin (GoodData sign-in on GitHub Pages) | MANAGE on the template and every carrier workspace, MANAGE on the data source | Control Center: template, carrier workspaces, data filter, who sees what, AI agents; the Brightwater-only template |
| CSM / insurance agent (Exzeo Customer Success) | Jordan Hayes (`exz.csm`) | Template: VIEW + export + alerts + AI. Every carrier workspace: ANALYZE + AI | All carriers side by side, then into each carrier: AI investigation, anomaly detection, ad hoc dashboards, alerts |
| End user, customer side (carrier executive) | Rachel Kim (`exz.brightwater.exec`) | Brightwater only: VIEW + PDF export + filter views + alerts + AI | Brightwater's command center and its client-only dashboard; AI for discovery, nothing saved |

Groups and permissions come from `../gooddata/personas.py`. The users are API-only demo users.

**Tokens:** `setup_tokens.py` copies the CSM's and the carrier user's API tokens from `../.tokens.json` (gitignored) into
`demo_app/.tokens.json`, which is committed and compiled into the static build on purpose so visitors can switch users.
The data engineer's token (MANAGE) stays local: on GitHub Pages that persona is a GoodData sign-in. The organization
admin token in `../.env` is used only locally (`server.py` overview, `snapshot_overview.py`, `setup_agents.py`).

## Run / publish

```bash
# once (from pc_insurance/)
.venv/bin/python demo_app/setup_agents.py       # Executive Briefing, SLA Watch, Account Review agents in AI Hub
.venv/bin/python demo_app/setup_tokens.py       # -> demo_app/.tokens.json + web/src/personas.json
.venv/bin/python demo_app/snapshot_overview.py  # Control Center snapshot -> web/public/overview.json
cd demo_app/web && npm install

# local (two terminals)
.venv/bin/python demo_app/server.py             # backend on 127.0.0.1:8765
cd demo_app/web && npm run dev                  # UI on http://localhost:5173 (an allowed origin of the org)

# GitHub Pages: push to main; .github/workflows/pages.yml builds with VITE_STATIC=1 (no backend)
```

## Screens

| Screen | What it shows |
|---|---|
| **Home** | Headline KPIs (last full quarter vs the one before), key drivers by **state** and **line of business**, an AI briefing and a watch list |
| **Control Center** (data engineer) | The template and carrier workspaces in their themes, the five access layers, who sees what, the AI agents |
| **Dashboards** | The six standard dashboards plus client-only ones, an agentic summary, and **+ New dashboard** for ANALYZE users |
| **Analyze** | Analytical Designer for ANALYZE users (CSM); locked for the carrier executive |
| **AI Assistant** | GoodData's assistant as the user, plus the Exzeo agents |
