"""Neo4j access: connection checks, named queries, seeding."""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass

import pandas as pd
from dotenv import load_dotenv
from neo4j import GraphDatabase
from neo4j.exceptions import AuthError, DriverError, Neo4jError

from src import config

QUERY_NAMES = [
    "q1_ship_card", "q2_compatible_ports", "q3_route_legs", "q4_leg_regulations",
    "q5_leg_zones", "q6_sensitive_zones", "q7_constraint_pack", "q8_compliance_check",
]
DEFAULTS = {"q4_leg_regulations": {"leg_id": None}, "q5_leg_zones": {"leg_id": None},
            "q6_sensitive_zones": {"hs_threshold": config.COMFORT_HS_M}}
logging.getLogger("neo4j").setLevel(logging.CRITICAL)


class GraphError(Exception):
    """Neo4j problem with a message ready to show in French."""


@dataclass
class Settings:
    """Connection settings read from .env (never printed)."""

    uri: str
    username: str
    password: str
    database: str

    def __repr__(self) -> str:
        return "Settings(<hidden>)"


def read_settings(env_file=None) -> Settings:
    """Load .env and reject empty or placeholder values."""
    load_dotenv(env_file or config.ROOT / ".env", override=False)
    values = {name: os.getenv(name, "").strip() for name in
              ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE")}
    for name, value in values.items():
        if not value or "XXXXXXXX" in value:
            raise GraphError(f"La variable {name} est vide ou non renseignée dans le fichier .env.")
    return Settings(*values.values())


def read_query(name: str) -> str:
    """Text of queries/<name>.cypher."""
    return (config.QUERIES / f"{name}.cypher").read_text(encoding="utf-8")


class GraphRepo:
    """Thin wrapper around the official driver."""

    source = "neo4j"

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or read_settings()
        try:
            self.driver = GraphDatabase.driver(
                self.settings.uri, auth=(self.settings.username, self.settings.password),
                connection_timeout=8, connection_acquisition_timeout=10,
                max_transaction_retry_time=8, notifications_min_severity="OFF")
            self.driver.verify_connectivity()
            self.cypher("RETURN 1 AS ok")
        except AuthError as exc:
            raise GraphError("Authentification refusée : vérifiez NEO4J_USERNAME et "
                             "NEO4J_PASSWORD dans .env.") from exc
        except (DriverError, ValueError, OSError) as exc:
            raise GraphError("Serveur Neo4j injoignable : vérifiez NEO4J_URI dans .env "
                             "(et que l'instance est démarrée).") from exc
        except Neo4jError as exc:
            raise GraphError("Base Neo4j inaccessible : vérifiez NEO4J_DATABASE dans .env.") from exc

    def cypher(self, query: str, **params) -> pd.DataFrame:
        """Run a query (the driver retries transient errors)."""
        records, _, keys = self.driver.execute_query(
            query, parameters_=params, database_=self.settings.database)
        return pd.DataFrame([r.data() for r in records], columns=list(keys))

    def run(self, name: str, **params) -> pd.DataFrame:
        """Run one of the 8 named queries."""
        if name not in QUERY_NAMES:
            raise GraphError(f"Requête inconnue : {name}")
        try:
            return self.cypher(read_query(name), **{**DEFAULTS.get(name, {}), **params})
        except (Neo4jError, DriverError, OSError) as exc:
            raise GraphError(f"La requête {name} a échoué : vérifiez la connexion Neo4j.") from exc

    def is_seeded(self) -> bool:
        """True when the project route is complete."""
        count = self.cypher("MATCH (l:Leg {project: $p}) RETURN count(l) AS n", p=config.PROJECT)
        return int(count["n"].iloc[0]) == len(config.LEG_IDS)

    def snapshot(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        """(nodes, edges) of the project graph, read-only."""
        nodes = self.cypher(
            "MATCH (n {project: $p}) RETURN labels(n)[0] + ':' + n.key AS id, "
            "labels(n)[0] AS label, n.key AS name", p=config.PROJECT)
        edges = self.cypher(
            "MATCH (a {project: $p})-[r]->(b {project: $p}) RETURN labels(a)[0] + ':' + a.key "
            "AS source, labels(b)[0] + ':' + b.key AS target, type(r) AS type", p=config.PROJECT)
        return nodes, edges

    def seed(self, payload: dict) -> None:
        """Idempotent load: constraints, MERGE nodes and relationships."""
        for label, items in payload["nodes"].items():
            self.cypher(f"CREATE CONSTRAINT cruiseops_{label.lower()} IF NOT EXISTS "
                        f"FOR (n:{label}) REQUIRE (n.project, n.key) IS UNIQUE")
            self.cypher(f"UNWIND $rows AS row MERGE (n:{label} {{project: $p, key: row.key}}) "
                        "SET n += row", rows=items, p=config.PROJECT)
        for r in payload["rels"]:
            self.cypher(
                f"MATCH (a:{r['from_label']} {{project: $p, key: $a}}) "
                f"MATCH (b:{r['to_label']} {{project: $p, key: $b}}) "
                f"MERGE (a)-[x:{r['type']}]->(b) SET x += $props",
                p=config.PROJECT, a=r["from_key"], b=r["to_key"], props=r["props"])
        self.cypher("MATCH (:Ship {project: $p})-[c:COMPATIBLE_WITH]->() DELETE c", p=config.PROJECT)
        self.cypher("MATCH (s:Ship {project: $p}) MATCH (q:Port {project: $p}) "
                    "WHERE q.max_draft >= s.draft AND q.max_loa >= s.loa "
                    "MERGE (s)-[:COMPATIBLE_WITH]->(q)", p=config.PROJECT)

    def reset(self) -> None:
        """Delete only the nodes of this project."""
        self.cypher("MATCH (n {project: $p}) DETACH DELETE n", p=config.PROJECT)

    def close(self) -> None:
        """Close the driver."""
        self.driver.close()
