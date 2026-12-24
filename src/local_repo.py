"""Local fallback: same query names and columns as the Neo4j repository."""
from __future__ import annotations

import pandas as pd

from src import config, graph_data
from src.models.compliance import evaluate


class LocalRepo:
    """Answers the 8 named queries from the JSON/CSV files."""

    source = "local"

    def __init__(self) -> None:
        payload = graph_data.build_payload()
        self.nodes = {label: {n["key"]: n for n in items}
                      for label, items in payload["nodes"].items()}
        self.rels = payload["rels"]
        self.ship = next(iter(self.nodes["Ship"].values()))

    def _targets(self, kind: str, key: str) -> list[str]:
        return [r["to_key"] for r in self.rels if r["type"] == kind and r["from_key"] == key]

    def _regulations(self, leg_id: str) -> list[dict]:
        """Regulations applying to a leg, its zones or its ports."""
        reach = {("Leg", leg_id)}
        reach |= {("WeatherZone", z) for z in self._targets("CROSSES", leg_id)}
        reach |= {("Port", p) for p in self._targets("DEPARTS_FROM", leg_id)
                  + self._targets("ARRIVES_AT", leg_id)}
        codes = {r["from_key"] for r in self.rels
                 if r["type"] == "APPLIES_TO" and (r["to_label"], r["to_key"]) in reach}
        return [self.nodes["Regulation"][c] for c in sorted(codes)]

    def q1_ship_card(self) -> list[dict]:
        keys = ["name", "imo", "loa", "beam", "draft", "gt", "pax", "v_service",
                "v_max", "v_min", "k_fuel"]
        return [{k: self.ship[k] for k in keys}]

    def q2_compatible_ports(self) -> list[dict]:
        rows = [{"port": p["name"], "scheduled": p["scheduled"], "max_draft": p["max_draft"],
                 "max_loa": p["max_loa"], "compatible": p["max_draft"] >= self.ship["draft"]
                 and p["max_loa"] >= self.ship["loa"]} for p in self.nodes["Port"].values()]
        return sorted(rows, key=lambda r: (not r["scheduled"], r["port"]))

    def q3_route_legs(self) -> list[dict]:
        return [{"leg_order": n["order"], "leg_id": n["id"], "from_port": n["from_port"],
                 "to_port": n["to_port"], "distance_nm": n["distance_nm"], "avail_h": n["avail_h"]}
                for n in sorted(self.nodes["Leg"].values(), key=lambda x: x["order"])]

    def q4_leg_regulations(self, leg_id: str | None = None) -> list[dict]:
        keys = ["code", "name", "type", "kind", "limit_value", "hypothesis"]
        legs = [leg_id] if leg_id else config.LEG_IDS
        return [{"leg_id": leg, **{k: r[k] for k in keys}}
                for leg in legs for r in self._regulations(leg)]

    def q5_leg_zones(self, leg_id: str | None = None) -> list[dict]:
        rows = []
        for rel in self.rels:
            if rel["type"] != "CROSSES" or (leg_id and rel["from_key"] != leg_id):
                continue
            zone = self.nodes["WeatherZone"][rel["to_key"]]
            rows.append({"leg_id": rel["from_key"], "zone": zone["name"],
                         "share_pct": rel["props"]["share_pct"],
                         **{k: zone.get(k) for k in ("hs_mean_calm", "hs_max_calm",
                                                     "wind_mean_calm")}})
        return sorted(rows, key=lambda r: (r["leg_id"], r["zone"]))

    def q6_sensitive_zones(self, hs_threshold: float = config.COMFORT_HS_M) -> list[dict]:
        rows = []
        for key, zone in self.nodes["WeatherZone"].items():
            caps = [self.nodes["Regulation"][r["from_key"]]["speed_cap_kn"] for r in self.rels
                    if r["type"] == "APPLIES_TO" and r["to_key"] == key]
            caps = [c for c in caps if c is not None]
            peak = max(zone.get("hs_max_calm") or 0, zone.get("hs_max_storm") or 0)
            if peak > hs_threshold or caps:
                rows.append({"zone": key, "hs_max": peak,
                             "speed_cap_kn": min(caps) if caps else None})
        return sorted(rows, key=lambda r: r["zone"])

    def q7_constraint_pack(self) -> list[dict]:
        rows = []
        for leg in self.q3_route_legs():
            regs = self._regulations(leg["leg_id"])
            caps = [r["speed_cap_kn"] for r in regs if r["speed_cap_kn"] is not None]
            hs = [r["limit_value"] for r in regs if r["kind"] == "hs_limit"]
            a, b = self.nodes["Port"][leg["from_port"]], self.nodes["Port"][leg["to_port"]]
            rows.append({"leg_id": leg["leg_id"], "speed_cap_kn": min(caps) if caps else None,
                         "hs_limit": min(hs) if hs else None, "from_port": a["name"],
                         "from_open_h": a["open_h"], "from_close_h": a["close_h"],
                         "to_port": b["name"], "to_open_h": b["open_h"],
                         "to_close_h": b["close_h"], "min_stay_h": b["min_stay_h"]})
        return rows

    def q8_compliance_check(self, plan: list[dict]) -> list[dict]:
        rows = []
        for item in plan:
            for r in self._regulations(item["leg_id"]):
                status, margin = evaluate(r["kind"], r["limit_value"], item)
                rows.append({"leg_id": item["leg_id"], "code": r["code"], "name": r["name"],
                             "kind": r["kind"], "status": status, "margin": margin,
                             "hypothesis": r["hypothesis"]})
        return rows

    def run(self, name: str, **params) -> pd.DataFrame:
        """Run one named query."""
        return pd.DataFrame(getattr(self, name)(**params))

    def snapshot(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """(nodes, edges) for the graph drawing."""
        nodes = [{"id": f"{label}:{key}", "label": label, "name": key}
                 for label, items in self.nodes.items() for key in items]
        edges = [{"source": f"{r['from_label']}:{r['from_key']}",
                  "target": f"{r['to_label']}:{r['to_key']}", "type": r["type"]}
                 for r in self.rels]
        compat = [{"source": f"Ship:{self.ship['name']}", "target": f"Port:{p['port']}",
                   "type": "COMPATIBLE_WITH"} for p in self.q2_compatible_ports() if p["compatible"]]
        return pd.DataFrame(nodes), pd.DataFrame(edges + compat)
