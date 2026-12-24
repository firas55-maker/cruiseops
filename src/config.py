"""Paths, constants and static data loading."""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
PROCESSED = DATA / "processed"
QUERIES = ROOT / "queries"
PROJECT = "cruiseops"

UTC_OFFSET_H = 2  # CEST
ORIGIN_LOCAL = datetime(2026, 6, 28)  # minute 0 of the schedule (local time)
COMFORT_HS_M = 2.5
HARD_HS_M = 4.0
HARD_GUST_KN = 35.0
MIN_STAY_H = 7
SEED = 42

CASE_FILES = {"calm": "weather_calm.csv", "storm": "weather_storm_extreme.csv"}
STORM_COMMAND = (
    ".venv\\Scripts\\python scripts\\download_weather.py fetch "
    "--case storm_extreme --start 2024-12-19 --end 2024-12-26"
)
CALM_COMMAND = (
    "python scripts/download_weather.py fetch --case calm "
    "--start 2026-06-28 --end 2026-07-05"
)

# Published schedule, local time: (leg, from, to, departure, arrival)
SCHEDULE = [
    ("L1", "Barcelona", "Marseille", "2026-06-28 18:00", "2026-06-29 09:00"),
    ("L2", "Marseille", "Livorno", "2026-06-29 17:00", "2026-06-30 09:00"),
    ("L3", "Livorno", "Cagliari", "2026-06-30 17:00", "2026-07-01 09:00"),
    ("L4", "Cagliari", "Palermo", "2026-07-01 17:00", "2026-07-02 09:00"),
    ("L5", "Palermo", "Valletta", "2026-07-02 17:00", "2026-07-03 09:00"),
    ("L6", "Valletta", "Barcelona", "2026-07-03 17:00", "2026-07-05 09:00"),
]
LEG_IDS = [row[0] for row in SCHEDULE]
# Display-only waypoints so that drawn lines do not cut across land.
EXTRA_WAYPOINTS = {("L5", 0): (12.25, 38.06)}


def load_json(name: str) -> Any:
    """Load data/<name>.json."""
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


def to_minutes(moment: datetime) -> int:
    """Local datetime -> minutes since the schedule origin."""
    return int((moment - ORIGIN_LOCAL).total_seconds() // 60)


def from_minutes(minutes: int) -> datetime:
    """Minutes since the origin -> local datetime."""
    return ORIGIN_LOCAL + timedelta(minutes=int(minutes))


def local_to_utc(moment: datetime) -> datetime:
    """Schedule (CEST) -> UTC."""
    return moment - timedelta(hours=UTC_OFFSET_H)


def load_legs() -> pd.DataFrame:
    """Legs with distances (legs.csv) and the published schedule."""
    dist = pd.read_csv(PROCESSED / "legs.csv").set_index("leg_id")["distance_nm"]
    rows = []
    for order, (leg, origin, dest, dep, arr) in enumerate(SCHEDULE, start=1):
        d, a = datetime.fromisoformat(dep), datetime.fromisoformat(arr)
        avail = (a - d).total_seconds() / 3600
        rows.append({
            "leg_id": leg, "order": order, "from": origin, "to": dest,
            "distance_nm": float(dist[leg]), "pub_dep": d, "pub_arr": a,
            "pub_dep_min": to_minutes(d), "pub_arr_min": to_minutes(a),
            "avail_h": avail, "required_kn": float(dist[leg]) / avail,
        })
    return pd.DataFrame(rows)


def load_points() -> pd.DataFrame:
    """Weather sampling points."""
    return pd.read_csv(PROCESSED / "legs_points.csv")


def leg_waypoints(leg_id: str) -> list[tuple[float, float]]:
    """(lon, lat) polyline: departure port, sampling points, arrival port."""
    ports = {p["name"]: (p["lon"], p["lat"]) for p in load_json("ports")}
    row = next(r for r in SCHEDULE if r[0] == leg_id)
    pts = load_points()
    line = [ports[row[1]]]
    for p in pts[pts.leg_id == leg_id].itertuples():
        line.append((float(p.lon), float(p.lat)))
        extra = EXTRA_WAYPOINTS.get((leg_id, int(p.point_idx)))
        if extra:
            line.append(extra)
    line.append(ports[row[2]])
    return line
