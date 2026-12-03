#!/usr/bin/env python3
"""
Create the generic themes + color palettes (no logos, no brand assets) and activate them.

    set -a; . ./.env; set +a
    python3 gooddata/themes.py

Parent pc_insurance = platform theme; each carrier child workspace gets its own carrier theme.
"""
import json
import os
import urllib.error
import urllib.request

HOST = os.environ.get("GOODDATA_HOST", "https://sandrasuszterova.demo.cloud.gooddata.com").rstrip("/")
TEMPLATE = r"""{{
 "version": "2",
 "palette": {{
  "primary": {{
   "base": "{primary}",
   "contrast": "#FFFFFF"
  }},
  "error": {{
   "base": "#D1435B"
  }},
  "warning": {{
   "base": "#FBBF24"
  }},
  "success": {{
   "base": "#2F9E7A"
  }},
  "complementary": {{
   "c0": "#FFFFFF",
   "c1": "{light}",
   "c2": "{light}",
   "c3": "{border}",
   "c4": "{border}",
   "c5": "#9A98A8",
   "c6": "#6E6C80",
   "c7": "#4F4D63",
   "c8": "{dark}",
   "c9": "{darkest}"
  }}
 }},
 "typography": {{
  "font": "https://fonts.gstatic.com/s/inter/v13/UcCO3FwrK3iLTeHuS_fvQtMwCp50KnMw2boKoduKmMEVuLyfAZ9hiA.woff2",
  "fontBold": "https://fonts.gstatic.com/s/inter/v13/UcCO3FwrK3iLTeHuS_fvQtMwCp50KnMw2boKoduKmMEVuLyfAZ9hiA.woff2"
 }},
 "button": {{
  "borderRadius": "8",
  "dropShadow": false,
  "textCapitalization": false
 }},
 "modal": {{
  "title": {{
   "color": "{darkest}",
   "lineColor": "{border}"
  }},
  "borderColor": "{border}",
  "borderRadius": "14",
  "borderWidth": "1",
  "dropShadow": true,
  "outsideBackgroundColor": "rgba(0, 0, 0, 0.45)"
 }},
 "tooltip": {{
  "color": "#FFFFFF",
  "backgroundColor": "{darkest}"
 }},
 "chart": {{
  "backgroundColor": "#FFFFFF",
  "gridColor": "{light}",
  "axisColor": "{border}",
  "axisLabelColor": "#7E7C90",
  "axisValueColor": "#4F4D63",
  "legendValueColor": "#4F4D63",
  "plotLineColor": "{border}",
  "tooltipBackgroundColor": "{darkest}",
  "tooltipBorderColor": "{darkest}",
  "tooltipLabelColor": "{border}",
  "tooltipValueColor": "#FFFFFF"
 }},
 "table": {{
  "valueColor": "{dark}",
  "nullValueColor": "#7E7C90",
  "hoverBackgroundColor": "{light}",
  "loadingIconColor": "{primary}",
  "headerLabelColor": "#7E7C90",
  "headerHoverBackgroundColor": "{light}",
  "subtotalBackgroundColor": "{light}",
  "totalBackgroundColor": "{border}",
  "totalValueColor": "{darkest}"
 }},
 "kpi": {{
  "primaryMeasureColor": "{darkest}",
  "secondaryInfoColor": "#4F4D63",
  "value": {{
   "positiveColor": "#2F9E7A",
   "negativeColor": "#D1435B"
  }}
 }},
 "dashboards": {{
  "title": {{
   "color": "{dark}",
   "backgroundColor": "#FFFFFF",
   "borderColor": "#FFFFFF"
  }},
  "navigation": {{
   "title": {{
    "color": "#FFFFFF"
   }},
   "backgroundColor": "{dark}",
   "borderColor": "{dark}",
   "item": {{
    "color": "#E6E9EE",
    "hoverColor": "#FFFFFF",
    "selectedColor": "{dark}",
    "selectedBackgroundColor": "{accent}"
   }}
  }},
  "filterBar": {{
   "backgroundColor": "#FFFFFF",
   "borderColor": "{border}",
   "filterButton": {{
    "backgroundColor": "{light}"
   }}
  }},
  "section": {{
   "title": {{
    "color": "{dark}",
    "lineColor": "{accent}"
   }},
   "description": {{
    "color": "#4F4D63"
   }},
   "backgroundColor": "{light}"
  }},
  "content": {{
   "backgroundColor": "{light}",
   "widget": {{
    "title": {{
     "color": "{darkest}",
     "textAlign": "center"
    }},
    "backgroundColor": "#FFFFFF",
    "borderColor": "{border}",
    "borderRadius": "16",
    "borderWidth": "0",
    "dropShadow": true
   }},
   "kpiWidget": {{
    "title": {{
     "color": "{muted}",
     "textAlign": "center"
    }},
    "backgroundColor": "{dark}",
    "borderColor": "{dark}",
    "borderRadius": "16",
    "borderWidth": "0",
    "dropShadow": true,
    "kpi": {{
     "primaryMeasureColor": "#FFFFFF",
     "secondaryInfoColor": "{muted}",
     "value": {{
      "positiveColor": "{accent}",
      "negativeColor": "#FFB3AA"
     }}
    }}
   }}
  }}
 }},
 "analyticalDesigner": {{
  "title": {{
   "color": "{darkest}"
  }}
 }},
 "documents": {{
  "visualizationPalette": [
   "{dark}",
   "{primary}",
   "{accent}",
   "#2F6DB5",
   "#44A942",
   "#8DA9C4",
   "#F2A33A",
   "#5C677D",
   "#B8D8B4",
   "#C6CED8"
  ],
  "page": {{
   "backgroundColor": "{light}"
  }},
  "textStyle": {{
   "typography": {{
    "fontFamily": "Inter, Helvetica Neue, Arial, sans-serif",
    "fonts": [
     {{
      "family": "Inter",
      "url": "https://fonts.gstatic.com/s/inter/v20/UcCO3FwrK3iLTeHuS_nVMrMxCp50SjIw2boKoduKmMEVuLyfAZ9hiJ-Ek-_0ew.woff2",
      "weight": 400
     }},
     {{
      "family": "Inter",
      "url": "https://fonts.gstatic.com/s/inter/v20/UcCO3FwrK3iLTeHuS_nVMrMxCp50SjIw2boKoduKmMEVuFuYAZ9hiJ-Ek-_0ew.woff2",
      "weight": 700
     }}
    ]
   }},
   "heading": {{
    "color": "{darkest}",
    "h1": {{
     "fontSize": 4.4,
     "lineHeight": 5,
     "color": "{darkest}"
    }},
    "h2": {{
     "fontSize": 2.1,
     "lineHeight": 2.7,
     "color": "{darkest}"
    }},
    "h3": {{
     "fontSize": 1.6,
     "lineHeight": 2.1,
     "color": "{darkest}"
    }},
    "h4": {{
     "fontSize": 1.35,
     "lineHeight": 1.8,
     "color": "{darkest}"
    }},
    "h5": {{
     "fontSize": 1.2,
     "lineHeight": 1.6,
     "color": "{darkest}"
    }},
    "h6": {{
     "fontSize": 1.1,
     "lineHeight": 1.5,
     "color": "{darkest}"
    }}
   }},
   "paragraph": {{
    "color": "#4F4D63",
    "largeText": {{
     "fontSize": 1.65,
     "lineHeight": 2.3,
     "color": "{darkest}"
    }},
    "normalText": {{
     "fontSize": 1.35,
     "lineHeight": 1.9,
     "color": "#4F4D63"
    }},
    "smallText": {{
     "fontSize": 1.1,
     "lineHeight": 1.5,
     "color": "#7E7C90"
    }}
   }}
  }}
 }},
 "header": {{
  "backgroundColor": "{dark}",
  "color": "#FFFFFF",
  "activeColor": "{accent}"
 }}
}}"""

