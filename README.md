# Garmin, Strava and Google Calendar dashboard

A starter dashboard for your own training. It connects your accounts and gives you a few simple pages. Then an AI coding assistant
interviews you and turns it into the dashboard you want.

| Page | What it shows | Comes from |
|---|---|---|
| This week | Training so far, last night, hours a week, the next 7 days | All three |
| Activities | Every workout, with distance, pace and heart rate | Strava, or Garmin if you prefer |
| Sleep and recovery | Sleep, HRV, resting heart rate, Body Battery | Garmin |
| Calendar | What's coming up | Google Calendar |

It runs on your own computer, only reads from your accounts, and starts with made-up demo data so you can look around first.

## 1. Try it

1. Install Python 3.12 or newer from [python.org](https://www.python.org/downloads/).
2. Get your own copy: click **Code** > **Download ZIP** above and unzip it. If you use GitHub, you can put it in a new **private** repository instead.
3. Open a terminal in that folder. On a Mac, right-click the folder in Finder and choose **New Terminal at Folder**. On Windows, right-click
   inside the folder and choose **Open in Terminal**.
4. Start it.

   On a Mac:

   ```bash
   python3 start.py
   ```

   On Windows:

   ```bash
   py start.py
   ```

The first start takes a few minutes. Your browser then opens the dashboard, or you can go to <http://localhost:8501>.
Press Control-C in the terminal to stop it.

## 2. Connect your accounts

Connect any of them, in any order. The dashboard's **Connections** page has the same steps. On Windows, type `py` instead of `python3`.

**Garmin**

1. Create a key on Garmin's [Personal API Key page](https://connect.garmin.com/app/settings/personalApiToken) and copy it. Garmin shows it only once.
2. Run this and paste the key:

   ```bash
   python3 start.py garmin
   ```

You choose how long the key lasts, up to a year. When it runs out, create a new one and run this again.

**Strava**

Strava [requires a paid subscription](https://developers.strava.com/docs/getting-started/) to use its API. Without one, set `source = "garmin"`
under `[activities]` in `config.toml`, and your workouts come from Garmin.

1. Create an app at [strava.com/settings/api](https://www.strava.com/settings/api). Any name and website work. Set **Authorization Callback Domain** to `localhost`.
2. Run this, then paste the Client ID and Client Secret:

   ```bash
   python3 start.py strava
   ```

3. Your browser opens Strava. Leave every box ticked and click **Authorize**.

**Google Calendar**

1. On a computer, open [Google Calendar](https://calendar.google.com), then **Settings** and the name of your calendar.
2. Under **Integrate calendar**, copy the **Secret address in iCal format**. Anyone who has it can read that calendar, so don't share it.
3. Run this and paste the address:

   ```bash
   python3 start.py calendar
   ```

After that, click **Refresh now** in the dashboard whenever you want new data.

## 3. Make it yours with an AI coding assistant

1. Open this folder in your assistant, for example Claude Code, Codex, Cursor or Gemini CLI.
2. Paste this:

   ```text
   Read PERSONALIZE.md and follow it. Interview me before you change anything.
   ```

It asks how you train, what you use Garmin, Strava and your calendar for, and what you want to see. Then it suggests a plan, and builds it once you
agree. You don't need to know how to code. Type keys and passwords only into the terminal, never into the chat.

You can also change simple things yourself in `config.toml`: the title, miles or kilometers, and how far back to download.

## Open it from your phone (optional)

This puts a password-protected copy on [Vercel](https://vercel.com). Your data and keys are then stored there too. Get everything working on your computer first.

1. Put your copy in a **private** GitHub repository.
2. On your computer, run this and choose a password for the website. It copies your keys, ready to paste:

   ```bash
   python3 start.py vercel
   ```

3. In Vercel, click **Add New** > **Project** and import your repository. Under **Environment Variables**, click the first **Key** box and paste. Click **Deploy**.
4. In the project, open **Storage**, create a **Blob** store, choose **Private** and connect it to the project. If it offers a read-write token, leave that ticked.
5. Under **Deployments**, open the menu next to the newest one and click **Redeploy**.
6. Open the project's address on your phone, sign in, open the sidebar and tap **Refresh now**.

From then on, refresh only on the website. Strava can replace the sign-in when it's renewed, so refreshing in both places can sign one of them out.

## Privacy

- Keys are kept in `.secrets` and your data in `.data`, both in this folder. Git ignores them, so they aren't uploaded with your code.
- Don't share a copy of the folder without deleting those two first.
- The dashboard sends nothing to anyone except the services you connect. Your AI assistant is a separate program with its own privacy rules.

## If something doesn't work

- **"This needs Python 3.12 or newer":** install it from python.org, then open a new terminal.
- **"Port 8501 is already in use", or a different address:** the dashboard is already running in another terminal. Stop it with Control-C first.
- **Strava says the redirect address is invalid:** check that **Authorization Callback Domain** is exactly `localhost`.
- **Garmin stops updating:** the key has probably run out. Create a new one and run `start.py garmin` again.

This project isn't made or endorsed by Garmin, Strava or Google. Watch measurements are estimates, not medical readings.

## License

This project uses the [Apache License 2.0](LICENSE). In plain words:

**You can**, for free and without asking:

- use it, for yourself or in a business
- change it however you like
- share it, publish your own version, or sell it

**If you share it**, changed or not, you must:

- include the [LICENSE](LICENSE) file
- keep the copyright notices, and the credit in the [NOTICE](NOTICE) file
- say in each file you changed that you changed it

You don't have to publish your changes, and none of this applies if you only use it yourself.

**Patents.** Everyone who contributes code also lets you use any patents of theirs that their contribution needs. You lose that if you sue someone claiming that
this project infringes a patent.

**Names.** The license doesn't let you use the author's name or trademarks, except to say where the code came from.

**There's no warranty.** The code comes as is. If it breaks, loses data or shows a wrong number, the author isn't liable. Check anything important in
the original app.

**What the license doesn't cover:**

- **Garmin, Strava and Google.** Their names, logos and data belong to them, and you agree to their terms when you connect an account. Those terms can be
  stricter than this license, for example about business use, showing data to other people, or using it with AI. Read
  [Strava's API policy](https://www.strava.com/legal/api_policy) and Garmin's [Personal API FAQ](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)
  before you share or sell anything that uses them.
- **Other people's code.** The packages in `requirements.txt` have their own licenses.
- **Your own data.** Training and health data you download isn't part of this project, and using the code gives nobody a right to it.

This is a summary to help you, not legal advice. If it differs from the [LICENSE](LICENSE) file, that file counts.
