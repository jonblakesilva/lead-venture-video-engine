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
python scripts/bad_takes.py transcript.json edit-plan.json
# Review the cuts, approve the ones you want, then set the plan to approved
python scripts/apply_cuts.py public/input.mp4 edit-plan.json public/edited.mp4
python scripts/transcribe.py public/edited.mp4 edited.json
python scripts/clip_candidates.py edited.json clip-plan.json
# Approve the clips you want
python scripts/export_clips.py public/edited.mp4 clip-plan.json public/clips
python scripts/transcribe.py public/clips/clip-001.mp4 clip.json
python scripts/track_speaker.py public/clips/clip-001.mp4 focus.json
python scripts/prepare_short.py public/clips/clip-001.mp4 clip.json profiles/lead-venture.example.json short-props.json --focus focus.json
npx remotion render src/index.tsx Short out/short.mp4 --props=short-props.json
python scripts/qc.py out/short.mp4 out/review --expect 1080x1920
```

Face tracking needs `pip install -r requirements-media.txt`. Nothing is published automatically.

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

All scenes read brand.config.json. To rebrand, run `python scripts/white_label.py --name "Acme Roofing" --accent "#e11d48" --activate`. The included colors approximate The Lead Venture brand and still need confirming.

## Status

Beta. The full workflow passes automated tests and renders on synthetic footage. It has not been proven on real recordings yet. See the [checklist](docs/IMPLEMENTATION_CHECKLIST.md) and [audit](docs/AUDIT.md) for known limits.

## Licensing

No open-source license has been selected; public visibility does not grant permission to reuse the source. [Remotion](https://github.com/remotion-dev/remotion) has its own license terms, which may require a paid license for some companies. Bundled fonts use the SIL Open Font License. Keep private footage, customer data and credentials out of Git.
