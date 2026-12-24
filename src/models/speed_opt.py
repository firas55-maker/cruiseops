"""Model A: speed / consumption / schedule trade-off with OR-Tools CP-SAT."""
from __future__ import annotations

import time
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from ortools.sat.python import cp_model

from src import config

CRITERIA = ["fuel", "ets", "duration", "comfort", "safety"]
SCALE = 10_000_000
SPEEDS10 = np.arange(100, 231)  # 10.0 .. 23.0 kn in tenths


@dataclass
class Result:
    """Outcome of one solve."""

    status: str
    message: str = ""
    plan: pd.DataFrame = field(default_factory=pd.DataFrame)
    solve_s: float = 0.0

    @property
    def ok(self) -> bool:
        """True when a plan is available."""
        return self.status in ("OPTIMAL", "FEASIBLE") and not self.plan.empty


def comfort_score(hs: float, speed: np.ndarray | float, hours: np.ndarray | float):
    """Passenger comfort 0..100 (motion dose, vibration, rough-sea speed)."""
    dose = 0.5 * max(0.0, hs - 1.5) * np.sqrt(np.asarray(hours) / 12.0)
    vibration = np.maximum(0.0, np.asarray(speed) - 18.0) / 3.0
    slamming = max(0.0, hs - config.COMFORT_HS_M) * np.maximum(0.0, np.asarray(speed) - 15.0) / 5.0
    return 100.0 * np.exp(-dose - vibration - slamming)


def risk_index(hs_max: float, gust_max: float, speed: np.ndarray, v_max: float):
    """Safety penalty: closeness to hard limits, amplified by speed."""
    sea = np.clip((hs_max - 1.5) / (config.HARD_HS_M - 1.5), 0, 1.5)
    wind = np.clip((gust_max - 20.0) / (config.HARD_GUST_KN - 20.0), 0, 1.5)
    return 50.0 * (sea + wind) * (speed / v_max) ** 2


def leg_values(speed, minutes, weather: pd.Series, ship: dict) -> dict:
    """Fuel, cost, CO2, comfort and risk of a leg for given speed(s)."""
    hours = np.asarray(minutes) / 60.0
    resistance = 1.0 + ship["wave_a"] * weather["hs_mean"] ** ship["wave_b"]
    fuel = ship["k_fuel"] * np.asarray(speed) ** 3 * hours * resistance
    co2 = ship["co2_factor"] * fuel
    ets_eur = co2 * ship["ets_price_eur"] * ship["ets_share"]
    fuel_usd = fuel * ship["fuel_price_usd"]
    return {
        "fuel_t": fuel, "co2_t": co2, "fuel_usd": fuel_usd,
        "ets_usd": ets_eur * ship["eur_usd"],
        "cost_usd": fuel_usd + ets_eur * ship["eur_usd"], "hours": hours,
        "comfort": comfort_score(weather["hs_p90"], speed, hours),
        "risk": risk_index(weather["hs_max"], weather["gust_max"], np.asarray(speed), ship["v_max"]),
    }


def build_tables(legs: pd.DataFrame, weather: pd.DataFrame, ship: dict,
                 caps: dict[str, float]) -> list[dict]:
    """Candidate values of every allowed speed, one table per leg."""
    stats = weather.set_index("leg_id")
    tables = []
    for leg in legs.itertuples():
        cap = min(ship["v_max"], caps.get(leg.leg_id, ship["v_max"]))
        s10 = SPEEDS10[(SPEEDS10 >= round(ship["v_min"] * 10)) & (SPEEDS10 <= int(cap * 10 + 1e-6))]
        d10 = int(round(leg.distance_nm * 10))
        minutes = (d10 * 60 + s10 - 1) // s10  # integer ceiling, never optimistic
        values = leg_values(s10 / 10.0, minutes, stats.loc[leg.leg_id], ship)
        values.update({"speed": s10 / 10.0, "minutes": minutes,
                       "duration": minutes.astype(float),
                       "fuel": values["fuel_usd"], "ets": values["ets_usd"],
                       "discomfort": 100.0 - values["comfort"], "safety": values["risk"]})
        tables.append(values)
    return tables


def criterion_key(name: str) -> str:
    """Column holding the value to minimise for a criterion."""
    return "discomfort" if name == "comfort" else name


def normalise_weights(weights: dict[str, float]) -> dict[str, float]:
    """Weights summing to 1 (equal weights if all are zero)."""
    total = sum(max(0.0, weights.get(c, 0.0)) for c in CRITERIA)
    if total <= 0:
        return {c: 1 / len(CRITERIA) for c in CRITERIA}
    return {c: max(0.0, weights.get(c, 0.0)) / total for c in CRITERIA}


