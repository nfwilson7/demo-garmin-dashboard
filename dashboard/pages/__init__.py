"""The pages, in the order they appear.

To add one: make a file here with a `show(d)` function, then add it to PAGES. `d` holds everything a page needs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd

from ..store import Store
from ..units import Units


@dataclass(frozen=True)
class Data:
    cfg: dict            # config.toml
    store: Store         # what each service sent, unchanged
    acts: pd.DataFrame   # one row per workout, see data.activities
    rec: pd.DataFrame    # one row per day of Garmin health data, see data.recovery
    events: list[dict]   # calendar events in order, see data.events
    today: date
    units: Units
    demo: bool


from . import activities, calendar, connections, recovery, week  # noqa: E402

PAGES = {
    "This week": week.show,
    "Activities": activities.show,
    "Sleep and recovery": recovery.show,
    "Calendar": calendar.show,
    "Connections": connections.show,
}
