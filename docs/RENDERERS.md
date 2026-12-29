# Renderers
Remotion renders the main compositions. HyperFrames is available through scripts/hyperframes_adapter.mjs, pinned to hyperframes 0.10.80 (Apache-2.0) and run with npx, so the first use downloads it. The adapter writes plain HTML with a GSAP timeline copied from node_modules, turns telemetry off and renders locally.

```sh
node scripts/hyperframes_adapter.mjs examples/hyperframes-plan.json out/hyperframes/demo --render out/hf-demo.mp4
```
Set approved to true in your copy of the plan first. GSAP and Remotion each have their own license terms. References: https://github.com/heygen-com/hyperframes and https://github.com/remotion-dev/remotion.

## Verification limits
Letter decks (scripts/deck.py) render through the same pinned HyperFrames version, installed by npm. Set HYPERFRAMES_BROWSER_PATH to use an installed Chrome. Of the 32 slide effects, four were rendered to film; the rest were only checked in a browser contact sheet. Of the eight speaker effects, only expose and mono were rendered.
