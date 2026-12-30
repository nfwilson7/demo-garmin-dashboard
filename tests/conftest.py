import pytest

from dashboard import config


@pytest.fixture(autouse=True)
def own_folder(tmp_path, monkeypatch):
    """Tests never touch your real keys or data."""
    for name in ("DB_PATH", "DEMO_DB_PATH", "STRAVA_FILE", "GARMIN_FILE", "GARMIN_TOKEN_CACHE", "CALENDAR_FILE"):
        monkeypatch.setattr(config, name, tmp_path / getattr(config, name).name)
    monkeypatch.setattr(config, "SECRETS", tmp_path)
