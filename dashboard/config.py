"""Settings from config.toml, and where keys and data are kept."""

from __future__ import annotations

import os
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOSTED = bool(os.environ.get("DASHBOARD_HOSTED"))  # set by server.py on Vercel, where only the temporary folder can be written
_HOME = Path(tempfile.gettempdir()) / "dashboard" if HOSTED else ROOT
SECRETS = _HOME / ".secrets"
DATA = _HOME / ".data"
DB_PATH = DATA / "dashboard.db"
DEMO_DB_PATH = DATA / "demo.db"
STRAVA_FILE = SECRETS / "strava.json"
GARMIN_FILE = SECRETS / "garmin_api_key"
GARMIN_TOKEN_CACHE = SECRETS / "garmin-token.json"
CALENDAR_FILE = SECRETS / "calendar_address"


class Problem(Exception):
    """Something to show the user as it is. Never put a key, address or token in one."""


def load() -> dict:
    with open(ROOT / "config.toml", "rb") as f:
        cfg = tomllib.load(f)
    if cfg["units"] not in ("miles", "kilometers"):
        raise Problem('In config.toml, units has to be "miles" or "kilometers".')
    if cfg["activities"]["source"] not in ("strava", "garmin"):
        raise Problem('In config.toml, the activities source has to be "strava" or "garmin".')
    return cfg


on_write = None  # called with each saved secret, so the hosted dashboard can keep renewed sign-ins


def write_secret(path: Path, text: str, tell: bool = True) -> None:
    """Save something private so that only this computer's user can read it."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    if on_write and tell:
        on_write(path, text)
