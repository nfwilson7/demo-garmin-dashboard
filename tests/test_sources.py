"""Strava, Garmin and Google Calendar, against made-up answers in place of the internet."""

import json
import threading
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
import requests

from dashboard import calendars, config, data, garmin, strava, sync
from dashboard.config import Problem
from dashboard.store import Store

CFG = config.load()
TODAY = date.today()


def answer(status=200, payload=None, content=b""):
    r = requests.Response()
    r.status_code, r._content = status, json.dumps(payload).encode() if payload is not None else content
    return r


# ---------- Strava ----------

def activity(n, sport="Run", **extra):
    return {"id": n, "name": f"Workout {n}", "sport_type": sport, "start_date_local": f"{TODAY}T07:00:00Z",
            "distance": 5000.0, "moving_time": 1500, "average_heartrate": 150.0, "total_elevation_gain": 20.0, **extra}


def signed_in(expires_in=3600):
    config.write_secret(config.STRAVA_FILE, json.dumps({
        "client_id": "1", "client_secret": "s", "access_token": "old", "refresh_token": "r1", "expires_at": time.time() + expires_in}))


def test_connecting_strava(monkeypatch):
    monkeypatch.setattr("builtins.input", lambda _: "123")
    monkeypatch.setattr(strava.getpass, "getpass", lambda _: "secret")
    sent = []

    def approve(address):
        """What the browser does once you click Authorize."""
        asked = {k: v[0] for k, v in parse_qs(urlparse(address).query).items()}
        assert urlparse(asked["redirect_uri"]).hostname == "localhost"

        def visit():
            for state in ("someone-elses", asked["state"]):  # only the second one counts
                try:
                    urllib.request.urlopen(f"{asked['redirect_uri'].replace('localhost', '127.0.0.1')}?state={state}&code=c-{state}&scope=read,activity:read_all")
                except urllib.error.HTTPError as e:
                    assert e.code == 404
            sent.append(asked["state"])

        threading.Thread(target=visit, daemon=True).start()

    monkeypatch.setattr(strava.webbrowser, "open", approve)
    monkeypatch.setattr(strava.requests, "post", lambda url, data, timeout: sent.append(data) or answer(
        payload={"access_token": "a", "refresh_token": "r", "expires_at": 9e9}))
    strava.setup({**CFG, "strava": {**CFG["strava"], "callback_port": 8791}})
    assert strava.is_connected()
    posted = next(s for s in sent if isinstance(s, dict))
    assert posted["code"].startswith("c-") and "someone-elses" not in posted["code"]


def test_strava_activities(monkeypatch):
    signed_in(expires_in=0)
    monkeypatch.setattr(strava.requests, "post", lambda url, data, timeout: answer(
        payload={"access_token": "new", "refresh_token": "r2", "expires_at": 9e9}))
    pages = {1: [activity(1), activity(2, "Ride", average_watts=150.0, device_watts=False), activity(3, "Ride", average_watts=150.0, device_watts=True)], 2: []}

    def get(url, params, timeout, headers):
        assert headers == {"Authorization": "Bearer new"}
        return answer(payload=pages[params["page"]])

    monkeypatch.setattr(strava.requests, "get", get)
    store = Store(config.DB_PATH)
    assert strava.sync(CFG, store) == "3 activities."
    assert json.loads(config.STRAVA_FILE.read_text())["refresh_token"] == "r2"  # the old one may have stopped working
    acts = data.activities(store, "strava")
    assert list(acts["sport"]) == ["Run", "Bike", "Bike"] and acts["minutes"].iloc[0] == 25
    assert acts["watts"].isna().tolist() == [True, True, False]  # estimated watts are left out
    pages[1] = pages[1][:1]  # two were deleted on Strava
    strava.sync(CFG, store)
    assert len(data.activities(store, "strava")) == 1


@pytest.mark.parametrize("status, words", [(401, "Connect Strava again"), (403, "subscription"), (429, "15 minutes"), (500, "HTTP 500")])
def test_strava_problems_keep_what_was_saved(status, words, monkeypatch):
    signed_in()
    store = Store(config.DB_PATH)
    store.replace_activities("strava", [(1, "2027-01-01T07:00:00Z", activity(1))])
    monkeypatch.setattr(strava.requests, "get", lambda *a, **k: answer(status))
    [(_, ok, message)] = sync.run(CFG)
    assert not ok and words in message and len(store.activities("strava")) == 1


# ---------- Garmin ----------

class FakeGarmin:
    def __init__(self):
        self.asked, self.broken = [], set()
        self.listed = [{"activityId": n, "activityName": "W", "activityType": {"typeKey": kind}, "startTimeLocal": f"{TODAY} 07:00:00",
                        "distance": 1000.0, "duration": 600.0, "movingDuration": 540.0, "averageHR": 140.0, "elevationGain": 5.0}
                       for n, kind in enumerate(["treadmill_running", "lap_swimming", "road_biking", "strength_training", "yoga"] * 30, 1)]

    def _days(self, kind, start, end, make):
        self.asked.append((kind, start, end))
        if kind in self.broken:
            raise requests.ConnectionError()
        return [{"calendarDate": str(start + timedelta(days=n)), **make} for n in range((end - start).days + 1)]

    def get_daily_summaries(self, start, end):
        return {"data": self._days("summary", start, end, {"heartRate": {"restingValue": 55}, "bodyBattery": {"maxValue": 90, "minValue": 20}})}

    def get_daily_sleep_summaries(self, start, end):
        return self._days("sleep", start, end, {"sleepTimeSeconds": 27000, "sleepScores": {"overall": {"value": 80}}})

    def get_daily_hrv_summaries(self, start, end):
        return {"hrvSummaries": self._days("hrv", start, end, {"lastNightAvg": 50, "baseline": {"balancedLow": 45, "balancedUpper": 60}})}

    def search_activities(self, start, limit, start_date, end_date):
        return self.listed[start:start + limit]


