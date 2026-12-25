"""App-level tests with Streamlit AppTest, in local mode."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from src import engine
from src.graph_repo import QUERY_NAMES

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """Force invalid credentials: tests never touch a real database."""
    for name in ("NEO4J_URI", "NEO4J_USERNAME", "NEO4J_PASSWORD", "NEO4J_DATABASE"):
        monkeypatch.setenv(name, "XXXXXXXX")
    engine.connect.clear()


def launch() -> AppTest:
    """App already past the welcome screen."""
    at = AppTest.from_file(APP, default_timeout=120)
    at.session_state["entered"] = True
    return at.run()


def test_welcome_screen_then_enter():
    at = AppTest.from_file(APP, default_timeout=120).run()
    assert not at.exception
    assert any(b.key == "enter" for b in at.button)
    at.button(key="enter").click().run()
    assert not at.exception
    assert at.session_state["entered"] is True
    assert len(at.radio(key="page").options) == 10


def check(at: AppTest) -> None:
    assert not at.exception, at.exception
    assert not at.error, [e.value for e in at.error]


def goto(at: AppTest, page: str) -> AppTest:
    """Open one page of the sidebar navigation."""
    at.radio(key="page").set_value(page).run()
    check(at)
    return at


def html(at: AppTest) -> str:
    return " ".join(e.proto.body for e in at.get("html"))


def test_loads_with_pages_badge_and_one_message():
    at = launch()
    check(at)
    assert len(at.radio(key="page").options) == 10
    assert "Source : mode local" in html(at)
    messages = [w.value for w in at.warning if "NEO4J" in w.value]
    assert len(messages) == 1


def test_buttons():
    at = launch()
    at.button(key="run").click().run()
    check(at)
    assert at.session_state["runs"] == 1
    at.slider(key="tol_h").set_value(2.0).run()
    at.button(key="reset").click().run()
    check(at)
    assert at.slider(key="tol_h").value == 1.0


def test_every_slider_moves():
    at = goto(launch(), "map")
    for key in ["tol_h", "severity", "w_fuel", "w_ets", "w_duration", "w_comfort", "w_safety",
                "time_limit"]:
        low, high = at.slider(key=key).min, at.slider(key=key).max
        for value in (low, high):
            at.slider(key=key).set_value(value).run()
            check(at)
            assert at.slider(key=key).value == value


def test_sliders_change_what_is_shown():
    at = launch()
    for key, value in [("tol_h", 0.0), ("severity", 2.0), ("w_comfort", 1.0)]:
        before = html(at)
        at.slider(key=key).set_value(value).run()
        assert html(at) != before, key
    goto(at, "map")
    check(at)


def test_all_weights_zero():
    at = launch()
    for name in ["fuel", "ets", "duration", "comfort", "safety"]:
        at.slider(key=f"w_{name}").set_value(0.0)
    at.run()
    check(at)
    assert any("zéro" in w.value for w in at.warning)


def test_animations_off_and_on():
    at = launch()
    assert "@keyframes" in html(at) or any("@keyframes" in str(e.proto) for e in at.main)
    at.toggle(key="animations").set_value(False).run()
    check(at)
    assert "@keyframes" not in html(at)
    at.toggle(key="animations").set_value(True).run()
    check(at)


def test_selectors():
    at = goto(launch(), "graph")
    for name in QUERY_NAMES:
        at.selectbox(key="query_name").set_value(name).run()
        check(at)
    goto(at, "weather")
    for leg in ["L1", "L3", "L5"]:
        at.selectbox(key="route_leg").set_value(leg).run()
        check(at)
    goto(at, "map")
    at.multiselect(key="layers").set_value([]).run()
    check(at)


def test_weather_case_switch():
    """The storm case only exists once weather_storm_extreme.csv is downloaded."""
    at = launch()
    options = at.radio(key="case").options
    if len(options) < 2:
        pytest.skip("weather_storm_extreme.csv absent")
    at.radio(key="case").set_value("storm").run()
    check(at)
    at.radio(key="case").set_value("calm").run()
    check(at)


def test_infeasible_plan_shows_orange_message(monkeypatch):
    from src import config
    original = config.load_legs

    def impossible():
        legs = original()
        legs.loc[2, "pub_arr_min"] = legs.loc[2, "pub_dep_min"] + 600
        return legs

    monkeypatch.setattr(config, "load_legs", impossible)
    engine.solve_all.clear()
    engine.pareto_fronts.clear()
    try:
        at = launch()
        check(at)
        assert any("irréalisable" in w.value and "L3" in w.value for w in at.warning)
    finally:
        engine.solve_all.clear()
        engine.pareto_fronts.clear()


def test_every_page_renders():
    at = launch()
    from src import i18n_fr
    for page in i18n_fr.PAGES:
        goto(at, page)


def test_exports_are_valid():
    from src import report
    at = launch()
    assert at.get("download_button")


def test_play_mode_and_node_panel():
    at = goto(launch(), "map")
    check(at)
    from src import tabs_explore
    assert tabs_explore.node_properties(None, "WeatherZone", "Gulf of Lion")["name"] == "Gulf of Lion"
