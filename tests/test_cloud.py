"""The hosted dashboard: the password, private storage and keys, against a stand-in for Vercel Blob."""

import asyncio
import base64
import json
import os
import re
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest

from dashboard import cloud, config, sync
from dashboard.store import Store

PASSWORD = "correct-horse-battery"
TOKEN = "vercel_blob_rw_Store1_secret"


class FakeBlob(BaseHTTPRequestHandler):
    files: dict = {}
    seen: list = []
    down = False

    def log_message(self, *args):
        pass

    def _send(self, status, body=b"", **headers):
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if status != 304:
            self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        self.seen.append(("GET", url.path, dict(self.headers)))
        assert parse_qs(url.query) == {"cache": ["0"]}
        if self.down or self.headers["Authorization"] != f"Bearer {TOKEN}":
            return self._send(403)
        if url.path[1:] not in self.files:
            return self._send(404)
        data, etag = self.files[url.path[1:]]
        self._send(304 if self.headers.get("If-None-Match") == etag else 200, data, etag=etag)

    def do_PUT(self):
        url, data = urlparse(self.path), self.rfile.read(int(self.headers["Content-Length"]))
        self.seen.append(("PUT", url.path, dict(self.headers)))
        if self.down or self.headers["x-vercel-blob-access"] != "private" or self.headers["x-allow-overwrite"] != "1":
            return self._send(403)
        etag = f'"{len(self.seen)}"'
        self.files[parse_qs(url.query)["pathname"][0]] = (data, etag)
        self._send(200, json.dumps({"etag": etag}).encode())


@pytest.fixture
def blob(tmp_path, monkeypatch):
    for name in ("DB_PATH", *cloud.SIGN_INS.values(), *cloud.KEYS.values()):
        monkeypatch.setattr(config, name, tmp_path / "here" / getattr(config, name).name)
    for name in (*cloud.SIGN_INS, *cloud.KEYS, "BLOB_STORE_ID"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(config, "SECRETS", tmp_path / "here")
    monkeypatch.setattr(config, "on_write", None)
    monkeypatch.setattr(cloud, "_version", "")
    monkeypatch.setattr(cloud, "_not_saved", set())
    monkeypatch.setattr(cloud, "problems", [])
    monkeypatch.setenv("BLOB_READ_WRITE_TOKEN", TOKEN)
    FakeBlob.files, FakeBlob.seen, FakeBlob.down = {}, [], False
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeBlob)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base, real = f"http://127.0.0.1:{server.server_port}", cloud.requests.request
    monkeypatch.setattr(cloud.requests, "request", lambda method, url, **kw: real(
        method, re.sub(r"^https://(store1\.private\.blob\.vercel-storage\.com|vercel\.com)", base, url), **kw))
    yield FakeBlob
    server.shutdown()
    server.server_close()


def paste(monkeypatch, name, text):
    monkeypatch.setenv(name, base64.b64encode(text.encode()).decode())


def forget(monkeypatch):
    """As if Vercel started a new copy of the dashboard, with an empty disk."""
    for name in ("DB_PATH", *cloud.SIGN_INS.values()):
        getattr(config, name).unlink(missing_ok=True)
    monkeypatch.setattr(cloud, "_version", "")


def test_data_survives_a_new_copy(blob, monkeypatch):
    Store(config.DB_PATH).set_meta("strava_synced", "2026-12-28T08:00")
    cloud.push()
    cloud.pull()  # nothing newer, so nothing is downloaded
    assert blob.seen[-1][2]["If-None-Match"] == blob.files["dashboard.db"][1]
    forget(monkeypatch)
    cloud.pull()
    assert Store(config.DB_PATH).get_meta("strava_synced") == "2026-12-28T08:00"