def _coefficients(tables: list[dict], weights: dict[str, float]) -> list[np.ndarray]:
    """Integer objective coefficient of every (leg, speed)."""
    coefs = [np.zeros(len(t["speed"])) for t in tables]
    for name in CRITERIA:
        key = criterion_key(name)
        weight = weights[name] + (0.001 if name == "fuel" else 0.0)  # tie-break
        low = [t[key].min() if len(t[key]) else 0.0 for t in tables]
        span = sum((t[key].max() - lo) if len(t[key]) else 0.0 for t, lo in zip(tables, low))
        if span <= 1e-9:
            continue
        for i, table in enumerate(tables):
            coefs[i] += weight * (table[key] - low[i]) / span
    return [np.rint(c * SCALE).astype(np.int64) for c in coefs]


def _schedule_constraints(model, legs, tables, picks, tol_min: int, min_stay_min: int):
    """Departure/arrival variables and their time windows."""
    deps, arrs, deviations = [], [], []
    for i, leg in enumerate(legs.itertuples()):
        dep = model.new_int_var(leg.pub_dep_min - tol_min, leg.pub_dep_min + tol_min, f"d{i}")
        arr = model.new_int_var(0, leg.pub_arr_min + tol_min, f"a{i}")
        sailing = sum(int(m) * x for m, x in zip(tables[i]["minutes"], picks[i]))
        model.add(arr == dep + sailing)
        if arrs:
            model.add(dep >= arrs[-1] + min_stay_min)
        dev = model.new_int_var(0, tol_min, f"e{i}")
        model.add_abs_equality(dev, dep - leg.pub_dep_min)
        deps.append(dep)
        arrs.append(arr)
        deviations.append(dev)
    return deps, arrs, deviations


def diagnose(legs: pd.DataFrame, tables: list[dict], tol_h: float) -> str:
    """French explanation of the likely cause of infeasibility."""
    for leg, table in zip(legs.itertuples(), tables):
        if not len(table["minutes"]):
            return (f"Tronçon {leg.leg_id} : le plafond de vitesse est sous la vitesse minimale. "
                    "Relâchez la limite réglementaire.")
        window_min = leg.pub_arr_min - leg.pub_dep_min + 2 * round(tol_h * 60)
        fastest = int(table["minutes"].min())
        if fastest > window_min:
            return (f"Tronçon {leg.leg_id} ({leg._3} - {leg.to}) : il faut au moins "
                    f"{fastest / 60:.1f} h à {table['speed'].max():.1f} nœuds, mais la fenêtre "
                    f"n'en laisse que {window_min / 60:.1f}. Augmentez la tolérance, avancez le "
                    "départ ou relâchez le plafond de vitesse.")
    return ("L'enchaînement des escales est impossible (durée d'escale minimale). "
            "Augmentez la tolérance horaire.")


def _extract(legs, tables, picks, deps, arrs, solver) -> pd.DataFrame:
    """Solution -> one row per leg."""
    rows = []
    for i, leg in enumerate(legs.itertuples()):
        j = next(k for k, x in enumerate(picks[i]) if solver.value(x))
        row = {key: float(tables[i][key][j]) for key in
               ("speed", "fuel_t", "co2_t", "fuel_usd", "ets_usd", "cost_usd",
                "hours", "comfort", "risk")}
        dep, arr = solver.value(deps[i]), solver.value(arrs[i])
        row.update({"leg_id": leg.leg_id, "from": leg._3, "to": leg.to,
                    "distance_nm": leg.distance_nm, "dep_min": dep, "arr_min": arr,
                    "dep": config.from_minutes(dep), "arr": config.from_minutes(arr)})
        rows.append(row)
    return pd.DataFrame(rows)


