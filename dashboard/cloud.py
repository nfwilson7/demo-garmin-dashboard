"""Optional: what changes when the dashboard runs on Vercel instead of your computer. Delete this and server.py if you don't need it.

Vercel keeps no files between visits and anyone can reach its address, so this module:
- asks for DASHBOARD_PASSWORD before anything else is served,
- reads keys from Vercel's environment variables,
- keeps the downloaded data, and the Strava sign-in that changes over time, in a private Vercel Blob store.
"""

from __future__ import annotations

import asyncio
import base64
import getpass
import hashlib
import hmac
import json
import os
import re
import sqlite3
import subprocess
import sys
import threading
import time
from contextlib import closing
from functools import cache
from pathlib import Path
from urllib.parse import parse_qs, quote

import requests
import streamlit as st

from . import config, sync as sources
from .config import Problem

SIGN_INS = {"STRAVA_SIGN_IN": "STRAVA_FILE"}  # Strava can replace it when it's renewed, so the newest copy is kept in the store
KEYS = {"GARMIN_KEY": "GARMIN_FILE", "CALENDAR_ADDRESS": "CALENDAR_FILE"}
DATABASE = "dashboard.db"
API = "https://vercel.com/api/blob"
TIMEOUT = 30
MIN_PASSWORD = 12
COOKIE, COOKIE_DAYS = "dashboard", 180

_lock = threading.Lock()
_version = ""  # of the saved data this copy of the dashboard has
_oidc = ""  # Vercel sends a fresh one with each request
_not_saved: set[str] = set()
problems: list[str] = []  # keys that couldn't be read, to show on the page


# ---------- keys and sign-ins ----------

def _decoded(name: str) -> str:
    text = os.environ.get(name, "").strip()
    try:
        return base64.b64decode(text, validate=True).decode()
    except ValueError:
        raise Problem(f"{name} in Vercel's environment variables isn't complete. Run start.py vercel on your computer and paste it again.") from None


def start() -> None:
    """Put the keys where the rest of the app expects them, in this copy's private temporary folder."""
    for name, attribute in {**SIGN_INS, **KEYS}.items():
        if os.environ.get(name):
            try:
                config.write_secret(getattr(config, attribute), _decoded(name), tell=False)
            except Problem as e:
                problems.append(str(e))
    config.on_write = _keep_sign_in


def _sign_in(path: Path) -> str | None:
    return next((name for name, attribute in SIGN_INS.items() if getattr(config, attribute) == path), None)


def _pasted(name: str) -> str:
    """Tells apart sign-ins renewed from what's in the environment variable now, and from an older one."""
    return hashlib.sha256(os.environ.get(name, "").strip().encode()).hexdigest()


def _keep_sign_in(path: Path, text: str) -> None:
    if name := _sign_in(path):
        try:
            _put(path.name, json.dumps({"pasted": _pasted(name), "text": text}).encode())
            _not_saved.discard(name)
        except Problem:
            _not_saved.add(name)  # it still works in this copy, and sync() says so


def _load_sign_ins() -> None:
    for name, attribute in SIGN_INS.items():
        path = getattr(config, attribute)
        if not path.exists() or name in _not_saved:
            continue
        text = _decoded(name)
        if found := _get(path.name):
            saved = json.loads(found[0])
            if saved["pasted"] == _pasted(name):
                text = saved["text"]
        config.write_secret(path, text, tell=False)


# ---------- the private Blob store ----------
# The same requests as Vercel's own @vercel/blob library makes.

def _store() -> tuple[str, dict]:
    token, store = os.environ.get("BLOB_READ_WRITE_TOKEN", "").strip(), os.environ.get("BLOB_STORE_ID", "").strip()
    if token.count("_") >= 4:  # vercel_blob_rw_<store>_<secret>
        return token.split("_")[3], {"Authorization": f"Bearer {token}"}
    if store and _oidc:
        store = store.removeprefix("store_")
        return store, {"Authorization": f"Bearer {_oidc}", "x-vercel-blob-store-id": store}
    raise Problem("There's nowhere to keep your data yet. In Vercel, open this project's Storage tab, create a private Blob store "
                     "and connect it, then redeploy.")


