#!/usr/bin/env python3
"""
AI assistant context for the P&C insurance workspaces.

* Parent (inherited by every carrier workspace): platform-wide rules and the knowledge guide
  (gooddata/knowledge/*.md: definitions, SLA catalog, personas, escalation path).
* Each carrier workspace: that carrier's own business context.

    set -a; . ./.env; set +a
    .venv/bin/python gooddata/ai_context.py       # re-running updates everything in place
"""
import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

HOST = os.environ.get("GOODDATA_HOST", "https://sandrasuszterova.demo.cloud.gooddata.com").rstrip("/")
TOKEN = os.environ["GOODDATA_API_TOKEN"]
PARENT = "pc_insurance"
KNOWLEDGE = Path(__file__).resolve().parent / "knowledge"

# (id, title, strategy, instruction <= 255 chars, keywords for AUTO)
PARENT_MEMORIES = [
    ("pci_loss_ratio", "Loss ratio: always split CAT", "ALWAYS",
     "Loss ratio = incurred losses / earned premium. Always split CAT vs non-CAT. Non-CAT normally runs 35-55%; "
     "hurricanes Helene/Milton (Sep-Oct 2024) and Hurricane 2026-A (Sep 2026) drive the spikes.", []),
    ("pci_sla", "SLAs and service credits", "ALWAYS",
     "A missed contract SLA becomes a service credit (penalty) on the carrier's monthly services fee. Calls: 80% "
     "answered in 30s (higher better), abandonment <=5% and speed of answer <=45s (lower better).", []),
    ("pci_periods", "Complete periods only", "ALWAYS",
     "Data runs to the end of the last complete month. Compare complete periods (last full quarter vs the quarter "
     "before) and never compare a partial month with a full month.", []),
    ("pci_answer_style", "Executive answer style", "ALWAYS",
     "Readers are insurance executives. Answer in one sentence first, then at most 3 numbers with their period, the "
     "likely driver (CAT, growth, staffing, rates, litigation) and one recommended next step.", []),
    ("pci_escalation", "New dashboards and KPIs go to Customer Success", "ALWAYS",
     "If asked to build or save a dashboard, a new KPI or data not in the model: show what you can, then always say "
     "who builds it: carrier users ask their Customer Success Manager; Customer Success asks the Data & Analytics "
     "team.", []),
    ("pci_broad", "Broad questions: answer, don't ask back", "ALWAYS",
     "If a summary or 'what changed' question names no area, do not ask which area. Answer for the last complete "
     "period across book growth, loss ratio (CAT vs non-CAT) and SLAs with service credits.", []),
    ("pci_tenant", "Carrier comparisons: parent yes, carrier workspace no", "ALWAYS",
     "The platform workspace holds all carriers and is for internal teams: comparing and ranking carriers there is "
     "expected, so answer it. In a carrier workspace (one carrier only) never mention, compare with or estimate "
     "other carriers' data.", []),
    ("pci_nonproducing", "Non-producing agents", "AUTO",
     "Non-producing agent = active appointment, no policy written in the last 12 months. The carrier still pays the "
     "state appointment fee each year; list them with fees paid as termination candidates.",
     ["non-producing", "appointment", "agents", "producer", "appointed"]),
    ("pci_anomaly", "Investigating a spike or drop", "AUTO",
     "For a spike or drop: check CAT flag and event first, then break down by state, line of business, queue or "
     "cause of loss, then compare with book growth (policies in force) before concluding.",
     ["why", "spike", "drop", "anomaly", "increase", "decrease", "investigate"]),
]

CLIENT_MEMORIES = {
    "pc_insurance_brightwater": [
        ("bw_context", "Brightwater context", "ALWAYS",
         "This workspace holds Brightwater data only. Brightwater grows ~25% a year and service staffing lags: since Aug 2026 the 30s call service level misses "
         "every month. Use the dashboard 'Brightwater · Service Capacity & SLA Recovery' for capacity questions.", []),
    ],
    "pc_insurance_gulfstream": [
        ("gs_context", "Gulfstream Home context", "ALWAYS",
         "This workspace holds Gulfstream Home data only. Gulfstream Home is a Florida-heavy homeowners carrier: hurricane (CAT) exposure dominates loss ratio and "
         "Florida litigation reform drives the falling litigation rate since 2024.", []),
    ],
    "pc_insurance_harborview": [
        ("hv_context", "Harborview context", "ALWAYS",
         "This workspace holds Harborview data only. Harborview insures condominium associations: few, large policies (~$250k premium) and low call volume, so "
         "monthly SLA results swing; judge SLAs on a quarter, not a single month.", []),
    ],
}


def api(method, path, body=None):
    req = urllib.request.Request(HOST + path, method=method, data=json.dumps(body).encode() if body else None,
                                 headers={"Authorization": f"Bearer {TOKEN}",
                                          "Content-Type": "application/vnd.gooddata.api+json"})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read() or b"{}")


def deploy_memories(ws, items, tag):
    path = f"/api/v1/entities/workspaces/{ws}/memoryItems"
    for mid, title, strategy, instruction, keywords in items:
        assert len(instruction) <= 255, (mid, len(instruction))
        body = {"data": {"id": mid, "type": "memoryItem", "attributes": {
            "title": title, "strategy": strategy, "instruction": instruction, "keywords": keywords,
            "tags": [tag], "isDisabled": False}}}
        try:
            api("POST", path, body)
        except urllib.error.HTTPError as e:
            if e.code != 409:
                raise RuntimeError(f"{ws}/{mid}: {e.code} {e.read().decode()[:300]}")
            api("PUT", f"{path}/{mid}", body)
    print(f"  {ws}: {len(items)} memory items")


def deploy_knowledge(ws):
    for doc in sorted(KNOWLEDGE.glob("*.md")):
        title = doc.read_text().splitlines()[0].lstrip("# ").strip()
        out = subprocess.run(
            ["curl", "-s", "-X", "PUT", f"{HOST}/api/v1/ai/workspaces/{ws}/knowledge/documents",
             "-H", f"Authorization: Bearer {TOKEN}",
             "-F", f"file=@{doc};type=text/markdown", "--form-string", f"title={title}"],
            capture_output=True, text=True, check=True).stdout
        res = json.loads(out)
        if not res.get("success"):
            raise RuntimeError(out)
        print(f"  {ws}: knowledge document {doc.name} ({res['numChunks']} chunks)")


if __name__ == "__main__":
    deploy_memories(PARENT, PARENT_MEMORIES, "Platform")
    for ws, items in CLIENT_MEMORIES.items():
        deploy_memories(ws, items, "Carrier")
    deploy_knowledge(PARENT)
