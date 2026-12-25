"""Animated ApexCharts (the library AdminLTE demos use), rendered in a Streamlit component."""
from __future__ import annotations

import json
import re

import streamlit as st

LOCAL = "/app/static/apexcharts.min.js"   # served by Streamlit (static folder), no CDN needed
CDN = "https://cdn.jsdelivr.net/npm/apexcharts@3.54.1/dist/apexcharts.min.js"   # fallback
FONT = '"Source Sans 3", "Segoe UI", system-ui, sans-serif'
PALETTE = {"blue": "#0d6efd", "green": "#20c997", "yellow": "#ffc107", "red": "#dc3545",
           "teal": "#0dcaf0", "purple": "#8c68d8", "orange": "#fd7e14", "grey": "#6c757d"}


def _clean(value):
    """Plain JSON types (numpy numbers become floats)."""
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(v) for v in value]
    if hasattr(value, "item"):
        return _clean(value.item())
    if isinstance(value, float):
        return round(value, 3)
    return value


def chart(options: dict, height: int = 320) -> None:
    """Render one chart with the shared dark theme and entrance animation."""
    animate = bool(st.session_state.get("animations", True))
    base = {
        "chart": {"height": height, "background": "transparent", "foreColor": "#adb5bd",
                  "fontFamily": FONT, "toolbar": {"show": False}, "zoom": {"enabled": False},
                  "animations": {"enabled": animate, "easing": "easeinout", "speed": 1000,
                                 "animateGradually": {"enabled": True, "delay": 120},
                                 "dynamicAnimation": {"enabled": True, "speed": 500}}},
        "theme": {"mode": "dark"},
        "grid": {"borderColor": "#3d4247", "strokeDashArray": 4},
        "tooltip": {"theme": "dark"},
        "legend": {"labels": {"colors": "#dee2e6"}, "markers": {"shape": "circle"}},
    }
    for key, value in options.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            base[key].update(value)
        else:
            base[key] = value
    payload = re.sub(r'"@@(.*?)@@"', lambda m: json.loads('"' + m.group(1) + '"'),
                     json.dumps(_clean(base)))
    token = st.session_state.get("runs", 0)   # a new run changes the page, so the animation replays
    page = (f'<!--run {token}--><style>html,body{{margin:0;background:transparent}}</style><div id="c"></div>'
            f'<script src="{LOCAL}"></script><script>(function(){{var o={payload};'
            'function go(){new ApexCharts(document.getElementById("c"),o).render();}'
            'if(window.ApexCharts){go();}else{var s=document.createElement("script");'
            f's.src="{CDN}";s.onload=go;document.head.appendChild(s);}}}})();</script>')
    st.iframe(page, height=height + 12)


def speed_area(ref, plan, service_kn: float) -> dict:
    """Published vs optimised speed per leg (smooth areas)."""
    return {"chart": {"type": "area"}, "stroke": {"curve": "smooth", "width": 3},
            "fill": {"type": "gradient", "gradient": {"opacityFrom": .45, "opacityTo": .04}},
            "colors": [PALETTE["green"], PALETTE["blue"]], "dataLabels": {"enabled": False},
            "series": [{"name": "Horaire de référence", "data": [round(v, 1) for v in ref["speed"]]},
                       {"name": "Plan optimisé", "data": [round(v, 1) for v in plan["speed"]]}],
            "xaxis": {"categories": list(plan["leg_id"]), "axisBorder": {"show": False}},
            "yaxis": {"title": {"text": "nœuds"}, "min": 10, "max": service_kn + 1.5},
            "annotations": {"yaxis": [{"y": service_kn, "borderColor": PALETTE["yellow"],
                                       "strokeDashArray": 4,
                                       "label": {"text": f"vitesse de service {service_kn:g} kn",
                                                 "style": {"background": PALETTE["yellow"],
                                                           "color": "#212529"}}}]}}


def fuel_donut(plan) -> dict:
    """Share of the fuel burnt on each leg."""
    return {"chart": {"type": "donut"}, "labels": list(plan["leg_id"]),
            "series": [round(v, 1) for v in plan["fuel_t"]],
            "colors": [PALETTE[c] for c in ("blue", "green", "yellow", "red", "teal", "purple")],
            "stroke": {"width": 2, "colors": ["#212529"]}, "dataLabels": {"enabled": False},
            "plotOptions": {"pie": {"donut": {"size": "70%", "labels": {
                "show": True, "total": {"show": True, "label": "t de carburant",
                                        "color": "#adb5bd",
                                        "formatter": "@@function(w){return (w.globals.seriesTotals.reduce(function(a,b){return a+b;},0)).toFixed(1)+' t';}@@"}}}}},
            "legend": {"position": "bottom"}}


def wave_bars(stats, colors: list[str], limit: float) -> dict:
    """Mean wave height per leg, coloured by severity."""
    return {"chart": {"type": "bar"}, "colors": colors, "dataLabels": {"enabled": False},
            "plotOptions": {"bar": {"distributed": True, "borderRadius": 6, "columnWidth": "55%"}},
            "series": [{"name": "Hs moyenne (m)", "data": [round(v, 2) for v in stats["hs_mean"]]}],
            "xaxis": {"categories": list(stats["leg_id"])}, "legend": {"show": False},
            "yaxis": {"min": 0, "title": {"text": "mètres"}},
            "annotations": {"yaxis": [{"y": limit, "borderColor": PALETTE["red"],
                                       "strokeDashArray": 4,
                                       "label": {"text": f"limite de confort {limit:g} m",
                                                 "style": {"background": PALETTE["red"],
                                                           "color": "#fff"}}}]}}


def gauge(value: float, label: str, color: str) -> dict:
    """Radial gauge 0..100."""
    return {"chart": {"type": "radialBar"}, "series": [round(value, 1)], "colors": [color],
            "plotOptions": {"radialBar": {"hollow": {"size": "62%"}, "track": {"background": "#3d4247"},
                                          "dataLabels": {"name": {"color": "#adb5bd"},
                                                         "value": {"color": "#fff", "fontSize": "30px"}}}},
            "labels": [label], "stroke": {"lineCap": "round"}}


def grouped_bars(categories: list[str], series: list[tuple[str, list[float], str]], unit: str = "") -> dict:
    """Clustered columns: series = [(name, values, colour)]."""
    return {"chart": {"type": "bar"}, "colors": [c for _, _, c in series], "dataLabels": {"enabled": False},
            "plotOptions": {"bar": {"borderRadius": 5, "columnWidth": "60%"}},
            "series": [{"name": n, "data": [round(float(v), 2) for v in vals]} for n, vals, _ in series],
            "xaxis": {"categories": categories}, "yaxis": {"title": {"text": unit}}, "stroke": {"width": 0}}


def tornado(labels: list[str], low: list[float], high: list[float], low_name: str, high_name: str) -> dict:
    """Horizontal sensitivity bars (change in % against the base case)."""
    return {"chart": {"type": "bar"}, "colors": [PALETTE["teal"], PALETTE["orange"]], "dataLabels": {"enabled": False},
            "plotOptions": {"bar": {"horizontal": True, "borderRadius": 4, "barHeight": "62%"}},
            "series": [{"name": low_name, "data": [round(v, 3) for v in low]},
                       {"name": high_name, "data": [round(v, 3) for v in high]}],
            "xaxis": {"categories": labels, "title": {"text": "variation du coût total (%)"}},
            "stroke": {"width": 0}}
