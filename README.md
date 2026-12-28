<div align="center">

<img src="docs/banner.svg" alt="Lead Venture Video Engine animated banner" width="100%">

# Lead Venture Video Engine

**Turn raw footage into visual stories with code.**

![Status](https://img.shields.io/badge/status-early%20prototype-orange) ![Format](https://img.shields.io/badge/video-1080×1920-blue) ![Engine](https://img.shields.io/badge/engine-Remotion-purple)

[Quick start](#quick-start) · [Scene library](#scene-library) · [Roadmap](#roadmap)

</div>

## Why this exists

Creators should spend more time teaching and less time moving text around a timeline. This project provides a code-driven starting point for educational shorts, software demos, sales content and branded explainers.

## Quick start

Install Node.js 22 or later, then run:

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

The transcript and edit planning stages are currently manual or agent-assisted, not automated.

## Brand system

The starter uses an editable provisional palette in src/brand.ts. Replace it with your approved brand colors. No private footage, credentials or customer data belongs in this public repository.

## Roadmap

- [x] Initial project documentation
- [ ] Verify local rendering and add a rendered demo
- [x] Word-level transcription script (untested)
- [ ] Caption alignment in rendered video
- [x] Candidate silence edit decision list (untested)
- [ ] Apply approved cuts
- [x] 40 scene concepts and shared preview layouts
- [ ] 40 distinct production-ready animations
- [ ] Brand profiles and visual quality checks
- [ ] HyperFrames integration evaluation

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
