"""Print labels, relationship types and node counts. Read-only."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.graph_repo import GraphError, GraphRepo  # noqa: E402


def main() -> int:
    """Entry point."""
    try:
        repo = GraphRepo()
        labels = repo.cypher("MATCH (n) UNWIND labels(n) AS label "
                             "RETURN label, count(*) AS nodes, "
                             "sum(CASE WHEN n.project = 'cruiseops' THEN 1 ELSE 0 END) AS cruiseops "
                             "ORDER BY label")
        rels = repo.cypher("MATCH ()-[r]->() RETURN type(r) AS type, count(*) AS count ORDER BY type")
        print("Connexion réussie.\n")
        print(labels.to_string(index=False) if not labels.empty else "Base vide.")
        print()
        print(rels.to_string(index=False) if not rels.empty else "Aucune relation.")
        repo.close()
        return 0
    except GraphError as exc:
        print(f"Erreur : {exc}")
    except Exception as exc:  # no traceback for the user
        print(f"Erreur Neo4j inattendue ({type(exc).__name__}).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
