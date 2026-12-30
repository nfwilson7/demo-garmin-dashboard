"""Colors and chart style, shared by every page."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

INK, MUTED, GRID, BACKGROUND = "#e8eefb", "#93a4c3", "#1f2c49", "#0b1224"
# One color per sport on every page. The five sports were checked for color blindness and contrast against the dark background. "Other" is a plain light gray.
SPORT = {"Swim": "#338ced", "Bike": "#e76624", "Run": "#00a888", "Walk": "#d28e05", "Strength": "#c052b0", "Other": "#c9d2e4"}
BLUE, VIOLET, GREEN, BAND = "#1a9fd0", "#9a4cf0", "#00a888", "rgba(26,159,208,0.16)"

CSS = """<style>
.block-container { padding-top: 3.2rem; max-width: 1200px; }
[class*="st-key-tiles"] [data-testid="stMetricValue"] { font-size: 1.7rem; }
@media (max-width: 640px) {
  .block-container { padding: 3.2rem .9rem 3rem; }
  /* Two tiles side by side on a phone, instead of one long column. */
  [class*="st-key-tiles"] [data-testid="stHorizontalBlock"] { display: grid; grid-template-columns: 1fr 1fr; gap: .9rem; }
  [class*="st-key-tiles"] [data-testid="stColumn"] { min-width: 0; width: auto; }
}
</style>"""


def figure(height: int = 260, **layout) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(height=height, margin=dict(l=8, r=8, t=8, b=8), paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=MUTED, size=12), legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, traceorder="normal"),
                      hoverlabel=dict(font_size=13, bgcolor="#16213c", bordercolor="#2b4170", font_color=INK),
                      hovermode="x unified", dragmode=False, bargap=0.25, **layout)
    fig.update_xaxes(showgrid=False, linecolor=GRID, automargin=True)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, automargin=True)
    return fig


def show(fig: go.Figure, key: str) -> None:
    st.plotly_chart(fig, key=key, theme=None, config={"displayModeBar": False})
