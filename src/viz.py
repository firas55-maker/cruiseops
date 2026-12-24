"""Plotly figures with one warm palette (no blue, navy or black)."""
from __future__ import annotations

import networkx as nx
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio

from src import config

CORAL, PEACH, BUTTER = "#FF7A66", "#FFB88C", "#FFD166"
SAGE, LAVENDER, ROSE, PLUM = "#8FBF9F", "#B8A1E3", "#F4A6C0", "#7B5EA7"
COCOA, MUTED, CREAM, SAND, GRID = "#3B2F2F", "#8A7A72", "#FBF6EF", "#F3E9DD", "#EADFD2"
SEVERITY = [(0.75, SAGE), (1.25, BUTTER), (1.75, PEACH), (2.5, CORAL), (99.0, PLUM)]
SEVERITY_LABELS = "Hs : sauge < 0,75 m · beurre < 1,25 · pêche < 1,75 · corail < 2,5 · prune au-delà"
LABEL_COLORS = {"Ship": PLUM, "Port": CORAL, "Leg": BUTTER, "Route": ROSE,
                "WeatherZone": SAGE, "Regulation": LAVENDER}
CONFIG = {"displaylogo": False}

pio.templates["cruise"] = go.layout.Template(layout=dict(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor=CREAM,
    font=dict(color=COCOA, family='-apple-system, "Segoe UI", Inter, sans-serif'),
    colorway=[CORAL, PLUM, SAGE, BUTTER, ROSE, PEACH, LAVENDER],
    xaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID),
    yaxis=dict(gridcolor=GRID, zerolinecolor=GRID, linecolor=GRID),
    polar=dict(bgcolor=CREAM, angularaxis=dict(gridcolor=GRID, linecolor=GRID),
               radialaxis=dict(gridcolor=GRID, linecolor=GRID)),
    hoverlabel=dict(bgcolor="#FFFFFF", font=dict(color=COCOA), bordercolor=PEACH),
    legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
    margin=dict(l=62, r=16, t=40, b=48),
))


def severity_color(hs: float) -> str:
    """Sage -> butter -> peach -> coral -> plum."""
    return next(color for limit, color in SEVERITY if hs < limit)


def _style(fig: go.Figure, height: int) -> go.Figure:
    fig.update_layout(template="cruise", height=height)
    return fig


def _line(coords, **kwargs) -> go.Scattermap:
    return go.Scattermap(lon=[c[0] for c in coords], lat=[c[1] for c in coords], **kwargs)


def route_map(weather: pd.DataFrame, plan: pd.DataFrame, ports: list[dict], zones: list[dict],
              ship: tuple[float, float] | None, layers: list[str]) -> go.Figure:
    """Main map: zones, legs by weather severity, ports and ship marker."""
    fig = go.Figure()
    if "Zones sensibles" in layers:
        for zone in zones:
            a, b, c, d = zone["bbox"]
            fig.add_trace(_line([(a, b), (c, b), (c, d), (a, d), (a, b)], mode="lines",
                                fill="toself", fillcolor="rgba(184,161,227,0.18)",
                                line=dict(color=LAVENDER, width=1), name=zone["name"],
                                hoverinfo="name", showlegend=False))
    if "Tronçons" in layers and not plan.empty:
        stats = weather.set_index("leg_id")
        for row in plan.itertuples():
            hs = stats.loc[row.leg_id, "hs_mean"]
            coords = config.leg_waypoints(row.leg_id)
            text = f"{row.leg_id} : {row.speed:.1f} nœuds, Hs {hs:.2f} m"
            fig.add_trace(_line(coords, mode="lines", line=dict(color=severity_color(hs), width=5),
                                name=row.leg_id, text=[text] * len(coords), hoverinfo="text"))
    if "Ports" in layers:
        for scheduled, outer, size in ((True, CORAL, 17), (False, MUTED, 11)):
            sel = [p for p in ports if p["scheduled"] == scheduled]
            coords = [(p["lon"], p["lat"]) for p in sel]
            names = [p["name"] + ("" if scheduled else " (candidat)") for p in sel]
            fig.add_trace(_line(coords, mode="markers", marker=dict(size=size, color=outer),
                                text=names, hoverinfo="text", showlegend=False))
            fig.add_trace(_line(coords, mode="markers", marker=dict(size=size - 7, color=CREAM),
                                text=names, hoverinfo="text", showlegend=False))
    if ship:
        fig.add_trace(_line([ship], mode="markers", marker=dict(size=24, color=PLUM),
                            name="Navire", hoverinfo="name"))
        fig.add_trace(_line([ship], mode="markers", marker=dict(size=9, color=BUTTER),
                            hoverinfo="skip", showlegend=False))
    fig.update_layout(map=dict(style="carto-positron", center=dict(lat=40.0, lon=8.4), zoom=4.5),
                      uirevision="map", margin=dict(l=0, r=0, t=40, b=0))
    return _style(fig, 600)


