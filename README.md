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

Needs Node.js 22 or later, Python 3.11 or later and FFmpeg.

```sh
git clone https://github.com/jonblakesilva/lead-venture-video-engine.git
cd lead-venture-video-engine
npm install
pip install -r requirements.txt
npm run studio      # preview every scene
npm run render      # render the demo, no footage needed
npm run dashboard   # review and approve edits in the browser
```

## From recording to shorts

Put your footage in public/, then:

```sh
python scripts/transcribe.py public/input.mp4 transcript.json
# Volume drops partway through? Run level_speech.py first (see the tool guide)
python scripts/retakes.py transcript.json out/takes
# Open out/takes/review.html, load the video, click words to cut, then save keep-plan.json
python scripts/cleanup.py public/input.mp4 transcript.json keep-plan.json out/clean --brand profiles/website.json --prepare-only
ffmpeg -i out/clean/edited.mkv -c:v libx264 -crf 16 -c:a aac public/edited.mp4
cp out/clean/edited.json edited.json
python scripts/clip_candidates.py edited.json clip-plan.json
# Approve the clips you want
python scripts/export_clips.py public/edited.mp4 clip-plan.json public/clips --transcript edited.json
python scripts/transcribe.py public/clips/clip-001.mp4 clip.json
python scripts/content_type.py public/clips/clip-001.mp4   # screen recording? skip face tracking
python scripts/track_speaker.py public/clips/clip-001.mp4 focus.json
python scripts/prepare_short.py public/clips/clip-001.mp4 clip.json profiles/lead-venture.example.json short-props.json --focus focus.json
npx remotion render src/index.tsx Short out/short.mp4 --props=short-props.json
python scripts/qc.py out/short.mp4 out/review --expect 1080x1920
python scripts/export_platforms.py out/short.mp4 out/upload
```

Turn the same recording into quote cards and a carousel:

```sh
python scripts/content_pack.py public/edited.mp4 edited.json out/pack --speaker "Your name"
# Edit out/pack/plan.json, then run the same command with --check
```

Face tracking and picking photos need `pip install -r requirements-media.txt`. Nothing is published automatically.

## Scene library

40 scenes in five groups: sales, software, education, speaker and conversion. See the [gallery](docs/GALLERY.md).

![Scene gallery](docs/previews/scenes-1.jpg)

## What else is here

- [Tool guide](docs/TOOLS.md): every script with its command
- [Short videos](docs/SHORT_RENDER.md), [long videos](docs/LONG_EDIT.md) and [clipping](docs/LONG_FORM.md)
- [Quote cards](docs/MEDIA_MULTIPLIER.md), [carousels](docs/CAROUSEL_STUDIO.md) and [layered designs](docs/DESIGN_LAYERS.md)
- [Renderers](docs/RENDERERS.md), [architecture](docs/ARCHITECTURE.md) and [AI agent setup](docs/AI_COMPATIBILITY.md)
- [Image generation without a required API](docs/IMAGE_GENERATION.md)

## Brand and white label

All scenes read brand.config.json. To rebrand, run `python scripts/white_label.py --name "Acme Roofing" --accent "#e11d48" --activate`. The included colors match The Lead Venture website.

## Status

Beta. The workflow passes automated tests on synthetic footage. One real phone recording (2:30, one speaker) went from transcript to finished vertical short in December 2026. An AI agent planned the cuts and graphics, and a person should still watch every video with sound before posting. A real 3:55 widescreen talk also went through the review page and the long video composition. B-roll, motion cards and the letter deck were tried on a section of it. Multiple cameras were tested on a staged conversation cut from real recordings. One text-only HighLevel draft has been saved to a real account. See the [checklist](docs/IMPLEMENTATION_CHECKLIST.md) and [audit](docs/AUDIT.md) for known limits.

## Licensing

This repository is not open source. No permission is granted to reuse the source. [Remotion](https://github.com/remotion-dev/remotion) has its own license terms, free for individuals and for-profit companies with up to 3 employees; larger companies need a paid license. Bundled fonts use the SIL Open Font License. Reused code and its licenses are listed in [third_party](third_party/README.md). Keep private footage, customer data and credentials out of Git.
