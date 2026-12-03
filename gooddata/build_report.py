"""
Build and deploy the P&C Insurance AI report: a GoodData document (v2) in the parent workspace `pc_insurance`,
inherited by every carrier workspace (each carrier sees only its own data, through the client_id data filter).

    python3 gooddata/build_report.py            # write gooddata/pc_insurance_business_report.json
    python3 gooddata/build_report.py --deploy   # ... and create/replace it in GoodData

Structure follows conference_env/publisher/build_ecommerce_report.py: split cover with a hero image, agenda,
a chapter page per topic, a KPI page and a two-chart page per chapter with a "What to look for" panel, and a
closing "where to act next" page.

Colours and images come from the active workspace theme (documents.colors and assets.images, written by
gooddata/themes.py), so the same report renders in the platform look in the parent and in each carrier's brand
in its child workspace.

Period: the last three complete months (relative months -3..-1). The demo data ends Nov 30, 2026, so in
December 2026 that is September to November 2026. Trend charts keep their own longer window.
"""
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "demo_app"))

PARENT = "pc_insurance"
DOC_ID = "pc_insurance_business_report"
REPORT_TITLE = "Carrier Performance Report"
SUMMARY = "Premium, underwriting, claims, service levels and the agency network, in one view."
BRAND = "P&C Insurance Analytics"

BG, CARD, PANEL, HERO_BG = ("{theme.colors.backgrounds.page}", "{theme.colors.backgrounds.card}",
                            "{theme.colors.backgrounds.panel}", "{theme.colors.backgrounds.hero}")
ACCENT, TXT, TXT2, MUTED = ("{theme.colors.texts.accent}", "{theme.colors.texts.default}",
                            "{theme.colors.texts.muted}", "{theme.colors.texts.subtle}")
INV, INV2, HIGH = "{theme.colors.texts.inverse}", "{theme.colors.texts.hero_muted}", "{theme.colors.texts.highlight}"
DATE = "activity_date"
_spacer = itertools.count(1)
_page = "page"
TITLES = {}


def load_titles():
    from setup_agents import req
    s, t = req("GET", f"/api/v1/entities/workspaces/{PARENT}/visualizationObjects?size=500")
    for d in json.loads(t)["data"]:
        TITLES[d["id"]] = d["attributes"]["title"]


# ---------------------------------------------------------------- primitives

def text(tid, markdown, text_style="normalText", proportion=None, **style):
    node = {"type": "text", "id": tid, "markdown": markdown, "style": {"textStyle": text_style, **style}}
    if proportion is not None:
        node["proportion"] = proportion
    return node


def heading(tid, label, text_style="largeText", proportion=None, as_title=False, **style):
    node = text(tid, f"**{label}**", text_style, proportion, **style)
    if as_title:
        node["type"] = "title"
    return node


def image(iid, source, proportion=None, fit="contain", h="left", v="center"):
    node = {"type": "image", "id": iid, "decorative": True, "source": source,
            "style": {"fit": fit, "horizontalAlign": h, "verticalAlign": v}}
    if proportion is not None:
        node["proportion"] = proportion
    return node


def rule(proportion):
    """Accent line: the theme's accent_bar image, left-aligned."""
    return image(f"{_page}_rule{next(_spacer)}", "{theme.assets.images.accent_bar}", proportion)


def spacer(proportion):
    """Invisible gap: a transparent 1x1 image (no 'Add text here' placeholder, unlike empty text)."""
    return image(f"{_page}_gap{next(_spacer)}", "{theme.assets.images.spacer}", proportion, h="center")


def card(children, background=CARD, proportion=None, pad=None):
    """Column with a background; `pad=(side, top, bottom)` insets the content with spacer images."""
    if pad:
        side, top, bottom = pad
        body = {"type": "column", "proportion": 1, "children": children}
        inner = {"type": "row", "proportion": 10, "children": [spacer(side), body, spacer(side)]} if side else \
            {"type": "column", "proportion": 10, "children": children}
        children = ([spacer(top)] if top else []) + [inner] + ([spacer(bottom)] if bottom else [])
    node = {"type": "column", "style": {"backgroundColor": background}, "children": children}
    if proportion is not None:
        node["proportion"] = proportion
    return node


def plain_row(children, proportion):
    return {"type": "row", "proportion": proportion, "children": children}


