# Full length editing
Local exports from Riverside, Tella, OBS, HeyGen, Zoom or cameras are supported as inputs, subject to codec compatibility. No direct platform API is required.

1. Transcribe the original recording.
2. Generate candidate silence cuts with scripts/edit_plan.py. Review and approve cuts, including any mistakes identified by the agent.
3. Apply cuts with scripts/apply_cuts.py. Optionally normalize audio with scripts/normalize_audio.py.
4. Re-transcribe the edited video.
5. Put edited footage under public/ and run:
```sh
python scripts/prepare_long.py public/edited.mp4 transcript.json profiles/lead-venture.example.json long-props.json
npx remotion render src/index.tsx LongHD out/long.mp4 --props=long-props.json
```
Use Long4K for 3840x2160 output; higher resolution does not restore missing source detail. Add chapter and overlay entries in the props using edited-video timestamps. Optional music must be licensed and stored under public/. Review mixing manually. Use scripts/thumbnails.py with selected timestamps for still candidates. Then use docs/LONG_FORM.md for shorts.

Current implementation is a single source timeline with chapter titles, timed graphics, optional captions and music. Automatic multicamera switching, face tracking, noise removal, automatic B-roll sourcing, animated intro/outro templates and semantic bad-take detection remain planned. Audio normalization is single-pass FFmpeg loudnorm, not full audio restoration. No render has been verified yet.
