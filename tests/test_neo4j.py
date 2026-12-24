"""Integration tests against the seeded cloud graph; skipped without credentials."""
import pandas as pd
import pytest

from src import config, weather
from src.graph_repo import QUERY_NAMES, GraphError, GraphRepo
from src.local_repo import LocalRepo
from src.models import compliance, speed_opt

pytestmark = pytest.mark.neo4j


@pytest.fixture(scope="module")
def repo():
    try:
        graph = GraphRepo()
    except GraphError as exc:
        pytest.skip(f"Neo4j non configuré : {exc}")
    if not graph.is_seeded():
        pytest.skip("Graphe non chargé : lancez seed.ps1")
    yield graph
    graph.close()


def parameters(name):
    if name != "q8_compliance_check":
        return {}
    stats = weather.leg_stats(weather.load_case("calm"), config.load_legs())
    plan = speed_opt.reference_plan(config.load_legs(), stats, config.load_json("ship")).plan
    return {"plan": compliance.plan_parameters(plan, stats)}


@pytest.mark.parametrize("name", QUERY_NAMES)
def test_query_matches_local_mode(repo, name):
    params = parameters(name)
    cloud, local = repo.run(name, **params), LocalRepo().run(name, **params)
    assert not cloud.empty
    assert len(cloud) == len(local)
    if name in ("q7_constraint_pack", "q8_compliance_check"):
        keys = ["leg_id"] + (["code"] if name == "q8_compliance_check" else [])
        column = "status" if name == "q8_compliance_check" else "speed_cap_kn"
        a = cloud.sort_values(keys)[column].reset_index(drop=True)
        b = local.sort_values(keys)[column].reset_index(drop=True)
        pd.testing.assert_series_equal(a, b, check_dtype=False)
