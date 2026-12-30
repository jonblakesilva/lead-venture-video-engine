<div align="center">

<img src="docs/media/hero.gif" alt="One video goes in. Shorts, a carousel, quote cards and a posting schedule come out, then you approve and send." width="100%">

# Lead Venture Video Engine

### Record once. Post all week.

**Drop in one video of you talking. Get shorts, a carousel, quote cards and a posting schedule. You approve. Then it sends to every platform.**

![Status](https://img.shields.io/badge/status-beta-orange) ![Tests](https://img.shields.io/badge/tests-444%20passing-brightgreen) ![Looks](https://img.shields.io/badge/card%20looks-11-blue) ![Scenes](https://img.shields.io/badge/scenes-53-purple) ![Runs](https://img.shields.io/badge/runs-on%20your%20computer-black)

[Start in 2 minutes](#start-in-2-minutes) · [What you get](#what-you-get-from-one-video) · [The app](#the-app-no-terminal) · [Connect and send](#connect-and-send) · [Honest status](#honest-status)

</div>

---

## The short version

- **One video in, a week of posts out.** A 4-minute talk became 3 shorts, 4 quote cards, 1 carousel and 8 scheduled posts in the last real test.
- **Nothing goes out until you say so.** Every post waits for your approval. Scheduling makes you type the word SCHEDULE first.
- **Your words only.** Cards and captions use what you said. It never makes up numbers, quotes or testimonials.
- **No terminal needed.** Double-click the start file. It installs what is missing and opens the app.
- **It gets smarter.** Feed it your results and it starts picking the look, style and posting hour that work best for you.
- **It stays on your computer.** Your footage, your key and your client images never go into this repository.

## Table of contents

1. [Start in 2 minutes](#start-in-2-minutes)
2. [How it works](#how-it-works)
3. [What you get from one video](#what-you-get-from-one-video)
4. [The app (no terminal)](#the-app-no-terminal)
   - [Quick preview first](#quick-preview-first)
5. [Connect and send](#connect-and-send)
6. [Eleven card looks](#eleven-card-looks)
7. [53 scenes and floating graphics](#53-scenes-and-floating-graphics)
8. [It learns from your results](#it-learns-from-your-results)
9. [Asset library](#asset-library)
10. [Your brand](#your-brand)
11. [Use it in VS Code, Antigravity, Cursor, Claude Code or Codex](#use-it-in-your-editor)
12. [Every command](#every-command)
13. [What it will never do](#what-it-will-never-do)
14. [Fix common problems](#fix-common-problems)
15. [Honest status](#honest-status)
16. [FAQ](#faq)
17. [All the docs](#all-the-docs)
18. [Licensing](#licensing)

---

## Start in 2 minutes

**The easy way.** Download or clone this folder, then:

| Your computer | Do this |
| --- | --- |
| **Mac** | Double-click **`Start on Mac.command`** |
| **Windows** | Double-click **`Start on Windows.bat`** |
| **Linux** | Run `./start.sh` |

That one file installs what is missing, checks your computer and opens the app in your browser. The first time takes a few minutes. After that it opens in seconds.

> **Mac note:** the first time, right-click the file and choose Open. If Python, Node.js or FFmpeg are missing and you have [Homebrew](https://brew.sh), it installs them for you. On Windows it uses winget.

**The manual way.** Needs Node.js 22+, Python 3.11+ and FFmpeg.

```sh
git clone https://github.com/jonblakesilva/lead-venture-video-engine.git
cd lead-venture-video-engine
npm run setup     # installs everything, then checks this computer
npm run app       # opens the app
```

Not sure what is missing? `python scripts/doctor.py` tells you, with the exact fix for each item.

**Then follow [your first real batch](docs/FIRST_RUN.md).** It is six steps.

---

## How it works

```mermaid
flowchart LR
    A[Your video] --> B[Listens<br>and writes down<br>every word]
    B --> C[Cuts mistakes<br>and dead air]
    C --> D[Picks your<br>best moments]
    D --> E[Shorts]
    D --> F[Carousel]
    D --> G[Quote cards]
    C --> H[Full video<br>with graphics]
    E & F & G & H --> I[Posting schedule]
    I --> J{You review<br>and approve}
    J -->|Save as drafts| K[Your social planner]
    J -->|Schedule| K
    K --> L[Instagram · Facebook · TikTok<br>YouTube · LinkedIn · Google]
    L -.results.-> M[Learns what works]
    M -.better picks.-> D
```

| Step | What happens | You do |
| --- | --- | --- |
| **1. Listen** | Writes down every word with its timing. Fixes names from your word list. Levels a mic that drops out. | Nothing |
| **2. Clean** | Removes clear mistakes, false starts and long pauses. Only cuts it is sure about. | Nothing |
| **3. Pick** | Finds moments that make sense alone. Skips clips that promise something they never deliver or stop mid-list. | Nothing |
| **4. Make** | Renders shorts with captions, hook titles and floating graphics. Builds cards from your best lines. | Nothing |
| **5. Plan** | One post per day at your times. Videos and images take turns. | Nothing |
| **6. Review** | Shows every post with its text, date and platforms. | **Watch, fix, approve** |
| **7. Send** | Saves drafts or schedules to the accounts you picked. | **Press the button** |
| **8. Learn** | Records what went out. Reads your results later. | Add an export file |

---

## What you get from one video

| You get | Details |
| --- | --- |
| **Shorts** | Vertical 1080×1920. Word-by-word captions that stay off your mouth. A hook title. Your logo. Separate files for YouTube, TikTok and Instagram. |
| **Floating graphics from what you say** | Mention reviews and the stars appear. Say a dollar figure and it pops. Say "texts back missed calls" and a message bubble shows it. Every word and number shown is one you said. |
| **More shapes** (optional) | 4:5 for the feed, square, and widescreen. Each platform gets its best shape on its own: Facebook and LinkedIn get 4:5, Instagram, TikTok and YouTube get vertical. |
| **3 styles of each short** (optional) | Educational, energy and premium. Same cut, same words, different feel. Post one and keep two as alternates, or post all three on different days. |
| **Full video** | Widescreen talks get the cleaned-up full version with graphics cards. |
| **Captions written per platform** | A YouTube title, a short TikTok line, an Instagram caption with the hook on its own first line, a longer LinkedIn write-up. All built from your own sentences, word for word. No hashtags. Edit each one on the review page. |
| **Cover images** | A flattering frame from the short with your hook on it, sent with the video to Instagram and Facebook. If no good frame exists it makes none, and never uses a bad one. |
| **Story-size quote cards** (optional) | Every quote card at 9:16 for Instagram and Facebook Stories, kept clear of the top and bottom the apps cover. |
| **Carousel** | 7 pages from one clear section of your talk, with a cover and a follow page. |
| **Quote cards** | Your strongest lines, one per card. |
| **Photos of you** | Pulled from moments you pause: eyes open, mouth closed, no hand near your face. |
| **Captions** | Post text for every item, from your own words. |
| **Schedule** | A date and time for each post. Starts unapproved. |
| **Review page** | One page to watch, edit and approve everything. |

Everything lands in `out/runs/<name>/`.

---

## The app (no terminal)

<img src="docs/media/app.jpg" alt="The app: a checklist at the top, a box to drop your video in, a few options, and a button to make your posts" width="720">

A page on your own computer. Nobody else on your network can open it.

1. **Three ticks at the top** tell you if you are set up: connected, accounts chosen, first run reviewed.
2. **Drop your video.** MP4, MOV, M4V or WEBM, up to 4 GB.
3. **Pick a few options,** or leave them. "Let my results decide" uses what has worked for you.
4. **Watch the steps tick off.** One video at a time. More wait in line.
5. **Review.** Fix words, dates and platforms. Press "Approve and save".
6. **"Check what will be sent"** gives one plain line, like *8 posts to 4 platforms. Skipped: tiktok (no account chosen).* It sends nothing.
7. **"Save as drafts"** or **"Schedule posts"**.

Full guide: [docs/APP.md](docs/APP.md).

---

## Quick preview first

A 4-minute talk can take half an hour to render. **Quick preview** makes small, rough versions in about a third of the time so you can check the clips and the words first.

1. Leave "Quick preview first" ticked when you start.
2. Check the picks and fix the words on the review page. A preview can never be sent.
3. Press **Make the final version**. It reuses the cuts and your edits and renders full quality.

From the terminal: `python scripts/run.py VIDEO --preview`, then the same command without `--preview`.

---

## Connect and send

<img src="docs/media/connect-empty.jpg" alt="The Connect card: paste your key and Location ID, then Test and save" width="49%"> <img src="docs/media/connect.jpg" alt="Connected: shows the location name, the last four characters of the key, and a dropdown of accounts for each platform" width="49%">

Sending goes through your HighLevel Social Planner. Connecting takes about a minute:

1. In the app, open **Connect**.
2. Paste your **Private Integration key** and your **Location ID**. You can paste your whole sub-account address and it finds the ID.
3. Press **Test and save**. It checks the key first. A bad key saves nothing.
4. Press **Find my connected accounts** and pick one per platform, or "Do not post here".

**Where your key lives:** your system keychain, or a private file in your user settings folder. Never in this folder. The browser only ever sees the last 4 characters. `python scripts/connection.py status` shows what is set without showing the key. `python scripts/connection.py forget` removes it.

Step by step, with the permissions to tick: [docs/CONNECT.md](docs/CONNECT.md).

<details>
<summary><b>Prefer the terminal?</b></summary>

```sh
python scripts/connection.py set                                              # asks for the key, hidden as you type
python scripts/social_drafts.py accounts --save instagram="yourhandle" facebook="Your Page"
python scripts/social_drafts.py plan out/runs/NAME/schedule.json              # shows what would go out, sends nothing
python scripts/social_drafts.py plan out/runs/NAME/schedule.json --send       # drafts
python scripts/social_drafts.py plan out/runs/NAME/schedule.json --send --schedule
```

Setting `HIGHLEVEL_TOKEN`, `HIGHLEVEL_LOCATION_ID` and `HIGHLEVEL_USER_ID` in your environment also works, and wins if set.

</details>

**Where posts go by default**

| Post | Instagram | Facebook | TikTok | YouTube | LinkedIn | Google |
| --- | :-: | :-: | :-: | :-: | :-: | :-: |
| Shorts | ✓ vertical | ✓ 4:5 if made | ✓ vertical | ✓ vertical | optional, 4:5 if made | |
| Carousel and quote cards | ✓ | ✓ | | | ✓ | optional |
| Story-size quote cards (off until you turn them on) | ✓ story | ✓ story | | | | |

Change any post's platforms on the review page.

---

## Eleven card looks

<img src="docs/media/looks.gif" alt="The same carousel pages shown in five different looks: bold, clean, poster, editorial and checklist" width="100%">

Same words, different look. Pick one with `--template`, or let your results decide.

| Look | Feels like | Best for |
| --- | --- | --- |
| `bold` | Dark, big type, page numbers behind the text | Strong opinions |
| `notes` | Lined paper and a handwritten label | Lessons and tips |
| `tweet` | A post card with your name and handle | Short punchy lines |
| `photo` | Your photo fills the card | Personal stories |
| `clean` | Light, calm, lots of space | Professional audiences |
| `frame` | Your photo in a frame with the line under it | Putting a face to the words |
| `poster` | All caps with highlight blocks | Bold claims |
| `editorial` | Magazine page on warm paper | Thoughtful takes |
| `chat` | Message bubbles | Conversational points |
| `checklist` | Numbered steps with ticks | How-to carousels |
| `spotlight` | You standing beside the line, on a dark stage | Authority pieces |

Every look has your logo on each page and a follow button on the last. The accent color is only used on buttons and small highlights, never as a full background.

---

## 53 scenes and floating graphics

<img src="docs/media/scenes.gif" alt="A grid cycling through all 53 scenes: review counters, return on investment cards, timelines, message threads, price cards and more" width="100%">

Scenes are ready-made graphics for videos. Eleven of them float over you while you talk, and the run picks them from your own words: a number that pops when you say it, review stars when you mention reviews, a message bubble, a timeline, a price slash, a filling calendar, a progress row.

| Group | Examples |
| --- | --- |
| **Sales** | Revenue counter, lead funnel, ROI calculator, before and after, pricing comparison, case study, offer reveal |
| **Software** | Browser mockup, CRM dashboard, AI chat, workflow diagram, website showcase, notification |
| **Education** | Numbered list, step guide, comparison table, myth vs fact, checklist, chapter card |
| **Speaker** | Split screen, push in, kinetic captions, lower third, picture in picture |
| **Conversion** | Comment keyword, follow prompt, book showcase, countdown, QR reveal, branded outro, logo sting |
| **Overlays** | Stat pop, keyword pill, callout arrow, text bubble, review stars, progress steps, price slash, calendar fill, toast stack, timeline bar, spotlight |

See them all: [docs/GALLERY.md](docs/GALLERY.md). Preview live with `npm run studio`.

---

## It learns from your results

Every post that goes out is recorded with what kind of post it was: the look, the shorts style, the kind of opening line, the length and the hour. Add the numbers later and the next run uses what worked.

```sh
python scripts/learn.py import youtube-export.csv --platform youtube
python scripts/learn.py report
python scripts/learn.py retention retention.csv out/runs/NAME/work/edited.json
```

Or use "Add results for this run" in the app.

**YouTube numbers without a file.** Save a YouTube Data API key in the Results panel and press "Get my YouTube numbers". It pulls views, likes and comments for your channel and matches them to your posts. Watch time is not in that data, so retention still needs the export file. [How to get the key](docs/CONNECT.md).

**It is careful on purpose:**

- A choice needs **5+ posts with 200+ views each** and a **15% lead** before it becomes the default.
- A post sent to four platforms counts as one post.
- **Every fourth run tries the least-tested choice,** so the comparison stays fair.
- Anything you choose by hand wins. `--no-learn` turns it off.
- **Numbers are never fetched or guessed.** They come from each platform's own export file, or from you. HighLevel reports totals per account, not per post.

`retention` shows the exact words you were saying where viewers left.

---

## Asset library

One folder of images and clips you use again and again: software screens, your pricing and offer, proof, client websites. It stays on your computer.

```sh
python scripts/assets.py sync library.sources.json    # pull from folders, links and live pages
python scripts/assets.py sheet                         # a searchable page of everything
python scripts/assets.py find calendar booked          # search by word
python scripts/assets.py approve client-websites       # clear a group after you have checked it
python scripts/assets.py export -o assets.json         # cleared items, ready for the editing tools
```

- Start from [examples/library.sources.json](examples/library.sources.json).
- Every item records where it came from and whether it is cleared.
- **Client work and unlabelled screenshots are held back** until you approve them. Only cleared items reach the editing tools.
- Say "calendar" and it also finds "booked" and "appointments".

---

## Your brand

Everything reads one file, `brand.config.json`: colors, fonts, logo, website, handle and the follow-page line.

```sh
python scripts/white_label.py --name "Acme Roofing" --accent "#e11d48" --activate
```

**Word list.** Names the transcriber gets wrong can be fixed for good:

```json
"vocabulary": { "Corey Ridge": "Quarry Ridge" }
```

**More than one brand.** Add clients in the app's Brands panel, or `python scripts/white_label.py --list` and `--use ID`. Each brand keeps its own look, word list, connection, accounts and results. A run remembers its brand and cannot be sent with another brand's connection.

**A copy for someone else.** `python scripts/affiliate_edition.py ../their-copy` makes a clean copy with a neutral brand and lists the files that still name yours.

---

## Use it in your editor

Works the same in **VS Code, Antigravity, Cursor, Claude Code and Codex**. Each reads its instructions from a file that is already here.

| Editor | What to do |
| --- | --- |
| **VS Code** | `Ctrl+Shift+B` opens the app. `Terminal → Run Task…` has numbered tasks: 1. Install everything, 2. Check this computer, 3. Open the app. |
| **Antigravity** | Type `/setup`, then `/make-posts`, then `/send-posts`. Always-on rules stop the agent from posting or touching your key. |
| **Cursor, Codex** | "Read AGENTS.md and docs/FIRST_RUN.md, then run the setup check." |
| **Claude Code** | "Follow .agents/skills/raw-to-posts/SKILL.md on this video." |

Full guide: [docs/EDITORS.md](docs/EDITORS.md).

---

## Every command

<details>
<summary><b>Open the full list</b></summary>

| I want to… | Run |
| --- | --- |
| Start everything | `./start.sh` or the Mac / Windows start file |
| Check this computer | `python scripts/doctor.py` |
| Open the app | `python scripts/app.py --open` |
| Turn a video into posts | `python scripts/run.py VIDEO --speaker "Name"` |
| Same, but skip the slow full video | add `--skip long` |
| Choose a look | add `--template frame` |
| Choose how many shorts | add `--shorts 4` |
| Also make feed, square or widescreen versions | add `--shapes feed square wide` |
| Make 3 styles of each short | add `--variations 3` |
| Quick rough version first | add `--preview` |
| Story-size quote cards | add `--stories` |
| Skip cover images | add `--covers off` |
| Run as another brand | add `--brand ID` |
| Get YouTube numbers | `python scripts/results_youtube.py --channel @handle` |
| Floating graphics: from speech, numbers only, or none | add `--overlays auto`, `basic` or `off` |
| Choose posting times | add `--times 08:15 17:30 --timezone America/New_York` |
| See what would be sent | `python scripts/social_drafts.py plan out/runs/NAME/schedule.json` |
| Save drafts | add `--send` |
| Schedule | add `--send --schedule` |
| Check the connection | `python scripts/connection.py status` |
| Add results | `python scripts/learn.py import FILE --platform NAME` |
| See what is working | `python scripts/learn.py report` |
| Build the asset library | `python scripts/assets.py sync library.sources.json` |
| Preview every scene | `npm run studio` |
| Rebrand | `python scripts/white_label.py --name "Name" --accent "#hex" --activate` |
| Run the tests | `python -m unittest discover -s tests` |

Every other tool, one per line: [docs/TOOLS.md](docs/TOOLS.md).

</details>

---

## What it will never do

- **Post or schedule without your approval.**
- **Make up numbers, quotes or testimonials.**
- **Change what you said,** except names in your word list.
- **Use client images you have not cleared.**
- **Put your key, footage, face or client files in Git.**
- **Fetch or estimate your results.** You give it the numbers.

---

## Fix common problems

| What you see | What to do |
| --- | --- |
| A line marked FIX in the check | Run the command printed under it, then check again |
| `python` not found | Use `python3`, or install Python 3.11+ |
| "That key was not accepted" | Copy the whole key again. See [docs/CONNECT.md](docs/CONNECT.md) |
| "That key cannot see this location" | Check the Location ID and the key's permissions |
| A post is skipped when sending | No account is chosen for that platform. Open "Where posts go" |
| A long video stops partway | Close other apps, or add `--skip long`. Under 8 GB of memory, long renders can run out |
| A name is spelled wrong in captions | Add it to `vocabulary` in `brand.config.json` and run again |
| Photos of you look dim | Add light on your face when you record. That fixes more than any setting |
| The port is busy | The app is already open at `http://127.0.0.1:8780`, or use `--port 8781` |

---

## Honest status

**Beta.** Here is exactly what has and has not been proven.

| Area | Status |
| --- | --- |
| Automated tests | 444 passing, plus a slow end-to-end suite |
| Real phone video (2:30) to finished short | Done, December 2026 |
| Real widescreen talk (3:55) through review, shorts, cards and schedule | Done |
| Caption name fixes and clip picker on real footage | Done |
| Account list read from a real account | Done |
| One text-only draft saved to a real account | Done |
| Floating graphics from speech, 4:5 and widescreen shapes, energy style | One real short of each rendered and checked frame by frame |
| Covers, story cards, a square short with graphics, a preview short, a second brand's card | One real example of each rendered and looked at |
| **Preview then final, covers, stories and per-platform captions in one full run** | **Stand-ins only, not on real footage end to end** |
| **Sending covers, stories or Pinterest pins** | **Built from the planner's docs, never sent live** |
| **YouTube numbers** | **Mocked only, no live key tried** |
| **Full run with extra shapes and 3 styles together** | **Tested with stand-ins only, not on real footage end to end** |
| **The app: real upload, real run, real send** | **Not clicked through by a person yet** |
| **Connect card against a live key** | **Not tested live** |
| **Drafts with video or images sent for real** | **Not yet** |
| **Learning from real results** | **Sample numbers only so far** |
| Slash commands inside Antigravity | Written from its docs, not run there |
| Start files on Mac and Windows | Linux launcher tested on a clean copy. Mac and Windows files not run |
| Two-person, two-camera shoot | Tested on a staged cut only |

A person should still watch every video with sound before posting. The automatic picks are a first pass. Known limits: [checklist](docs/IMPLEMENTATION_CHECKLIST.md) and [audit](docs/AUDIT.md).

---

## FAQ

<details>
<summary><b>Does it post on its own?</b></summary>
No. Every schedule starts unapproved. You approve on the review page, then press a button. Scheduling asks you to type SCHEDULE.
</details>

<details>
<summary><b>Does it cut the video for every platform?</b></summary>
Yes. Vertical for Reels, TikTok and Shorts by default. Tick 4:5, square or widescreen and each platform gets its best shape. Each extra shape adds a render per short, so it takes longer.
</details>

<details>
<summary><b>How long does a video take?</b></summary>
On an 8 GB machine, a 4-minute talk took about 30 minutes for three shorts, plus roughly 40 more for the full-length video. Faster computers are quicker. Start with a 1 to 2 minute video.
</details>

<details>
<summary><b>Do I need a paid Remotion license?</b></summary>
Remotion is free for individuals and for-profit companies with up to 3 employees. Larger companies need a paid license. See their terms.
</details>

<details>
<summary><b>Does my footage get uploaded anywhere?</b></summary>
Everything is made on your computer. Media only leaves when you press send, and then it goes to your own social planner.
</details>

<details>
<summary><b>Can I use it for clients?</b></summary>
Yes. Add each client as a brand in the app. Each brand has its own look, connection, accounts and results, and one video is made at a time.
</details>

<details>
<summary><b>What kind of video works best?</b></summary>
You talking to the camera, with good light on your face and a clear mic. Finish your sentences and pause between points. Pauses are where the best photos and cleanest cuts come from.
</details>

<details>
<summary><b>Why did it skip a clip I liked?</b></summary>
It marks down clips that start mid-thought, end on a question, promise something later, or stop partway through a list. You can still choose your own clips: see docs/LONG_FORM.md.
</details>

---

## All the docs

| Start here | Making things | Under the hood |
| --- | --- | --- |
| [Your first real batch](docs/FIRST_RUN.md) | [Short videos](docs/SHORT_RENDER.md) | [Architecture](docs/ARCHITECTURE.md) |
| [The app](docs/APP.md) | [Long videos](docs/LONG_EDIT.md) | [Renderers](docs/RENDERERS.md) |
| [Connect your planner](docs/CONNECT.md) | [Clipping](docs/LONG_FORM.md) | [AI agent setup](docs/AI_COMPATIBILITY.md) |
| [Editor guide](docs/EDITORS.md) | [Quote cards](docs/MEDIA_MULTIPLIER.md) | [Checklist](docs/IMPLEMENTATION_CHECKLIST.md) |
| [Every tool](docs/TOOLS.md) | [Carousels](docs/CAROUSEL_STUDIO.md) | [Audit](docs/AUDIT.md) |
| [Scene gallery](docs/GALLERY.md) | [Layered designs](docs/DESIGN_LAYERS.md) | [Images without a required API](docs/IMAGE_GENERATION.md) |

---

## Licensing

This repository is not open source. No permission is granted to reuse the source. [Remotion](https://github.com/remotion-dev/remotion) has its own license terms, free for individuals and for-profit companies with up to 3 employees; larger companies need a paid license. Bundled fonts use the SIL Open Font License. Reused code and its licenses are listed in [third_party](third_party/README.md). Keep private footage, customer data and credentials out of Git.
