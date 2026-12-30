"""Garmin's daily health measures over time."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from .. import look
from . import Data


def show(d: Data) -> None:
    if not len(d.rec):
        st.info("No Garmin health data yet. The Connections page shows how to get it.")
        return
    days = st.segmented_control("Show", [14, 30, 90], default=30, required=True, format_func=lambda n: f"{n} days", key="days")
    today = pd.Timestamp(d.today)
    rec = d.rec.reindex(pd.date_range(today - pd.Timedelta(days=days - 1), today))

    charts = [("Sleep", "sleep_h", " h", look.VIOLET, ".1f"), ("Overnight HRV", "hrv", " ms", look.BLUE, ".0f"),
              ("Resting heart rate", "resting_hr", " bpm", look.VIOLET, ".0f"), ("Body Battery high", "battery_high", "", look.GREEN, ".0f")]
    for row in (charts[:2], charts[2:]):
        for where, (name, column, unit, color, digits) in zip(st.columns(2, gap="large"), row, strict=True):
            with where:
                st.subheader(name)
                _chart(rec, name, column, unit, color, digits)
    st.caption("Heart rate variability (HRV) is shown with the normal range Garmin worked out for you. "
               "These are estimates from a watch, not medical readings.")


def _chart(rec: pd.DataFrame, name: str, column: str, unit: str, color: str, digits: str) -> None:
    if not rec[column].notna().any():
        st.info("No readings in this period.")
        return
    fig = look.figure(220, showlegend=False)
    if column == "hrv" and rec["hrv_low"].notna().any():
        fig.add_scatter(x=rec.index, y=rec["hrv_low"], mode="lines", line_width=0, hoverinfo="skip")
        fig.add_scatter(x=rec.index, y=rec["hrv_high"], mode="lines", line_width=0, fill="tonexty", fillcolor=look.BAND, hoverinfo="skip")
    if column == "sleep_h":
        fig.add_bar(x=rec.index, y=rec[column], marker_color=color, hovertemplate=f"%{{y:{digits}}}{unit}<extra></extra>")
    else:
        fig.add_scatter(x=rec.index, y=rec[column], mode="lines+markers", line=dict(color=color, width=2), marker_size=5,
                        hovertemplate=f"%{{y:{digits}}}{unit}<extra></extra>")
    fig.update_yaxes(ticksuffix=unit)
    fig.update_xaxes(hoverformat="%a, %b %d", tickformat="%b %d")
    look.show(fig, column)
    average = rec[column].mean()
    st.caption(f"Average: {average:{digits}}{unit}")
