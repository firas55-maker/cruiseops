"""Tabs 4 to 7: optimisation, weather, scenarios, method."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src import config, engine, i18n_fr, kpi, ui_theme, viz
from src.context import Context
from src.models import speed_opt
from src.tabs_explore import show, table


def optimisation_tab(ctx: Context) -> None:
    """Status, per-leg plan, Gantt, speeds and Pareto fronts."""
    ui_theme.section("Optimisation (modèle A, CP-SAT)", "Plan calculé avec les poids de la barre latérale.")
    result = ctx.result
    if result.status == "OPTIMAL":
        st.success(f"OPTIMAL · résolu en {kpi.fr(result.solve_s, 2)} s")
    else:
        st.warning(f"{result.status} · {result.message or 'Solution non prouvée optimale.'}")
    if not result.ok:
        return
    plan = result.plan
    table(pd.DataFrame({
        "Tronçon": plan.leg_id, "De": plan["from"], "Vers": plan["to"],
        "Vitesse (nœuds)": plan.speed.map(lambda v: kpi.fr(v, 1)),
        "Départ": plan.dep.dt.strftime("%d/%m %H:%M"), "Arrivée": plan.arr.dt.strftime("%d/%m %H:%M"),
        "Carburant (t)": plan.fuel_t.map(lambda v: kpi.fr(v, 1)),
        "CO2 (t)": plan.co2_t.map(lambda v: kpi.fr(v, 1)),
        "Confort": plan.comfort.map(lambda v: kpi.fr(v, 0)),
    }))
    show(viz.gantt(plan), "gantt")
    show(viz.speed_profile(plan, ctx.legs), "speed")
    st.subheader("Fronts de Pareto (epsilon-contrainte)")
    p = ctx.params
    fronts = engine.pareto_fronts(p["case"], p["severity"], p["stamp"], p["caps"], p["tol_h"],
                                  p["time_limit"])
    chosen = speed_opt.totals(plan, ctx.ship)
    left, right = st.columns(2)
    for column, other, x, label in ((left, "comfort", "comfort", "Confort /100"),
                                    (right, "duration", "duration_h", "Durée en mer (h)")):
        with column:
            front = fronts[other]
            show(viz.pareto_chart(front, x, label, chosen), f"pareto_{other}")
            st.caption(f"{len(front)} points non dominés.")


def weather_tab(ctx: Context) -> None:
    """Weather per leg, alerts, compliance and routing."""
    ui_theme.section("Météo & alertes", "Moyennes sur la fenêtre de navigation publiée.")
    left, right = st.columns(2)
    with left:
        show(viz.weather_bars(ctx.stats, {"hs_mean": "Hs moyenne", "hs_p90": "Hs P90",
                                          "hs_max": "Hs max"}, "mètres",
                              [(2.5, "confort 2,5 m"), (4.0, "limite 4 m")]), "hs")
    with right:
        show(viz.weather_bars(ctx.stats, {"wind_mean": "Vent moyen", "wind_max": "Vent max",
                                          "gust_max": "Rafales max"}, "nœuds",
                              [(35.0, "limite 35 nœuds")]), "wind")
    st.subheader("Alertes")
    if ctx.alerts:
        st.html("".join(ui_theme.alert(a["level"], a["leg_id"], a["text"]) for a in ctx.alerts))
    else:
        st.success("Aucune alerte.")
    with st.expander("Contrôle de conformité complet (modèle C)"):
        frame = ctx.compliance
        if not frame.empty:
            frame = pd.DataFrame({
                "Tronçon": frame.leg_id, "Règlement": frame["name"],
                "Statut": frame.status.map({"OK": "OK", "VIOLATION": "VIOLATION",
                                            "ADVISORY": "CONSEIL"}),
                "Marge": frame.margin.map(lambda v: "n/a" if pd.isna(v) else kpi.fr(v, 2)),
                "Hypothèse": frame.hypothesis.map({True: "hypothèse de modélisation", False: ""}),
            })
        table(frame)
    routing_section(ctx)


def routing_section(ctx: Context) -> None:
    """Model B for one chosen leg."""
    st.subheader("Routage météo (modèle B, Dijkstra)")
    leg_id = st.selectbox("Tronçon à router", list(ctx.legs.leg_id), key="route_leg")
    plan = ctx.result.plan
    source = plan.set_index("leg_id")["speed"] if not plan.empty \
        else ctx.legs.set_index("leg_id")["required_kn"]
    p = ctx.params
    res = engine.route(p["case"], p["severity"], p["stamp"], leg_id, float(source[leg_id]))
    if res is None:
        st.warning("Aucun itinéraire alternatif trouvé pour ce tronçon.")
        return
    ui_theme.cards([
        ("time", "Distance en plus", f"{kpi.fr(res['extra_nm'], 1)} nm", "négatif = plus court"),
        ("comfort", "Hs évitée", f"{kpi.fr(res['avoided_hs'], 2)} m", "moyenne pondérée"),
        ("fuel", "Écart carburant", f"{kpi.fr(res['fuel_delta_t'], 2)} t", "à vitesse égale"),
    ])
    show(viz.routing_map(res), "routing")
    st.caption("Démonstration : côtes simplifiées et vagues interpolées, pas une route navigable.")


def scenarios_tab(ctx: Context) -> None:
    """Comparison of the five scenarios."""
    ui_theme.section("Scénarios", "Tous calculés sur le même cas météo. Écarts par rapport à S1.")
    data = ctx.comparison
    if data.empty:
        table(data)
        return
    columns = {"scenario": ("Scénario", None), "fuel_t": ("Carburant (t)", 1),
               "cost_usd": ("Coût (USD)", 0), "co2_t": ("CO2 (t)", 0),
               "duration_h": ("Durée (h)", 1), "comfort": ("Confort", 1),
               "fuel_saved_pct": ("Carburant économisé (%)", 1), "co2_saved_t": ("CO2 évité (t)", 0),
               "extra_min": ("Minutes en plus", 0), "comfort_gain": ("Gain de confort", 1)}
    table(pd.DataFrame({
        name: data[key] if digits is None else data[key].map(lambda v, d=digits: kpi.fr(v, d))
        for key, (name, digits) in columns.items()}))
    missing = [n for n, r in ctx.results.items() if r.plan.empty]
    if missing:
        st.warning(f"Scénarios irréalisables : {', '.join(missing)}.")
    left, right = st.columns(2)
    with left:
        show(viz.scenario_bars(data), "bars")
    with right:
        show(viz.scenario_radar(data), "radar")


def method_tab(ctx: Context) -> None:
    """Equations, assumptions, sources and limits."""
    ui_theme.section("Méthodologie", "Formulation complète dans docs/math_model.md.")
    for title, formula in i18n_fr.EQUATIONS:
        st.markdown(f"**{title}**")
        st.latex(formula)
    st.markdown(i18n_fr.ASSUMPTIONS)
    st.caption(f"Escale minimale : {config.MIN_STAY_H} h · graine du solveur : {config.SEED}")