def test_renewed_sign_ins_are_kept(blob, monkeypatch):
    paste(monkeypatch, "STRAVA_SIGN_IN", '{"refresh_token": "r1"}')
    cloud.start()
    assert json.loads(config.STRAVA_FILE.read_text())["refresh_token"] == "r1"
    monkeypatch.setattr(sync, "run", lambda cfg: Store(config.DB_PATH) and [("strava", True, "ok")])
    config.write_secret(config.STRAVA_FILE, '{"refresh_token": "r2"}')  # as strava.py does when it renews
    forget(monkeypatch)
    cloud.start()
    assert cloud.refresh({}) == [("strava", True, "ok")]
    assert json.loads(config.STRAVA_FILE.read_text())["refresh_token"] == "r2"
    paste(monkeypatch, "STRAVA_SIGN_IN", '{"refresh_token": "r9"}')  # connected again on your computer
    forget(monkeypatch)
    cloud.start()
    cloud.refresh({})
    assert json.loads(config.STRAVA_FILE.read_text())["refresh_token"] == "r9"


def test_storage_problems_are_shown(blob, monkeypatch):
    paste(monkeypatch, "STRAVA_SIGN_IN", '{"refresh_token": "r1"}')
    cloud.start()
    ran = []
    monkeypatch.setattr(sync, "run", lambda cfg: ran.append(1) or [])
    blob.down = True
    assert "refused" in cloud.refresh({})[0][2] and not ran  # a sign-in that can't be saved isn't used up
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN")
    assert "private Blob store" in cloud.refresh({})[0][2]
    monkeypatch.setenv("CALENDAR_ADDRESS", "not complete")
    cloud.start()
    assert len(cloud.problems) == 1 and "CALENDAR_ADDRESS" in cloud.problems[0]


def test_vercels_own_sign_in_works_without_a_token(blob, monkeypatch):
    monkeypatch.delenv("BLOB_READ_WRITE_TOKEN")
    monkeypatch.setenv("BLOB_STORE_ID", "store_Store1")
    monkeypatch.setattr(cloud, "_oidc", TOKEN)
    cloud._put("x", b"1")
    assert cloud._get("x")[0] == b"1"
    assert {h["x-vercel-blob-store-id"] for _, _, h in blob.seen} == {"Store1"}


def test_settings_to_paste(blob, monkeypatch):
    config.write_secret(config.STRAVA_FILE, '{"refresh_token": "r1"}')
    config.write_secret(config.GARMIN_FILE, "garmin-key")
    text, covered = cloud.settings(PASSWORD)
    assert covered == ["your password", "Strava", "Garmin"]
    for line in text.splitlines():
        name, value = line.split("=", 1)
        assert re.fullmatch(r"[A-Za-z0-9_+/=-]+", value)  # nothing a settings page could read differently
        monkeypatch.setenv(name, value)
    config.GARMIN_FILE.unlink()
    cloud.start()
    assert config.GARMIN_FILE.read_text() == "garmin-key"


# ---------- the password ----------

def ask(path="/", method="GET", cookie="", body=b"", kind="http"):
    """One request through the gate. Returns (status or websocket event, headers, body, whether the app was reached)."""
    reached, sent = [], []

    async def app(scope, receive, send):
        reached.append(scope["path"])

    async def receive():
        return {"type": "http.request", "body": body} if kind == "http" else {"type": "websocket.connect"}

    async def send(message):
        sent.append(message)

    scope = {"type": kind, "path": path, "headers": [(b"cookie", b"_vercel_jwt=a.b.c; other"), (b"cookie", cookie.encode())]}
    if kind == "http":
        scope["method"] = method
    asyncio.run(cloud.Gate(app)(scope, receive, send))
    first = sent[0] if sent else {}
    return first.get("status", first.get("type")), dict(first.get("headers", [])), b"".join(m.get("body", b"") for m in sent), bool(reached)


@pytest.mark.parametrize("path", ["/", "/_stcore/health", "/_stcore/stream", "/static/x.js", "/media/a", "/sign-in", "/resting", "//", "/app.py"])
def test_nothing_is_served_without_the_password(path, monkeypatch):
    monkeypatch.setenv("DASHBOARD_PASSWORD", PASSWORD)
    good = f"dashboard=99999999999.{cloud._signed(PASSWORD, '99999999999')}"
    for cookie in ("", "dashboard=", "dashboard=1.x", "dashboard=99999999999.", f"dashboard=1000.{cloud._signed(PASSWORD, '1000')}",
                   good.replace("9.", "8."), f"dashboard=99999999999.{cloud._signed('some-other-password', '99999999999')}"):
        status, _, _, reached = ask(path, cookie=cookie)
        assert status == 401 and not reached
        assert ask(path, cookie=cookie, kind="websocket")[::3] == ("websocket.close", False)
    assert ask("/_stcore/stream", cookie=good)[3] and ask("/_stcore/stream", cookie=good, kind="websocket")[3]


