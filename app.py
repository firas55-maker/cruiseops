"""CruiseOps Graph: Streamlit entry point. Run with run.ps1."""
from __future__ import annotations

import logging

import streamlit as st

from src import apex, intro, report, config, engine, i18n_fr, kpi, tabs_analyse, tabs_explore, tabs_extra, ui_theme, viz, weather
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
    st.session_state.setdefault("page", "dashboard")
    st.session_state.setdefault("entered", False)
    st.session_state.setdefault("runs", 0)
    st.session_state.setdefault("celebrate", True)


def on_run() -> None:
    """Button: recompute from scratch."""
    engine.solve_all.clear()
    st.session_state["runs"] += 1
    st.session_state["celebrate"] = True
    st.session_state["toast_run"] = True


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
        ui_theme.brand()
        st.radio("Pages", list(i18n_fr.PAGES), format_func=i18n_fr.PAGES.get, key="page",
                 label_visibility="collapsed")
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
        st.button("Écran d'accueil", key="home", width="stretch",
                  on_click=lambda: st.session_state.update(entered=False))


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
                  alerts=compliance.alerts(checked, stats), params=params,
                  weights=tuple(current_weights().items()))
    return ctx, warning


def header(ctx: Context, warning: str) -> None:
    """Status badges and connection message."""
    source = (("Source : Neo4j", "green") if ctx.repo.source == "neo4j"
              else ("Source : mode local, Neo4j indisponible", "orange"))
    quality = (f"Qualité des données : {kpi.fr(ctx.stats.imputed_pct.mean(), 1)} % de valeurs imputées",
               "plum")
    result = ctx.result
    done = (f"Dernier calcul : {result.status} en {kpi.fr(result.solve_s, 2)} s"
            f" · lancement n° {st.session_state['runs']}", "green" if result.ok else "orange")
    ui_theme.badges([source, quality, done])
    if st.session_state.pop("toast_run", False):
        st.toast(f"Optimisation relancée : {result.status} en {kpi.fr(result.solve_s, 2)} s",
                 icon=":material/check_circle:")
    if warning:
        st.warning(warning)


def dashboard(ctx: Context) -> None:
    """Landing page: info boxes, animated charts, progress bars and verdict."""
    result = ctx.result
    totals = speed_opt.totals(result.plan, ctx.ship)
    ui_theme.cards(kpi.kpi_items(totals, ctx.alerts))
    if not result.ok:
        st.warning(f"Plan irréalisable. {result.message}")
        return
    left_btn, right_btn, _ = st.columns([1, 1, 3])
    left_btn.download_button("Exporter en Excel", report.excel_bytes(ctx), "rapport_cruiseops.xlsx",
                             icon=":material/table_view:", width="stretch",
                             mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    right_btn.download_button("Rapport imprimable", report.html_report(ctx), "rapport_cruiseops.html",
                              icon=":material/description:", mime="text/html", width="stretch")
    ref_plan = ctx.results["S1 Référence"].plan
    reference = speed_opt.totals(ref_plan, ctx.ship)
    plan, service = result.plan, float(ctx.ship["v_service"])
    left, right = st.columns([2, 1])
    with left:
        with ui_theme.card("Vitesse par tronçon : plan optimisé et horaire de référence"):
            apex.chart(apex.speed_area(ref_plan, plan, service), 300)
            ui_theme.stats(kpi.stat_items(totals, reference))
    with right:
        with ui_theme.card("Bilan du plan"):
            ui_theme.progress(kpi.progress_rows(totals, reference, plan, ctx.alerts, service))
            apex.chart(apex.gauge(totals["comfort"], "Confort /100", "#0dcaf0"), 230)
    one, two, three = st.columns(3)
    with one:
        with ui_theme.card("Carburant par tronçon"):
            apex.chart(apex.fuel_donut(plan), 300)
    with two:
        with ui_theme.card("Mer moyenne par tronçon"):
            colors = [viz.severity_color(v) for v in ctx.stats["hs_mean"]]
            apex.chart(apex.wave_bars(ctx.stats, colors, 2.5), 300)
    with three:
        with ui_theme.card("Verdict du commandant", warn=True):
            ui_theme.verdict(kpi.verdict(totals, reference, plan, ctx.alerts))
            saving = reference["cost_usd"] - totals["cost_usd"]
            ui_theme.ticker(f"{kpi.fr(saving)} $", "Économie sur le coût face à la référence")


def safe(render, ctx: Context) -> None:
    """One failing component never breaks the page."""
    try:
        render(ctx)
    except Exception as exc:  # shown in French, no traceback for the user
        log.info("Tab failed: %s: %s", type(exc).__name__, exc, exc_info=True)
        st.error(f"Cet affichage a rencontré un problème ({type(exc).__name__}). "
                 "Essayez « Réinitialiser » ou vérifiez les fichiers de données.")


def main() -> None:
    """Page."""
    st.set_page_config(page_title="CruiseOps Graph", layout="wide", initial_sidebar_state="expanded")
    init_state()
    ui_theme.inject(st.session_state["animations"])
    if not st.session_state["entered"]:
        ui_theme.intro_mode()
        intro.show()
        return
    try:
        sidebar()
        ctx, warning = build_context()
        ui_theme.title_bar(i18n_fr.PAGE_TITLES[st.session_state["page"]],
                           i18n_fr.PAGE_TITLES[st.session_state["page"]])
        header(ctx, warning)
    except weather.DataError as exc:
        st.error(str(exc))
        return
    except Exception as exc:  # last safety net
        log.info("Startup failed: %s: %s", type(exc).__name__, exc)
        st.error(f"Impossible de préparer les données ({type(exc).__name__}). "
                 "Vérifiez les fichiers du dossier data.")
        return
    pages = {"dashboard": dashboard, "ship": tabs_explore.ship_tab, "map": tabs_explore.map_tab,
             "graph": tabs_explore.graph_tab, "optimisation": tabs_analyse.optimisation_tab,
             "weather": tabs_analyse.weather_tab, "compare": tabs_extra.compare_tab,
             "sensitivity": tabs_extra.sensitivity_tab, "scenarios": tabs_analyse.scenarios_tab,
             "method": tabs_analyse.method_tab}
    safe(pages[st.session_state["page"]], ctx)


main()
