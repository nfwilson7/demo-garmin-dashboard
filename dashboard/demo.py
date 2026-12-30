"""Made-up data in the same shape as the real answers, so every page can be tried before anything is connected."""

from __future__ import annotations

import json
import random
from datetime import date, datetime, timedelta

from . import config
from .store import Store

DAYS = 180


def build(cfg: dict) -> Store:
    config.DEMO_DB_PATH.unlink(missing_ok=True)
    store, rng, today = Store(config.DEMO_DB_PATH), random.Random(7), date.today()
    strava, garmin = [], []

    def add(day: date, hour: int, sport: str, garmin_type: str, name: str, meters: float, minutes: float, hr: float, climb: float = 0, watts: float | None = None):
        if day == today and hour > datetime.now().hour:
            return
        n, start = len(strava) + 1, datetime(day.year, day.month, day.day, hour, rng.randint(0, 59))
        strava.append((n, f"{start.isoformat()}Z", {
            "id": n, "name": name, "sport_type": sport, "start_date_local": f"{start.isoformat()}Z", "distance": meters, "moving_time": round(minutes * 60),
            "average_heartrate": round(hr), "total_elevation_gain": climb, "average_watts": watts, "device_watts": watts is not None}))
        garmin.append((n, str(start), {
            "activityId": n, "activityName": name, "activityType": {"typeKey": garmin_type}, "startTimeLocal": str(start), "distance": meters,
            "duration": minutes * 60, "movingDuration": minutes * 60, "averageHR": round(hr), "elevationGain": climb, "avgPower": watts}))

    summary, sleep, hrv = {}, {}, {}
    for n in range(DAYS + 1):
        day, growth = today - timedelta(days=DAYS - n), 1 + n / DAYS
        weekday = day.weekday()
        if weekday in (1, 3, 6) and rng.random() < 0.85:
            km = (7 if weekday == 6 else 4) * growth * rng.uniform(0.85, 1.15)
            add(day, 7, "Run", "running", "Long run" if weekday == 6 else "Easy run", km * 1000, km * rng.uniform(5.8, 6.6), rng.gauss(150, 5), rng.randint(10, 90))
        if weekday in (2, 5) and rng.random() < 0.85:
            km, indoor = (22 if weekday == 5 else 14) * growth * rng.uniform(0.85, 1.15), weekday == 2
            add(day, 17 if indoor else 9, "VirtualRide" if indoor else "Ride", "indoor_cycling" if indoor else "road_biking",
                "Indoor ride" if indoor else "Weekend ride", km * 1000, km / rng.uniform(23, 27) * 60, rng.gauss(138, 5),
                0 if indoor else rng.randint(80, 320), rng.randint(125, 165) if indoor else None)
        if weekday in (0, 4) and rng.random() < 0.7:
            meters = rng.choice([800, 1000, 1200, 1500])
            add(day, 6, "Swim", "lap_swimming", "Pool swim", meters, meters / 100 * rng.uniform(2.0, 2.4), rng.gauss(134, 5))
        if weekday == 4 and rng.random() < 0.7:
            add(day, 18, "WeightTraining", "strength_training", "Strength", 0, 45, 108)

        key, hours = day.isoformat(), rng.gauss(7.2, 0.7)
        summary[key] = {"calendarDate": key, "heartRate": {"restingValue": round(rng.gauss(57 - n / 60, 1.5))},
                        "bodyBattery": {"maxValue": rng.randint(66, 98), "minValue": rng.randint(8, 30)}}
        sleep[key] = {"calendarDate": key, "sleepTimeSeconds": round(hours * 3600), "sleepScores": {"overall": {"value": min(96, round(35 + hours * 6))}}}
        hrv[key] = {"calendarDate": key, "lastNightAvg": round(rng.gauss(52, 5)), "baseline": {"balancedLow": 45, "balancedUpper": 60}}

    store.replace_activities("strava", strava)
    store.replace_activities("garmin", garmin)
    for kind, rows in (("summary", summary), ("sleep", sleep), ("hrv", hrv)):
        store.save_garmin(kind, rows)

    plans = {0: ("06:00", 45, "Pool swim"), 1: ("07:00", 40, "Easy run"), 2: ("17:30", 60, "Indoor ride"), 3: ("07:00", 45, "Run with hills"),
             4: ("18:00", 45, "Strength"), 5: ("09:00", 120, "Weekend ride"), 6: ("08:00", 80, "Long run")}
    events = []
    for n in range(cfg["calendar"]["days_ahead"] + 1):
        day = today + timedelta(days=n)
        clock, minutes, title = plans[day.weekday()]
        start = datetime.fromisoformat(f"{day}T{clock}").astimezone()
        events.append({"start": start.isoformat(), "end": (start + timedelta(minutes=minutes)).isoformat(), "title": title, "text": "", "place": ""})
        if n == 5:
            events.append({"start": day.isoformat(), "end": (day + timedelta(days=1)).isoformat(), "title": "Friends visiting", "text": "", "place": ""})
    store.set_meta("calendar_events", json.dumps(events))
    return store
