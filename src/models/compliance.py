"""Model C: every (leg, regulation) pair is OK, ADVISORY or VIOLATION."""
from __future__ import annotations

import pandas as pd

from src import config

COLUMNS = ["leg_id", "code", "name", "kind", "status", "margin", "hypothesis"]


def plan_parameters(plan: pd.DataFrame, weather: pd.DataFrame) -> list[dict]:
    """Candidate speed plan in the shape expected by query Q8."""
    if plan.empty:
        return []
    hs = weather.set_index("leg_id")["hs_p90"]

    def clock(moment) -> float:
        return moment.hour + moment.minute / 60

    return [{"leg_id": r.leg_id, "speed": float(r.speed), "hs": float(hs[r.leg_id]),
             "dep_h": float(clock(r.dep)), "arr_h": float(clock(r.arr))}
            for r in plan.itertuples()]


def evaluate(kind: str, limit: float, item: dict) -> tuple[str, float | None]:
    """Status and margin of one regulation for one leg (mirrors q8.cypher)."""
    if kind in ("speed_cap", "advisory_speed"):
        margin = limit - item["speed"]
        bad = "VIOLATION" if kind == "speed_cap" else "ADVISORY"
        return ("OK" if margin >= -1e-9 else bad), margin
    if kind == "hs_limit":
        margin = limit - item["hs"]
        return ("OK" if margin >= -1e-9 else "VIOLATION"), margin
    if kind == "quiet_hours":
        margin = min(min(item["dep_h"], item["arr_h"]) - 6.0,
                     22.0 - max(item["dep_h"], item["arr_h"]))
        return ("OK" if margin >= -1e-9 else "VIOLATION"), margin
    return "OK", None  # fuel sulphur and ETS: covered by modelling assumptions


def alerts(compliance: pd.DataFrame, weather: pd.DataFrame) -> list[dict]:
    """Alerts (critique / attention / info) from weather and model C."""
    out: list[dict] = []
    for w in weather.itertuples():
        if w.hs_max > config.HARD_HS_M:
            out.append(_alert("critique", w.leg_id, f"Hs max {_fr(w.hs_max)} m au-dessus de 4 m"))
        elif w.hs_max > config.COMFORT_HS_M:
            out.append(_alert("attention", w.leg_id,
                              f"Hs max {_fr(w.hs_max)} m au-dessus du seuil de confort 2,5 m"))
        if w.gust_max > config.HARD_GUST_KN:
            out.append(_alert("critique", w.leg_id,
                              f"Rafales {w.gust_max:.0f} nœuds au-dessus de 35 nœuds"))
    for row in compliance.itertuples() if not compliance.empty else []:
        if row.status == "VIOLATION":
            out.append(_alert("critique", row.leg_id,
                              f"Non-respect : {row.name} (marge {_fr(row.margin)})"))
        elif row.status == "ADVISORY":
            out.append(_alert("info", row.leg_id, f"Conseil non suivi : {row.name}"))
    order = {"critique": 0, "attention": 1, "info": 2}
    return sorted(out, key=lambda a: (order[a["level"]], a["leg_id"]))


def _fr(value: float) -> str:
    return f"{value:.2f}".replace(".", ",")


def _alert(level: str, leg_id: str, text: str) -> dict:
    return {"level": level, "leg_id": leg_id, "text": text}