@pytest.mark.parametrize("password", [None, "", "short"])
def test_locked_until_a_password_is_set(password, monkeypatch):
    monkeypatch.delenv("DASHBOARD_PASSWORD", raising=False)
    if password is not None:
        monkeypatch.setenv("DASHBOARD_PASSWORD", password)
    cookie = f"dashboard=99999999999.{cloud._signed(password or '', '99999999999')}"
    status, _, body, reached = ask(cookie=cookie)
    assert status == 503 and b"DASHBOARD_PASSWORD" in body and not reached
    assert ask("/sign-in", "POST", body=f"password={password or ''}".encode())[0] == 503
    assert not ask(cookie=cookie, kind="websocket")[3]


def test_signing_in(monkeypatch):
    monkeypatch.setenv("DASHBOARD_PASSWORD", PASSWORD)
    assert ask("/sign-in", "POST", body=b"password=wrong")[0] == 401
    status, headers, _, reached = ask("/sign-in", "POST", body=f"user=dashboard&password={PASSWORD}".encode())
    cookie = headers[b"set-cookie"].decode()
    assert status == 303 and headers[b"location"] == b"/" and not reached
    assert all(part in cookie for part in ("HttpOnly", "Secure", "SameSite=Lax")) and PASSWORD not in cookie
    assert ask(cookie=cookie.split(";")[0])[3]
    monkeypatch.setenv("DASHBOARD_PASSWORD", PASSWORD + "-changed")  # signs every device out
    assert not ask(cookie=cookie.split(";")[0])[3]


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="Vercel runs Linux")
def test_the_phones_time_zone(monkeypatch):
    monkeypatch.setenv("TZ", "UTC")
    cloud.use_timezone("America/New_York")
    assert time.localtime(1798434000).tm_hour != time.gmtime(1798434000).tm_hour
    kept = os.environ["TZ"]
    for bad in (None, "", "../../etc/passwd", "Nowhere/Land", "/etc/passwd"):
        cloud.use_timezone(bad)
        assert os.environ["TZ"] == kept
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()


def test_vercel_can_start_it(tmp_path):
    """server.py, as Vercel runs it: locked without a password, and then the real page."""
    code = """
import socket, threading, time
import requests, streamlit, uvicorn
from server import app
from dashboard import config
assert not streamlit.config.get_option("global.developmentMode")
sock = socket.create_server(("127.0.0.1", 0))
server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True).start()
while not server.started:
    time.sleep(0.05)
site = f"http://127.0.0.1:{sock.getsockname()[1]}"
first = requests.get(site)
assert first.status_code == 401 and "streamlit" not in first.text.lower()
answer = requests.post(site + "/sign-in", data={"password": "correct-horse-battery"}, allow_redirects=False)
cookie = {"Cookie": answer.headers["set-cookie"].split(";")[0]}
assert "<title>Streamlit</title>" in requests.get(site, headers=cookie).text
assert requests.get(site + "/_stcore/health", headers=cookie).text == "ok"
print(config.DB_PATH)
server.should_exit = True
"""
    env = {k: v for k, v in os.environ.items() if not k.startswith("STREAMLIT_")}
    done = subprocess.run([sys.executable, "-c", code], cwd=config.ROOT, capture_output=True, text=True,
                          env=env | {"DASHBOARD_PASSWORD": PASSWORD, "TMPDIR": str(tmp_path), "TEMP": str(tmp_path)})
    assert done.returncode == 0, done.stderr[-2000:]
    assert done.stdout.strip().startswith(str(tmp_path))  # nothing is written next to the code


def test_vercel_installs_the_requirements():
    assert not (config.ROOT / "pyproject.toml").exists()  # Vercel would read this instead of requirements.txt
