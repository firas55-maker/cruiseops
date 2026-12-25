"""Extra pages: calm vs storm comparison and sensitivity analysis."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src import apex, config, engine, i18n_fr, kpi, ui_theme, weather
from src.context import Context
from src.models import compliance, speed_opt
from src.tabs_explore import table

FR = kpi.fr


def bundle(ctx: Context, case: str) -> dict:
    """Plan, weather, alerts and totals of one weather case with the current parameters."""
    p, stamp = ctx.params, engine.file_stamp(case)
    solved = engine.solve_all(case, p["severity"], stamp, p["caps"], p["tol_h"], p["time_limit"], ctx.weights)
    stats = engine.weather_stats(case, p["severity"], stamp)
    result = solved["results"]["Personnalisé"]
    out = {"result": result, "stats": stats, "plan": result.plan}
    if result.ok:
        alerts = compliance.alerts(engine.check_compliance(ctx.repo, result.plan, stats), stats)
        out.update(alerts=alerts, tot=speed_opt.totals(result.plan, ctx.ship),
                   active=sum(a["level"] != "info" for a in alerts))
    return out


def compare_tab(ctx: Context) -> None:
    """Same parameters, calm weather against the extreme storm."""
    ui_theme.section("Calme contre tempête", "Mêmes paramètres, deux fichiers météo : ce que la tempête change au plan.")
    if "storm" not in weather.available_cases():
        st.warning("Le fichier de la tempête est absent. Créez-le (PowerShell, dossier cruiseops) :")
        st.code(config.STORM_COMMAND, language=None, wrap_lines=True)
        return
    calm, storm = bundle(ctx, "calm"), bundle(ctx, "storm")
    if not (calm["result"].ok and storm["result"].ok):
        st.warning("Un des deux plans est irréalisable avec ces paramètres : "
                   f"{storm['result'].message or calm['result'].message}")
        return
    rows = [("Carburant (t)", "fuel_t", 1), ("Coût (USD)", "cost_usd", 0), ("CO2 (t)", "co2_t", 0),
            ("Durée en mer (h)", "duration_h", 1), ("Confort (/100)", "comfort", 1)]
    frame = pd.DataFrame({"Indicateur": [r[0] for r in rows],
                          "Calme": [FR(calm["tot"][k], d) for _, k, d in rows],
                          "Tempête": [FR(storm["tot"][k], d) for _, k, d in rows],
                          "Écart": [FR(100 * (storm["tot"][k] / calm["tot"][k] - 1), 1) + " %" for _, k, d in rows]})
    frame.loc[len(frame)] = ["Alertes actives", str(calm["active"]), str(storm["active"]),
                             f"{storm['active'] - calm['active']:+d}"]
    frame.loc[len(frame)] = ["Hs max sur le parcours (m)", FR(calm["stats"]["hs_max"].max(), 2),
                             FR(storm["stats"]["hs_max"].max(), 2), ""]
    legs = list(calm["plan"]["leg_id"])
    slow = (calm["plan"]["speed"].to_numpy() - storm["plan"]["speed"].to_numpy())
    worst = int(slow.argmax())
    extra = storm["tot"]["fuel_t"] - calm["tot"]["fuel_t"]
    with ui_theme.card("Verdict : ce que la tempête change", warn=True):
        ui_theme.verdict([
            f"En tempête, le plan consomme {FR(abs(extra), 1)} t de {'plus' if extra >= 0 else 'moins'} "
            f"({FR(100 * abs(extra) / calm['tot']['fuel_t'], 1)} %) et le confort passe de "
            f"{FR(calm['tot']['comfort'], 1)} à {FR(storm['tot']['comfort'], 1)} sur 100.",
            f"Tronçon le plus ralenti : {legs[worst]} ({FR(slow[worst], 1)} nœuds de moins).",
            f"{storm['active']} alerte(s) active(s) en tempête contre {calm['active']} par temps calme."])
    left, right = st.columns([2, 3])
    with left:
        with ui_theme.card("Indicateurs"):
            table(frame)
    with right:
        with ui_theme.card("Vitesse optimisée par tronçon (nœuds)"):
            apex.chart(apex.grouped_bars(legs, [("Calme", calm["plan"]["speed"], "#20c997"),
                                                ("Tempête", storm["plan"]["speed"], "#dc3545")], "nœuds"), 280)
    one, two = st.columns(2)
    with one:
        with ui_theme.card("Hauteur de vagues moyenne (m)"):
            apex.chart(apex.grouped_bars(list(calm["stats"]["leg_id"]), [
                ("Calme", calm["stats"]["hs_mean"], "#20c997"), ("Tempête", storm["stats"]["hs_mean"], "#dc3545")], "m"), 280)
    with two:
        with ui_theme.card("Confort par tronçon (/100)"):
            apex.chart(apex.grouped_bars(legs, [("Calme", calm["plan"]["comfort"], "#20c997"),
                                                ("Tempête", storm["plan"]["comfort"], "#dc3545")], "/100"), 280)


@st.cache_data(show_spinner="Analyse de sensibilité...")
def _cost(case: str, stamp: float, caps: tuple, severity: float, tol_h: float, weights: tuple,
          overrides: tuple) -> dict | None:
    """Optimise with modified ship constants; totals of the resulting plan."""
    legs, ship = config.load_legs(), {**config.load_json("ship"), **dict(overrides)}
    stats = engine.weather_stats(case, severity, stamp)
    tables = speed_opt.build_tables(legs, stats, ship, dict(caps))
    result = speed_opt.solve(legs, tables, dict(weights), tol_h, 5.0)
    return speed_opt.totals(result.plan, ship) if result.ok else None


SENS = [("Constante k (consommation)", "k_fuel"), ("Vagues : coefficient a", "wave_a"),
        ("Vagues : exposant b", "wave_b"), ("Prix du carburant", "fuel_price_usd"),
        ("Prix du CO2 (ETS)", "ets_price_eur"), ("Sévérité météo", "severity"),
        ("Tolérance horaire", "tol_h")]


def sensitivity_tab(ctx: Context) -> None:
    """One-at-a-time +/-20 % on the main assumptions."""
    ui_theme.section("Analyse de sensibilité", "Chaque hypothèse varie de -20 % puis +20 %, les autres restent fixes ; "
                     "le plan est ré-optimisé à chaque fois.")
    p, ship = ctx.params, ctx.ship
    base_args = dict(case=p["case"], stamp=p["stamp"], caps=p["caps"], weights=ctx.weights)
    base = _cost(severity=p["severity"], tol_h=p["tol_h"], overrides=(), **base_args)
    if base is None:
        st.warning("Le plan de base est irréalisable : rien à comparer.")
        return
    labels, low, high, rows = [], [], [], []
    for label, key in SENS:
        values = []
        for factor in (0.8, 1.2):
            severity, tol, over = p["severity"], p["tol_h"], ()
            if key == "severity":
                severity *= factor
            elif key == "tol_h":
                tol *= factor
            else:
                over = ((key, ship[key] * factor),)
            values.append(_cost(severity=severity, tol_h=tol, overrides=over, **base_args))
        if None in values:
            continue
        deltas = [100 * (v["cost_usd"] / base["cost_usd"] - 1) for v in values]
        labels.append(label)
        low.append(deltas[0])
        high.append(deltas[1])
        rows.append({"Hypothèse": label, "Coût à -20 % (USD)": FR(values[0]["cost_usd"]),
                     "Coût à +20 % (USD)": FR(values[1]["cost_usd"]),
                     "Carburant -20 % / +20 % (t)": f"{FR(values[0]['fuel_t'], 1)} / {FR(values[1]['fuel_t'], 1)}",
                     "Confort -20 % / +20 %": f"{FR(values[0]['comfort'], 1)} / {FR(values[1]['comfort'], 1)}"})
    order = sorted(range(len(labels)), key=lambda i: -max(abs(low[i]), abs(high[i])))
    with ui_theme.card("Variation du coût total (base : " + FR(base["cost_usd"]) + " USD)"):
        apex.chart(apex.tornado([labels[i] for i in order], [low[i] for i in order],
                                [high[i] for i in order], "-20 %", "+20 %"), 380)
    with ui_theme.card("Détail"):
        table(pd.DataFrame(rows))
        st.caption("Lecture : plus la barre est longue, plus la conclusion dépend de cette hypothèse. "
                   "Les prix et la constante k changent le coût sans changer la vitesse optimale.")
