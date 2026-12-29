<div align="center">

<img src="docs/banner.svg" alt="Lead Venture Video Engine animated banner" width="100%">

# Lead Venture Video Engine

**Turn raw footage into visual stories with code.**

![Status](https://img.shields.io/badge/status-beta-orange) ![Format](https://img.shields.io/badge/video-1080×1920-blue) ![Engine](https://img.shields.io/badge/engine-Remotion-purple)

[Quick start](#quick-start) · [Scene library](#scene-library) · [Status](#status)

</div>

## Why this exists

Creators should spend more time teaching and less time moving text around a timeline. This project turns recordings into branded shorts, long videos, quote cards, carousels and written content, with a person approving each step.

![Scene previews](docs/previews/reel.gif)

## Quick start

Using VS Code, Antigravity, Cursor, Claude Code or Codex? See [the editor guide](docs/EDITORS.md). The short version: `npm run setup`, then `npm run app`.

Needs Node.js 22 or later, Python 3.11 or later and FFmpeg.

```sh
git clone https://github.com/jonblakesilva/lead-venture-video-engine.git
cd lead-venture-video-engine
npm install
pip install -r requirements.txt
python scripts/doctor.py   # checks this computer and says how to fix anything missing
npm run studio      # preview every scene
npm run render      # render the demo, no footage needed
npm run dashboard   # review and approve edits in the browser
```

## No terminal: the app

```sh
python scripts/app.py --open
```

A page opens in your browser, on this computer only. Drop a video in, pick the options, watch the steps tick off, review every post, approve, then save drafts or schedule. Nothing is sent until the schedule is approved, and scheduling asks you to type SCHEDULE first. See [the app guide](docs/APP.md) and [your first real batch](docs/FIRST_RUN.md).

## One command: footage in, posts out

```sh
python scripts/run.py my-recording.mp4 --speaker "Your name"
```

It removes clear mistakes and dead air, then makes:

- **Shorts** with captions and your logo, in YouTube, TikTok and Instagram versions
- **The full video** with graphics (widescreen footage)
- **Quote cards and a carousel** in one of eleven looks: `--template bold`, `notes`, `tweet`, `photo`, `clean`, `frame`, `poster`, `editorial`, `chat`, `checklist` or `spotlight`. Photos of you are taken from moments when you pause, with eyes open, mouth closed and no hand near your face
- **A posting schedule** with a caption and a date for every post

Open `out/runs/<name>/index.html` to watch, edit and approve. Nothing is posted until you approve and send:

```sh
python scripts/social_drafts.py accounts --save instagram="yourhandle" facebook="Your Page"
python scripts/social_drafts.py plan out/runs/<name>/schedule.json --send              # drafts
python scripts/social_drafts.py plan out/runs/<name>/schedule.json --send --schedule   # scheduled
```

To connect your social planner, open the app and use the **Connect** card: paste your key and Location ID, press "Test and save", done. The key is kept in your system keychain or a private file outside this folder, never in the repository. [Step by step](docs/CONNECT.md). Setting `HIGHLEVEL_TOKEN`, `HIGHLEVEL_LOCATION_ID` and `HIGHLEVEL_USER_ID` in your environment still works and wins if set.

The automatic picks are a first pass. An AI agent or a person should check them: see [the workflow skill](.agents/skills/raw-to-posts/SKILL.md). Each step also runs on its own; the [tool guide](docs/TOOLS.md) lists them.

Names the transcriber gets wrong can be fixed for good: add them to `vocabulary` in brand.config.json, like `"Corey Ridge": "Quarry Ridge"`.

Face tracking, photos on cards and cutouts need `pip install -r requirements-media.txt`.

## It learns from your results

Every post that is sent gets recorded with what kind of post it was: the look, the shorts style, the kind of opening line, the length and the hour. Add the numbers later and the next run uses what worked.

```sh
python scripts/learn.py import youtube-export.csv --platform youtube   # a platform's own export file
python scripts/learn.py add --run my-recording --post short-01 --platform instagram --views 1800 --likes 60 --comments 4 --shares 9
python scripts/learn.py report                                          # what is working, and why
python scripts/learn.py retention retention.csv out/runs/my-recording/work/edited.json   # the words where people left
```

It is careful on purpose. A choice needs at least 5 posts with 200 views each, and a 15% lead over the next choice, before it becomes the default. Every fourth run tries the least-tested choice so the comparison stays fair. Anything you pass on the command line wins, and `--no-learn` turns it off. Numbers are never fetched or estimated: they come from your export files or from you. HighLevel reports totals per account, not per post, so post numbers come from each platform's export.

## Asset library

One folder of images and clips you use again and again: software screens, your offer and pricing, client websites, proof. It stays on your computer and is never committed.

```sh
python scripts/assets.py sync library.sources.json    # pull from folders, links and live pages
python scripts/assets.py sheet                         # out/library.html, a searchable page of everything
python scripts/assets.py find calendar booked          # search by word
python scripts/assets.py approve client-websites       # clear a group after you have checked it
python scripts/assets.py export -o assets.json         # cleared items, ready for support.py --assets
```

Start from [examples/library.sources.json](examples/library.sources.json). Each item records where it came from and whether it is cleared. Your own material can be cleared in the source file. Client work and unlabelled screenshots are held back until you approve them, and only cleared items reach the editing tools.

## Scene library

53 scenes in six groups: sales, software, education, speaker, conversion and overlays that float over the speaker. See the [gallery](docs/GALLERY.md).

![Scene gallery](docs/previews/scenes-1.jpg)

## What else is here

- [Tool guide](docs/TOOLS.md): every script with its command
- [Short videos](docs/SHORT_RENDER.md), [long videos](docs/LONG_EDIT.md) and [clipping](docs/LONG_FORM.md)
- [Quote cards](docs/MEDIA_MULTIPLIER.md), [carousels](docs/CAROUSEL_STUDIO.md) and [layered designs](docs/DESIGN_LAYERS.md)
- [Renderers](docs/RENDERERS.md), [architecture](docs/ARCHITECTURE.md) and [AI agent setup](docs/AI_COMPATIBILITY.md)
- [Image generation without a required API](docs/IMAGE_GENERATION.md)

## Brand and white label

All scenes and cards read brand.config.json: colors, fonts, logo, website and handle. Cards follow the brand guide: the accent color is used for buttons and small highlights only, never as a full background. To rebrand, run `python scripts/white_label.py --name "Acme Roofing" --accent "#e11d48" --activate`. The included colors match The Lead Venture website.

## Status

Beta. The workflow passes automated tests on synthetic footage. One real phone recording (2:30, one speaker) went from transcript to finished vertical short in December 2026. An AI agent planned the cuts and graphics, and a person should still watch every video with sound before posting. A real 3:55 widescreen talk also went through the review page and the long video composition. B-roll, motion cards and the letter deck were tried on a section of it. Multiple cameras were tested on a staged conversation cut from real recordings. One text-only HighLevel draft has been saved to a real account. The learning step has been tested on sample numbers only: no real results have been fed in yet. The app has been tested with stand-in commands and opened on one real run; uploading, starting a run and sending from the app have not been clicked through by a person yet. See the [checklist](docs/IMPLEMENTATION_CHECKLIST.md) and [audit](docs/AUDIT.md) for known limits.

## Licensing

This repository is not open source. No permission is granted to reuse the source. [Remotion](https://github.com/remotion-dev/remotion) has its own license terms, free for individuals and for-profit companies with up to 3 employees; larger companies need a paid license. Bundled fonts use the SIL Open Font License. Reused code and its licenses are listed in [third_party](third_party/README.md). Keep private footage, customer data and credentials out of Git.
