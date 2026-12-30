# The app

A small page on your own computer. Drop in a video, watch it turn into posts, review them, then send them. No terminal after you start it.

## Start it

```
python scripts/app.py
```

It prints an address like `http://127.0.0.1:8780`. Open it in your browser. Add `--open` to have it open for you, or `--port 8781` to use another port. Press Ctrl+C to stop it. If a video is being made when you stop, that run stops too. Start it again later and it carries on.

The page only works on this computer. Other people on your network cannot open it.

## What each part does

**First time here.** Three ticks at the top: the sending settings are found, at least one account is chosen, and one run has been approved. Until sending is set up, the first tick links to the Connect card. Each tick shows the real state of this computer. When all three are green the strip says "You are set up".

**Turn a video into posts.** Drop a video (MP4, MOV, M4V or WEBM, up to 4 GB). It is copied to `out/uploads/`. Fill in the speaker name, how many shorts (0 to 6), the shorts style, the card look, the first posting day, the posting time and the timezone. "Let my results decide" uses what has done best for you so far. Press **Make my posts**.

**Quick preview first (a few minutes, lower quality)** is ticked for you, and unticked on its own when the video is 90 seconds or shorter. A preview has the same clips, words and graphics as the final, but half size and rough on purpose, so you can catch a wrong clip or caption in minutes instead of waiting for the full run. It makes one style of each short, no extra shapes, no full video and no copy per platform. On the review page a banner says it is a preview and there is no Approve button: fix the words and dates and press "Save my changes". Back in the app, the run shows **Make the final version**. That runs the same choices at full quality, keeps the clips and graphics you saw, and keeps the words and dates you saved. A preview can never be sent. On the 2-core test machine one 20-second short took 56 seconds to draw as a preview against about 3 minutes 15 seconds at full quality, so three shorts from a 4-minute talk should take about 10 minutes instead of the 35 they took at full quality (the 10 is worked out from that one measured short, not timed end to end).

Under **Also make** you can ask for more from the same video. Each choice adds time, and a note under the boxes says how much.

- **4:5 for the feed**, **Square**, **Widescreen**: each short in that shape too. When you send, Facebook gets the 4:5 file, LinkedIn the 4:5 or square file, and Instagram, TikTok and YouTube the vertical one. Widescreen only works when the footage is widescreen. A shape that would cover your face or cut off a graphic is skipped, and the review page says why.
- **Make 3 styles of each short**: the same cut and words as educational, energy and premium. About three times longer. One style is scheduled. On the review page the three play side by side: pick the one to post, or tick "Post all three on different days". Extra shapes are made only for the style that is scheduled.
- **Floating graphics**: "From what I say" adds graphics for numbers, reviews, steps and the like when you say them. "Numbers only" shows spoken money and percent figures. "None" shows no graphics.

**Working on it.** Shows the steps and which one is happening now. One video is made at a time. If you add another, it waits in line. You can stop a run. If a run stops with a problem, press Make my posts again with the same video and name and it picks up where it left off. Everything the run printed is saved in `out/runs/NAME/app.log`.

**Your runs.** Every folder in `out/runs`, newest first, with its date, how many shorts, card posts and posts are planned, and whether it is approved.

- **Review** opens the run's review page. Fix the words, dates and platforms there. "Approve and save" writes the plan into the run. The plan before your change is kept as `schedule.prev.json`.
- **Words for each platform**: every post is written once per platform, from your own sentences only. Nothing is reworded or added, and there are no hashtags or emojis. Instagram opens on the hook line and ends "Follow @yourhandle for more." Facebook is short paragraphs and your site. LinkedIn is longer. TikTok is one or two short sentences. YouTube gets a title (90 characters or less) and a short description. Google stays under 300 characters. On the review page, pick a platform under "Post text for" to read and fix its words. The counter shows the platform's limit. "Same for all" copies the words you are looking at to every platform of that post. A run made before this has one text for everywhere and still works the same. The brand lines come from `handle`, `url` and `cta_slide` in `brand.config.json`.
- **Check what will be sent** lists the posts that would go out. It sends nothing. A one-line count comes first, like "8 posts to 4 platforms, 26 items. Skipped: tiktok (no account chosen)." Under it, each post shows the platforms it goes to and the ones it skips, and why. When a short was made in more than one shape, the shape each platform gets is in brackets, like "Facebook (4:5)". The tool's own lines stay below. Save as drafts and Schedule posts show the same count for what was sent.
- **Save as drafts** puts the posts in your social planner as drafts. Nothing goes public.
- **Schedule posts** books each post for its date. These go public on their own, so you must type the word SCHEDULE first.
- **Add results for this run** takes the export file (CSV) from a platform and adds the numbers to what the engine has learned.
- **Load a saved schedule file** is for a `schedule.json` you downloaded earlier.

**Connect your social planner.** The card at the top of "Where posts go". Paste your **Private Integration key** and your **Location ID**, then press **Test and save**. Full steps, permissions and fixes are in [CONNECT.md](CONNECT.md).

