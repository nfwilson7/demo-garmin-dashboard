"""Every page, with demo data and with nothing at all."""

import pytest
from streamlit.testing.v1 import AppTest

from dashboard import config, demo, sync
from dashboard.pages import PAGES
from dashboard.store import Store
from dashboard.units import Units


def open_page(name):
    at = AppTest.from_file(str(config.ROOT / "app.py"), default_timeout=60)
    at.session_state["page"] = name
    return at


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.parametrize("units, source", [("miles", "strava"), ("kilometers", "garmin")])
def test_demo(page, units, source, monkeypatch):
    settings = {**config.load(), "units": units, "activities": {"source": source}}
    monkeypatch.setattr(config, "load", lambda: settings)
    at = open_page(page).run()
    assert not at.exception and not at.error
    assert any("made-up demo data" in i.value for i in at.info)


@pytest.mark.parametrize("page", PAGES)
def test_nothing_connected(page):
    at = open_page(page).run()
    at.sidebar.toggle[0].set_value(False).run()
    assert not at.exception and not at.error


def test_refresh_shows_your_data_and_any_problem(monkeypatch):
    def run(cfg):
        Store(config.DB_PATH).set_meta("strava_synced", "2027-01-02T08:00+00:00")
        return [("strava", True, "Strava: 3 activities."), ("garmin", False, "Garmin: Try again later.")]

    monkeypatch.setattr(sync, "run", run)
    at = open_page("Connections").run()
    at.sidebar.button[0].click().run()
    assert not at.exception and [s.value for s in at.success] == ["Strava: 3 activities."]
    assert [w.value for w in at.warning] == ["Garmin: Try again later."] and not any("demo data" in i.value for i in at.info)


def test_a_typo_in_the_settings_is_explained(monkeypatch):
    def load():
        raise config.Problem("units is wrong")

    monkeypatch.setattr(config, "load", load)
    at = open_page("Calendar").run()
    assert not at.exception and "units is wrong" in at.error[0].value


def test_demo_has_everything():
    store = demo.build(config.load())
    assert len(store.activities("strava")) == len(store.activities("garmin")) > 50
    assert store.garmin("sleep") and store.garmin("hrv") and store.garmin("summary")


def test_units():
    miles, km = Units(True), Units(False)
    assert (miles.distance("Run", 5000), km.distance("Run", 5000)) == ("3.1 mi", "5.0 km")
    assert (miles.distance("Swim", 914.4), km.distance("Swim", 1000)) == ("1,000 yd", "1,000 m")
    assert (miles.pace("Run", 1609.344, 9.5), km.pace("Run", 1000, 5.25)) == ("9:30 /mi", "5:15 /km")
    assert (miles.pace("Swim", 91.44, 2), km.pace("Bike", 30000, 60)) == ("2:00 /100yd", "30.0 km/h")
    assert miles.distance("Strength", 0) == miles.pace("Strength", 0, 45) == ""
