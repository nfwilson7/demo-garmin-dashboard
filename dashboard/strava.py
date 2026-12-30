"""Strava: a one-time browser sign-in, then your list of activities. Read-only."""

from __future__ import annotations

import getpass
import json
import secrets
import time
import webbrowser
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlparse

import requests

from . import config
from .config import Problem
from .store import Store

AUTH_URL = "https://www.strava.com/oauth/authorize"
TOKEN_URL = "https://www.strava.com/oauth/token"
APP_PAGE = "https://www.strava.com/settings/api"
SCOPE = "read,activity:read_all"
TIMEOUT = 30


def is_connected() -> bool:
    return config.STRAVA_FILE.exists()


# ---------- connecting ----------

def setup(cfg: dict) -> None:
    print(f"Open {APP_PAGE} and create an app if you don't have one. Set its Authorization Callback Domain to: localhost")
    client_id = input("Paste the Client ID, then press Enter: ").strip()
    if not client_id.isdigit():
        raise Problem("The Client ID is a number. Copy it from the Strava page and try again.")
    client_secret = getpass.getpass("Paste the Client Secret (nothing will appear as you paste), then press Enter: ").strip()
    if not client_secret:
        raise Problem("No Client Secret was entered.")
    reply = _ask_in_browser(client_id, cfg["strava"]["callback_port"])
    if "activity:read_all" not in reply.get("scope", ""):
        raise Problem("Strava didn't give access to your activities. Try again and leave every box ticked.")
    _save(client_id, client_secret, _tokens({"client_id": client_id, "client_secret": client_secret,
                                             "code": reply["code"], "grant_type": "authorization_code"}))
    print("Strava is connected.")


def _ask_in_browser(client_id: str, port: int, wait: int = 300) -> dict:
    """Open Strava's approval page and catch its reply on this computer."""
    state = secrets.token_urlsafe(16)  # so only the reply to this request counts
    reply: dict = {}

    class Reply(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            url = urlparse(self.path)
            params = {k: v[0] for k, v in parse_qs(url.query).items()}
            ok = url.path == "/callback" and secrets.compare_digest(params.get("state", "").encode(), state.encode())
            if ok:
                reply.update(params)
            self.send_response(200 if ok else 404)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"<h2>Done. You can close this tab and go back to the terminal.</h2>" if ok else b"")

        def log_message(self, *args):  # the address holds a one-time code
            pass

    try:
        server = HTTPServer(("127.0.0.1", port), Reply)
    except OSError:
        raise Problem(f"Port {port} is in use. Close whatever is using it, or change callback_port in config.toml.") from None
    address = AUTH_URL + "?" + urlencode({
        "client_id": client_id, "redirect_uri": f"http://localhost:{port}/callback", "response_type": "code",
        "approval_prompt": "force", "scope": SCOPE, "state": state})
    print(f"\nOpening Strava. Leave every box ticked, then click Authorize. If your browser doesn't open, visit:\n{address}\n")
    webbrowser.open(address)
    server.timeout, deadline = 5, time.time() + wait
    try:
        while not reply and time.time() < deadline:
            server.handle_request()
    finally:
        server.server_close()
    if not reply:
        raise Problem("Timed out waiting for Strava. Try again.")
    if "code" not in reply:
        raise Problem("Strava access wasn't approved.")
    return reply


def _tokens(data: dict) -> dict:
    try:
        r = requests.post(TOKEN_URL, data=data, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise Problem(f"Couldn't reach Strava ({type(e).__name__}).") from None
    if r.status_code in (400, 401):
        raise Problem("Strava rejected the sign-in. Connect Strava again, and check the Client ID and Client Secret.")
    if not r.ok:
        raise Problem(f"The Strava sign-in failed (HTTP {r.status_code}).")
    return r.json()


def _save(client_id: str, client_secret: str, tokens: dict) -> None:
    config.write_secret(config.STRAVA_FILE, json.dumps({
        "client_id": client_id, "client_secret": client_secret, "access_token": tokens["access_token"],
        "refresh_token": tokens["refresh_token"], "expires_at": tokens["expires_at"]}))


def _access_token() -> str:
    saved = json.loads(config.STRAVA_FILE.read_text(encoding="utf-8"))
    if saved["expires_at"] - time.time() > 300:
        return saved["access_token"]
    tokens = _tokens({"client_id": saved["client_id"], "client_secret": saved["client_secret"],
                      "refresh_token": saved["refresh_token"], "grant_type": "refresh_token"})
    # Strava can send a new refresh token, and the old one then stops working, so this has to be saved every time.
    _save(saved["client_id"], saved["client_secret"], tokens)
    return tokens["access_token"]


# ---------- downloading ----------

def get(cfg: dict, path: str, **params):
    """One request to Strava's API, for example get(cfg, "/activities/123") for one activity's description and laps."""
    try:
        r = requests.get(cfg["strava"]["api_base"].rstrip("/") + path, params=params, timeout=TIMEOUT,
                         headers={"Authorization": f"Bearer {_access_token()}"})
    except requests.RequestException as e:
        raise Problem(f"Couldn't reach Strava ({type(e).__name__}).") from None
    if r.status_code == 429:
        raise Problem("Strava's request limit was reached. Try again in 15 minutes.")
    if r.status_code == 401:
        raise Problem("The sign-in has expired or was removed. Connect Strava again.")
    if r.status_code in (402, 403):
        raise Problem(f"Strava refused access (HTTP {r.status_code}). Its API needs an active Strava subscription.")
    if not r.ok:
        raise Problem(f"Strava returned HTTP {r.status_code}.")
    return r.json()


def sync(cfg: dict, store: Store) -> str:
    first = datetime.now() - timedelta(days=cfg["history_days"])
    after = int(first.replace(tzinfo=timezone.utc).timestamp()) - 86400  # a day of slack, because Strava counts in UTC
    found, page = [], 1
    while batch := get(cfg, "/athlete/activities", after=after, per_page=200, page=page):
        found += batch
        page += 1
    store.replace_activities("strava", [(a["id"], a["start_date_local"], a) for a in found])
    return f"{len(found)} activities."
