# Production workflow

1. Put licensed footage in public/.
2. Install Python dependencies: `pip install -r requirements.txt`.
3. Run `python scripts/transcribe.py public/input.mp4 transcript.json`.
4. Run `python scripts/edit_plan.py transcript.json edit-plan.json`.
5. Review proposed silence cuts manually. The script does not apply cuts or detect bad takes.
6. Build scenes from the transcript, using real metrics only.
7. Render with Remotion and inspect frames and audio.

HyperFrames remains an evaluation target. Do not claim integration until tested.
