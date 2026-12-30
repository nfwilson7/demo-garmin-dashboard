# Personalizing this dashboard

*For the AI coding assistant. If you're the person whose dashboard this is, paste this into your assistant:
"Read PERSONALIZE.md and follow it. Interview me before you change anything."*

Your job is to find out how this person trains and what they want to see, then change the starter to fit. Interview first and build second.
Read `AGENTS.md` too. Its rules apply the whole time.

## Step 1: Get ready

1. Read `README.md`, `AGENTS.md`, `config.toml` and the files in `dashboard/pages/`. Don't change anything yet.
2. If `MY_DASHBOARD.md` exists, read it and ask only what's new or has changed.
3. Ask whether the dashboard already starts on their computer. If not, help with that first. The demo data gives you both something to point at.

## Step 2: Interview

How to ask:

- Ask **one group at a time**, with 2 to 4 questions, then wait for the answer. Don't paste this whole list.
- Use plain words. Offer a few example answers, and say "not sure" is fine. When they're not sure, suggest a default and say why.
- Skip what they've already told you. Follow up on anything vague: for "I want to see progress", ask in what, and what would count as progress.
- Don't assume they do triathlons, are training for a race, or use all three services.
- Health is their choice to share. Ask only if there's something the dashboard should take into account, and don't press.

### A. You and your goal

- What do you do: running, cycling, swimming, gym, walking, something else? How often in a normal week?
- Are you working toward something, such as a race with a date, a distance, a habit or coming back from an injury? Or do you mostly want to keep an eye on things?
- **When you open this dashboard, what question should it answer in the first ten seconds?** This matters most.
- What do you use for that today, and what annoys you about it?

### B. How you use Garmin

- Which Garmin device do you have? Do you wear it day and night, or only for workouts? (Without nights, there's no sleep or HRV to show.)
- Which numbers do you look at now, and which do you ignore?
- Does anything ever change what you do that day, such as poor sleep or low Body Battery? If so, how?
- Do you use laps, structured workouts, swim drills or a power meter?

### C. How you use Strava

- Do you use Strava, and do you pay for it? (Its API needs a subscription.)
- Do all your workouts get there from your Garmin, or do some come from elsewhere, such as Zwift, a phone or typed in by hand?
- Do you write anything in titles or descriptions that the dashboard should understand, such as how it felt? Ask for a made-up example.
- When Garmin and Strava differ, which do you trust?

Then choose the source for workouts. **Strava** fits if some workouts only exist there, or if they write notes there. **Garmin** fits if everything is recorded on
the watch or they don't pay for Strava.

### D. How you use Google Calendar

- Is your training in your calendar? In its own calendar, or mixed with everything else?
- Who puts it there: you, a coach or an app? How are the titles written? Ask for two or three examples.
- Should the dashboard only show what's coming, or also compare what was planned with what you did?
- Would you ever want to change the calendar from the dashboard, such as checking off a workout? (That takes extra setup.)

### E. What to show

- Go through the starter's pages: what stays, what goes, and what's missing?
- Which matters more: today, this week, or how things change over months?
- Which comparisons mean something to you: last week, the same time last year, your plan, a goal?
- Should it call things out, such as a missed workout or a week far above normal, or just show the numbers?

### F. Look and feel

- Miles or kilometers? Monday or Sunday as the first day of the week?
- Dark or light? Any colors, or a dashboard you like the look of?
- Lots of numbers on one page, or a few big ones?
- What should it be called?

### G. Where it runs, and who sees it

- Is your own computer enough, or do you want it on your phone too? (That means putting it online, with your data stored there.)
- Is it only for you? If others should see it, check Strava's current rules first, because they limit showing a person's data to anyone else.
- How comfortable are you with a terminal and with GitHub?
- Is there anything you don't want shown or stored, or anything you're not willing to pay for?

## Step 3: Agree on a plan

1. Write what you learned in `MY_DASHBOARD.md`: the goal, the ten-second question, how they use each service, what they want, what they don't want, and decisions made.
   Git ignores this file, because it can hold personal details.
2. Show a short plan in plain words: what changes on each page, in what order, and anything that needs setup, costs money or can't be done. If an idea
   needs data that Garmin or Strava doesn't give, say so now.
3. Put the thing that answers their ten-second question first. Suggest leaving out anything that doesn't help with their goal.
4. **Wait for a clear yes before you build.**

## Step 4: Build in small steps

1. Start with `config.toml`: title, units, source and days.
2. Remove what they don't want, so the rest is easier to change. If they'll never use the website, `server.py`, `vercel.json`, `dashboard/cloud.py`, its uses in
   `app.py` and `dashboard/__main__.py`, and `tests/test_cloud.py` can go too.
3. Make one change at a time. Add demo data for it, run the tests, look at the page if you can, and let them see it before the next one.
4. Once their accounts are connected, ask whether the numbers match what Garmin and Strava show. Demo data can't tell you that.
5. Keep `MY_DASHBOARD.md` up to date.

Be careful with anything that sounds like a verdict, such as "you're improving" or "you're overtraining". Check that there are enough similar workouts to say so, compare
like with like (indoor with indoor, easy with easy), and show what it's based on. "Not enough data yet" is a good answer.

## Ideas, if they ask

| Idea | What it needs |
|---|---|
| Countdown and weekly targets for a race | A date and targets in `config.toml` |
| Planned against done, with missed workouts | Training in the calendar, with titles written the same way each time |
| Check off workouts and add notes | Google's Calendar API with permission to change that calendar |
| Charts for a single workout | Garmin's original FIT file, see `AGENTS.md` |
| Whether they're getting fitter | At least 6 to 10 similar workouts with heart rate, or a power meter |
| How they felt, from their notes | Strava descriptions, one extra request per workout |
| VO2 max, weight, blood oxygen, steps | More Garmin measures. Some depend on the watch |
| Email or phone alerts | Something that runs on a schedule. The starter only updates when someone clicks Refresh |

## Step 5: Finish

Tell them what changed, how to start and refresh it, what you couldn't test, and what would make a good next step. Remind them that Garmin keys run out.
