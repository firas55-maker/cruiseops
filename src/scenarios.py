"""Named scenarios S1..S4 plus the custom one."""
from __future__ import annotations

import pandas as pd

from src.models import speed_opt

PRESETS: dict[str, dict[str, float] | None] = {
    "S1 Référence": None,
    "S2 Économie carburant": {"fuel": 0.7, "ets": 0.3},
    "S3 Confort passagers": {"comfort": 0.9, "safety": 0.1},
    "S4 Équilibré": {c: 0.2 for c in speed_opt.CRITERIA},
}


def run_all(legs, weather, tables, ship, custom: dict, tol_h: float,
            time_limit: float) -> dict[str, speed_opt.Result]:
    """Solve every scenario on the same weather."""
    results = {}
    for name, weights in {**PRESETS, "Personnalisé": custom}.items():
        if weights is None:
            results[name] = speed_opt.reference_plan(legs, weather, ship)
        else:
            results[name] = speed_opt.solve(legs, tables, weights, tol_h, time_limit)
    return results


def comparison(results: dict, ship: dict) -> pd.DataFrame:
    """Indicators and deltas against the reference."""
    rows = []
    reference = speed_opt.totals(results["S1 Référence"].plan, ship)
    for name, result in results.items():
        if result.plan.empty:
            continue
        tot = speed_opt.totals(result.plan, ship)
        rows.append({
            "scenario": name, **tot,
            "fuel_saved_pct": 100 * (1 - tot["fuel_t"] / reference["fuel_t"]),
            "co2_saved_t": reference["co2_t"] - tot["co2_t"],
            "extra_min": 60 * (tot["duration_h"] - reference["duration_h"]),
            "comfort_gain": tot["comfort"] - reference["comfort"],
        })
    return pd.DataFrame(rows)
