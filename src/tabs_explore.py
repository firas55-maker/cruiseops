"""Tabs 1 to 3: ship, map, knowledge graph."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src import config, i18n_fr, kpi, ui_theme, viz
from src.context import Context
from src.graph_repo import read_query

NO_DATA = "Aucune donnée à afficher avec ces paramètres."


def show(fig, key: str) -> None:
    """Plot a figure, or a friendly message when there is nothing."""
    if fig is None:
        st.warning(NO_DATA)
    else:
        st.plotly_chart(fig, width="stretch", theme=None, key=key, config=viz.CONFIG)


def table(frame: pd.DataFrame, **kwargs) -> None:
    """Dataframe with an empty-state message."""
    if frame is None or frame.empty:
        st.warning(NO_DATA)
    else:
        st.dataframe(frame, hide_index=True, width="stretch", **kwargs)


def ship_tab(ctx: Context) -> None:
    """Ship card, compatible ports and regulations."""
    ui_theme.section("MSC Splendida", "Valeurs approximatives, sources publiques, à vérifier.")
    card = ctx.repo.run("q1_ship_card").iloc[0]
    ui_theme.cards([
        ("fuel", "Longueur / largeur", f"{card['loa']:.0f} / {card['beam']:.0f} m", "approx."),
        ("alert", "Tirant d'eau", f"{kpi.fr(card['draft'], 1)} m", "approx."),
        ("cost", "Jauge brute", kpi.fr(card["gt"]), "GT"),
        ("comfort", "Passagers", kpi.fr(card["pax"]), "approx."),
        ("time", "Vitesses", f"{card['v_min']:.0f} à {card['v_max']:.0f} nœuds",
         f"service {card['v_service']:.0f}"),
    ])
    st.subheader("Compatibilité des ports")
    ports = ctx.repo.run("q2_compatible_ports")
    view = pd.DataFrame({
        "Port": ports.port, "Itinéraire": ports.scheduled.map({True: "oui", False: "candidat"}),
        "Tirant d'eau max (m)": ports.max_draft.map(lambda v: kpi.fr(v, 1)),
        "Longueur max (m)": ports.max_loa.map(kpi.fr),
        "Compatible": ports.compatible.map({True: "Oui", False: "Non"}),
    })
    styled = view.style.map(lambda v: "background-color: rgba(25,135,84,.35)" if v == "Oui"
                            else "background-color: rgba(220,53,69,.35)", subset=["Compatible"])
    st.dataframe(styled, hide_index=True, width="stretch")
    st.subheader("Règlements applicables au navire")
    codes = set(ctx.repo.run("q4_leg_regulations")["code"])
    rows = [{"Règlement": r["name"], "Règle": r["rule"],
             "Statut": "hypothèse de modélisation" if r["hypothesis"] else "texte publié",
             "Remarque": r["status_note"], "Source": r["source"]}
            for r in config.load_json("regulations") if r["code"] in codes]
    st.table(pd.DataFrame(rows).set_index("Règlement"))


def map_tab(ctx: Context) -> None:
    """Map with layers and a browser-side ship animation."""
    ui_theme.section("Carte & itinéraire", viz.SEVERITY_LABELS)
    layers = st.multiselect("Couches", ["Tronçons", "Ports", "Zones sensibles"], key="layers")
    plan = ctx.result.plan
    zones = []
    sensitive = set(ctx.repo.run("q6_sensitive_zones")["zone"])
    for z in config.load_json("zones"):
        if z["name"] in sensitive:
            zones.append({"name": z["name"], "bbox": [z["lon_min"], z["lat_min"],
                                                     z["lon_max"], z["lat_max"]]})

    position, _ = kpi.ship_position(plan, 0.0)
    st.caption("Appuyez sur « Lecture » sous la carte : le navire navigue le long de la route (animation fluide, "
               "sans rechargement). Le curseur permet de se placer à un moment précis.")
    show(viz.route_map(ctx.stats, plan, ctx.ports, zones, position, layers, animate=True), "map")
    st.subheader("Journal de bord")
    rows = "".join(f'<div class="co-day co-fade" style="{ui_theme.delay(i)}"><b>{d}</b><span>{t}</span></div>'
                   for i, (d, t) in enumerate(kpi.logbook(plan, ctx.stats, ctx.alerts)))
    if rows:
        st.html(rows)
    else:
        st.warning(NO_DATA)


QUERY_OF = {"Ship": "q1_ship_card", "Port": "q2_compatible_ports", "Leg": "q3_route_legs",
            "Regulation": "q4_leg_regulations", "WeatherZone": "q5_leg_zones", "Route": "q3_route_legs"}


def node_properties(ctx: Context, label: str, key: str) -> dict:
    """Properties of one node, read from the project data files."""
    if label == "Ship":
        return {k: v for k, v in ctx.ship.items() if not k.startswith("_")}
    if label == "Port":
        return next((p for p in ctx.ports if p["name"] == key), {})
    if label == "Leg":
        row = ctx.legs[ctx.legs.leg_id == key]
        return {k: str(v) for k, v in row.iloc[0].to_dict().items()} if len(row) else {}
    if label == "WeatherZone":
        return next((z for z in config.load_json("zones") if z["name"] == key), {})
    if label == "Regulation":
        return {k: v for k, v in next((r for r in config.load_json("regulations") if r["code"] == key), {}).items()
                if v not in (None, [], "")}
    return {"name": key}


def node_panel(ctx: Context, node_id: str, edges: pd.DataFrame) -> None:
    """Properties, neighbours and Cypher of the clicked node."""
    label, key = node_id.split(":", 1)
    ui_theme.section(f"{label} : {key}", "Détails du noeud sélectionné dans le graphe.")
    props = node_properties(ctx, label, key)
    left, right = st.columns(2)
    with left:
        st.markdown("**Propriétés**")
        table(pd.DataFrame({"Propriété": list(props), "Valeur": [str(v) for v in props.values()]}))
    with right:
        st.markdown("**Relations**")
        out = edges[edges["source"] == node_id].assign(sens="vers")[["type", "target", "sens"]].rename(columns={"target": "noeud"})
        inc = edges[edges["target"] == node_id].assign(sens="depuis")[["type", "source", "sens"]].rename(columns={"source": "noeud"})
        links = pd.concat([out, inc], ignore_index=True)
        table(links.rename(columns={"type": "Relation", "noeud": "Noeud lié", "sens": "Sens"}))
    name = QUERY_OF.get(label)
    if name:
        st.markdown(f"**Requête Cypher associée : {i18n_fr.QUERIES[name]}**")
        st.code(read_query(name), language=None)


def graph_tab(ctx: Context) -> None:
    """Clickable graph drawing and read-only query explorer."""
    local = ctx.repo.source == "local"
    ui_theme.section("Graphe de connaissances", ("Reconstruit depuis les fichiers locaux. " if local else "Lu dans Neo4j. ")
                     + "Cliquez sur un noeud pour voir ses propriétés, ses relations et sa requête.")
    nodes, edges = ctx.repo.snapshot()
    fig = viz.knowledge_graph(nodes, edges)
    if fig is None:
        st.warning(NO_DATA)
    else:
        event = st.plotly_chart(fig, width="stretch", theme=None, key="graph", config=viz.CONFIG,
                                on_select="rerun", selection_mode="points")
        points = (event.selection.points if event and event.selection else [])
        if points:
            picked = points[0].get("customdata")
            picked = picked[0] if isinstance(picked, (list, tuple)) else picked
            if picked:
                node_panel(ctx, str(picked), edges)
    st.subheader("Explorateur de requêtes (lecture seule)")
    name = st.selectbox("Requête", list(i18n_fr.QUERIES), format_func=i18n_fr.QUERIES.get,
                        key="query_name")
    params: dict = {}
    if name in ("q4_leg_regulations", "q5_leg_zones"):
        params["leg_id"] = st.selectbox("Tronçon", list(ctx.legs.leg_id), key="query_leg")
    if name == "q8_compliance_check":
        result = ctx.compliance
    else:
        result = ctx.repo.run(name, **params)
    st.code(read_query(name), language=None)
    if local:
        st.caption("Mode local : résultat calculé en Python, la requête Cypher n'est pas exécutée.")
    table(result)
