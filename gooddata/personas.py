#!/usr/bin/env python3
"""
The three demo personas as GoodData user groups and workspace permissions. No users are created.

    set -a; . ./.env; set +a
    .venv/bin/python gooddata/personas.py                                  # groups + permissions (safe to re-run)
    .venv/bin/python gooddata/personas.py --add-user <user_id> --persona csm
    .venv/bin/python gooddata/personas.py --add-user <user_id> --persona client:brightwater
    .venv/bin/python gooddata/personas.py --show                           # who has what

Personas
  1. csm      Customer Success / Account Manager (platform side). The bridge between the carrier and the internal team.
              Parent (all carriers): VIEW + export + alerts/schedules + AI, so the shared templates stay read-only.
              Every carrier workspace (hierarchy): ANALYZE, so they can build ad-hoc dashboards and save AI answers.
  2. data     Data & Analytics team (platform side). Owns the data source, semantic model, metric store and
              templates: MANAGE on the parent and every carrier workspace, MANAGE on the data source.
  3. client:<carrier>  Carrier executive (C-suite, ~10 per carrier). Their own workspace only: VIEW + PDF export,
              saved filter views, their own alerts/schedules and the AI assistant (ask, explain, summarise; nothing
              is saved to the workspace).
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

HOST = os.environ.get("GOODDATA_HOST", "https://sandrasuszterova.demo.cloud.gooddata.com").rstrip("/")
TOKEN = os.environ["GOODDATA_API_TOKEN"]
PARENT = "pc_insurance"
DATA_SOURCE = "pc-insurance-motherduck"
CARRIERS = {"gulfstream": "Gulfstream Home", "brightwater": "Brightwater", "harborview": "Harborview"}
JSONAPI = "application/vnd.gooddata.api+json"

# CREATE_DOCUMENT: GoodData shows AI Publisher reports (documents) only to users who hold it
VIEW_AI = ["VIEW", "EXPORT_PDF", "CREATE_FILTER_VIEW", "CREATE_AUTOMATION", "USE_AI_ASSISTANT", "CREATE_DOCUMENT"]
ANALYZE_AI = ["ANALYZE", "EXPORT", "CREATE_FILTER_VIEW", "CREATE_AUTOMATION", "USE_AI_ASSISTANT", "CREATE_DOCUMENT"]

# group id -> (name, {workspace: (permissions, hierarchyPermissions)}, data source permission)
GROUPS = {
    "pci_customer_success": ("P&C · Customer Success & Account Managers",
                             {PARENT: (["VIEW", "EXPORT", "CREATE_FILTER_VIEW", "CREATE_AUTOMATION",
                                        "USE_AI_ASSISTANT", "CREATE_DOCUMENT"], ANALYZE_AI)}, None),
    "pci_data_team": ("P&C · Data & Analytics Team",
                      {PARENT: (["MANAGE"], ["MANAGE"])}, "MANAGE"),
}
for cid, name in CARRIERS.items():
    GROUPS[f"pci_client_{cid}"] = (f"P&C · {name} executives (client, view + AI)",
                                    {f"pc_insurance_{cid}": (VIEW_AI, [])}, None)
PERSONA_GROUP = {"csm": "pci_customer_success", "data": "pci_data_team",
                 **{f"client:{c}": f"pci_client_{c}" for c in CARRIERS}}


def call(method, path, body=None, ctype="application/json"):
    req = urllib.request.Request(HOST + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": ctype,
                                          "Accept": f"application/json, {JSONAPI}"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:600]


def ok(status, resp, what):
    if status not in (200, 201, 204):
        sys.exit(f"FAILED {what}: {status} {resp}")


def ensure_groups():
    for gid, (name, _, _) in GROUPS.items():
        body = {"data": {"id": gid, "type": "userGroup", "attributes": {"name": name}}}
        s, r = call("POST", "/api/v1/entities/userGroups", body, JSONAPI)
        if s == 409:
            s, r = call("PATCH", f"/api/v1/entities/userGroups/{gid}", body, JSONAPI)
        ok(s, r, f"group {gid}")
        print(f"  group  {gid:24} {name}")


def apply_workspace_permissions():
    ours = set(GROUPS)
    wss = {ws for _, perms, _ in GROUPS.values() for ws in perms}
    for ws in sorted(wss):
        s, cur = call("GET", f"/api/v1/layout/workspaces/{ws}/permissions")
        ok(s, cur, f"read permissions {ws}")
        keep = lambda lst: [p for p in lst if p["assignee"]["id"] not in ours]
        perms, hier = keep(cur["permissions"]), keep(cur["hierarchyPermissions"])
        for gid, (_, wmap, _) in GROUPS.items():
            if ws not in wmap:
                continue
            p, h = wmap[ws]
            perms += [{"assignee": {"id": gid, "type": "userGroup"}, "name": n} for n in p]
            hier += [{"assignee": {"id": gid, "type": "userGroup"}, "name": n} for n in h]
        s, r = call("PUT", f"/api/v1/layout/workspaces/{ws}/permissions",
                    {"permissions": perms, "hierarchyPermissions": hier})
        ok(s, r, f"permissions {ws}")
        print(f"  perms  {ws:24} {len(perms)} direct, {len(hier)} inherited by children")


def apply_data_source_permissions():
    s, cur = call("GET", f"/api/v1/layout/dataSources/{DATA_SOURCE}/permissions")
    ok(s, cur, "read data source permissions")
    perms = [p for p in cur["permissions"] if p["assignee"]["id"] not in GROUPS]
    perms += [{"assignee": {"id": gid, "type": "userGroup"}, "name": ds}
              for gid, (_, _, ds) in GROUPS.items() if ds]
    s, r = call("PUT", f"/api/v1/layout/dataSources/{DATA_SOURCE}/permissions", {"permissions": perms})
    ok(s, r, "data source permissions")
    print(f"  perms  {DATA_SOURCE:24} {len(perms)}")


def add_user(uid, persona):
    gid = PERSONA_GROUP[persona]
    s, u = call("GET", f"/api/v1/entities/users/{uid}?include=userGroups")
    ok(s, u, f"user {uid} (users are never created by this script)")
    groups = u["data"].get("relationships", {}).get("userGroups", {}).get("data", [])
    if gid not in {g["id"] for g in groups}:
        groups.append({"id": gid, "type": "userGroup"})
    s, r = call("PATCH", f"/api/v1/entities/users/{uid}",
                {"data": {"id": uid, "type": "user",
                          "relationships": {"userGroups": {"data": groups}}}}, JSONAPI)
    ok(s, r, f"add {uid} to {gid}")
    print(f"  {uid} -> {gid}")


def share_dashboards():
    """Dashboards deployed by the admin are private to the admin until shared: share every parent dashboard with
    all workspace users (VIEW), so the CSM and the carrier users see them in every carrier workspace."""
    status, resp = call("GET", f"/api/v1/entities/workspaces/{PARENT}/analyticalDashboards?size=100")
    for d in (resp or {}).get("data", []):
        ok(*call("POST", f"/api/v1/actions/workspaces/{PARENT}/analyticalDashboards/{d['id']}/managePermissions",
                 [{"assigneeRule": {"type": "allWorkspaceUsers"}, "permissions": ["VIEW"]}]), f"share {d['id']}")


def show():
    s, r = call("GET", "/api/v1/entities/users?include=userGroups&size=200")
    ok(s, r, "users")
    for u in r["data"]:
        gs = [g["id"] for g in u.get("relationships", {}).get("userGroups", {}).get("data", []) if g["id"] in GROUPS]
        if gs:
            print(f"  {u['id']:40} {', '.join(gs)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--add-user")
    ap.add_argument("--persona", choices=sorted(PERSONA_GROUP))
    ap.add_argument("--show", action="store_true")
    a = ap.parse_args()
    if a.show:
        return show()
    if a.add_user:
        if not a.persona:
            sys.exit("--persona is required with --add-user")
        return add_user(a.add_user, a.persona)
    ensure_groups()
    apply_workspace_permissions()
    apply_data_source_permissions()
    share_dashboards()


if __name__ == "__main__":
    main()
