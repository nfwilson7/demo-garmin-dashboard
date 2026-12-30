#!/bin/bash
# Mac: double-click to start the dashboard. To connect an account, use Terminal: python3 start.py strava
cd "$(dirname "$0")" || exit 1
for c in python3.13 python3.14 python3.12 python3; do
  if command -v "$c" >/dev/null && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 12))' 2>/dev/null; then
    exec "$c" start.py "$@"
  fi
done
echo "This needs Python 3.12 or newer. Install it from https://www.python.org/downloads/ and try again."
exit 1
