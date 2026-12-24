"""Unit tests: no database needed."""
from datetime import datetime

import pandas as pd
import pytest

from src import config, kpi, scenarios, viz, weather
from src.local_repo import LocalRepo
from src.models import compliance, routing, speed_opt

CHEAP = {"fuel": 1.0}


@pytest.fixture(scope="module")
def case():
    legs, ship = config.load_legs(), config.load_json("ship")
    stats = weather.leg_stats(weather.load_case("calm"), legs)
    pack = LocalRepo().run("q7_constraint_pack")
    caps = dict(zip(pack.leg_id, pack.speed_cap_kn))
    return legs, ship, stats, speed_opt.build_tables(legs, stats, ship, caps)


def test_inputs():
    legs = config.load_legs()
    assert list(legs.leg_id) == config.LEG_IDS
    assert legs.distance_nm.sum() == pytest.approx(1907, abs=1)
    assert len(config.load_points()) == 30
    assert list(legs.required_kn.round(1)) == [12.7, 15.9, 19.8, 12.9, 16.2, 17.0]


def test_distance_units():
    # one degree of latitude is about 60 nautical miles
    assert routing.distance_nm((5.0, 40.0), (5.0, 41.0)) == pytest.approx(60, abs=0.2)


def test_utc_local_conversion():
    assert config.local_to_utc(datetime(2026, 6, 28, 18)) == datetime(2026, 6, 28, 16)
    legs = config.load_legs()
    sel = weather.window(weather.load_case("calm"), legs.iloc[0])
    assert sel.time.min() == pd.Timestamp("2026-06-28 16:00")
    assert sel.time.max() == pd.Timestamp("2026-06-29 07:00")


def test_storm_week_is_replayed_on_cruise_calendar(tmp_path):
    """Test fixture only: calm values re-dated to check the date mapping."""
    frame = weather.load_case("calm")
    frame["time"] = frame["time"] - (pd.Timestamp("2026-06-28") - pd.Timestamp("2024-12-19"))
    frame.to_csv(tmp_path / config.CASE_FILES["storm"], index=False)
    assert "storm" in weather.available_cases(tmp_path)
    storm = weather.load_case("storm", tmp_path)
    legs = config.load_legs()
    assert weather.window(storm, legs.iloc[0]).time.min() == pd.Timestamp("2024-12-19 16:00")
    pd.testing.assert_frame_equal(weather.leg_stats(storm, legs),
                                  weather.leg_stats(weather.load_case("calm"), legs))


def test_missing_values_are_imputed():
    frame = weather.load_case("calm")
    frame.loc[(frame.leg_id == "L1") & (frame.point_idx == 0), "wave_height"] = float("nan")
    stats = weather.leg_stats(frame, config.load_legs())
    assert stats.hs_mean.notna().all()
    assert stats.imputed_pct.iloc[0] > 0


def test_fuel_monotonic(case):
    for table in case[3]:
        assert (pd.Series(table["fuel_t"]).diff().dropna() > 0).all()


@pytest.mark.parametrize("tol", [0.0, 1.0, 2.0])
def test_base_case_optimal(case, tol):
    legs, _, _, tables = case
    res = speed_opt.solve(legs, tables, CHEAP, tol)
    assert res.status == "OPTIMAL" and res.solve_s < 5
    plan = res.plan
    assert (plan.arr_min <= legs.pub_arr_min + tol * 60).all()
    assert ((plan.dep_min - legs.pub_dep_min).abs() <= tol * 60).all()
    assert (plan.dep_min.iloc[1:].values - plan.arr_min.iloc[:-1].values
            >= config.MIN_STAY_H * 60).all()


def test_infeasible_has_french_explanation(case):
    legs, ship, stats, tables = case
    short = legs.copy()
    short.loc[2, "pub_arr_min"] = short.loc[2, "pub_dep_min"] + 600  # L3 cut to 10 h
    res = speed_opt.solve(short, tables, CHEAP, 1.0)
    assert res.status == "INFEASIBLE" and res.plan.empty
    assert "L3" in res.message and "tolérance" in res.message


def test_no_crash_on_empty_results(case):
    _, ship, stats, _ = case
    empty = pd.DataFrame()
    assert speed_opt.totals(empty, ship) == {}
    assert viz.gantt(empty) is None and viz.pareto_chart(empty, "comfort", "x", {}) is None
    assert viz.scenario_radar(empty) is None and viz.knowledge_graph(empty, empty) is None
    assert compliance.plan_parameters(empty, stats) == []
    assert kpi.ship_position(empty, 1)[0] is None and kpi.logbook(empty, stats, []) == []
    assert kpi.kpi_items({}, [])


@pytest.mark.parametrize("other,column,sense", [("comfort", "comfort", -1),
                                                ("duration", "duration_h", 1)])
def test_pareto_non_dominated(case, other, column, sense):
    legs, ship, _, tables = case
    front = speed_opt.pareto(legs, tables, ship, other, 1.0)
    assert len(front) >= 10
    for i, a in front.iterrows():
        for j, b in front.iterrows():
            if i != j:
                assert not (b.cost_usd <= a.cost_usd and b[column] * sense <= a[column] * sense)


def test_scenarios_ordering(case):
    legs, ship, stats, tables = case
    res = scenarios.run_all(legs, stats, tables, ship, {"fuel": 1}, 1.0, 10)
    table = scenarios.comparison(res, ship).set_index("scenario")
    assert table.loc["S2 Économie carburant", "fuel_t"] < table.loc["S1 Référence", "fuel_t"]
    assert table.loc["S3 Confort passagers", "comfort"] > table.loc["S2 Économie carburant", "comfort"]


def test_compliance_flags_violation(case):
    _, ship, stats, _ = case
    plan = speed_opt.reference_plan(config.load_legs(), stats, ship).plan
    plan.loc[plan.leg_id == "L2", "speed"] = 22.5
    rows = LocalRepo().run("q8_compliance_check", plan=compliance.plan_parameters(plan, stats))
    bad = rows[(rows.leg_id == "L2") & (rows.status == "VIOLATION")]
    assert "PELAGOS_CAP" in set(bad.code)
    assert any(a["level"] == "critique" for a in compliance.alerts(rows, stats))


def test_graph_filter_excludes_small_ports():
    ports = LocalRepo().run("q2_compatible_ports")
    assert set(ports[~ports.compatible].port) == {"Villefranche-sur-Mer", "Portofino"}


def test_all_queries_non_empty_locally(case):
    _, ship, stats, _ = case
    repo = LocalRepo()
    plan = speed_opt.reference_plan(config.load_legs(), stats, ship).plan
    for name in ["q1_ship_card", "q2_compatible_ports", "q3_route_legs", "q4_leg_regulations",
                 "q5_leg_zones", "q6_sensitive_zones", "q7_constraint_pack"]:
        assert not repo.run(name).empty, name
    assert not repo.run("q8_compliance_check", plan=compliance.plan_parameters(plan, stats)).empty


def test_routing_every_leg():
    legs, ship = config.load_legs().set_index("leg_id", drop=False), config.load_json("ship")
    frame = weather.load_case("calm")
    for leg_id in config.LEG_IDS:
        field = weather.point_field(frame, legs.loc[leg_id], 1.0)
        assert routing.optimise_route(leg_id, field, 16.0, ship) is not None