def _request(method: str, url: str, headers: dict, **kwargs) -> requests.Response:
    for attempt in range(3):
        try:
            r = requests.request(method, url, headers=headers, timeout=TIMEOUT, **kwargs)
            if r.status_code < 500 and r.status_code != 429:
                return r
            problem = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            problem = type(e).__name__
        if attempt < 2:
            time.sleep(0.5 * 2 ** attempt)
    raise Problem(f"Couldn't reach your private storage on Vercel ({problem}). Try again in a minute.")


def _refused(r: requests.Response) -> Problem:
    return Problem(f"Vercel's private storage refused the request (HTTP {r.status_code}). In Vercel, check the Storage tab: "
                      "the Blob store must be private, connected to this project, and within the free limits.")


def _get(name: str, version: str = "") -> tuple[bytes, str] | None:
    """The newest saved copy and its version. None if there isn't one, or if it's still `version`."""
    store, headers = _store()
    if version:
        headers["If-None-Match"] = version
    # cache=0 skips Vercel's cache, which can hand out an older copy for a while.
    r = _request("GET", f"https://{store.lower()}.private.blob.vercel-storage.com/{quote(name)}?cache=0", headers)
    if r.status_code in (304, 404):
        return None
    if not r.ok:
        raise _refused(r)
    return r.content, r.headers.get("etag", "")


def _put(name: str, data: bytes) -> str:
    _, headers = _store()
    r = _request("PUT", f"{API}/", {**headers, "x-api-version": "12", "x-vercel-blob-access": "private", "x-allow-overwrite": "1",
                                    "x-add-random-suffix": "0", "x-content-type": "application/octet-stream"},
                 params={"pathname": name}, data=data)
    if not r.ok:
        raise _refused(r)
    return r.json().get("etag", "")


def pull() -> None:
    """Get your saved data, unless this copy of the dashboard already has the newest."""
    global _version
    with _lock:
        found = _get(DATABASE, _version if config.DB_PATH.exists() else "")
        if found:
            config.DB_PATH.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            new = config.DB_PATH.with_suffix(".new")
            new.write_bytes(found[0])
            os.replace(new, config.DB_PATH)
            _version = found[1]


def push() -> None:
    """Save this copy's data. All of it can be downloaded again, so the last one to save wins."""
    global _version
    with _lock, closing(sqlite3.connect(config.DB_PATH, timeout=15)) as db:
        _version = _put(DATABASE, db.serialize())


def refresh(cfg: dict) -> list[tuple[str, bool, str]]:
    """Refresh every source, starting from and ending with what's in the store."""
    try:
        _load_sign_ins()
        pull()
    except Problem as e:
        return [("storage", False, str(e))]
    results = sources.run(cfg)
    try:
        push()
    except Problem as e:
        results.append(("storage", False, f"Refreshed, but not saved for next time. {e}"))
    for name in sorted(_not_saved):
        results.append(("storage", False, f"{name.split('_')[0].title()} renewed its sign-in but it couldn't be saved. Refresh again soon to retry. "
                                          "If it stops working, connect it again on your computer, then run start.py vercel."))
    return results


# ---------- in the page ----------

def use_timezone(name: str | None) -> None:
    """Vercel's clock is in UTC. Use the phone's time zone, so 'today' is your today."""
    import tzdata

    zones = Path(tzdata.__file__).parent / "zoneinfo"
    if name and re.fullmatch(r"[A-Za-z0-9_+\-]+(/[A-Za-z0-9_+\-]+)*", name) and (zones / name).is_file():
        if os.environ.get("TZ") != f":{zones / name}":
            os.environ["TZ"] = f":{zones / name}"
            time.tzset()