def viz(vid, visualization, date=DATE):
    node = {"type": "visualization", "id": vid,
            "visualization": {"identifier": {"id": visualization, "type": "visualizationObject"}}}
    if date:
        node["dateDataSet"] = {"identifier": {"id": date, "type": "dataset"}}
    return node


def brand(tid, proportion, color=MUTED):
    return text(tid, f"**{BRAND.upper()}**", "smallText", proportion, textColor=color, verticalAlign="bottom")


# ---------------------------------------------------------------- building blocks

def kpi_tile(visualization, date=DATE):
    return card([
        heading(f"{_page}_{visualization}_lbl", TITLES[visualization].upper(), "smallText", 0.55,
                textColor=TXT2, horizontalAlign="center", verticalAlign="bottom"),
        {"type": "column", "proportion": 3.6, "children": [viz(f"{_page}_{visualization}", visualization, date)]},
    ])


def kpi_row(kpis, proportion=4.8):
    tiles = []
    for k in kpis:
        vid, date = (k, DATE) if isinstance(k, str) else k
        if tiles:
            tiles.append(spacer(0.06))
        tiles.append(kpi_tile(vid, date))
    return plain_row(tiles, proportion)


def chart_card(vid, visualization, proportion=None, date=DATE):
    return card([
        heading(f"{vid}_lbl", TITLES[visualization], "normalText", 1, textColor=TXT,
                horizontalAlign="center", verticalAlign="center"),
        {"type": "column", "proportion": 8, "children": [viz(vid, visualization, date)]},
    ], proportion=proportion)


def insight(body, proportion=1.3, label="What to look for"):
    return card([
        heading(f"{_page}_ih", label, "normalText", 1, textColor=ACCENT, verticalAlign="center"),
        text(f"{_page}_ib", body, "smallText", 5.5, textColor=TXT),
    ], background=PANEL, proportion=proportion, pad=(0.07, 0.3, 0.3))


def footer(chapter):
    return {"type": "row", "proportion": 0.45, "children": [
        text(f"{_page}_brand", f"**{BRAND}**", "smallText", 2, textColor=MUTED, verticalAlign="bottom"),
        text(f"{_page}_section", chapter, "smallText", 5, textColor=MUTED, horizontalAlign="center",
             verticalAlign="bottom"),
        text(f"{_page}_pageno", "{currentPageNumber} / {totalPages}", "smallText", 2, textColor=MUTED,
             horizontalAlign="right", verticalAlign="bottom")]}


def content_page(page_id, chapter, kicker, title, lead, body_rows):
    global _page
    _page = page_id
    children = [
        # the header needs a fixed share of the page height: with a lead line (two-chart pages) it is taller
        {"type": "column", "proportion": 2.8 if lead else 1.9, "children": [
            text(f"{page_id}_kicker", kicker, "smallText", 0.8, textColor=ACCENT, verticalAlign="bottom"),
            heading(f"{page_id}_title", title, "largeText", 1.1, as_title=True, textColor=TXT,
                    verticalAlign="center"),
            *([text(f"{page_id}_lead", lead, "normalText", 1.0, textColor=TXT2, verticalAlign="top")] if lead else [])]},
        rule(0.05),
        *body_rows(),
        footer(chapter),
    ]
    return {"id": page_id, "kind": "content", "style": {"backgroundColor": BG},
            "layout": {"type": "column", "children": children}}


def kpi_page(page_id, chapter, kicker, title, lead, kpis, chart, chart_vis, body, chart_date=DATE):
    # KPI pages carry no lead line, so the tiles get the height for their comparison row
    return content_page(page_id, chapter, kicker, title, None, lambda: [
        spacer(0.15),
        kpi_row(kpis),
        spacer(0.15),
        plain_row([chart_card(chart, chart_vis, proportion=2.7, date=chart_date), spacer(0.04), insight(body)], 5.2)])


def two_chart_page(page_id, chapter, kicker, title, lead, left, right, body, left_weight=1.0):
    def cc(spec, weight=None):
        vid, vis, *date = spec
        return chart_card(vid, vis, proportion=weight, date=date[0] if date else DATE)
    return content_page(page_id, chapter, kicker, title, lead, lambda: [
        plain_row([cc(left, left_weight), spacer(0.03), cc(right), spacer(0.03),
                   insight(body, proportion=0.75)], 8)])


def hero_image(iid, source):
    return image(iid, source, fit="cover", h="center")


