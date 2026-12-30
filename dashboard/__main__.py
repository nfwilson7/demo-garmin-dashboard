"""What `python3 start.py <command>` runs."""

import sys

from . import calendars, cloud, config, garmin, strava, sync


def main() -> int:
    command, cfg = sys.argv[1], config.load()
    try:
        if command == "vercel":
            cloud.copy_settings()
            return 0
        if command != "refresh":
            {"strava": strava, "garmin": garmin, "calendar": calendars}[command].setup(cfg)
            print("\nDownloading your data...")
    except (config.Problem, KeyboardInterrupt) as e:
        print(f"\n{e or 'Stopped.'}")
        return 1
    results = sync.run(cfg)
    for _, _, message in results:
        print(message)
    return 0 if all(ok for _, ok, _ in results) else 1


sys.exit(main())