# id: (name, workspace, primary, dark, darkest, light, border, accent, muted, palette)
THEMES = {
    "pc_insurance": ("P&C Insurance Platform", "pc_insurance", "#0E7C86", "#14324A", "#0B1D2C", "#F2F6F8", "#D9E2E8",
                     "#4FD1C5", "#CFDCE6",
                     ["#14324A", "#0E7C86", "#4FB8B0", "#2F6DB5", "#E8A317", "#8DA9C4", "#D1435B", "#5C677D",
                      "#A7D8D3", "#C6CED8"]),
    "pc_insurance_gulfstream": ("Gulfstream Home", "pc_insurance_gulfstream", "#1F4E79", "#17324F", "#0C1A2A",
                                "#F3F6FA", "#DAE2EC", "#F28C28", "#D4DEEA",
                                ["#17324F", "#1F4E79", "#F28C28", "#5B8DB8", "#2F9E7A", "#8DA9C4", "#D1435B",
                                 "#5C677D", "#F7C59F", "#C6CED8"]),
    "pc_insurance_brightwater": ("Brightwater", "pc_insurance_brightwater", "#5B3E96", "#2E2152", "#17102B",
                                 "#F5F3FA", "#E0DBEC", "#F2B705", "#E2DCF0",
                                 ["#2E2152", "#5B3E96", "#F2B705", "#8F78C2", "#0E7C86", "#8DA9C4", "#D1435B",
                                  "#5C677D", "#F7E09A", "#D3CCE6"]),
    "pc_insurance_harborview": ("Harborview", "pc_insurance_harborview", "#2C6E49", "#1E3A2B", "#0F1E16", "#F3F7F4",
                                "#DAE5DD", "#C9A227", "#D5E3D9",
                                ["#1E3A2B", "#2C6E49", "#C9A227", "#6BAA75", "#2F6DB5", "#8DA9C4", "#D1435B",
                                 "#5C677D", "#E8D9A0", "#C6CED8"]),
}


