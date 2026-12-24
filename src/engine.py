"""Cached computations and data-source selection (no UI here)."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from src import config, scenarios, weather
from src.graph_repo import GraphError, GraphRepo
from src.local_repo import LocalRepo
from src.models import compliance, routing, speed_opt


@st.cache_resource(ttl=300, show_spinner=False)
def connect() -> tuple[object, str]:
    """(repository, warning). Falls back to local data with an explicit reason."""
    try:
        repo = GraphRepo()
        if not repo.is_seeded():
            repo.close()
            raise GraphError("La base Neo4j ne contient pas le graphe du projet : lancez "
                             "seed.ps1 (vérifiez aussi NEO4J_DATABASE dans .env).")
        return repo, ""
    except GraphError as exc:
        return LocalRepo(), str(exc)
    except Exception:  # any driver surprise must not show a traceback
        return LocalRepo(), "Connexion Neo4j impossible : vérifiez NEO4J_URI dans .env."


@st.cache_resource(show_spinner=False)
def local_repo() -> LocalRepo:
    """Local repository used if Neo4j fails during the session."""
    return LocalRepo()


def constraint_pack() -> tuple[object, str, pd.DataFrame]:
    """Repository in use, warning and Q7 result."""
    repo, warning = connect()
    try:
        return repo, warning, repo.run("q7_constraint_pack")
    except GraphError as exc:
        fallback = local_repo()
        return fallback, str(exc), fallback.run("q7_constraint_pack")


def file_stamp(case: str) -> float:
    """Modification time, so that a new weather file refreshes the cache."""
    path = weather.case_path(case)
    return path.stat().st_mtime if path.exists() else 0.0


@st.cache_data(show_spinner=False)
def weather_stats(case: str, severity: float, stamp: float) -> pd.DataFrame:
    """Per-leg weather of a case."""
    return weather.leg_stats(weather.load_case(case), config.load_legs(), severity)


def _tables(case: str, severity: float, stamp: float, caps: tuple):
    legs, ship = config.load_legs(), config.load_json("ship")
    stats = weather_stats(case, severity, stamp)
    return legs, ship, stats, speed_opt.build_tables(legs, stats, ship, dict(caps))


@st.cache_data(show_spinner="Optimisation en cours...")
def solve_all(case: str, severity: float, stamp: float, caps: tuple, tol_h: float,
              time_limit: float, weights: tuple) -> dict:
    """All scenarios for the current parameters."""
    legs, ship, stats, tables = _tables(case, severity, stamp, caps)
    results = scenarios.run_all(legs, stats, tables, ship, dict(weights), tol_h, time_limit)
    return {"results": results, "comparison": scenarios.comparison(results, ship)}


@st.cache_data(show_spinner="Calcul du front de Pareto...")
def pareto_fronts(case: str, severity: float, stamp: float, caps: tuple, tol_h: float,
                  time_limit: float) -> dict:
    """Epsilon-constraint sweeps."""
    legs, ship, _, tables = _tables(case, severity, stamp, caps)
    limit = min(time_limit, 2.0)
    return {other: speed_opt.pareto(legs, tables, ship, other, tol_h, limit)
            for other in ("comfort", "duration")}


@st.cache_data(show_spinner=False)
def route(case: str, severity: float, stamp: float, leg_id: str, speed: float) -> dict | None:
    """Model B for one leg."""
    legs = config.load_legs().set_index("leg_id", drop=False)
    field = weather.point_field(weather.load_case(case), legs.loc[leg_id], severity)
    return routing.optimise_route(leg_id, field, speed, config.load_json("ship"))


def check_compliance(repo, plan: pd.DataFrame, stats: pd.DataFrame) -> pd.DataFrame:
    """Model C through query Q8."""
    items = compliance.plan_parameters(plan, stats)
    if not items:
        return pd.DataFrame(columns=compliance.COLUMNS)
    try:
        return repo.run("q8_compliance_check", plan=items)
    except GraphError:
        return local_repo().run("q8_compliance_check", plan=items)
