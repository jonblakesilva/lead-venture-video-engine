# Branded footage rendering
Put a clip in public/ and transcribe it. Generate props:
```sh
python scripts/prepare_short.py public/clip.mp4 transcript.json profiles/lead-venture.example.json short-props.json
npx remotion render src/index.tsx Short out/short.mp4 --props=short-props.json
```
The Short composition uses source duration, synchronized word highlights, configurable brand colors and a manually selected horizontal crop focus. Set layout to split and add timed visual scenes in props to use the upper graphics panel. This is manual framing, not face tracking. Preview before rendering. The layout and rendering are not yet verified.
