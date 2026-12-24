"""Model B: weather-optimal routing of one leg (NetworkX, Dijkstra)."""
from __future__ import annotations

import math

import networkx as nx
import numpy as np
import pandas as pd

from src import config

OFFSETS_NM = [-40, -25, -12, 0, 12, 25, 40]

# Very coarse land polygons (lon, lat), good enough to forbid obvious crossings.
LAND = {
    "Corsica": [(8.55, 42.38), (8.75, 42.57), (9.30, 42.70), (9.35, 43.02), (9.47, 42.99),
                (9.56, 42.10), (9.28, 41.37), (8.78, 41.55), (8.57, 42.00)],
    "Sardinia": [(8.15, 40.95), (9.20, 41.26), (9.80, 40.55), (9.65, 39.15), (9.05, 39.22),
                 (8.60, 38.90), (8.38, 39.30), (8.38, 40.30)],
    "Sicily": [(12.45, 37.95), (13.40, 38.18), (15.60, 38.28), (15.10, 36.65), (14.50, 36.75),
               (12.65, 37.55)],
    "Mallorca": [(2.35, 39.55), (3.20, 39.95), (3.48, 39.72), (3.05, 39.27)],
    "Menorca": [(3.80, 40.05), (4.30, 39.95), (4.30, 39.80), (3.82, 39.92)],
    "Mainland FR-ES": [(0.0, 40.0), (2.1, 41.30), (3.30, 42.30), (3.05, 42.90), (4.0, 43.55),
                       (5.0, 43.33), (6.2, 43.02), (7.4, 43.72), (8.9, 44.42), (0.0, 44.5)],
    "Italy": [(9.9, 44.08), (10.5, 43.0), (11.1, 42.4), (12.6, 41.45), (14.0, 40.8),
              (15.9, 39.9), (16.5, 44.5), (9.9, 44.5)],
    "Tunisia": [(7.0, 36.9), (9.8, 37.35), (11.05, 37.08), (10.5, 36.4), (11.1, 35.2),
                (7.0, 35.2)],
}


def distance_nm(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Great-circle distance between (lon, lat) points."""
    p1, p2 = math.radians(a[1]), math.radians(b[1])
    h = (math.sin((p2 - p1) / 2) ** 2
         + math.cos(p1) * math.cos(p2) * math.sin(math.radians(b[0] - a[0]) / 2) ** 2)
    return 2 * 3440.065 * math.asin(math.sqrt(h))


def _inside(point: tuple[float, float], polygon: list[tuple[float, float]]) -> bool:
    x, y = point
    inside = False
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1]):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def crosses_land(a: tuple[float, float], b: tuple[float, float]) -> bool:
    """Sample the segment and test every sample against the polygons."""
    for f in np.linspace(0, 1, 25):
        point = (a[0] + f * (b[0] - a[0]), a[1] + f * (b[1] - a[1]))
        if any(_inside(point, poly) for poly in LAND.values()):
            return True
    return False


def hs_at(point: tuple[float, float], field: pd.DataFrame) -> float:
    """Inverse-distance interpolation of Hs from the sampling points."""
    dist = np.array([distance_nm(point, (x, y)) for x, y in zip(field.lon, field.lat)])
    weight = 1.0 / np.maximum(dist, 1.0) ** 2
    return float((weight * field["wave_height"].to_numpy()).sum() / weight.sum())


def _stations(line: list[tuple[float, float]], step_nm: float = 30.0) -> list[tuple]:
    """Densify the reference polyline; each station has its unit normal."""
    points = [line[0]]
    for a, b in zip(line[:-1], line[1:]):
        n = max(1, int(round(distance_nm(a, b) / step_nm)))
        points += [(a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
                   for k in range(1, n + 1)]
    out = []
    for i, p in enumerate(points):
        a, b = points[max(i - 1, 0)], points[min(i + 1, len(points) - 1)]
        cos = math.cos(math.radians(p[1]))
        dx, dy = (b[0] - a[0]) * cos, b[1] - a[1]
        norm = math.hypot(dx, dy) or 1.0
        out.append((p, (-dy / norm, dx / norm, cos)))
    return out


def build_graph(line, field: pd.DataFrame) -> tuple[nx.Graph, int]:
    """Lattice of waypoints around the reference route."""
    stations = _stations(line)
    graph = nx.Graph()
    last = len(stations) - 1
    previous: list = []
    for i, (p, (nx_, ny_, cos)) in enumerate(stations):
        current = []
        for off in ([0] if i in (0, last) else OFFSETS_NM):
            pos = (p[0] + nx_ * off / 60 / cos, p[1] + ny_ * off / 60)
            if off and any(_inside(pos, poly) for poly in LAND.values()):
                continue
            graph.add_node((i, off), pos=pos, hs=hs_at(pos, field))
            current.append((i, off))
        for u in previous:
            for v in current:
                a, b = graph.nodes[u]["pos"], graph.nodes[v]["pos"]
                reference = u[1] == 0 and v[1] == 0
                if abs(u[1] - v[1]) > 15 or (not reference and crosses_land(a, b)):
                    continue
                length = distance_nm(a, b)
                hs = (graph.nodes[u]["hs"] + graph.nodes[v]["hs"]) / 2
                penalty = 1 + 0.35 * hs ** 2 / config.COMFORT_HS_M
                graph.add_edge(u, v, length=length, hs=hs, weight=length * penalty)
        previous = current
    return graph, last


def _measure(graph: nx.Graph, path: list) -> dict:
    edges = [graph.edges[u, v] for u, v in zip(path[:-1], path[1:])]
    length = sum(e["length"] for e in edges)
    return {"nm": length, "hs": sum(e["hs"] * e["length"] for e in edges) / length,
            "line": [graph.nodes[n]["pos"] for n in path]}


def optimise_route(leg_id: str, field: pd.DataFrame, speed_kn: float, ship: dict) -> dict | None:
    """Compare the reference route with the weather-optimal route."""
    if field.empty:
        return None
    graph, last = build_graph(config.leg_waypoints(leg_id), field)
    try:
        best_path = nx.dijkstra_path(graph, (0, 0), (last, 0), weight="weight")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None
    direct = _measure(graph, [(i, 0) for i in range(last + 1)])
    best = _measure(graph, best_path)

    def fuel(route: dict) -> float:
        resistance = 1 + ship["wave_a"] * route["hs"] ** ship["wave_b"]
        return ship["k_fuel"] * speed_kn ** 2 * route["nm"] * resistance

    return {"direct": direct, "optimal": best, "extra_nm": best["nm"] - direct["nm"],
            "avoided_hs": direct["hs"] - best["hs"], "fuel_delta_t": fuel(best) - fuel(direct)}
