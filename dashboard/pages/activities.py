"""Every workout, with its distance, pace and heart rate."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import look
from ..data import SPORTS
from ..units import duration
from . import Data


def show(d: Data) -> None:
    sports = [s for s in SPORTS if s in set(d.acts["sport"])]
    if not sports:
        st.info("No workouts yet. The Connections page shows how to get them.")
        return
    sport = st.segmented_control("Sport", ["All", *sports], default="All", required=True, key="sport")
    acts = d.acts if sport == "All" else d.acts[d.acts["sport"] == sport]

    by_distance = sport != "All" and acts["meters"].sum() > 0
    unit = d.units.name(sport) if by_distance else "h"
    st.subheader(f"{'Distance' if by_distance else 'Hours'} each week")
    weeks = pd.date_range(acts["week"].min(), pd.Timestamp(d.today), freq="7D")
    totals = acts.groupby("week")[["meters", "minutes"]].sum().reindex(weeks, fill_value=0)
    amounts = totals["meters"].map(lambda m: d.units.value(sport, m)) if by_distance else totals["minutes"] / 60
    fig = look.figure(220)
    fig.add_bar(x=weeks, y=amounts, name=sport, marker_color=look.SPORT.get(sport, look.BLUE),
                hovertemplate=f"%{{y:,.{0 if unit in ('yd', 'm') else 1}f}} {unit}<extra></extra>")
    fig.update_yaxes(ticksuffix=f" {unit}")
    fig.update_xaxes(hoverformat="Week of %b %d", tickformat="%b %d", tickvals=weeks[::-max(1, len(weeks) // 6)])
    look.show(fig, "weekly")

    st.subheader(f"{len(acts)} workout{'' if len(acts) == 1 else 's'}")
    source = d.cfg["activities"]["source"]
    link = "View on Strava" if source == "strava" else "View on Garmin"
    newest = acts.iloc[::-1]
    table = pd.DataFrame({
        "When": newest["start"], "Workout": newest["name"], "Sport": newest["sport"], "Time": newest["minutes"].map(duration),
        "Distance": [d.units.distance(a.sport, a.meters) for a in newest.itertuples()],
        "Pace or speed": [d.units.pace(a.sport, a.meters, a.minutes) for a in newest.itertuples()],
        "Heart rate": _whole(newest["avg_hr"], "bpm"), "Watts": _whole(newest["watts"], "W"), "Climb": newest["climb_m"].map(d.units.climb),
        "Link": newest["link"],
    })
    if d.demo:
        del table["Link"]  # made-up workouts have no page to open
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        "When": st.column_config.DatetimeColumn(format="MMM D, h:mm A"), "Watts": st.column_config.Column(help="Only from a power meter or trainer."),
        "Link": st.column_config.LinkColumn(display_text=link)})


def _whole(values: pd.Series, unit: str) -> pd.Series:
    return values.map(lambda v: "" if pd.isna(v) else f"{v:.0f} {unit}")
