"""What's coming up in your Google calendar."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from itertools import groupby

import streamlit as st

from . import Data


def show(d: Data) -> None:
    days = d.cfg["calendar"]["days_ahead"]
    st.subheader(f"Next {days} days")
    agenda(d, days)


def agenda(d: Data, days: int) -> None:
    """The coming events, day by day, starting today."""
    coming = [e for e in d.events if d.today <= e["day"] < d.today + timedelta(days=days)]
    if not coming:
        st.info("Nothing coming up." if d.events else "No calendar events yet. The Connections page shows how to get them.")
    for day, events in groupby(coming, key=lambda e: e["day"]):
        with st.container(gap=None):
            st.markdown(f"**{_name(day, d.today)}**")
            # Shown as plain text, because an event's title can hold anything.
            st.text("\n".join(f"{_when(e)}  {e['title'] or '(no title)'}" for e in events))


def _name(day: date, today: date) -> str:
    named = {0: "Today", 1: "Tomorrow"}.get((day - today).days)
    return f"{named or day.strftime('%A')}, {day:%b} {day.day}"


def _when(e: dict) -> str:
    return "All day" if e["all_day"] else _clock(e["start"]) + (f" – {_clock(e['end'])}" if e["end"] else "")


def _clock(t: datetime) -> str:
    return t.strftime("%I:%M %p").lstrip("0")
