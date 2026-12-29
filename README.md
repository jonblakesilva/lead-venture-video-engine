<div align="center">

<img src="docs/banner.svg" alt="Lead Venture Video Engine animated banner" width="100%">

# Lead Venture Video Engine

**Turn raw footage into visual stories with code.**

![Status](https://img.shields.io/badge/status-early%20prototype-orange) ![Format](https://img.shields.io/badge/video-1080×1920-blue) ![Engine](https://img.shields.io/badge/engine-Remotion-purple)

[Quick start](#quick-start) · [Scene library](#scene-library) · [Roadmap](#roadmap)

</div>

## Why this exists

Creators should spend more time teaching and less time moving text around a timeline. This project provides a code-driven starting point for educational shorts, software demos, sales content and branded explainers.

## Add supporting visuals and draft a carousel

![Animated team, inspection and follow-up cards](docs/previews/visual-cards.gif)

[Match approved local footage or motion cards to a transcript](docs/SUPPORT.md), review the timing in a browser and export a vertical MP4. The same edited transcript can produce a Q&A carousel draft with timestamped excerpts for every slide.

## Automatic transcription and camera direction

Install requirements.txt and run the CPU transcription locally. The first run may download the model. For offline use, point --model at a complete local model directory and add --offline.

```sh
python scripts/transcribe.py out/input.mp4 out/words.json --model base.en
python scripts/retakes.py out/words.json out/takes
```

Open out/takes/review.html and load the recording. Use **Correct** to fix uncertain text or switch on caption editing to correct any word. Preview the changes and export the plan. Pass the original JSON and the exported plan to cleanup.py. Text corrections preserve timing and do not modify spoken audio. Check timestamps before removing words. Low confidence, overlaps and merged timestamps appear as suggestions. Try --no-vad if quiet speech is missed.

For synchronized camera recordings or three framing options for a single recording, see [camera direction](docs/DIRECTOR.md). The planner uses isolated microphone activity to suggest switches. Preview before approving a render.

## Remove mistakes from a short

[Review takes and render a clean edit](docs/TAKE_REVIEW.md) with a local word timeline. Select the words to remove, preview the edit and save a plan. The renderer cuts the video and audio together, updates the captions and can export a smaller mobile MP4. An optional offline model flags paraphrased takes. Every deletion requires a reviewed plan.

## Caption a short recording

Use Python 3.11+, Pillow, DejaVu Sans Bold, FFmpeg with libass and libx264, and ffprobe. Work inside the ignored out/ folder. Start with an edited MP4 and a reviewed word transcript from scripts/transcribe.py. Every word needs text, start and end in seconds on the edited timeline. Keep timestamps ordered and non-overlapping. Example input

```json
{"words":[{"text":"Start","start":0,"end":0.35},{"text":"here.","start":0.35,"end":0.8}]}
```

```sh
python scripts/vertical.py out/input.mp4 out/words.json out/review
```

Open out/review/review.html locally. Click a caption to seek and play. The folder includes the 1080×1920 MP4, plain SRT, styled ASS and JSON timeline. Use a fresh folder for each pass. The command keeps the whole recording, applies a mild contrast and saturation adjustment and filters low frequencies below 85 Hz. Inspect the result before sharing. Subtitle timing depends on the input transcript. Use Latin text supported by DejaVu Sans. The renderer rejects markup and text that cannot fit.

The default crop centers the frame. Add --track with opencv-python-headless installed to follow the largest face horizontally when there is excess width. Native 9:16 footage already fills the frame. Vertical crop alignment remains centered. The tracker cannot distinguish voices. Use --brand for a profile with a short name and hex background, foreground and accent colors.

The local review workflow was exercised on a rotated phone clip and a native vertical DJI clip. Test timestamps were manually prepared, with word timing estimated inside longer phrases. No recordings or transcripts are bundled. Automated tests render a synthetic fixture and check for captions and an audio stream.

## Compare performance snapshots

```sh
python scripts/compare_metrics.py out/earlier/references.json out/later/references.json > out/changes.json
```

Supply authorized snapshots in chronological order. The command matches creator and post ID, reports view, like and comment changes, and flags new or missing posts and declining counters. Engagement change is the difference in cumulative (likes + comments) / views, in percentage points. Both snapshots must have positive views, comparable set to true, and no decreasing counts. The report does not establish what caused a change.

## Local studio preview

![Four original estimate follow-up slides](docs/previews/estimate.jpg)

[Download the 12-second MP4](docs/previews/estimate.mp4) · [Animated GIF](docs/previews/estimate.gif) · [Local dashboard screenshot](docs/previews/dashboard.jpg) · [Editing and import guide](docs/RENDERERS.md)

Turn an approved carousel into PNGs, a silent 1080×1350 film, a local review timeline and JSON drafts for a post, email and chapters. The sample teaches a contractor how to follow up on an estimate. It uses the provisional Lead Venture palette.

With Node 22.19+, Python 3.11+, FFmpeg, Chromium and DejaVu Sans Bold installed on Linux, run from the repository root

```sh
npm ci
python -m pip install 'Pillow>=10,<13'
export HYPERFRAMES_BROWSER_PATH=/usr/bin/chromium
python scripts/deck.py examples/estimate.json out/estimate --font /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf --render
python scripts/check_deck.py out/estimate
npm test
```

For the interactive editor, run the following command and open the loopback URL printed in your terminal.

```sh
python scripts/studio.py examples/estimate.json --font /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
```

Edit the slide text and timing, update the preview, review each slide and approve the current version to render. Each revision gets its own folder under `out/studio`.

For offline review, open `out/estimate/review.html` and select the generated film to review it. No API key required. See the [implementation checklist](docs/IMPLEMENTATION_CHECKLIST.md) for remaining release work.

## Quick start

Install Node.js 22.19 or later, then run:

```sh
git clone https://github.com/jonblakesilva/lead-venture-video-engine.git
cd lead-venture-video-engine
npm install
npm run studio
npm run render
```

The starter renders a synthetic demo without requiring footage. Edit the scene data in the source to customize it. Place your own licensed footage in public/ and set the video prop to its filename.

## Scene library

| Scene | Purpose |
| --- | --- |
| Metric | Animated number reveal |
| List | Staggered teaching points |
| CTA | Highlighted action |
| Speaker | Optional footage with caption |

## Workflow

```mermaid
flowchart LR
 A[Raw footage] --> B[Transcript and edit plan]
 B --> C[Scene selection]
 C --> D[Brand styling]
 D --> E[Render]
 E --> F[Human review]
```

Local transcription and cut suggestions are available. Review timing, wording and proposed edits before approval.

## Brand system

The starter uses an editable provisional palette in src/brand.ts. Replace it with your approved brand colors. No private footage, credentials or customer data belongs in this public repository.

## Roadmap

- [x] Initial project documentation
- [ ] Verify local rendering and add a rendered demo
- [x] Local word-level transcription and correction review (two short recordings tested)
- [ ] Caption alignment in rendered video
- [x] Candidate silence edit decision list (untested)
- [ ] Apply approved cuts
- [x] 40 scene concepts and shared preview layouts
- [ ] 40 distinct production-ready animations
- [ ] Brand profiles and visual quality checks
- [x] HyperFrames carousel adapter

## Inspiration and dependencies

- [Remotion](https://github.com/remotion-dev/remotion): rendering
- [HyperFrames](https://github.com/heygen-com/hyperframes): motion workflows
- [WhisperX](https://github.com/m-bain/whisperX): transcription research
- [FFmpeg](https://github.com/FFmpeg/FFmpeg): media processing
- [Lucide](https://github.com/lucide-icons/lucide): icon inspiration

These are references, not claims of completed integrations. Review each dependency's license before commercial use. Remotion has its own licensing terms.

## Contributing

Open an issue describing the scene, expected behavior and a reproducible example. Keep assets licensed and avoid committing secrets or personal footage.

## Status and licensing

Early prototype by Lead Venture. No open-source license has been selected yet; public visibility does not grant permission to reuse the source.

## Expanded starter

Browse the [40 scene concepts](docs/GALLERY.md), [production workflow](docs/WORKFLOW.md), and [contribution guide](CONTRIBUTING.md). The Studio exposes 32 generic scene previews; eight speaker effects remain planned. A GitHub Actions workflow attempts a demo render on pushes. Results must be checked before claiming the build passes.

## Creative direction and extensibility

Explore the [architecture](docs/ARCHITECTURE.md), [upstream research](docs/UPSTREAM.md), [renderer integration plan](docs/RENDERERS.md), and [delivery backlog](docs/NEXT.md).

- [Brand profile](profiles/lead-venture.example.json) and [reference style](profiles/reference-educational.example.json): editable examples, not verified brand assets.
- [Platform presets](profiles/platforms.json): dimensions only; landscape and square rendering are not wired up yet.
- [Template manifest](templates/manifest.example.json): local example, not a live marketplace.
- [Visual plan](examples/visual-plan.json): transcript-linked B-roll planning example.
- [Video director skill](.agents/skills/video-director/SKILL.md): agent instructions for reference analysis and quality review.

### Experimental tools

After installing FFmpeg and Python dependencies, review the edit plan, set approved=true, and run `python scripts/apply_cuts.py public/input.mp4 edit-plan.json public/edited.mp4`. Re-transcribe the edited footage to preserve caption timing. Run `python scripts/qc.py out/demo.mp4 out/review` for metadata checks and sampled stills. Batch rendering accepts up to ten jobs via `node scripts/batch.mjs jobs.json`, with each job containing name, composition and props. These scripts are not yet verified end to end.

## Long-form to Shorts (experimental)

Repurpose podcasts, webinars and tutorials using [the clipping workflow](docs/LONG_FORM.md). After transcription:

```sh
python scripts/clip_candidates.py transcript.json clip-plan.json --min 25 --max 60
# Review candidates and mark selected clips approved=true
python scripts/export_clips.py public/input.mp4 clip-plan.json out/clips
```

Clip exports retain source aspect ratio. Use the separate vertical renderer or camera director to reframe. Re-transcribe clips before captioning. Candidate selection is heuristic and requires agent or human review.

See [AI compatibility](docs/AI_COMPATIBILITY.md) for Codex, Claude Code, Gemini CLI, Cursor and other agents. No model API is required for the local scripts.

## Branded footage renderer (experimental)

The `Short` composition connects footage, word timestamps, configurable branding, manual crop focus and timed graphics. See [render instructions](docs/SHORT_RENDER.md). A clipping unit test is included; CI results and actual footage renders must be verified.

## Full length video editing (experimental)

Edit full YouTube videos, webinars and podcasts using the [long editing workflow](docs/LONG_EDIT.md). Includes landscape HD and 4K compositions, chapter titles, timed image/text overlays, optional captions and music, audio normalization and thumbnail still extraction. See [product backlog](docs/PRODUCT_BACKLOG.md) for remaining features. No end-to-end render verified.

## Native AI image generation and cost control

Use [Antigravity's native Nano Banana image subagent](https://antigravity.google/blog/nano-banana-3/) where available, or Codex native image tools if exposed by the client. ChatGPT Images is a manual import alternative. Subscription allowances are not unlimited free API access; quotas vary and API-key sessions can incur separate charges. No paid API fallback without approval. See [image workflow](docs/IMAGE_GENERATION.md).

## Build-first roadmap

See [implementation phases](docs/BUILD_PLAN.md). New experimental utilities: project history snapshots (`scripts/project_history.py`), user-supplied cost ledger (`scripts/cost_report.py`), asset manifest checks (`scripts/validate_assets.py`), and agent skills for content repurposing and asset direction. These are not yet tested. See the local studio guide for dashboard, tracking and animation coverage.

## Future white-label edition

Lead Venture is the initial development brand. After the core engine is complete and tested, we plan to offer a separate customizable edition that users can duplicate or fork, subject to the repository license selected before release.

Planned customization: company name, logos, colors, fonts, intro/outro, lower thirds, captions, calls to action, thumbnails, sound assets and default editing styles. Keep brand configuration separate from engine code so users can change their identity without rewriting the renderer. Support multiple brand profiles and local private assets. The public edition should ship with neutral sample assets, not Lead Venture proprietary branding or customer footage.

White-label setup, repository duplication, license selection and release packaging are deferred until the core product is complete. No separate repository has been created yet.

## Content Multiplier 3X

Generate one to three visual variations per approved clip. Ten clips can produce thirty render jobs, split into batches of ten. Educational, energy and premium presets vary framing, zoom and caption styling. See [variation workflow](docs/VARIATIONS.md). Initial presets and tests are committed but not verified. Advanced hook rewriting, sound design and independent scene planning remain agent-assisted or planned.

## Quote Card Multiplier

Create up to three branded SVG quote cards per approved transcript quote. Ten approved quotes can yield thirty cards. See [quote card workflow](docs/QUOTE_CARDS.md) and [implementation checklist](docs/IMPLEMENTATION_CHECKLIST.md). SVG generator is untested; Text-only PNG layouts have smoke coverage. Never invent attributed quotes.

## Photo-aware Media Studio

Six quote card layouts with optional approved speaker photos and four output sizes. PNG rendering via Pillow; see [Media Multiplier](docs/MEDIA_MULTIPLIER.md). Local font required. Portrait text layouts have smoke coverage.

## Carousel Studio and Content Intelligence

Six original carousel presets, optional approved photos, PNG slides, and offline outlier scoring from authorized metrics. See [Carousel Studio](docs/CAROUSEL_STUDIO.md) and [static audit](docs/AUDIT.md). Inspired by Top Carousels research and Frank Kern audience-first education. See the local studio guide for authorized metrics feeds and rendered samples.

## Rich Media Studio

Experimental local face candidate extraction, background removal, waveform audiograms, slow-zoom quote videos, sourced bar chart infographics and mixed visual carousel slides (photo, diagram, statistic). See [Rich Media](docs/RICH_MEDIA.md). Optional dependencies and model download required; untested. Visual carousel plans use style=visual and per-slide layout=photo, diagram or stat with approved assets or sourced numbers.

## Production review

Batch jobs continue after failures and save a resumable JSON report in out/. Resume with the same input; existing conflicting outputs must be moved manually. Review rendered PNGs using `python scripts/contact_sheet.py out/cards out/contact-sheet.png`. These changes are not yet verified by a completed test run.

### Editing a short around one exchange

Write down the exact moment the advice changes what someone would say. Keep the speaker on screen for the reversal. Show the next exchange as an example, clearly labeled. For a carousel, start one beat earlier with the customer's question. Give the reader a chance to answer before showing the suggested reply.

The HyperFrames group text in `templates/message` was rendered and inspected. Copy its HTML to `out/message/` alongside a licensed vertical `phone.mp4` and Inter `inter.woff2`. Edit the sample conversation in the copy. Keep the example label for dramatizations.

```sh
mkdir -p public/spot out/message
cp templates/message/index.html out/message/
npx --no-install hyperframes render out/message --strict -o "$PWD/public/spot/message.mp4" -w 2 --fps 30
```

The separate Remotion Editorial composition is experimental. Its types and plan checks passed. Its final video render is unverified. Put a trimmed 12-second vertical clip with audio at `public/spot/speaker.mp4`. Save this example as `out/editorial.json` after verifying rights and updating the source record.

```json
{
  "title": ["Can you", "introduce us?"],
  "inserts": [
    {"start":7,"end":10,"video":"spot/message.mp4","source":"Local message scene with owned phone footage","license":"Owned","approved":true}
  ]
}
```

Run `npm run editorial -- --props=out/editorial.json`. Set `durationSeconds` to match your edit and `titleEnd` to the title exit in seconds. Optional `words` contain text, start and end in edited seconds. Use zero-based word indices in `breaks` for new lines after the first group and `strike` for a single crossed-out word. Asset paths are relative to public. Inserts mute their own audio. Check that each source covers its interval including any offset. Run `node --experimental-strip-types tests/editorial.mjs` on Node 24 for plan checks.

The reviewed sample used local FFmpeg compositing with the rendered HyperFrames insert. Its [roofing](https://www.pexels.com/video/19654640/), [house](https://www.pexels.com/video/34823847/) and [phone](https://www.pexels.com/video/39494839/) shots are covered by the [Pexels license](https://www.pexels.com/license/). Source footage is excluded from Git.