def routing_map(result: dict) -> go.Figure:
    """Reference route against weather-optimal route."""
    fig = go.Figure()
    for key, color, width, label in (("direct", CORAL, 6, "Route de référence"),
                                     ("optimal", PLUM, 3, "Route météo-optimale")):
        fig.add_trace(_line(result[key]["line"], mode="lines",
                            line=dict(color=color, width=width), name=label))
    line = result["direct"]["line"]
    lons, lats = [p[0] for p in line], [p[1] for p in line]
    span = max(max(lons) - min(lons), max(lats) - min(lats), 1.0)
    zoom = 6.2 if span < 3 else 5.3 if span < 6 else 4.4
    fig.update_layout(map=dict(style="carto-positron", zoom=zoom, center=dict(
        lat=(max(lats) + min(lats)) / 2, lon=(max(lons) + min(lons)) / 2)))
    return _style(fig, 420)


def knowledge_graph(nodes: pd.DataFrame, edges: pd.DataFrame) -> go.Figure | None:
    """Spring layout of the project graph."""
    if nodes.empty:
        return None
    graph = nx.Graph()
    graph.add_nodes_from(nodes["id"])
    if not edges.empty:
        graph.add_edges_from(zip(edges["source"], edges["target"]))
    alone = sorted(nx.isolates(graph))
    linked = graph.subgraph([n for n in graph if n not in alone])
    pos = nx.spring_layout(linked, seed=config.SEED, k=0.9, iterations=150)
    for i, node in enumerate(alone):  # incompatible ports: parked bottom left
        pos[node] = (-1.0 + 0.18 * i, -1.05)
    xs, ys = [], []
    for a, b in graph.edges:
        xs += [pos[a][0], pos[b][0], None]
        ys += [pos[a][1], pos[b][1], None]
    fig = go.Figure(go.Scatter(x=xs, y=ys, mode="lines", line=dict(color="#DCCDBD", width=1),
                               hoverinfo="skip", showlegend=False))
    for label, group in nodes.groupby("label"):
        show_text = label in ("Ship", "Leg", "WeatherZone")
        fig.add_trace(go.Scatter(
            x=[pos[i][0] for i in group["id"]], y=[pos[i][1] for i in group["id"]],
            mode="markers+text" if show_text else "markers", name=label, text=group["name"],
            textposition="top center", hovertemplate="%{text}<extra>" + label + "</extra>",
            marker=dict(size=26 if label == "Ship" else 15, color=LABEL_COLORS.get(label, PEACH),
                        line=dict(color="#FFFFFF", width=2))))
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    return _style(fig, 620)


def gantt(plan: pd.DataFrame) -> go.Figure | None:
    """Sailing periods per leg."""
    if plan.empty:
        return None
    data = plan.assign(tronçon=plan.leg_id + " " + plan["from"] + " - " + plan["to"])
    fig = px.timeline(data, x_start="dep", x_end="arr", y="tronçon", color="speed",
                      color_continuous_scale=[SAGE, BUTTER, PEACH, CORAL, PLUM],
                      labels={"speed": "nœuds", "tronçon": ""}, template="cruise")
    fig.update_yaxes(autorange="reversed")
    fig.update_layout(margin=dict(l=190, r=16, t=20, b=40))
    return _style(fig, 330)