@pytest.fixture
def fake(monkeypatch):
    config.write_secret(config.GARMIN_FILE, "key")
    fake = FakeGarmin()

    @contextmanager
    def client():
        yield fake

    monkeypatch.setattr(garmin, "client", client)
    return fake


def test_garmin_health(fake):
    store = Store(config.DB_PATH)
    garmin.sync(CFG, store)
    rec = data.recovery(store)
    assert len(rec) == CFG["history_days"] + 1 and rec.iloc[-1][["sleep_h", "hrv", "resting_hr", "battery_high"]].tolist() == [7.5, 50, 55, 90]
    assert all((end - start).days < 31 for kind, start, end in fake.asked if kind != "hrv")
    fake.asked.clear()
    garmin.sync(CFG, store)  # the next time, only the last few days
    assert {start for _, start, _ in fake.asked} == {TODAY - timedelta(days=5)}
    fake.asked.clear()
    garmin.sync({**CFG, "history_days": 300}, store)  # asking for more history fetches it
    assert min(start for _, start, _ in fake.asked) == TODAY - timedelta(days=300)


def test_garmin_activities(fake):
    store = Store(config.DB_PATH)
    assert "150 activities" in garmin.sync({**CFG, "activities": {"source": "garmin"}}, store)
    acts = data.activities(store, "garmin")
    assert acts["sport"].iloc[:5].tolist() == ["Run", "Swim", "Bike", "Strength", "Other"] and acts["minutes"].iloc[0] == 9
    assert str(acts["start"].iloc[0]) == f"{TODAY} 07:00:00"


def test_one_missing_measure_doesnt_hide_the_rest(fake):
    store = Store(config.DB_PATH)
    fake.broken = {"hrv"}
    assert "Skipped hrv" in garmin.sync(CFG, store) and store.garmin("sleep")
    fake.broken = {"hrv", "sleep", "summary"}
    with pytest.raises(Problem):
        garmin.sync(CFG, store)


def test_a_rejected_garmin_key(monkeypatch):
    monkeypatch.setattr(garmin.getpass, "getpass", lambda _: "")
    with pytest.raises(Problem):
        garmin.setup(CFG)
    assert not garmin.is_connected()


# ---------- Google Calendar ----------

ADDRESS = "https://calendar.google.com/calendar/ical/me/private-abc/basic.ics"


def ics(*events):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//test//EN", "X-WR-CALNAME:Training"]
    for n, e in enumerate(events):
        lines += ["BEGIN:VEVENT", f"UID:{n}", "DTSTAMP:20270101T000000Z", *e, "END:VEVENT"]
    return "\r\n".join([*lines, "END:VCALENDAR", ""]).encode()


def test_calendar(monkeypatch):
    tomorrow = TODAY + timedelta(days=1)
    content = ics([f"DTSTART;VALUE=DATE:{tomorrow:%Y%m%d}", "SUMMARY:Rest day"],
                  [f"DTSTART:{TODAY:%Y%m%d}T120000Z", f"DTEND:{TODAY:%Y%m%d}T130000Z", "RRULE:FREQ=DAILY;COUNT=3", "SUMMARY:Run <b>5 mi</b>"],
                  [f"DTSTART:{TODAY:%Y%m%d}T150000Z", "STATUS:CANCELLED", "SUMMARY:Called off"])
    monkeypatch.setattr(calendars.getpass, "getpass", lambda _: ADDRESS)
    monkeypatch.setattr(calendars.requests, "get", lambda *a, **k: answer(content=content))
    calendars.setup(CFG)
    store = Store(config.DB_PATH)
    assert calendars.sync(CFG, store) == "4 events from 'Training'."
    events = data.events(store)
    assert [e["title"] for e in events].count("Run <b>5 mi</b>") == 3 and not any(e["title"] == "Called off" for e in events)
    first = next(e for e in events if not e["all_day"])
    assert first["start"].astimezone() == datetime.fromisoformat(f"{TODAY}T12:00:00+00:00")
    assert next(e for e in events if e["all_day"])["day"] == tomorrow


def test_calendar_problems_never_show_the_address(monkeypatch):
    config.write_secret(config.CALENDAR_FILE, ADDRESS)

    def refuse(url, timeout):
        raise requests.ConnectionError(url)

    for get in (refuse, lambda *a, **k: answer(404), lambda *a, **k: answer(content=b"<html>")):
        monkeypatch.setattr(calendars.requests, "get", get)
        [(_, ok, message)] = sync.run(CFG)
        assert not ok and "private-abc" not in message
    monkeypatch.setattr(calendars.getpass, "getpass", lambda _: "https://example.com/private-abc")
    with pytest.raises(Problem) as e:
        calendars.setup(CFG)
    assert "private-abc" not in str(e.value)


def test_nothing_connected():
    [(_, ok, message)] = sync.run(CFG)
    assert not ok and "Nothing is connected" in message
