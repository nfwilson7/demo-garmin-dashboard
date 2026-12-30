"""The dashboard. Start it with: python3 start.py (on Windows: py start.py)"""

from datetime import date

import streamlit as st

from dashboard import cloud, config, data, demo, look, sync
from dashboard.pages import PAGES, Data
from dashboard.store import Store
from dashboard.units import Units

try:
    cfg = config.load()
except (config.Problem, ValueError, KeyError) as e:
    st.error(f"There's a problem in config.toml: {e}")
    st.stop()
st.set_page_config(page_title=cfg["title"], page_icon=":material/monitoring:", layout="wide")
st.html(look.CSS)
if config.HOSTED:
    cloud.on_each_visit()

live = Store(config.DB_PATH)
has_data = any(live.get_meta(f"{name}_synced") for name in sync.SOURCES)

with st.sidebar:
    if st.button("Refresh now", icon=":material/refresh:", type="primary", width="stretch"):
        with st.spinner("Fetching your data..."):
            st.session_state["results"] = cloud.refresh(cfg) if config.HOSTED else sync.run(cfg)
        if any(ok for _, ok, _ in st.session_state["results"]):
            st.session_state["demo"] = False
        st.rerun()
    use_demo = st.toggle("Show demo data", value=not has_data, key="demo")
    for _, ok, message in st.session_state.get("results", []):
        (st.success if ok else st.warning)(message)
    for problem in cloud.problems:
        st.warning(problem)

store = live
if use_demo:
    if "demo-ready" not in st.session_state or not config.DEMO_DB_PATH.exists():
        demo.build(cfg)
        st.session_state["demo-ready"] = True
    store = Store(config.DEMO_DB_PATH)

st.title(cfg["title"])
if use_demo:
    st.info("This is made-up demo data. Open Connections to add your own.", icon=":material/science:")
source = cfg["activities"]["source"]
d = Data(cfg=cfg, store=store, acts=data.activities(store, source), rec=data.recovery(store), events=data.events(store),
         today=date.today(), units=Units(cfg["units"] == "miles"), demo=use_demo)
page = st.segmented_control("Page", list(PAGES), default=next(iter(PAGES)), required=True, key="page", label_visibility="collapsed")
PAGES[page](d)
if source == "strava" and page in ("This week", "Activities") and not use_demo:
    st.caption("Powered by Strava")  # Strava asks apps that show its data to say so
