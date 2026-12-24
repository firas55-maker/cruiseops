"""Builds the knowledge-graph content from the data files (used by seed and local mode)."""
from __future__ import annotations

import json

from src import config, weather

SENSITIVE_HS_DEFAULT = config.COMFORT_HS_M


def zone_of(lon: float, lat: float, zones: list[dict]) -> str:
    """First zone (file order) whose bounding box holds the point."""
    for z in zones:
        if z["lon_min"] <= lon <= z["lon_max"] and z["lat_min"] <= lat <= z["lat_max"]:
            return z["name"]
    raise ValueError(f"Point hors zones : {lon}, {lat}")


def _zone_nodes(zones: list[dict], points) -> list[dict]:
    """Zone nodes with per-case weather aggregates."""
    nodes = {z["name"]: {"key": z["name"], "name": z["name"], "bbox": [
        z["lon_min"], z["lat_min"], z["lon_max"], z["lat_max"]]} for z in zones}
    for case in weather.available_cases():
        data = weather.load_case(case)
        data["zone"] = [zone_of(x, y, zones) for x, y in zip(data.lon, data.lat)]
        agg = data.groupby("zone").agg(hs_mean=("wave_height", "mean"),
                                       hs_max=("wave_height", "max"),
                                       wind_mean=("wind_speed_10m", "mean"))
        for name, row in agg.iterrows():
            for column, value in row.items():
                nodes[name][f"{column}_{case}"] = round(float(value), 3)
    used = {zone_of(p.lon, p.lat, zones) for p in points.itertuples()}
    return [node for name, node in nodes.items() if name in used]


def _leg_nodes() -> list[dict]:
    """Leg nodes."""
    return [{
        "key": leg.leg_id, "id": leg.leg_id, "order": int(leg.order),
        "distance_nm": float(leg.distance_nm), "pub_dep": leg.pub_dep.isoformat(),
        "pub_arr": leg.pub_arr.isoformat(), "avail_h": float(leg.avail_h),
        "waypoints": json.dumps(config.leg_waypoints(leg.leg_id)),
        "from_port": leg._3, "to_port": leg.to,
    } for leg in config.load_legs().itertuples()]


def build_payload() -> dict:
    """All nodes (by label) and relationships of the project."""
    ship, ports = config.load_json("ship"), config.load_json("ports")
    zones, regs = config.load_json("zones"), config.load_json("regulations")
    points = config.load_points()
    ship_node = {k: v for k, v in ship.items() if not k.startswith("_")}
    nodes = {
        "Ship": [{"key": ship["name"], **ship_node}],
        "Port": [{"key": p["name"], **p} for p in ports],
        "Route": [{"key": "MSC-BCN-7N", "name": "Barcelone A/R 7 nuits"}],
        "Leg": _leg_nodes(),
        "WeatherZone": _zone_nodes(zones, points),
        "Regulation": [{"key": r["code"], **{k: v for k, v in r.items()
                                           if k not in ("zones", "ports", "legs")}} for r in regs],
    }
    used = {z["key"] for z in nodes["WeatherZone"]}
    rels: list[dict] = []

    def link(kind, a, a_key, b, b_key, **props):
        rels.append({"type": kind, "from_label": a, "from_key": a_key,
                     "to_label": b, "to_key": b_key, "props": props})

    link("SAILS", "Ship", ship["name"], "Route", "MSC-BCN-7N")
    for leg in nodes["Leg"]:
        link("HAS_LEG", "Route", "MSC-BCN-7N", "Leg", leg["key"], order=leg["order"])
        link("DEPARTS_FROM", "Leg", leg["key"], "Port", leg["from_port"])
        link("ARRIVES_AT", "Leg", leg["key"], "Port", leg["to_port"])
        mine = points[points.leg_id == leg["key"]]
        names = [zone_of(p.lon, p.lat, zones) for p in mine.itertuples()]
        for name in sorted(set(names)):
            link("CROSSES", "Leg", leg["key"], "WeatherZone", name,
                 share_pct=round(100 * names.count(name) / len(names), 1))
    for r in regs:
        link("SUBJECT_TO", "Ship", ship["name"], "Regulation", r["code"])
        for label, targets in (("WeatherZone", r["zones"]), ("Port", r["ports"]),
                               ("Leg", r["legs"])):
            for target in targets:
                if label != "WeatherZone" or target in used:
                    link("APPLIES_TO", "Regulation", r["code"], label, target)
    return {"nodes": nodes, "rels": rels}