# An open page uses up Vercel's free hours even when nobody is looking, so it steps aside after a while.
REST = """<script>
if (!window.dashboardRest) {
    window.dashboardRest = true;
    let last = Date.now();
    const used = () => { last = Date.now(); };
    for (const e of ['pointerdown', 'keydown', 'wheel', 'touchmove']) addEventListener(e, used, { passive: true, capture: true });
    document.addEventListener('visibilitychange', () => { if (!document.hidden) used(); });
    setInterval(() => {
        if (Date.now() - last > 20 * 60000) location.replace('/resting');
    }, 30000);
}
</script>"""


def on_each_visit() -> None:
    """Before the page is drawn: use the visitor's time zone, and get the newest saved data once per visit."""
    use_timezone(st.context.timezone)
    st.html(REST, unsafe_allow_javascript=True)
    if "opened" not in st.session_state:
        try:
            pull()
        except Problem as e:
            st.error(str(e))
            st.stop()
        st.session_state["opened"] = True


# ---------- the password ----------

_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Dashboard</title>
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="robots" content="noindex">
<style>body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #0b1224; color: #e8eefb; font: 1rem/1.5 system-ui, sans-serif; }
main { width: min(20rem, 85vw); } h1 { font-size: 1.5rem; margin: 0 0 1rem; } label { display: block; margin-bottom: .35rem; }
input, button { box-sizing: border-box; width: 100%%; min-height: 3rem; font: inherit; border-radius: .75rem; }
input { padding: 0 .9rem; background: #16213c; color: inherit; border: 1px solid #4a6296; }
button { margin-top: .9rem; border: 0; background: #1a9fd0; color: #06101f; font-weight: 600; cursor: pointer; }
:focus-visible { outline: 3px solid #8fd3f0; outline-offset: 2px; }</style></head><body><main><h1>Dashboard</h1>%s</main></body></html>"""
_FORM = """<form method="post" action="/sign-in">%s<input type="text" name="user" value="dashboard" autocomplete="username" hidden>
<label for="p">Password</label><input id="p" name="password" type="password" autocomplete="current-password" required autofocus>
<button>Open</button></form>"""
_RESTING = """<p>Paused, because an open page uses up Vercel's free hours.</p><button onclick="go()">Continue</button>
<script>const go = () => location.replace('/'); document.addEventListener('visibilitychange', () => { if (!document.hidden) go(); });</script>"""


@cache
def _signing_key(password: str) -> bytes:
    return hashlib.scrypt(password.encode(), salt=b"dashboard sign-in", n=2 ** 14, r=8, p=1)


def _signed(password: str, until: str) -> str:
    return hmac.new(_signing_key(password), until.encode(), hashlib.sha256).hexdigest()


def _valid(password: str, value: str) -> bool:
    """Whether a cookie was given out for this password and hasn't run out."""
    until, _, signature = value.partition(".")
    return bool(password and re.fullmatch("[0-9]{1,12}", until) and int(until) > time.time()
                and hmac.compare_digest(signature.encode(), _signed(password, until).encode()))


def _signed_in(password: str, headers: list[tuple[bytes, bytes]]) -> bool:
    cookies = [c.strip().partition("=") for k, v in headers if k == b"cookie" for c in v.decode("latin-1").split(";")]
    return any(name == COOKIE and _valid(password, value) for name, _, value in cookies)


def _password() -> str:
    """The one that opens the website. Empty when it isn't set or is too short, and then nothing opens."""
    password = os.environ.get("DASHBOARD_PASSWORD", "").strip()
    return password if len(password) >= MIN_PASSWORD else ""


class Gate:
    """Wraps the whole site, so nothing is served without the password: no page, no data and no live connection."""

    def __init__(self, app):
        self.app = app
        self.tries = asyncio.Lock()

    async def __call__(self, scope, receive, send) -> None:
        global _oidc
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        password = _password()
        if _signed_in(password, scope["headers"]):
            _oidc = headers.get(b"x-vercel-oidc-token", b"").decode("latin-1") or _oidc
            if scope["path"] == "/resting":
                await _reply(send, 200, _RESTING)
            else:
                await self.app(scope, receive, send)
        elif scope["type"] == "websocket":
            await receive()
            await send({"type": "websocket.close", "code": 1008})
        elif not password:
            await _reply(send, 503, f"<p>This site is locked until <b>DASHBOARD_PASSWORD</b>, at least {MIN_PASSWORD} characters, "
                                    "is set in Vercel's environment variables. Then redeploy.</p>")
        elif scope["path"] == "/sign-in" and scope["method"] == "POST":
            await self._sign_in(password, receive, send)
        else:
            await _reply(send, 401, _FORM % "")

    async def _sign_in(self, password: str, receive, send) -> None:
        body, more = b"", True
        while more and len(body) < 4096:
            message = await receive()
            if message["type"] != "http.request":
                return
            body, more = body + message.get("body", b""), message.get("more_body", False)
        typed = parse_qs(body.decode("latin-1")).get("password", [""])[0].strip()
        async with self.tries:  # one at a time, so guessing is slow
            if not hmac.compare_digest(typed.encode(), password.encode()):
                await asyncio.sleep(1)
                await _reply(send, 401, _FORM % "<p role='alert'>That isn't the password. Try again.</p>")
                return
        until = str(int(time.time()) + COOKIE_DAYS * 86400)
        cookie = f"{COOKIE}={until}.{_signed(password, until)}; Path=/; Max-Age={COOKIE_DAYS * 86400}; HttpOnly; Secure; SameSite=Lax"
        await send({"type": "http.response.start", "status": 303,
                    "headers": [(b"location", b"/"), (b"set-cookie", cookie.encode()), (b"cache-control", b"no-store"), (b"content-length", b"0")]})
        await send({"type": "http.response.body", "body": b""})


async def _reply(send, status: int, content: str) -> None:
    body = (_PAGE % content).encode()
    await send({"type": "http.response.start", "status": status, "headers": [
        (b"content-type", b"text/html; charset=utf-8"), (b"content-length", str(len(body)).encode()), (b"cache-control", b"no-store"),
        (b"x-frame-options", b"DENY"), (b"referrer-policy", b"no-referrer")]})
    await send({"type": "http.response.body", "body": body})


# ---------- on your own computer ----------

def settings(password: str) -> tuple[str, list[str]]:
    """The environment variables to paste into Vercel, and what they cover."""
    lines, covered = [f"DASHBOARD_PASSWORD={password}"], ["your password"]
    for name, attribute in {**SIGN_INS, **KEYS}.items():
        path = getattr(config, attribute)
        if path.exists():
            lines.append(f"{name}={base64.b64encode(path.read_bytes()).decode()}")
            covered.append({"STRAVA_SIGN_IN": "Strava", "GARMIN_KEY": "Garmin", "CALENDAR_ADDRESS": "Google Calendar"}[name])
    return "\n".join(lines) + "\n", covered


def copy_settings() -> None:
    print("This copies your keys, ready to paste into Vercel's environment variables. Nothing is sent anywhere.\n")
    password = getpass.getpass(f"Choose a password for the website, at least {MIN_PASSWORD} letters, numbers or dashes (nothing will appear as you type): ").strip()
    if not re.fullmatch(rf"[A-Za-z0-9_-]{{{MIN_PASSWORD},}}", password):
        raise Problem(f"Use at least {MIN_PASSWORD} characters: letters, numbers, - and _ only.")
    if getpass.getpass("Type it again: ").strip() != password:
        raise Problem("Those didn't match. Run this again.")
    text, covered = settings(password)
    try:
        subprocess.run(["clip" if sys.platform == "win32" else "pbcopy"], input=text, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        path = config.SECRETS / "vercel.env"
        config.write_secret(path, text)
        print(f"Couldn't use the clipboard, so it's saved in {path}. Delete that file once you've pasted it.")
        return
    print(f"\nCopied: {', '.join(covered)}.")
    print("In Vercel, click the first Key box under Environment Variables and paste. Then copy something else, so the keys leave your clipboard.")
