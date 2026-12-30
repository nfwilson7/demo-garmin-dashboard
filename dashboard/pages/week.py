"""This week against last week, last night, and what's coming up."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import look
from ..data import SPORTS
from ..units import duration
from . import Data
from .calendar import agenda

WEEKS = 12


def show(d: Data) -> None:
    today = pd.Timestamp(d.today)
    monday = today - pd.Timedelta(days=today.weekday())
    this = d.acts[d.acts["week"] == monday]
    # Up to the same weekday, so a Tuesday isn't compared with a whole week.
    before = d.acts[(d.acts["week"] == monday - pd.Timedelta(days=7)) & (d.acts["day"] <= today - pd.Timedelta(days=7))]

    st.subheader("Training so far this week")
    sports = [s for s in SPORTS if s in {*this["sport"], *before["sport"]}]
    with st.container(key="tiles-week"):
        tiles = st.columns(1 + len(sports))
        _tile(tiles[0], "All training", this["minutes"].sum(), before["minutes"].sum(), "")
        for tile, sport in zip(tiles[1:], sports, strict=True):
            a, b = this[this["sport"] == sport], before[before["sport"] == sport]
            _tile(tile, sport, a["minutes"].sum(), b["minutes"].sum(), d.units.distance(sport, a["meters"].sum()))
    st.caption("The change is against the same days last week.")

    if len(d.rec) and d.rec.index.max() >= today - pd.Timedelta(days=1):
        st.subheader("Last night")
        with st.container(key="tiles-night"):
            _last_night(d.rec, today)

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader(f"Hours a week, last {WEEKS} weeks")
        _hours(d.acts, monday)
    with right:
        st.subheader("Next 7 days")
        agenda(d, 7)


def _tile(where, name: str, minutes: float, before: float, note: str) -> None:
    change = round(minutes) - round(before)
    where.metric(name + (f" · {note}" if note else ""), duration(minutes),
                 delta=f"{'+' if change > 0 else '-'}{duration(abs(change))}" if change else "same", delta_color="off", delta_arrow="auto" if change else "off")


def _last_night(rec: pd.DataFrame, today: pd.Timestamp) -> None:
    now = rec.loc[rec.index.max()]
    usual = rec[(rec.index < rec.index.max()) & (rec.index >= today - pd.Timedelta(days=30))].median()
    tiles = st.columns(4)
    for tile, (name, column, text) in zip(tiles, (
            ("Sleep", "sleep_h", lambda v: duration(v * 60)), ("Overnight HRV", "hrv", lambda v: f"{v:.0f} ms"),
            ("Resting heart rate", "resting_hr", lambda v: f"{v:.0f} bpm"), ("Body Battery high", "battery_high", lambda v: f"{v:.0f}")), strict=True):
        tile.metric(name, text(now[column]) if pd.notna(now[column]) else "–")
        if pd.notna(usual[column]):
            tile.caption(f"Usually {text(usual[column])}")


def _hours(acts: pd.DataFrame, monday: pd.Timestamp) -> None:
    weeks = pd.date_range(end=monday, periods=WEEKS, freq="7D")
    hours = acts.pivot_table(index="week", columns="sport", values="minutes", aggfunc="sum").reindex(weeks).fillna(0) / 60
    fig = look.figure(barmode="stack")
    for sport in SPORTS:
        if sport in hours and hours[sport].any():
            fig.add_bar(x=weeks, y=hours[sport], name=sport, marker=dict(color=look.SPORT[sport], line=dict(color=look.BACKGROUND, width=1)),
                        hovertemplate="%{y:.1f} h")
    fig.update_yaxes(ticksuffix=" h")
    fig.update_xaxes(hoverformat="Week of %b %d", tickformat="%b %d", tickvals=weeks[::-3])
    if fig.data:
        look.show(fig, "hours")
    else:
        st.info("No workouts in this period yet.")
