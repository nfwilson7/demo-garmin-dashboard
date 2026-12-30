"""Turns what each service sent into tables the pages can draw. Distances here are in meters, and units.py converts them."""

from __future__ import annotations

import json
from datetime import datetime

import pandas as pd

from .store import Store

SPORTS = ["Swim", "Bike", "Run", "Walk", "Strength", "Other"]
STRAVA_SPORT = {
    "Run": "Run", "TrailRun": "Run", "VirtualRun": "Run", "Swim": "Swim", "Walk": "Walk", "Hike": "Walk",
    "Ride": "Bike", "VirtualRide": "Bike", "GravelRide": "Bike", "MountainBikeRide": "Bike", "EBikeRide": "Bike",
    "EMountainBikeRide": "Bike", "WeightTraining": "Strength", "Workout": "Strength", "Crossfit": "Strength",
}
# Garmin has many types, such as treadmill_running and lap_swimming. The first match counts.
GARMIN_SPORT = [("running", "Run"), ("run", "Run"), ("swimming", "Swim"), ("cycling", "Bike"), ("biking", "Bike"), ("ride", "Bike"),
                ("walking", "Walk"), ("hiking", "Walk"), ("strength", "Strength"), ("hiit", "Strength")]
ACTIVITY = ["id", "start", "name", "sport", "meters", "minutes", "avg_hr", "watts", "climb_m", "link"]


def dig(row, *path):
    """row["a"]["b"], or None when any part is missing."""
    for key in path:
        row = row.get(key) if isinstance(row, dict) else None
    return row


def _from_strava(a: dict) -> dict:
    return {
        "id": a["id"], "start": a["start_date_local"], "name": a.get("name", ""),
        "sport": STRAVA_SPORT.get(a.get("sport_type") or a.get("type"), "Other"),
        "meters": a.get("distance"), "minutes": (a.get("moving_time") or 0) / 60, "avg_hr": a.get("average_heartrate"),
        # Without a power meter, Strava's watts are an estimate from speed and climbing, so they're left out.
        "watts": a.get("average_watts") if a.get("device_watts") else None,
        "climb_m": a.get("total_elevation_gain"), "link": f"https://www.strava.com/activities/{a['id']}",
    }


def _from_garmin(a: dict) -> dict:
    kind = dig(a, "activityType", "typeKey") or ""
    return {
        "id": a["activityId"], "start": a["startTimeLocal"], "name": a.get("activityName") or "",
        "sport": next((sport for word, sport in GARMIN_SPORT if word in kind), "Other"),
        "meters": a.get("distance"), "minutes": (a.get("movingDuration") or a.get("duration") or 0) / 60, "avg_hr": a.get("averageHR"),
        "watts": a.get("avgPower"), "climb_m": a.get("elevationGain"),
        "link": f"https://connect.garmin.com/modern/activity/{a['activityId']}",
    }


def activities(store: Store, source: str) -> pd.DataFrame:
    """One row per workout, oldest first."""
    read = _from_strava if source == "strava" else _from_garmin
    df = pd.DataFrame([read(a) for a in store.activities(source)], columns=ACTIVITY)
    # The time on your watch, without a time zone.
    df["start"] = pd.to_datetime([str(s).removesuffix("Z").replace(" ", "T") for s in df["start"]], format="ISO8601")
    for c in ("meters", "minutes", "avg_hr", "watts", "climb_m"):
        df[c] = pd.to_numeric(df[c])
    df["meters"] = df["meters"].fillna(0.0)
    df["day"] = df["start"].dt.normalize()
    df["week"] = df["day"] - pd.to_timedelta(df["day"].dt.day_of_week, unit="D")  # weeks start on Monday
    return df


def recovery(store: Store) -> pd.DataFrame:
    """One row per day of Garmin health data. Days without a reading are empty, not zero."""
    summary, sleep, hrv = store.garmin("summary"), store.garmin("sleep"), store.garmin("hrv")
    rows = {}
    for day in sorted({*summary, *sleep, *hrv}):
        s, z, h = summary.get(day), sleep.get(day), hrv.get(day)
        rows[pd.Timestamp(day)] = {
            "sleep_h": (dig(z, "sleepTimeSeconds") or 0) / 3600 or None, "sleep_score": dig(z, "sleepScores", "overall", "value"),
            "hrv": dig(h, "lastNightAvg"), "hrv_low": dig(h, "baseline", "balancedLow"), "hrv_high": dig(h, "baseline", "balancedUpper"),
            "resting_hr": dig(s, "heartRate", "restingValue"),
            "battery_high": dig(s, "bodyBattery", "maxValue"), "battery_low": dig(s, "bodyBattery", "minValue"),
        }
    columns = ["sleep_h", "sleep_score", "hrv", "hrv_low", "hrv_high", "resting_hr", "battery_high", "battery_low"]
    df = pd.DataFrame.from_dict(rows, orient="index", columns=columns).apply(pd.to_numeric)
    df.index = pd.DatetimeIndex(df.index)
    return df.reindex(pd.date_range(df.index.min(), df.index.max())) if len(df) else df


def events(store: Store) -> list[dict]:
    """Calendar events in order, with `start` and `end` in your time zone and `day` to group them by."""
    out = []
    for e in json.loads(store.get_meta("calendar_events") or "[]"):
        all_day = len(e["start"]) == 10
        start, end = (datetime.fromisoformat(e[k]) if e[k] else None for k in ("start", "end"))
        if not all_day:  # an event without a time zone means "whatever the local time is"
            start, end = (t and t.astimezone().replace(tzinfo=None) for t in (start, end))
        out.append({**e, "start": start, "end": end, "all_day": all_day, "day": start.date()})
    return sorted(out, key=lambda e: (e["day"], not e["all_day"], e["start"]))


def updated(store: Store, source: str) -> datetime | None:
    when = store.get_meta(f"{source}_synced")
    return datetime.fromisoformat(when).astimezone().replace(tzinfo=None) if when else None
