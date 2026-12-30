"""Vercel starts the dashboard here. On your own computer, use start.py instead."""

import os

os.environ["DASHBOARD_HOSTED"] = "1"  # before the dashboard is imported
# Vercel installs packages in a folder Streamlit doesn't recognize, so it would think it's being developed and serve no page.
os.environ["STREAMLIT_GLOBAL_DEVELOPMENT_MODE"] = "false"

from streamlit.starlette import App  # noqa: E402

from dashboard import cloud, config  # noqa: E402

cloud.start()
app = cloud.Gate(App(config.ROOT / "app.py"))
