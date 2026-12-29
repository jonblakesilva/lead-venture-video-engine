# The app

A small page on your own computer. Drop in a video, watch it turn into posts, review them, then send them. No terminal after you start it.

## Start it

```
python scripts/app.py
```

It prints an address like `http://127.0.0.1:8780`. Open it in your browser. Add `--open` to have it open for you, or `--port 8781` to use another port. Press Ctrl+C to stop it. If a video is being made when you stop, that run stops too. Start it again later and it carries on.

The page only works on this computer. Other people on your network cannot open it.

## What each part does

**Turn a video into posts.** Drop a video (MP4, MOV, M4V or WEBM, up to 4 GB). It is copied to `out/uploads/`. Fill in the speaker name, how many shorts (0 to 6), the shorts style, the card look, the first posting day, the posting time and the timezone. "Let my results decide" uses what has done best for you so far. Press **Make my posts**.

**Working on it.** Shows the steps and which one is happening now. One video is made at a time. If you add another, it waits in line. You can stop a run. If a run stops with a problem, press Make my posts again with the same video and name and it picks up where it left off. Everything the run printed is saved in `out/runs/NAME/app.log`.

**Your runs.** Every folder in `out/runs`, newest first, with its date, how many shorts, card posts and posts are planned, and whether it is approved.

- **Review** opens the run's review page. Fix the words, dates and platforms there. "Approve and save" writes the plan into the run. The plan before your change is kept as `schedule.prev.json`.
- **Check what will be sent** lists the posts that would go out. It sends nothing.
- **Save as drafts** puts the posts in your social planner as drafts. Nothing goes public.
- **Schedule posts** books each post for its date. These go public on their own, so you must type the word SCHEDULE first.
- **Add results for this run** takes the export file (CSV) from a platform and adds the numbers to what the engine has learned.
- **Load a saved schedule file** is for a `schedule.json` you downloaded earlier.

**What is working.** Shows which looks, styles and times have done best, from the numbers you added.

**Asset library.** Shows only when `public/library/library.json` exists. Builds and opens the browse page.

## Brand

The app shows the active brand but cannot change it. The brand lives in one file, `brand.config.json`, shared by every run, so switching it while a video is being made or waiting in line would mix two brands. Change it before you start the app:

```
python scripts/white_label.py --from profiles/NAME.json --activate
```

## Sending needs three settings

Drafts and scheduling use three settings from the environment the app was started in: `HIGHLEVEL_TOKEN`, `HIGHLEVEL_LOCATION_ID` and `HIGHLEVEL_USER_ID`. If any are missing the page says which ones, and nothing is sent. The app never asks for them, never shows them and never saves them. Set them in the terminal before you start the app.

The accounts to post to are chosen once, in a terminal: `python scripts/social_drafts.py accounts --save instagram="yourhandle"`. Until then every post is skipped and the page says so.

## What it will never do on its own

- Post, draft or schedule anything. Each needs its own button press.
- Send a run that is not approved.
- Schedule without the typed word SCHEDULE.
- Change the media files of a post. A saved plan must have the same posts and the same files as the run.
- Show files from outside `out/` and `public/`.
- Accept a change from another website. Every change needs a secret that is made new each time the app starts and exists only in the page it serves.
- Call out to the internet. Only the send buttons do, through `scripts/social_drafts.py`.

## Not built yet

- Picking social accounts in the page.
- Changing brand in the page.
- Deleting runs or uploads. Remove folders in `out/runs` and files in `out/uploads` by hand.
- Remembering the line of waiting videos after the app is closed.

## Tests

```
python -m unittest tests.test_app
```

They use stand-in commands in a temporary folder. Nothing is rendered and nothing is sent.
