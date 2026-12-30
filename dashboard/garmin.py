"""Garmin through its official Personal API: daily health measures, and activities if you choose Garmin for those. Read-only."""

from __future__ import annotations

import getpass
from contextlib import contextmanager
from datetime import date, timedelta

import requests
from garmin_personal_api import GarminPersonalApiClient, GarminPersonalApiError, HttpError, PersonalApiAuthenticator

from . import config
from .config import Problem
from .store import Store

KEY_PAGE = "https://connect.garmin.com/app/settings/personalApiToken"

# What to download: kind -> (client method, most days per request, where the list is in the answer, date field).
# The client has more, for example get_daily_vo2_max and get_weight_measurements. See https://github.com/garmin/connect-personal-api-python
DAILY = {
    "summary": ("get_daily_summaries", 31, "data", "calendarDate"),  # resting heart rate, Body Battery, stress, steps
    "sleep": ("get_daily_sleep_summaries", 31, "data", "calendarDate"),
    "hrv": ("get_daily_hrv_summaries", 365, "hrvSummaries", "calendarDate"),
}


def is_connected() -> bool:
    return config.GARMIN_FILE.exists()


def setup(cfg: dict) -> None:
    print(f"Create a key at {KEY_PAGE} and copy it. Garmin shows it only once.")
    key = getpass.getpass("Paste it here (nothing will appear as you paste), then press Enter: ").strip()
    if not key:
        raise Problem("No key was entered.")
    _token(key, fresh=True)
    config.write_secret(config.GARMIN_FILE, key)
    print("Garmin is connected.")


def _explain(e: Exception) -> str:
    if isinstance(e, HttpError):
        if e.status_code in (401, 403):
            return f"The key was rejected. It may have expired: create a new one at {KEY_PAGE} and connect Garmin again."
        if e.status_code == 429:
            return "The request limit was reached. Try again later."
        return f"Garmin returned HTTP {e.status_code}."
    if isinstance(e, requests.RequestException):
        return f"Couldn't reach Garmin ({type(e).__name__})."
    return "Garmin sent an answer the dashboard didn't understand."


def _token(key: str, fresh: bool = False) -> str:
    config.SECRETS.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        with PersonalApiAuthenticator(bearer_token_cache_file=config.GARMIN_TOKEN_CACHE) as auth:
            return auth.obtain_token(key, force_refresh=fresh).access_token
    except (GarminPersonalApiError, requests.RequestException) as e:
        raise Problem(_explain(e)) from None


@contextmanager
def client():
    with GarminPersonalApiClient(_token(config.GARMIN_FILE.read_text(encoding="utf-8").strip())) as c:
        yield c


def _rows(answer, *wrappers: str) -> list[dict]:
    """Answers are either a list or a list under one of `wrappers`."""
    if isinstance(answer, dict):
        answer = next((answer[w] for w in wrappers if isinstance(answer.get(w), list)), [])
    return [r for r in answer or [] if isinstance(r, dict)]


def sync(cfg: dict, store: Store) -> str:
    today = date.today()
    first = today - timedelta(days=cfg["history_days"])
    days, problems, parts = 0, [], len(DAILY)
    with client() as c:
        for kind, (method, at_once, wrapper, field) in DAILY.items():
            start, saved_from, saved_to = first, store.get_meta(f"garmin_{kind}_from"), store.get_meta(f"garmin_{kind}_to")
            if saved_from and saved_to and saved_from <= first.isoformat():
                # Only what's new, plus a few days of overlap, because Garmin revises recent days.
                start = max(first, date.fromisoformat(saved_to) - timedelta(days=5))
            else:
                saved_from = first.isoformat()
            try:
                while start <= today:
                    end = min(start + timedelta(days=at_once - 1), today)
                    rows = {str(r[field])[:10]: r for r in _rows(getattr(c, method)(start, end), wrapper) if r.get(field)}
                    store.save_garmin(kind, rows)
                    days += len(rows)
                    start = end + timedelta(days=1)
                store.set_meta(f"garmin_{kind}_from", saved_from)
                store.set_meta(f"garmin_{kind}_to", today.isoformat())
            except (GarminPersonalApiError, requests.RequestException) as e:
                problems.append(f"{kind}: {_explain(e)}")  # one missing measure shouldn't hide the rest
        message = f"{days} daily records"
        if cfg["activities"]["source"] == "garmin":
            parts += 1
            try:
                message += f", {_sync_activities(c, store, first, today)} activities"
            except (GarminPersonalApiError, requests.RequestException) as e:
                problems.append(f"activities: {_explain(e)}")
    if len(problems) == parts:
        raise Problem(problems[0].split(": ", 1)[1])
    return message + "." + (" Skipped " + "; ".join(problems) if problems else "")


def _sync_activities(c: GarminPersonalApiClient, store: Store, first: date, today: date) -> int:
    found, size = {}, 100
    while True:
        batch = _rows(c.search_activities(start=len(found), limit=size, start_date=first, end_date=today), "activities", "activityList")
        new = {a["activityId"]: a for a in batch if a.get("activityId") and a.get("startTimeLocal") and a["activityId"] not in found}
        found |= new
        if len(batch) < size or not new:
            break
    store.replace_activities("garmin", [(i, a["startTimeLocal"], a) for i, a in found.items()])
    return len(found)