def chapter_page(page_id, number, name, description, contents):
    """Split layout: chapter text on the dark brand colour on the left, the hero visual on the right."""
    global _page
    _page = page_id
    return {"id": page_id, "kind": "section", "style": {"backgroundColor": HERO_BG},
            "layout": {"type": "row", "children": [
                card([
                    spacer(0.7),
                    heading(f"{page_id}_num", number, "largeText", 2.4, textColor=HIGH, verticalAlign="bottom"),
                    heading(f"{page_id}_title", name, "largeText", 1.2, as_title=True, textColor=INV,
                            verticalAlign="center"),
                    rule(0.08),
                    text(f"{page_id}_desc", f"{description}\n\n**In this chapter:** {contents}",
                         "normalText", 2.0, textColor=INV2, verticalAlign="top"),
                    brand(f"{page_id}_brand", 0.6, INV2)],
                    background=HERO_BG, proportion=1, pad=(0.08, 0.3, 0.3)),
                {"type": "column", "proportion": 1.15, "children": [
                    hero_image(f"{page_id}_hero", "{theme.assets.images.section_bg}")]}]}}


# ---------------------------------------------------------------- chapters

CHAPTERS = [
    ("01", "Premium & Book", "How premium, losses and the policy book developed over the period.",
     "At a Glance  ·  Where the Premium Comes From"),
    ("02", "Underwriting", "How quotes turn into policies, and what the new business looks like.",
     "Growth Engine  ·  Quote Outcomes & Channels"),
    ("03", "Claims & Catastrophe", "Claim volume, what drives the losses, and how fast claimants are reached.",
     "Claims Health  ·  Causes & CAT Events"),
    ("04", "Service & SLAs", "Whether the contractual service levels were met, and what misses cost.",
     "Service Levels  ·  SLA Scorecard"),
    ("05", "Agency & Billing", "The agent network and the fees behind it, and how premium is collected.",
     "Cash Collection  ·  Agent Appointments"),
]


def cover():
    global _page
    _page = pid = "page_cover"
    return {"id": pid, "kind": "cover", "style": {"backgroundColor": HERO_BG},
            "layout": {"type": "row", "children": [
                card([
                    spacer(2.0),
                    text("cover_kicker", "CARRIER REPORT  ·  {documentDateRange}", "smallText", 0.6,
                         textColor=HIGH, verticalAlign="bottom"),
                    heading("cover_title", REPORT_TITLE, "largeText", 1.4, as_title=True, textColor=INV,
                            verticalAlign="center"),
                    rule(0.08),
                    text("cover_meta", SUMMARY, "normalText", 1.3, textColor=INV2, verticalAlign="top"),
                    brand("cover_brand", 0.6, INV2)],
                    background=HERO_BG, proportion=1, pad=(0.08, 0.3, 0.3)),
                {"type": "column", "proportion": 1.25, "children": [
                    hero_image("cover_hero", "{theme.assets.images.cover_bg}")]}]}}


def agenda():
    global _page
    _page = pid = "page_agenda"
    items = []
    for n, name, desc, contents in CHAPTERS:
        items.append({"type": "row", "children": [
            heading(f"ag_n{n}", n, "largeText", 0.7, textColor=ACCENT, verticalAlign="top"),
            {"type": "column", "proportion": 5, "children": [
                heading(f"ag_t{n}", name, "normalText", 1, textColor=TXT, verticalAlign="top"),
                text(f"ag_d{n}", desc, "smallText", 1.4, textColor=TXT2)]}]})
    return {"id": pid, "kind": "content", "style": {"backgroundColor": BG},
            "layout": {"type": "row", "children": [
                card(items + [brand("ag_brand", 0.5)], background=BG, proportion=3, pad=(0.05, 0.25, 0.25)),
                card([
                    heading("ag_title", "Inside this report", "largeText", 4.2, as_title=True, textColor=INV,
                            verticalAlign="bottom"),
                    rule(0.06),
                    text("ag_lead", "Five chapters: the premium and loss result first, then the underwriting, "
                         "claims, service and agency activity behind it.", "normalText", 4, textColor=INV2,
                         verticalAlign="top"),
                ], background=HERO_BG, proportion=2, pad=(0.08, 0.3, 0.3))]}}


