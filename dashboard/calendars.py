"""One Google calendar, read through its secret iCal address. It can't change anything there."""

from __future__ import annotations

import getpass
import json
import re
from datetime import date, datetime, timedelta

import icalendar
import recurring_ical_events
import requests

from . import config
from .config import Problem
from .store import Store

ADDRESS = re.compile(r"https://calendar\.google\.com/calendar/ical/[^/\s]+/\S+\.ics")
DAYS_BACK = 30


def is_connected() -> bool:
    return config.CALENDAR_FILE.exists()


def setup(cfg: dict) -> None:
    print("On a computer, open Google Calendar: Settings > your calendar's name > Integrate calendar.\n"
          "Copy the 'Secret address in iCal format'. Anyone who has it can read that calendar, so don't share it.")
    address = getpass.getpass("Paste it here (nothing will appear as you paste), then press Enter: ").strip()
    if not ADDRESS.fullmatch(address):
        raise Problem("That isn't an iCal address. It starts with https://calendar.google.com/calendar/ical/ and ends in .ics.")
    name, events = fetch(address, *_span(cfg))
    config.write_secret(config.CALENDAR_FILE, address)
    print(f"Connected to '{name}', with {len(events)} events around now.")


def _span(cfg: dict) -> tuple[date, date]:
    today = date.today()
    return today - timedelta(days=DAYS_BACK), today + timedelta(days=cfg["calendar"]["days_ahead"] + 1)


def _text(moment: date | datetime) -> str:
    """'2027-03-01' for all-day events, and a time with its UTC offset for the others."""
    return moment.astimezone().isoformat() if isinstance(moment, datetime) else moment.isoformat()


def fetch(address: str, start: date, end: date) -> tuple[str, list[dict]]:
    """(calendar name, events). Repeating events come back once for each time they happen."""
    try:
        r = requests.get(address, timeout=30)
    except requests.RequestException as e:
        raise Problem(f"Couldn't reach Google Calendar ({type(e).__name__}).") from None
    if r.status_code in (400, 401, 403, 404):
        raise Problem("Google didn't accept the calendar address. Copy it again and connect the calendar again.")
    if not r.ok:
        raise Problem(f"Google Calendar returned HTTP {r.status_code}.")
    try:
        calendar = icalendar.Calendar.from_ical(r.content)
        found = [e for e in recurring_ical_events.of(calendar).between(start, end) if str(e.get("STATUS", "")).upper() != "CANCELLED"]
        events = [{"start": _text(e["DTSTART"].dt), "end": _text(e["DTEND"].dt) if "DTEND" in e else None,
                   "title": str(e.get("SUMMARY", "")).strip(), "text": str(e.get("DESCRIPTION", "")),
                   "place": str(e.get("LOCATION", ""))} for e in found]
    except (ValueError, KeyError) as e:
        raise Problem(f"Google Calendar sent something that couldn't be read ({type(e).__name__}).") from None
    return str(calendar.get("X-WR-CALNAME", "your calendar")), events


def sync(cfg: dict, store: Store) -> str:
    name, events = fetch(config.CALENDAR_FILE.read_text(encoding="utf-8").strip(), *_span(cfg))
    store.set_meta("calendar_events", json.dumps(events))
    return f"{len(events)} events from '{name}'."