- The key is checked first, by asking your planner for the location. If it is not accepted, the card says why in plain words and nothing is saved.
- If your team has one person, posts go out as that person. If it has more, pick one under **Posts go out as**. If the team cannot be listed, the card says which permission to add and lets you paste the user ID.
- Right after connecting, the app looks up your connected accounts for you.
- The card then shows: "Connected to NAME · key ending 1a2b · stored in your system keychain" (or "a private file on this computer").
- **Disconnect** removes the saved key from this computer. Your account choices stay.
- The key field is never filled in for you and the key is never sent back to the page. The page only ever gets the last 4 characters.
- If any of the three values is set in the environment the app was started in, the card only reports ("set in your environment") and cannot be changed.

**Where posts go.** Press **Find my connected accounts** to ask your social planner which accounts are connected. Each platform (Instagram, Facebook, TikTok, YouTube, LinkedIn, Google Business Profile, Pinterest, and any other your planner returns) gets a list of its accounts, by name, plus "Do not post here". The account ID is shown small under the list. Press **Save where posts go** to keep your choices. A platform with no account is skipped when you send.

- Choices are saved in `social.accounts.json` in the project folder, the same file and shape `social_drafts.py accounts --save` writes (`{"instagram": "ACCOUNT_ID"}`). It is git-ignored. Saving replaces the whole file with what the page shows.
- The last list of accounts is kept in `out/accounts-found.json` (names and IDs only, never the token), so names show when the app starts again. Opening the page never calls your planner. Only the Find button does.
- You can only save an account that was in the last list, or one that is already saved.
- Until your planner is connected, the button is off and nothing is called. Accounts can be looked up before "Posts go out as" is chosen. Sending cannot.

**What is working.** Shows which looks, styles and times have done best, from the numbers you added.

**Asset library.** Shows only when `public/library/library.json` exists. Builds and opens the browse page.

## Brand

The app shows the active brand but cannot change it. The brand lives in one file, `brand.config.json`, shared by every run, so switching it while a video is being made or waiting in line would mix two brands. Change it before you start the app:

```
python scripts/white_label.py --from profiles/NAME.json --activate
```

## Sending needs three values

Drafts and scheduling need the key, the Location ID and who posts go out as. There are two ways to give them, and `scripts/connection.py` is the one place that works out the answer:

1. **The Connect card** (the easy way). The key goes in your system keychain when the optional `keyring` package is installed and works. Otherwise it goes in a private file outside this folder (`connection.json` in your user settings folder, readable only by you on macOS and Linux). The Location ID and user ID go in that same file. Nothing is written inside the project.
2. **The environment.** Set `HIGHLEVEL_TOKEN`, `HIGHLEVEL_LOCATION_ID` and `HIGHLEVEL_USER_ID` before you start the app. The environment always wins.

If something is missing the page says so and nothing is sent. The key never appears in the page, in `/api/state`, in the lines a tool prints, in error messages or in `app.log`: any tool output that contains it has it replaced with `[hidden]`.

`python scripts/connection.py status` shows which values are set and where each comes from (never the key). `set` and `forget` do the same job as the card from a terminal. `scripts/social_drafts.py` reads the same connection, so the command line works after you connect in the app.

The accounts to post to are chosen in the page, under **Where posts go**. The terminal still works too: `python scripts/social_drafts.py accounts --save instagram="yourhandle"` (note that this replaces the saved choices with only the ones you name). `accounts --json` prints the connected accounts as data. Until an account is chosen every post is skipped and the page says so.

## What it will never do on its own

- Post, draft or schedule anything. Each needs its own button press.
- Send a run that is not approved.
- Schedule without the typed word SCHEDULE.
- Change the media files of a post. A saved plan must have the same posts and the same files as the run.
- Show files from outside `out/` and `public/`.
- Accept a change from another website. Every change needs a secret that is made new each time the app starts and exists only in the page it serves.
- Call out to the internet. Only the send buttons, **Find my connected accounts**, **Test and save** and **Load my team** do, through `scripts/social_drafts.py`. Test and save and Load my team only read (your location and your team list).
- Save a key that did not work, or show a saved key.

## Brands, covers, stories

- **Brands.** Add a brand in the Brands panel (name, color, logo, handle, website, word list). Pick the brand when you start a video. Each brand has its own connection, accounts and results, and a run can never be sent with another brand's connection.
- **Covers.** Each short gets a cover image when a good frame exists. It is sent with the video to Instagram and Facebook.
- **Stories.** Run with `--stories` to also make each quote card in story size. Story posts are added switched off; turn them on in the review page.
- **Pinterest.** Turn it on for a quote card or carousel on the review page. The pin gets a title and a link and goes to your account's default board. A "Pin link" box shows on the review page while Pinterest is on: paste the page the pin should open, or leave it empty for your website. Tracking is added so clicks show as coming from Pinterest. To use another board, save its ID as `pinterest_board` in `social.accounts.json`. Picture pins only; a carousel goes up as its cover.

## Not built yet

- Choosing platforms per post in the app page. Each post's platforms are set on the review page.
- Deleting runs or uploads. Remove folders in `out/runs` and files in `out/uploads` by hand.
- Remembering the line of waiting videos after the app is closed.

## Tests

```
python -m unittest tests.test_app tests.test_connection
```

They use stand-in commands and a stand-in planner in temporary folders. Nothing is rendered, nothing is sent and nothing is asked of the real planner. The saved connection is pointed at a temporary folder (`LVVE_CONFIG_DIR`), so your real one is never touched.
