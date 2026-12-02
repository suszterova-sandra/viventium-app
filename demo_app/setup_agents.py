"""Create or update the three Exzeo agents in AI Hub (idempotent).

    python3 demo_app/setup_agents.py

Every carrier executive group, Exzeo Customer Success and the Data & Analytics team get the Executive Briefing and the
SLA Watch agents; the Account Review agent (QBR / renewal preparation) is for Exzeo's internal teams only.
"""
import json
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV = dict(l.split("=", 1) for l in (ROOT / ".env").read_text().splitlines() if "=" in l)
TOKEN = ENV["GOODDATA_API_TOKEN"].strip().strip('"')  # org admin, local only
HOST = "https://sandrasuszterova.demo.cloud.gooddata.com"


def req(method, path, body=None):
    r = urllib.request.Request(HOST + path, method=method, data=json.dumps(body).encode() if body else None,
                               headers={"Authorization": "Bearer " + TOKEN,
                                        "Content-Type": "application/vnd.gooddata.api+json"})
    try:
        with urllib.request.urlopen(r) as x:
            return x.status, x.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def ins(title, content):
    assert len(content) <= 255, (title, len(content))
    return {"title": title, "strategy": "ALWAYS", "content": content}


CARRIERS = ["pci_client_gulfstream", "pci_client_brightwater", "pci_client_harborview"]
INTERNAL = ["pci_customer_success", "pci_data_team", "adminGroup"]

AGENTS = [
    dict(id="exzeo-briefing-agent", name="Executive Briefing",
         description="Briefing for a carrier executive: premium, losses, service levels and what needs attention, with the driver behind each change.",
         personality="You brief the C-suite of a P&C insurance carrier. Lead with the headline, then the numbers and the driver. Plain business language, no filler.",
         skills=["dashboard_summary", "visualization_summary", "visualization", "key_driver_analysis", "anomaly_detection"],
         instructions=[ins("Format", "Start with a one-line headline. Then at most 5 bullets: metric, change vs the previous quarter, and the driver (CAT event, state, line of business, queue, book growth). End with one next step."),
                       ins("Rules", "Always split loss ratio into CAT and non-CAT. Compare complete periods only. Never mention or estimate another carrier's data.")],
         groups=CARRIERS + INTERNAL),
    dict(id="exzeo-sla-agent", name="SLA Watch",
         description="Checks the contractual SLAs of the embedded services (call center, claims first contact, back office, billing, appointments): breaches, at-risk SLAs and service credits.",
         personality="You are Exzeo's service-delivery analyst. Be precise, show the evidence and say what it costs in service credits.",
         skills=["key_driver_analysis", "anomaly_detection", "visualization", "forecasting", "alert", "metric"],
         instructions=[ins("Method", "List SLAs breached or at risk with target vs actual and the credit. Break call SLAs down by queue and month; compare with claims and call volume (CAT surges) and book growth."),
                       ins("Format", "Return: 1) which SLAs miss and since when, 2) the service credits, 3) the likely cause, 4) an alert to set so it is caught next time. Ask before creating anything.")],
         groups=CARRIERS + INTERNAL),
    dict(id="exzeo-account-review-agent", name="Account Review",
         description="Prepares a carrier QBR or renewal review for Customer Success: book growth, loss ratio, SLAs and penalties, non-producing agent appointments, open regulatory filings.",
         personality="You are an Exzeo Customer Success Manager preparing a quarterly business review with a carrier. Balanced, factual, focused on actions for both sides.",
         skills=["dashboard_summary", "visualization", "key_driver_analysis", "forecasting", "schedule_export", "metric"],
         instructions=[ins("Format", "Sections: Book & growth, Losses (CAT vs non-CAT), Service levels & credits, Agency network (non-producing appointments, fees), Filings. Each: 2-3 numbers vs last quarter and one action."),
                       ins("Rules", "Internal use: you may compare carriers in the template workspace. In a carrier workspace stay inside that carrier. Offer to schedule the export before the QBR; ask first.")],
         groups=INTERNAL),
]

if __name__ == "__main__":
    for a in AGENTS:
        body = {"data": {"id": a["id"], "type": "agent",
                         "attributes": {"enabled": True, "name": a["name"], "description": a["description"],
                                        "personality": a["personality"], "skillsMode": "custom",
                                        "customSkills": a["skills"], "aiKnowledge": True, "availableToAll": False,
                                        "instructions": a["instructions"]},
                         "relationships": {"userGroups": {"data": [{"id": g, "type": "userGroup"} for g in a["groups"]]}}}}
        s, t = req("POST", "/api/v1/entities/agents", body)
        if s == 409:
            s, t = req("PUT", "/api/v1/entities/agents/" + a["id"], body)
        print(a["id"], s, t[:300] if s >= 300 else "ok")
