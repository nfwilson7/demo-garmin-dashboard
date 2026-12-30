"""start.py, without installing anything."""

import subprocess
import sys

import pytest

import start


def run(monkeypatch, *args):
    called = []
    monkeypatch.setattr(start, "prepare", lambda: None)
    monkeypatch.setattr(start.subprocess, "call", lambda command, cwd: called.append(command[1:]) or 0)
    monkeypatch.setattr(sys, "argv", ["start.py", *args])
    return start.main(), called


def test_commands(monkeypatch):
    assert run(monkeypatch) == (0, [["-m", "streamlit", "run", "app.py"]])
    assert run(monkeypatch, "garmin") == (0, [["-m", "dashboard", "garmin"]])
    for wrong in (["nonsense"], ["garmin", "extra"]):
        assert run(monkeypatch, *wrong) == (2, [])


def test_a_failed_install_is_explained(monkeypatch, capsys):
    def fail():
        raise subprocess.CalledProcessError(1, "pip")

    monkeypatch.setattr(start, "prepare", fail)
    monkeypatch.setattr(sys, "argv", ["start.py"])
    assert start.main() == 1 and "internet" in capsys.readouterr().out


@pytest.mark.parametrize("command", ["strava", "garmin", "calendar"])
def test_leaving_a_question_empty_changes_nothing(command):
    """The real commands, answered with nothing."""
    done = subprocess.run([sys.executable, "-c", f"""
import builtins, getpass, sys
from pathlib import Path
from dashboard import config
builtins.input = getpass.getpass = lambda *a: ""
config.write_secret = lambda *a, **k: sys.exit("saved something")
sys.argv = ["dashboard", "{command}"]
import runpy; runpy.run_module("dashboard", run_name="__main__")
"""], cwd=start.ROOT, capture_output=True, text=True)
    assert done.returncode == 1 and "Traceback" not in done.stderr and "saved something" not in done.stderr