SPACER = ("data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")
UNSPLASH = "https://images.unsplash.com/{}?w=1600&q=80&fm=jpg"
# hero photo on the report cover and chapter pages, per workspace theme (Unsplash, free to use)
HEROES = {
    "pc_insurance": UNSPLASH.format("photo-1535498730771-e735b998cd64"),              # Miami skyline at dusk
    "pc_insurance_gulfstream": UNSPLASH.format("photo-1564013799919-ab600027ffc6"),   # Florida home with pool
    "pc_insurance_brightwater": UNSPLASH.format("photo-1580587771525-78b9dba3b914"),  # modern coastal home
    "pc_insurance_harborview": UNSPLASH.format("photo-1545324418-cc1a3fa10c00"),      # condominium building
}


def add_report_style(content, hero, primary, dark, darkest, light, border, accent, muted):
    """Colours and images the AI report (gooddata/build_report.py) reads through {theme.colors.*} and
    {theme.assets.images.*}, so the same report renders in each carrier's brand."""
    content["documents"]["colors"] = {
        "backgrounds": [{"id": "page", "color": light}, {"id": "card", "color": "#FFFFFF"},
                        {"id": "panel", "color": border}, {"id": "hero", "color": dark},
                        {"id": "accent", "color": primary}],
        "texts": [{"id": "default", "color": darkest}, {"id": "muted", "color": "#5C6B7A"},
                  {"id": "subtle", "color": "#8A97A5"}, {"id": "accent", "color": primary},
                  {"id": "inverse", "color": "#FFFFFF"}, {"id": "hero_muted", "color": muted},
                  {"id": "highlight", "color": accent}],
    }
    img = lambda i, u, t: {"id": i, "url": u, "title": t, "altText": t}
    bgs = [img("cover_bg", hero, "Cover background"), img("section_bg", hero, "Section background")]
    rule = accent.lstrip("#")
    content["assets"] = {"backgrounds": bgs, "images": bgs + [
        img("accent_bar", f"https://placehold.co/1600x12/{rule}/{rule}/png", "Accent rule"),
        img("spacer", SPACER, "Spacer")]}


def call(method, path, body):
    req = urllib.request.Request(HOST + path, method=method, data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {os.environ['GOODDATA_API_TOKEN']}",
                                          "Content-Type": "application/vnd.gooddata.api+json"})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def upsert(kind, oid, attributes):
    body = {"data": {"id": oid, "type": kind, "attributes": attributes}}
    s = call("PUT", f"/api/v1/entities/{kind}s/{oid}", body)
    if s == 404:
        s = call("POST", f"/api/v1/entities/{kind}s", body)
    return s


def main():
    for tid, (name, ws, primary, dark, darkest, light, border, accent, muted, palette) in THEMES.items():
        content = json.loads(TEMPLATE.format(primary=primary, dark=dark, darkest=darkest, light=light,
                                             border=border, accent=accent, muted=muted))
        content["documents"]["visualizationPalette"] = palette
        add_report_style(content, HEROES[tid], primary, dark, darkest, light, border, accent, muted)
        s1 = upsert("theme", tid, {"name": name, "content": content})
        pal = [{"guid": f"{i + 1:02d}", "fill": {"r": int(c[1:3], 16), "g": int(c[3:5], 16), "b": int(c[5:7], 16)}}
               for i, c in enumerate(palette)]
        s2 = upsert("colorPalette", tid, {"name": name, "content": {"colorPalette": pal}})
        s3 = s4 = None
        for sid, stype, ref in (("active_theme", "ACTIVE_THEME", "theme"),
                                ("active_color_palette", "ACTIVE_COLOR_PALETTE", "colorPalette")):
            body = {"data": {"id": sid, "type": "workspaceSetting",
                             "attributes": {"type": stype, "content": {"id": tid, "type": ref}}}}
            s = call("PUT", f"/api/v1/entities/workspaces/{ws}/workspaceSettings/{sid}", body)
            if s == 404:
                s = call("POST", f"/api/v1/entities/workspaces/{ws}/workspaceSettings", body)
            s3, s4 = (s, s4) if s3 is None else (s3, s)
        print(f"{tid:<28} theme {s1}  palette {s2}  settings {s3}/{s4}")


if __name__ == "__main__":
    main()
