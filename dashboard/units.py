"""Distances, speeds and times as people read them, in miles or kilometers."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

MILE, YARD, FOOT = 1609.344, 0.9144, 0.3048


def duration(minutes: float) -> str:
    """'45 min' or '1 h 20 min'."""
    minutes = round(minutes)
    if minutes < 60:
        return f"{minutes} min"
    return f"{minutes // 60} h" + (f" {minutes % 60} min" if minutes % 60 else "")


@dataclass(frozen=True)
class Units:
    miles: bool = True

    def name(self, sport: str) -> str:
        if sport == "Swim":
            return "yd" if self.miles else "m"
        return "mi" if self.miles else "km"

    def value(self, sport: str, meters: float) -> float:
        if sport == "Swim":
            return meters / (YARD if self.miles else 1)
        return meters / (MILE if self.miles else 1000)

    def distance(self, sport: str, meters: float) -> str:
        """'5.2 mi', '1,200 yd', or nothing when there's no distance, as for strength work."""
        if pd.isna(meters) or not meters:
            return ""
        return f"{self.value(sport, meters):,.{0 if sport == 'Swim' else 1}f} {self.name(sport)}"

    def pace(self, sport: str, meters: float, minutes: float) -> str:
        """Speed for rides, time per 100 for swims, time per mile or kilometer for the rest."""
        if pd.isna(meters) or not meters or not minutes:
            return ""
        if sport == "Bike":
            return f"{self.value(sport, meters) / minutes * 60:.1f} {'mph' if self.miles else 'km/h'}"
        each = 100 if sport == "Swim" else 1
        seconds = round(minutes * 60 / self.value(sport, meters) * each)
        return f"{seconds // 60}:{seconds % 60:02d} /{'100' if sport == 'Swim' else ''}{self.name(sport)}"

    def climb(self, meters: float) -> str:
        if pd.isna(meters) or not meters:
            return ""
        return f"{meters / FOOT:,.0f} ft" if self.miles else f"{meters:,.0f} m"
