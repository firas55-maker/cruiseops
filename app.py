"""CruiseOps Graph: Streamlit entry point. Run with run.ps1."""
from __future__ import annotations

import logging

import streamlit as st

from src import config, engine, i18n_fr, kpi, tabs_analyse, tabs_explore, ui_theme, weather
from src.context import Context
from src.models import compliance, speed_opt

DEFAULTS = {
    "case": "calm", "tol_h": 1.0, "severity": 1.0, "time_limit": 10, "animations": True,
    "w_fuel": 0.2, "w_ets": 0.2, "w_duration": 0.2, "w_comfort": 0.2, "w_safety": 0.2,
    "day": 0.0, "layers": ["Tronçons", "Ports", "Zones sensibles"], "route_leg": "L6",
    "query_name": "q1_ship_card", "query_leg": "L1",
}
log = logging.getLogger("cruiseops")


def init_state() -> None:
    """Defaults, and keep widget values across reruns."""
    for key, value in DEFAULTS.items():
        st.session_state[key] = st.session_state.get(key, value)
    st.session_state.setdefault("runs", 0)
    st.session_state.setdefault("celebrate", True)


def on_run() -> None:
    """Button: recompute from scratch."""
    engine.solve_all.clear()
    st.session_state["runs"] += 1
    st.session_state["celebrate"] = True


def on_reset() -> None:
    """Button: back to default parameters."""
    for key, value in DEFAULTS.items():
        st.session_state[key] = value
    st.session_state["celebrate"] = True


def sidebar() -> None:
    """All parameters."""
    cases = weather.available_cases()
    if st.session_state["case"] not in cases:
        st.session_state["case"] = "calm"
    with st.sidebar:
        st.header("Paramètres")
        st.radio("Cas météo", cases, format_func=i18n_fr.CASES.get, key="case")
        if "storm" not in cases:
            st.caption("Cas tempête masqué : le fichier weather_storm_extreme.csv est absent. "
                       "Pour le créer (PowerShell, dossier cruiseops) :")
            st.code(config.STORM_COMMAND, language=None, wrap_lines=True)
            st.caption("Pour chercher d'autres semaines : "
                       "download_weather.py scan --years 2023 2024 2025")
        st.slider("Tolérance horaire (± h)", 0.0, 2.0, step=0.25, key="tol_h")
        st.slider("Sévérité météo (x Hs)", 0.5, 2.0, step=0.1, key="severity")
        st.subheader("Poids des critères")
        for name, label in i18n_fr.WEIGHTS.items():
            st.slider(label, 0.0, 1.0, step=0.05, key=f"w_{name}")
        weights = current_weights()
        st.caption("Normalisés : " + " · ".join(f"{kpi.fr(100 * v)} %" for v in weights.values()))
        if sum(st.session_state[f"w_{n}"] for n in speed_opt.CRITERIA) == 0:
            st.warning("Tous les poids sont à zéro : poids égaux utilisés.")
        st.slider("Limite du solveur (s)", 1, 30, key="time_limit")
        st.toggle("Animations", key="animations")
        st.button("Lancer l'optimisation", key="run", on_click=on_run, type="primary",
                  width="stretch")
        st.button("Réinitialiser", key="reset", on_click=on_reset, width="stretch")


def current_weights() -> dict:
    """Normalised weights from the sliders."""
    return speed_opt.normalise_weights(
        {n: st.session_state[f"w_{n}"] for n in speed_opt.CRITERIA})


def build_context() -> tuple[Context, str]:
    """Load data and solve."""
    repo, warning, pack = engine.constraint_pack()
    state = st.session_state
    caps = tuple(sorted((r.leg_id, float(r.speed_cap_kn)) for r in pack.itertuples()
                        if r.speed_cap_kn == r.speed_cap_kn and r.speed_cap_kn is not None))
    params = {"case": state["case"], "severity": float(state["severity"]),
              "stamp": engine.file_stamp(state["case"]), "caps": caps,
              "tol_h": float(state["tol_h"]), "time_limit": float(state["time_limit"])}
    solved = engine.solve_all(**params, weights=tuple(current_weights().items()))
    stats = engine.weather_stats(params["case"], params["severity"], params["stamp"])
    plan = solved["results"]["Personnalisé"].plan
    checked = engine.check_compliance(repo, plan, stats)
    ctx = Context(repo=repo, legs=config.load_legs(), ship=config.load_json("ship"),
                  ports=config.load_json("ports"), stats=stats, results=solved["results"],
                  comparison=solved["comparison"], compliance=checked,
                  alerts=compliance.alerts(checked, stats), params=params)
    return ctx, warning


def header(ctx: Context, warning: str) -> None:
    """Hero, badges, connection message."""
    source = (("Source : Neo4j", "green") if ctx.repo.source == "neo4j"
              else ("Source : mode local, Neo4j indisponible", "orange"))
    quality = (f"Qualité des données : {kpi.fr(ctx.stats.imputed_pct.mean(), 1)} % de valeurs imputées",
               "plum")
    ui_theme.hero(i18n_fr.SUBTITLE, [source, quality], [leg for leg in ctx.legs["from"]])
    if warning:
        st.warning(warning)


def summary(ctx: Context) -> None:
    """KPI row and the verdict card, always visible."""
    result = ctx.result
    totals = speed_opt.totals(result.plan, ctx.ship)
    ui_theme.cards(kpi.kpi_items(totals, ctx.alerts))
    if not result.ok:
        st.warning(f"Plan irréalisable. {result.message}")
        return
    reference = speed_opt.totals(ctx.results["S1 Référence"].plan, ctx.ship)
    animate = st.session_state["animations"]
    celebrate = animate and st.session_state["celebrate"] and result.status == "OPTIMAL"
    extra = ui_theme.sparkles(st.session_state["runs"]) if celebrate else ""
    ui_theme.verdict(kpi.verdict(totals, reference, result.plan, ctx.alerts), extra)
    st.session_state["celebrate"] = False
    saving = reference["cost_usd"] - totals["cost_usd"]
    ui_theme.ticker(f"{kpi.fr(saving)} $", "Économie sur le coût face à la référence")


def safe(render, ctx: Context) -> None:
    """One failing component never breaks the page."""
    try:
        render(ctx)
    except Exception as exc:  # shown in French, no traceback for the user
        log.info("Tab failed: %s: %s", type(exc).__name__, exc)
        st.error(f"Cet affichage a rencontré un problème ({type(exc).__name__}). "
                 "Essayez « Réinitialiser » ou vérifiez les fichiers de données.")


def main() -> None:
    """Page."""
    st.set_page_config(page_title="CruiseOps Graph", layout="wide", initial_sidebar_state=360)
    init_state()
    ui_theme.inject(st.session_state["animations"])
    try:
        sidebar()
        ctx, warning = build_context()
        header(ctx, warning)
        summary(ctx)
    except weather.DataError as exc:
        st.error(str(exc))
        return
    except Exception as exc:  # last safety net
        log.info("Startup failed: %s: %s", type(exc).__name__, exc)
        st.error(f"Impossible de préparer les données ({type(exc).__name__}). "
                 "Vérifiez les fichiers du dossier data.")
        return
    renderers = [tabs_explore.ship_tab, tabs_explore.map_tab, tabs_explore.graph_tab,
                 tabs_analyse.optimisation_tab, tabs_analyse.weather_tab,
                 tabs_analyse.scenarios_tab, tabs_analyse.method_tab]
    for tab, render in zip(st.tabs(i18n_fr.TABS), renderers):
        with tab:
            safe(render, ctx)


main()
