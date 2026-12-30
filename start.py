"""Sets up what the dashboard needs, then runs it. Works on Mac, Windows and Linux.

    python3 start.py            start the dashboard (on Windows: py start.py)
    python3 start.py strava     connect Strava
    python3 start.py garmin     connect Garmin
    python3 start.py calendar   connect Google Calendar
    python3 start.py refresh    download new data without opening the dashboard
    python3 start.py vercel     copy your keys, ready to paste into Vercel (optional)
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
COMMANDS = ("strava", "garmin", "calendar", "refresh", "vercel")


def prepare() -> None:
    """Install the packages into this folder's own .venv, the first time and whenever requirements.txt changes."""
    wanted, installed = (ROOT / "requirements.txt").read_text(), VENV / "installed.txt"
    if PYTHON.exists() and installed.exists() and installed.read_text() == wanted:
        return
    print("Installing what the dashboard needs. This can take a few minutes the first time...", flush=True)
    if not PYTHON.exists():
        subprocess.run([sys.executable, "-m", "venv", str(VENV)], check=True)
    subprocess.run([str(PYTHON), "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r", "requirements.txt"], cwd=ROOT, check=True)
    installed.write_text(wanted)


def main() -> int:
    args = sys.argv[1:]
    if sys.version_info < (3, 12):
        print("This needs Python 3.12 or newer. Install it from https://www.python.org/downloads/ and try again.")
        return 1
    if len(args) > 1 or (args and args[0] not in COMMANDS):
        print(__doc__)
        return 2
    try:
        prepare()
        run = ["-m", "dashboard", args[0]] if args else ["-m", "streamlit", "run", "app.py"]
        return subprocess.call([str(PYTHON), *run], cwd=ROOT)
    except subprocess.CalledProcessError:
        print("\nSetting up didn't work. Check your internet connection and the messages above, then try again.")
        return 1
    except KeyboardInterrupt:  # Control-C stops the dashboard
        return 0


if __name__ == "__main__":
    sys.exit(main())