def solve(legs: pd.DataFrame, tables: list[dict], weights: dict[str, float], tol_h: float = 1.0,
          time_limit: float = 10.0, limit: tuple[str, float] | None = None,
          min_stay_h: float = config.MIN_STAY_H) -> Result:
    """Solve model A. `limit` = (criterion, upper bound) for epsilon-constraint."""
    started = time.perf_counter()
    if legs.empty or any(not len(t["speed"]) for t in tables):
        message = "Aucun tronçon à optimiser." if legs.empty else diagnose(legs, tables, tol_h)
        return Result("INFEASIBLE", message)
    model = cp_model.CpModel()
    picks = [[model.new_bool_var(f"x{i}_{k}") for k in range(len(t["speed"]))]
             for i, t in enumerate(tables)]
    for row in picks:
        model.add_exactly_one(row)
    deps, arrs, devs = _schedule_constraints(
        model, legs, tables, picks, round(tol_h * 60), round(min_stay_h * 60))
    if limit:
        key = criterion_key(limit[0])
        scale = 1 if key == "duration" else 1000  # minutes are already integers
        model.add(sum(int(round(v * scale)) * x for table, row in zip(tables, picks)
                      for v, x in zip(table[key], row)) <= int(limit[1] * scale))
    coefs = _coefficients(tables, normalise_weights(weights))
    model.minimize(sum(int(c) * x for cs, row in zip(coefs, picks) for c, x in zip(cs, row))
                   + sum(devs))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(time_limit)
    solver.parameters.random_seed = config.SEED
    solver.parameters.num_workers = 1
    solver.parameters.linearization_level = 2
    code = solver.solve(model)
    elapsed = time.perf_counter() - started
    if code in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        status = "OPTIMAL" if code == cp_model.OPTIMAL else "FEASIBLE"
        return Result(status, "", _extract(legs, tables, picks, deps, arrs, solver), elapsed)
    if code == cp_model.INFEASIBLE:
        return Result("INFEASIBLE", diagnose(legs, tables, tol_h), solve_s=elapsed)
    return Result("UNKNOWN", "Temps de calcul insuffisant : augmentez la limite du solveur.",
                  solve_s=elapsed)


def reference_plan(legs: pd.DataFrame, weather: pd.DataFrame, ship: dict) -> Result:
    """Scenario S1: published schedule at the required speed, no optimisation."""
    stats = weather.set_index("leg_id")
    rows = []
    for leg in legs.itertuples():
        minutes = leg.pub_arr_min - leg.pub_dep_min
        speed = leg.distance_nm / (minutes / 60)
        values = leg_values(speed, minutes, stats.loc[leg.leg_id], ship)
        row = {k: float(v) for k, v in values.items()}
        row.update({"speed": speed, "leg_id": leg.leg_id, "from": leg._3, "to": leg.to,
                    "distance_nm": leg.distance_nm, "dep_min": leg.pub_dep_min,
                    "arr_min": leg.pub_arr_min, "dep": leg.pub_dep, "arr": leg.pub_arr})
        rows.append(row)
    return Result("REFERENCE", "", pd.DataFrame(rows))


def totals(plan: pd.DataFrame, ship: dict) -> dict[str, float]:
    """Headline indicators of a plan."""
    if plan.empty:
        return {}
    cost = plan["cost_usd"].sum()
    return {"fuel_t": plan["fuel_t"].sum(), "cost_usd": cost, "cost_eur": cost / ship["eur_usd"],
            "co2_t": plan["co2_t"].sum(), "duration_h": plan["hours"].sum(),
            "comfort": plan["comfort"].mean(), "risk": plan["risk"].mean()}


def non_dominated(points: pd.DataFrame, minimise: str, other: str, sense: int) -> pd.DataFrame:
    """Keep Pareto-efficient rows. sense=+1 minimise `other`, -1 maximise it."""
    if points.empty:
        return points
    ordered = points.assign(_o=points[other] * sense).sort_values([minimise, "_o"])
    best, keep = np.inf, []
    for index, row in ordered.iterrows():
        if row["_o"] < best - 1e-6:
            keep.append(index)
            best = row["_o"]
    return points.loc[keep].reset_index(drop=True)


def pareto(legs: pd.DataFrame, tables: list[dict], ship: dict, other: str,
           tol_h: float = 1.0, time_limit: float = 2.0, steps: int = 15) -> pd.DataFrame:
    """Epsilon-constraint sweep: minimise cost under a bound on `other`."""
    cheap_w = {"fuel": 1.0, "ets": 1.0}
    cheap = solve(legs, tables, cheap_w, tol_h, time_limit)
    best = solve(legs, tables, {other: 1.0}, tol_h, time_limit)
    if not (cheap.ok and best.ok):
        return pd.DataFrame()
    key = criterion_key(other)

    def value(result: Result) -> float:
        if other == "comfort":
            return float((100 - result.plan["comfort"]).sum())
        return float(result.plan["hours"].sum() * 60)

    rows = []
    bounds = np.linspace(value(best), value(cheap), steps)
    for bound in bounds:
        res = solve(legs, tables, cheap_w, tol_h, time_limit, limit=(key, float(bound) + 0.01))
        if res.ok:
            tot = totals(res.plan, ship)
            rows.append({"cost_usd": tot["cost_usd"], "comfort": tot["comfort"],
                         "duration_h": tot["duration_h"]})
    column, sense = ("comfort", -1) if other == "comfort" else ("duration_h", 1)
    front = non_dominated(pd.DataFrame(rows), "cost_usd", column, sense)
    return front.sort_values("cost_usd").reset_index(drop=True)
