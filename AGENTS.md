# Instructions for AI coding assistants

This is a starter dashboard (Python and Streamlit) that one person adapts for their own training. Assume they may not know how to code.

**If they want to personalize it, or `MY_DASHBOARD.md` doesn't exist yet, read `PERSONALIZE.md` and follow it before changing anything.**
If `MY_DASHBOARD.md` exists, read it first: it holds what they already told you.

## Rules

- **Never open `.secrets/`**, and never ask for a key, password or calendar address in the chat. They type those into the terminal themselves, with `start.py`.
- **Don't open `.data/` either.** It holds their own health and training data, and Strava's rules don't allow giving data from its API to AI tools.
  Work from the code and the demo data. If something only goes wrong with real data, ask them to describe what they see.
- Never commit `.secrets/`, `.data/` or `MY_DASHBOARD.md`, and don't put personal details in code, tests or demo data.
- The app only reads from the accounts. Ask before adding anything that changes data in Strava, Garmin or Google, costs money, or sends data somewhere new.
- Keep health wording modest. These are estimates from a watch, and the dashboard doesn't give medical advice.
- Say plainly what you tested and what you couldn't.

## Where things are

| File | What it does |
|---|---|
| `config.toml` | Settings the person can edit |
| `app.py` | Draws the sidebar and the chosen page |
| `dashboard/pages/` | One file per page. `__init__.py` lists them and explains what each page is given |
| `dashboard/data.py` | Turns stored answers into tables: `activities`, `recovery`, `events` |
| `dashboard/strava.py`, `garmin.py`, `calendars.py` | Each has `is_connected`, `setup` and `sync` |
| `dashboard/sync.py` | Refreshes every connected source |
| `dashboard/store.py` | SQLite storage. Keeps the full answers, so new pages can use more fields |
| `dashboard/units.py`, `look.py` | Miles or kilometers, colors and chart style |
| `dashboard/demo.py` | Made-up data in the same shape as the real answers |
| `dashboard/cloud.py`, `server.py`, `vercel.json` | Only for the optional website on Vercel |
| `start.py` | Installs the packages and runs everything |

## Commands

On Windows, use `py` instead of `python3`, and `.venv\Scripts\python` instead of `.venv/bin/python`.

```bash
python3 start.py
```

```bash
.venv/bin/python -m pip install pytest
```

```bash
.venv/bin/python -m pytest
```

Run the tests after every change. They use no real accounts. `tests/test_app.py` opens every page in `PAGES`, so new pages are covered automatically.

## How to make common changes

- **A new page:** add a file in `dashboard/pages/` with a `show(d)` function, and one line in `PAGES`.
- **A new Garmin measure:** add it to `DAILY` in `garmin.py`, add a column in `data.recovery`, and add made-up values in `demo.py`.
  The client's methods are listed at <https://github.com/garmin/connect-personal-api-python>.
- **A new setting:** add it to `config.toml` with a short comment.
- **A new source:** copy the shape of `calendars.py`, then add it to `SOURCES` and `NAMES` in `sync.py`, and to `FOR` and `STEPS` in `pages/connections.py`.

## Things that are easy to get wrong

**Strava**
- The activity list has no descriptions, laps or splits. Those need `strava.get(cfg, f"/activities/{id}")`, one request per workout, so save them and watch the request limit.
- `device_watts: false` means the watts are Strava's estimate, not a measurement.
- `start_date_local` ends in `Z` but is the person's local time.
- Every renewed sign-in has to be saved, because Strava can replace the old one.

**Garmin**
- Recent days get revised, so refreshes overlap by a few days.
- Many fields can be missing, and negative stress means "no reading". Never show a missing value as zero.
- `client().download_activity(id)` returns a ZIP with the original FIT file: second-by-second heart rate, pace and power, laps, and swim drills. Garmin's `garmin-fit-sdk` package reads it.
- The activity fields in `data._from_garmin` haven't been checked against a real account. If a column stays empty, ask the person to check it on Garmin Connect.

**Google Calendar**
- The secret address is read-only. Changing events needs Google's Calendar API, for example with a service account that the person shares just that calendar with.
- Titles are free text. If the dashboard should understand them, agree on how they're written, with examples.

**Everything**
- Most workouts recorded on a Garmin also reach Strava. Use one source for the list, or they'll be counted twice.
- Windows doesn't have `%-d` in `strftime`. Use `{day:%b} {day.day}`.
- On Vercel, only the temporary folder can be written, a request can take at most 5 minutes, and the clock is in UTC until `cloud.use_timezone` runs.