def speed_profile(plan: pd.DataFrame, legs: pd.DataFrame) -> go.Figure | None:
    """Optimised speed against the required published speed."""
    if plan.empty:
        return None
    fig = go.Figure(go.Bar(x=plan.leg_id, y=plan.speed, name="Vitesse optimisée",
                           marker_color=CORAL, text=plan.speed.round(1), textposition="outside"))
    fig.add_trace(go.Scatter(x=legs.leg_id, y=legs.required_kn, name="Requise (horaire publié)",
                             mode="lines+markers", line=dict(color=PLUM, width=3, dash="dot")))
    fig.update_yaxes(title="nœuds", range=[0, 25])
    return _style(fig, 340)


def pareto_chart(front: pd.DataFrame, x: str, label: str, chosen: dict) -> go.Figure | None:
    """Cost against another criterion, current plan highlighted."""
    if front.empty:
        return None
    fig = go.Figure(go.Scatter(x=front[x], y=front["cost_usd"], mode="lines+markers",
                               name="Front de Pareto", line=dict(color=SAGE, width=3),
                               marker=dict(size=9, color=PLUM)))
    if chosen:
        fig.add_trace(go.Scatter(x=[chosen[x]], y=[chosen["cost_usd"]], mode="markers",
                                 name="Plan choisi", marker=dict(size=20, color=CORAL,
                                                                symbol="star")))
    fig.update_xaxes(title=label)
    fig.update_yaxes(title="Coût (USD)")
    return _style(fig, 360)


def weather_bars(weather: pd.DataFrame, columns: dict[str, str], unit: str,
                 limits: list[tuple[float, str]]) -> go.Figure | None:
    """Grouped weather bars per leg with limit lines."""
    if weather.empty:
        return None
    fig = go.Figure()
    for color, (column, name) in zip([SAGE, PEACH, PLUM], columns.items()):
        fig.add_trace(go.Bar(x=weather.leg_id, y=weather[column], name=name, marker_color=color))
    for value, text in limits:
        fig.add_hline(y=value, line=dict(color=CORAL, dash="dash"), annotation_text=text)
    fig.update_yaxes(title=unit)
    return _style(fig, 340)


def scenario_bars(table: pd.DataFrame) -> go.Figure | None:
    """Fuel, CO2 and comfort of each scenario."""
    if table.empty:
        return None
    fig = go.Figure()
    for column, name, color in (("fuel_t", "Carburant (t)", CORAL), ("co2_t", "CO2 (t)", PLUM)):
        fig.add_trace(go.Bar(x=table.scenario, y=table[column], name=name, marker_color=color))
    fig.update_layout(barmode="group", margin=dict(l=62, r=16, t=40, b=110))
    fig.update_xaxes(tickangle=-30)
    return _style(fig, 360)


def scenario_radar(table: pd.DataFrame) -> go.Figure | None:
    """Relative score per criterion (100 = best scenario)."""
    if table.empty:
        return None
    axes = ["Carburant", "Coût", "Durée", "Confort", "Sécurité"]
    fig = go.Figure()
    for color, (_, row) in zip([MUTED, CORAL, SAGE, BUTTER, PLUM], table.iterrows()):
        scores = [100 * table.fuel_t.min() / row.fuel_t, 100 * table.cost_usd.min() / row.cost_usd,
                  100 * table.duration_h.min() / row.duration_h,
                  100 * row.comfort / table.comfort.max(),
                  100 * (100 - row.risk) / (100 - table.risk.min())]
        fig.add_trace(go.Scatterpolar(r=scores + scores[:1], theta=axes + axes[:1],
                                      name=row.scenario, line=dict(color=color, width=2)))
    fig.update_layout(polar=dict(radialaxis=dict(range=[60, 101])),
                      margin=dict(l=60, r=60, t=80, b=30))
    return _style(fig, 420)
