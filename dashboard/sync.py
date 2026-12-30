"""Refresh every connected source. One that fails never blocks the others."""

from __future__ import annotations

from datetime import datetime

from . import calendars, config, garmin, strava
from .store import Store

SOURCES = {"strava": strava, "garmin": garmin, "calendar": calendars}
NAMES = {"strava": "Strava", "garmin": "Garmin", "calendar": "Google Calendar"}


def run(cfg: dict) -> list[tuple[str, bool, str]]:
    """Returns (source, whether it worked, message) for each connected source."""
    store, results = Store(config.DB_PATH), []
    for name, source in SOURCES.items():
        if not source.is_connected():
            continue
        try:
            results.append((name, True, f"{NAMES[name]}: {source.sync(cfg, store)}"))
            store.set_meta(f"{name}_synced", datetime.now().astimezone().isoformat(timespec="minutes"))
        except config.Problem as e:
            results.append((name, False, f"{NAMES[name]}: {e}"))
    return results or [("none", False, "Nothing is connected yet. The Connections page shows how.")]