def premium():
    ch, k = "01  Premium & Book", "01 — PREMIUM & BOOK"
    return [
        chapter_page("page_chapter_01", *CHAPTERS[0]),
        kpi_page("page_glance", ch, k, "At a Glance", "Headline results for the period.",
                 ["k_written", "k_loss_ratio", "k_pif", "k_sla"],
                 "v_premium_bridge", "exec_premium_bridge",
                 "Growth is only good if losses grow slower than premium.\n\n"
                 "**Ask:** is the book growing in the states and lines we want?"),
        two_chart_page("page_mix", ch, k, "Where the Premium Comes From",
                       "Premium by state, and the loss ratio of each carrier with and without CAT.",
                       ("v_premium_state", "x_premium_state_bar"),
                       ("v_lr_carrier", "exec_lr_carrier"),
                       "Florida carries most of the premium, and most of the storm exposure.\n\n"
                       "A carrier with a high non-CAT loss ratio has an underwriting issue, not a weather issue.\n\n"
                       "**Ask:** which carrier needs a rate or appetite change?"),
    ]


def underwriting():
    ch, k = "02  Underwriting", "02 — UNDERWRITING"
    return [
        chapter_page("page_chapter_02", *CHAPTERS[1]),
        kpi_page("page_uw", ch, k, "Growth Engine", "How quotes convert, and how well the book is kept.",
                 ["k_nb", "k_bind", ("k_retention", "expiration_date"), "k_avg_prem"],
                 "v_quotes_trend", "uw_quotes_trend",
                 "A falling bind rate with steady quotes points to price, not demand.\n\n"
                 "**Ask:** which channel brings the quotes that actually bind?", chart_date=None),
        two_chart_page("page_risk", ch, k, "Quote Outcomes & Channels",
                       "Why quotes do not bind, and which channels quote fastest and bind best.",
                       ("v_quote_outcome", "uw_quote_outcome"),
                       ("v_channel", "uw_channel"),
                       "Price-driven losses can be won back; appetite declines are deliberate.\n\n"
                       "Channels that quote fast usually bind more.\n\n"
                       "**Ask:** is growth coming from the risk we want to write?", left_weight=0.9),
    ]


def claims():
    ch, k = "03  Claims & Catastrophe", "03 — CLAIMS & CATASTROPHE"
    return [
        chapter_page("page_chapter_03", *CHAPTERS[2]),
        kpi_page("page_claims", ch, k, "Claims Health", "Volume, cost, speed of first contact and litigation.",
                 ["k_claims", "k_incurred", "k_fc", "k_lit"],
                 "v_claims_trend", "cl_trend",
                 "Slow first contact is the earliest sign of litigation later.\n\n"
                 "**Ask:** did the CAT surge slow down handling of regular claims?", chart_date=None),
        two_chart_page("page_causes", ch, k, "Causes & CAT Events", "What drives incurred losses, and the storms behind them.",
                       ("v_causes", "cl_cause_bar"),
                       ("v_cat_events", "cl_cat_events"),
                       "Wind and water dominate in CAT periods; non-weather causes show the everyday risk.\n\n"
                       "**Ask:** which causes can mitigation or inspections reduce?", left_weight=1.1),
    ]


def service():
    ch, k = "04  Service & SLAs", "04 — SERVICE & SLAs"
    return [
        chapter_page("page_chapter_04", *CHAPTERS[3]),
        kpi_page("page_service", ch, k, "Service Levels", "Calls answered on time, abandonment, breaches and penalties.",
                 ["k_sl", "k_abn", "k_breaches", "k_penalties"],
                 "v_sl_carrier", "svc_sl_carrier",
                 "Service level drops when calls spike after a storm, and every breach can cost a penalty.\n\n"
                 "**Ask:** which queue needs overflow capacity before the next CAT event?", chart_date=None),
        two_chart_page("page_sla", ch, k, "SLA Scorecard", "Each carrier's contractual SLAs, and why customers call.",
                       ("v_sla_carrier", "exec_sla_carrier"),
                       ("v_reasons", "svc_reason"),
                       "SLAs met with a thin margin are at risk next month.\n\n"
                       "Top contact reasons show which calls self-service could take away.\n\n"
                       "**Ask:** which SLA should we raise with the carrier before the review?", left_weight=1.3),
    ]


