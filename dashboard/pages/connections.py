"""What's connected, and how to connect the rest."""

from __future__ import annotations

import os

import streamlit as st

from .. import config, data
from ..store import Store
from ..sync import NAMES, SOURCES
from . import Data

PYTHON = "py" if os.name == "nt" else "python3"
FOR = {"strava": "Your workouts", "garmin": "Sleep, HRV, resting heart rate and Body Battery", "calendar": "What's coming up"}
STEPS = {
    "strava": """You need a paid Strava subscription, because Strava requires one for its API.

1. Create an app at [strava.com/settings/api](https://www.strava.com/settings/api). Any name and website work. Set **Authorization Callback Domain** to `localhost`.
2. Run this in a terminal, in this folder, and follow what it says:""",
    "garmin": """1. Create a key on Garmin's [Personal API Key page](https://connect.garmin.com/app/settings/personalApiToken) and copy it. Garmin shows it only once.
2. Run this in a terminal, in this folder, and paste the key:""",
    "calendar": """1. On a computer, open [Google Calendar](https://calendar.google.com), then **Settings** and the name of your calendar.
2. Under **Integrate calendar**, copy the **Secret address in iCal format**. Anyone who has it can read that calendar.
3. Run this in a terminal, in this folder, and paste the address:""",
}


def show(d: Data) -> None:
    store = Store(config.DB_PATH)
    for name, source in SOURCES.items():
        connected = source.is_connected()
        when = data.updated(store, name)
        with st.container(border=True):
            st.markdown(f"**{NAMES[name]}** · {FOR[name]}")
            if connected:
                st.markdown(":material/check_circle: Connected. " + (f"Updated {when:%b} {when.day} at {when.strftime('%I:%M %p').lstrip('0')}." if when else "Press **Refresh now**."))
            elif name == "strava" and d.cfg["activities"]["source"] == "garmin":
                st.markdown("Not needed, because `config.toml` takes your workouts from Garmin.")
            elif config.HOSTED:
                st.markdown(f"Not connected. Connect it on your computer, run `{PYTHON} start.py vercel` there, and paste the result into Vercel's environment variables.")
            else:
                st.markdown("Not connected yet.")
                with st.expander("How to connect"):
                    st.markdown(STEPS[name])
                    st.code(f"{PYTHON} start.py {name}", language="bash")
    st.caption("The dashboard only reads from these accounts. It never changes anything in them.")
