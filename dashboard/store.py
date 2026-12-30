"""Local SQLite storage. It keeps what each service sent, so new pages can use more of it without downloading again."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS activities (
    source TEXT NOT NULL, id INTEGER NOT NULL, start_local TEXT NOT NULL, json TEXT NOT NULL, PRIMARY KEY (source, id));
CREATE TABLE IF NOT EXISTS garmin_daily (
    kind TEXT NOT NULL, day TEXT NOT NULL, json TEXT NOT NULL, PRIMARY KEY (kind, day));
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class Store:
    def __init__(self, path: Path):
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = path
        with closing(self._connect()) as db, db:
            db.executescript(SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=15)

    def replace_activities(self, source: str, rows: list[tuple[int, str, dict]]) -> None:
        """Rows are (id, local start time, activity). Replacing them all also drops the ones deleted at the source."""
        with closing(self._connect()) as db, db:
            db.execute("DELETE FROM activities WHERE source=?", (source,))
            db.executemany("INSERT OR REPLACE INTO activities VALUES (?,?,?,?)",
                           [(source, i, start, json.dumps(a)) for i, start, a in rows])

    def activities(self, source: str) -> list[dict]:
        with closing(self._connect()) as db:
            return [json.loads(r[0]) for r in db.execute(
                "SELECT json FROM activities WHERE source=? ORDER BY start_local", (source,))]

    def save_garmin(self, kind: str, rows: dict[str, dict]) -> None:
        with closing(self._connect()) as db, db:
            db.executemany("INSERT OR REPLACE INTO garmin_daily VALUES (?,?,?)",
                           [(kind, day, json.dumps(row)) for day, row in rows.items()])

    def garmin(self, kind: str) -> dict[str, dict]:
        with closing(self._connect()) as db:
            return {day: json.loads(row) for day, row in db.execute(
                "SELECT day, json FROM garmin_daily WHERE kind=? ORDER BY day", (kind,))}

    def get_meta(self, key: str) -> str | None:
        with closing(self._connect()) as db:
            row = db.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
            return row[0] if row else None

    def set_meta(self, key: str, value: str) -> None:
        with closing(self._connect()) as db, db:
            db.execute("INSERT OR REPLACE INTO meta VALUES (?,?)", (key, value))
