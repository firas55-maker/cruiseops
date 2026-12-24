"""Idempotent seeding of the project graph. `--reset` deletes project nodes only."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src import config, graph_data  # noqa: E402
from src.graph_repo import GraphError, GraphRepo  # noqa: E402


def main() -> int:
    """Entry point."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="delete cruiseops nodes first")
    args = parser.parse_args()
    try:
        repo = GraphRepo()
        if args.reset:
            if input("Supprimer les noeuds project='cruiseops' ? (oui/non) ").strip().lower() != "oui":
                print("Annulé.")
                return 0
            repo.reset()
        repo.seed(graph_data.build_payload())
        counts = repo.cypher("MATCH (n {project: $p}) RETURN labels(n)[0] AS label, count(*) AS n "
                             "ORDER BY label", p=config.PROJECT)
        rels = repo.cypher("MATCH ({project: $p})-[r]->() RETURN type(r) AS type, count(*) AS n "
                           "ORDER BY type", p=config.PROJECT)
        print(counts.to_string(index=False), "\n", rels.to_string(index=False), sep="\n")
        repo.close()
        return 0
    except GraphError as exc:
        print(f"Erreur : {exc}")
    except Exception as exc:  # no traceback for the user
        print(f"Erreur Neo4j inattendue ({type(exc).__name__}).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
