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
    styled = view.style.map(lambda v: "background-color: #D8F0E2" if v == "Oui"
                            else "background-color: #FFD9D3", subset=["Compatible"])
    st.dataframe(styled, hide_index=True, width="stretch")
    st.subheader("Règlements applicables au navire")
    codes = set(ctx.repo.run("q4_leg_regulations")["code"])
    rows = [{"Règlement": r["name"], "Règle": r["rule"],
             "Statut": "hypothèse de modélisation" if r["hypothesis"] else "texte publié",
             "Remarque": r["status_note"], "Source": r["source"]}
            for r in config.load_json("regulations") if r["code"] in codes]
    st.table(pd.DataFrame(rows).set_index("Règlement"))


def map_tab(ctx: Context) -> None:
    """Map with layers and the cruise-day slider."""
    ui_theme.section("Carte & itinéraire", viz.SEVERITY_LABELS)
    left, right = st.columns([2, 3])
    layers = left.multiselect("Couches", ["Tronçons", "Ports", "Zones sensibles"], key="layers")
    day = right.slider("Jour de croisière", 0.0, 7.0, step=0.25, key="day",
                       help="Jours écoulés depuis le départ de Barcelone (28/06 à 18:00)")
    plan = ctx.result.plan
    position, text = kpi.ship_position(plan, day)
    st.caption(text)
    zones = []
    sensitive = set(ctx.repo.run("q6_sensitive_zones")["zone"])
    for z in config.load_json("zones"):
        if z["name"] in sensitive:
            zones.append({"name": z["name"], "bbox": [z["lon_min"], z["lat_min"],
                                                     z["lon_max"], z["lat_max"]]})
    show(viz.route_map(ctx.stats, plan, ctx.ports, zones, position, layers), "map")
    st.subheader("Journal de bord")
    rows = "".join(f'<div class="co-day co-fade" style="{ui_theme.delay(i)}"><b>{d}</b><span>{t}</span></div>'
                   for i, (d, t) in enumerate(kpi.logbook(plan, ctx.stats, ctx.alerts)))
    if rows:
        st.html(rows)
    else:
        st.warning(NO_DATA)


def graph_tab(ctx: Context) -> None:
    """Graph drawing and read-only query explorer."""
    local = ctx.repo.source == "local"
    ui_theme.section("Graphe de connaissances", "Reconstruit depuis les fichiers locaux."
                     if local else "Lu dans Neo4j.")
    show(viz.knowledge_graph(*ctx.repo.snapshot()), "graph")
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