def agency():
    ch, k = "05  Agency & Billing", "05 — AGENCY & BILLING"
    return [
        chapter_page("page_chapter_05", *CHAPTERS[4]),
        kpi_page("page_billing", ch, k, "Cash Collection", "Premium billed, collected and paid late.",
                 ["k_billed", "k_collection", "k_late", "k_past_due"],
                 "v_billing_trend", "bi_trend",
                 "Late payments today become cancellations for non-payment later.\n\n"
                 "**Ask:** which payment methods are late most often?", chart_date=None),
        two_chart_page("page_agents", ch, k, "Agent Appointments",
                       "Appointment fees still paid for agents who write nothing, and the agencies that write the most.",
                       ("v_np_state", "ag_np_state"),
                       ("v_top_agencies", "ag_top_agencies"),
                       "Every non-producing appointment is a fee with no premium behind it.\n\n"
                       "**Ask:** which appointments should not be renewed?", left_weight=1.0),
    ]


def closing():
    global _page
    _page = pid = "page_actions"
    actions = [
        ("Price for the losses you see", "Act on carriers and lines whose non-CAT loss ratio keeps rising."),
        ("Protect the service levels", "Plan overflow capacity before storm season and watch SLAs with thin margins."),
        ("Clean up the agent network", "Cancel appointments that write nothing and focus on the agencies that do."),
    ]
    items = []
    for i, (head, body) in enumerate(actions, 1):
        items.append({"type": "row", "proportion": 2, "children": [
            heading(f"{pid}_n{i}", f"0{i}", "largeText", 0.6, textColor=ACCENT, verticalAlign="top"),
            {"type": "column", "proportion": 6, "children": [
                heading(f"{pid}_h{i}", head, "normalText", 1, textColor=TXT),
                text(f"{pid}_b{i}", body, "smallText", 2, textColor=TXT2)]}]})
    items.append(text(f"{pid}_pageno", "{currentPageNumber} / {totalPages}", "smallText", 0.6, textColor=MUTED,
                      horizontalAlign="right", verticalAlign="bottom"))
    return {"id": pid, "kind": "content", "style": {"backgroundColor": HERO_BG},
            "layout": {"type": "row", "children": [
                card([
                    text(f"{pid}_kicker", "WHERE TO ACT NEXT", "smallText", 3.7, textColor=HIGH, verticalAlign="bottom"),
                    heading(f"{pid}_title", "Three priorities", "largeText", 1.2, as_title=True, textColor=INV),
                    rule(0.06),
                    text(f"{pid}_lead", "What the five chapters add up to.", "normalText", 2.9, textColor=INV2,
                         verticalAlign="top"),
                    brand(f"{pid}_brand", 0.6, INV2)],
                    background=HERO_BG, proportion=2, pad=(0.08, 0.3, 0.3)),
                card(items, background=CARD, proportion=3, pad=(0.06, 0.4, 0.3))]}}


def build():
    sections = [{"id": "section_intro", "pages": [cover(), agenda()]}]
    for (n, name, desc, _), fn in zip(CHAPTERS, [premium, underwriting, claims, service, agency]):
        sections.append({"id": f"section_{n}", "title": name, "description": desc, "pages": fn()})
    sections.append({"id": "section_actions", "pages": [closing()]})
    return {
        "version": "2",
        "title": REPORT_TITLE,
        "description": SUMMARY,
        "period": {"granularity": "GDC.time.month", "from": -3, "to": -1, "type": "relative"},
        "content": {
            "defaults": {
                "pageSize": "widescreen",
                "takeaway": {"generation": {"instructions": (
                    "Act as a senior analyst for a property & casualty insurance platform that serves several carriers. "
                    "Write short messages, max 255 characters. Explain what stands behind the numbers (carriers, states, "
                    "lines of business, CAT events, queues, agencies) more than restating the numbers themselves. "
                    "Call out SLA risk and penalties explicitly.")}},
            },
            "sections": sections,
        },
    }


def deploy(doc):
    from setup_agents import req
    body = {"data": {"id": DOC_ID, "type": "document", "attributes": doc}}
    s, t = req("PUT", f"/api/v1/entities/workspaces/{PARENT}/documents/{DOC_ID}", body)
    if s == 404:
        s, t = req("POST", f"/api/v1/entities/workspaces/{PARENT}/documents", body)
    print("document", DOC_ID, s, t[:1500] if s >= 300 else "ok")
    return s < 300


if __name__ == "__main__":
    load_titles()
    doc = build()
    out = HERE / "pc_insurance_business_report.json"
    out.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    print("wrote", out)
    if "--deploy" in sys.argv:
        sys.exit(0 if deploy(doc) else 1)
