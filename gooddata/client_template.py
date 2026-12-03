#!/usr/bin/env python3
"""
Persona 2 (Data & Analytics team) output: a client-specific template built on the shared semantic layer and metric store.

Story: Brightwater's COO asks their Customer Success Manager: "We're growing ~25% a year. Is the service center keeping
up, what are we being credited in penalties, and which queues are slipping?" The CSM explores ad hoc and then hands it
to the data team, who build this governed template. It lives ONLY in Brightwater's workspace (native child content), so
no other carrier sees it. It reuses parent metrics (service_level, calls, pif_avg, sla_penalties, ...) and inherited
visualizations, and adds three client-specific metrics.

Later, when the template is useful for every carrier, --promote moves it to the parent workspace (generic title), and
every carrier workspace inherits it at once.

    set -a; . ./.env; set +a
    .venv/bin/python gooddata/client_template.py               # create / update in pc_insurance_brightwater
    .venv/bin/python gooddata/client_template.py --promote     # move to the parent (shared with all carriers)
    .venv/bin/python gooddata/client_template.py --remove [--ws pc_insurance]
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

HOST = os.environ.get("GOODDATA_HOST", "https://sandrasuszterova.demo.cloud.gooddata.com").rstrip("/")
TOKEN = os.environ["GOODDATA_API_TOKEN"]
PARENT, CLIENT_WS = "pc_insurance", "pc_insurance_brightwater"
JSONAPI = "application/vnd.gooddata.api+json"
DATE = {"identifier": {"type": "dataset", "id": "activity_date"}}
MONTH = {"attribute": {"localIdentifier": "month", "displayForm": {"identifier": {"type": "label",
                                                                                   "id": "activity_date.month"}}}}
NAVY, TEAL, RED = {"r": 20, "g": 50, "b": 74}, {"r": 14, "g": 124, "b": 134}, {"r": 200, "g": 50, "b": 50}

METRICS = [
    ("bw_calls_per_1k_pif", "Calls per 1,000 Policies In Force",
     "SELECT {metric/calls} / {metric/pif_avg} * 1000", "#,##0.0",
     "Service demand normalised by book size: does call volume grow faster than the book?"),
    ("bw_penalty_share", "Penalty Share of Service Fees",
     "SELECT IFNULL({metric/sla_penalties}, 0) / {metric/service_fees}", "#,##0.0%",
     "SLA service credits as a share of the monthly embedded-services fee."),
    ("bw_sl_gap", "Service Level Gap to Target (pts)",
     "SELECT ({metric/service_level} - 0.8) * 100", "[<0][red]-#,##0.0 pts;[green]+#,##0.0 pts",
     "Percentage points above (+) or below (-) the contractual 80% of calls answered within 30 seconds."),
]


def m(mid, title=None, lid=None):
    return {"measure": {"localIdentifier": lid or mid, "title": title or mid,
                        "definition": {"measureDefinition": {"item": {"identifier": {"type": "metric", "id": mid}},
                                                             "filters": []}}}}


def rel(gran, frm, to=-1):
    return {"relativeDateFilter": {"dataSet": DATE, "granularity": gran, "from": frm, "to": to}}


def vis(vid, title, desc, url, buckets, filters, controls=None):
    return vid, {"title": title, "description": desc,
                 "content": {"version": "2", "visualizationUrl": url, "buckets": buckets, "filters": filters,
                             "sorts": [], "properties": {"controls": controls or {}}}}


def headline(vid, title, mid, desc):
    return vis(vid, title, desc, "local:headline", [
        {"localIdentifier": "measures", "items": [m(mid, title, "primary")]},
        {"localIdentifier": "secondary_measures", "items": [{"measure": {
            "localIdentifier": "secondary", "alias": "Previous quarter", "title": f"{title} - period ago",
            "definition": {"previousPeriodMeasure": {"measureIdentifier": "primary",
                                                     "dateDataSets": [{"dataSet": DATE, "periodsAgo": 1}]}}}}]},
    ], [rel("GDC.time.quarter", -1)], {"comparison": {"enabled": True, "calculationType": "change",
                                                     "isArrowEnabled": True}})


VISUALS = [
    headline("bw_k_calls_per_1k", "Calls per 1k PIF", "bw_calls_per_1k_pif", "Demand per 1,000 policies in force."),
    headline("bw_k_sl_gap", "Gap to 80/30 Target", "bw_sl_gap", "Service level vs the contractual target."),
    headline("bw_k_penalty_share", "Penalty Share of Fees", "bw_penalty_share", "Service credits / service fees."),
    vis("bw_capacity_combo", "Demand vs Service Level",
        "Calls per 1,000 PIF (columns) against the 30-second service level (line). Demand per policy is stable; the "
        "service level falls because staffing has not followed book growth.", "local:combo2",
        [{"localIdentifier": "measures", "items": [m("bw_calls_per_1k_pif", "Calls per 1k PIF")]},
         {"localIdentifier": "secondary_measures", "items": [m("service_level", "Service Level (30s)")]},
         {"localIdentifier": "view", "items": [MONTH]}],
        [rel("GDC.time.month", -18)],
        {"primaryChartType": "column", "secondaryChartType": "line", "dualAxis": True,
         "secondary_yaxis": {"measures": ["service_level"]}, "legend": {"position": "bottom"},
         "colorMapping": [{"id": "bw_calls_per_1k_pif", "color": {"type": "rgb", "value": NAVY}},
                          {"id": "service_level", "color": {"type": "rgb", "value": RED}}]}),
    vis("bw_queue_sl", "Service Level by Queue",
        "Which queues are slipping: 30-second service level per queue, last 12 months.", "local:line",
        [{"localIdentifier": "measures", "items": [m("service_level", "Service Level (30s)")]},
         {"localIdentifier": "trend", "items": [MONTH]},
         {"localIdentifier": "segment", "items": [{"attribute": {"localIdentifier": "queue", "displayForm": {
             "identifier": {"type": "label", "id": "calls.queue"}}}}]}],
        [rel("GDC.time.month", -12)], {"legend": {"position": "bottom"}}),
    vis("bw_penalty_combo", "Service Credits vs Share of Fees",
        "SLA penalties (columns) and their share of the monthly services fee (line).", "local:combo2",
        [{"localIdentifier": "measures", "items": [m("sla_penalties", "SLA Penalties")]},
         {"localIdentifier": "secondary_measures", "items": [m("bw_penalty_share", "Penalty Share of Fees")]},
         {"localIdentifier": "view", "items": [MONTH]}],
        [rel("GDC.time.month", -18)],
        {"primaryChartType": "column", "secondaryChartType": "line", "dualAxis": True,
         "secondary_yaxis": {"measures": ["bw_penalty_share"]}, "legend": {"position": "bottom"},
         "colorMapping": [{"id": "sla_penalties", "color": {"type": "rgb", "value": RED}},
                          {"id": "bw_penalty_share", "color": {"type": "rgb", "value": TEAL}}]}),
    vis("bw_sla_table", "Contract SLA Scorecard",
        "Every contractual SLA for the selected period: target, actual, breaches and service credits.",
        "local:table",
        [{"localIdentifier": "measures", "items": [m("sla_target", "Target"), m("sla_actual", "Actual"),
                                                   m("sla_breaches", "Breaches"), m("sla_penalties", "Penalties")]},
         {"localIdentifier": "attribute", "items": [
             {"attribute": {"localIdentifier": "sla_category", "displayForm": {
                 "identifier": {"type": "label", "id": "sla_monthly.sla_category"}}}},
             {"attribute": {"localIdentifier": "sla_name", "displayForm": {
                 "identifier": {"type": "label", "id": "sla_monthly.sla_name"}}}}]}],
        [], {}),
]


# widget titles: an empty widget title hides the visualization's own title on the dashboard
TITLES = {vid: v["title"] for vid, v in VISUALS}
TITLES.update({"k_penalties": "SLA Penalties", "svc_calls_anom": "Calls by Month — Anomaly Detection",
               "exec_pif_forecast": "Policies In Force — Trend & Forecast"})  # inherited from the parent


def widget(vid, w, h, date=True, title=None):
    wd = {"type": "insight", "localIdentifier": f"w_{vid}",
          "insight": {"identifier": {"type": "visualizationObject", "id": vid}},
          "title": title or TITLES[vid], "description": "", "ignoreDashboardFilters": [], "drills": [], "properties": {},
          "configuration": {"hideTitle": False, "description": {"includeMetrics": False, "source": "insight",
                                                                "visible": True}}}
    if date:
        wd["dateDataSet"] = DATE
    return {"type": "IDashboardLayoutItem", "size": {"xl": {"gridWidth": w, "gridHeight": h}}, "widget": wd}


def text(key, md, h=4):
    return {"type": "IDashboardLayoutItem", "size": {"xl": {"gridWidth": 12, "gridHeight": h}},
            "widget": {"type": "richText", "localIdentifier": key, "content": md, "title": "", "description": "",
                       "drills": [], "ignoreDashboardFilters": []}}


def section(items, title=None):
    s = {"type": "IDashboardLayoutSection", "items": items}
    if title:
        s["header"] = {"title": title}
    return s


def dashboard(title, intro):
    layout = {"type": "IDashboardLayout", "sections": [
        section([text("t_intro", intro)]),
        section([widget("bw_k_calls_per_1k", 3, 8), widget("bw_k_sl_gap", 3, 8), widget("bw_k_penalty_share", 3, 8),
                 widget("k_penalties", 3, 8)]),
        section([widget("bw_capacity_combo", 7, 18, False), widget("svc_calls_anom", 5, 18, False)],
                "Is service capacity keeping up with growth?"),
        section([widget("bw_queue_sl", 6, 18, False), widget("bw_penalty_combo", 6, 18, False)],
                "Where it slips, and what it costs"),
        section([widget("bw_sla_table", 7, 16), widget("exec_pif_forecast", 5, 16, False)],
                "Contract scorecard and expected growth"),
    ]}
    return {"title": title, "description": "Data & Analytics team template: service capacity vs book growth, "
                                           "queue service levels and SLA service credits.",
            "content": {"version": "2", "layout": layout, "dateFilterConfig": {"filterName": "Period"},
                        "filterContextRef": {"identifier": {"type": "filterContext", "id": "bw_service_recovery_fc"}}}}


FILTER_CONTEXT = {"title": "", "content": {"version": "2", "filters": [
    {"dateFilter": {"localIdentifier": "period", "type": "relative", "granularity": "GDC.time.quarter",
                    "from": -1, "to": -1}}]}}

CLIENT_INTRO = ("### Service Capacity & SLA Recovery · prepared for Brightwater\n"
                "Requested by Brightwater's COO through Customer Success; built by the Platform Data & Analytics team "
                "on the shared metric store. **Only Brightwater sees this dashboard.** KPIs follow **Period** "
                "(last full quarter vs the quarter before); trends show their own window.")
SHARED_INTRO = ("### Service Capacity & SLA Recovery\n"
                "Template from the Platform Data & Analytics team, now shared with every carrier. KPIs follow "
                "**Period** (last full quarter vs the quarter before); trends show their own window.")


def call(method, path, body=None, ctype=JSONAPI):
    req = urllib.request.Request(HOST + path, method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": ctype,
                                          "Accept": f"application/json, {JSONAPI}"})
    try:
        with urllib.request.urlopen(req) as r:
            raw = r.read()
            return r.status, (json.loads(raw) if raw else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()[:800]


def upsert(ws, kind, oid, attrs):
    body = {"data": {"id": oid, "type": kind, "attributes": attrs}}
    s, r = call("POST", f"/api/v1/entities/workspaces/{ws}/{kind}s", body)
    if s == 409:
        s, r = call("PUT", f"/api/v1/entities/workspaces/{ws}/{kind}s/{oid}", body)
    if s not in (200, 201):
        sys.exit(f"FAILED {ws} {kind} {oid}: {s} {r}")
    print(f"  {kind:22} {oid}")


def objects(shared):
    yield from (("metric", mid, {"title": t, "description": d, "content": {"format": f, "maql": q}})
                for mid, t, q, f, d in METRICS)
    yield from (("visualizationObject", vid, a) for vid, a in VISUALS)
    yield "filterContext", "bw_service_recovery_fc", FILTER_CONTEXT
    yield "analyticalDashboard", "bw_service_recovery", dashboard(
        "7. Service Capacity & SLA Recovery" if shared else "Brightwater · Service Capacity & SLA Recovery",
        SHARED_INTRO if shared else CLIENT_INTRO)


def deploy(ws, shared):
    print(f"Deploy to {ws}")
    for kind, oid, attrs in objects(shared):
        upsert(ws, kind, oid, attrs)
    # dashboards created through the API are private to the creator: share with everyone in the workspace
    s, r = call("POST", f"/api/v1/actions/workspaces/{ws}/analyticalDashboards/bw_service_recovery/managePermissions",
                [{"assigneeRule": {"type": "allWorkspaceUsers"}, "permissions": ["VIEW"]}], "application/json")
    if s not in (200, 204):
        sys.exit(f"FAILED share dashboard: {s} {r}")
    print("  shared with all workspace users (VIEW)")


def remove(ws):
    print(f"Remove from {ws}")
    for kind, oid, _ in reversed(list(objects(False))):
        s, r = call("DELETE", f"/api/v1/entities/workspaces/{ws}/{kind}s/{oid}")
        print(f"  {kind:22} {oid}: {'deleted' if s == 204 else s}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--promote", action="store_true", help="move the template to the parent (all carriers)")
    ap.add_argument("--remove", action="store_true")
    ap.add_argument("--ws", default=CLIENT_WS)
    a = ap.parse_args()
    if a.remove:
        return remove(a.ws)
    if a.promote:
        remove(CLIENT_WS)   # ids must be free in the child before the parent can own them
        return deploy(PARENT, shared=True)
    deploy(a.ws, shared=a.ws == PARENT)


if __name__ == "__main__":
    main()
