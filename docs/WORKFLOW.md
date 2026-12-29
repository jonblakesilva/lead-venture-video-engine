# Production workflow

1. Put licensed footage in public/.
2. Install Python dependencies: `pip install -r requirements.txt`.
3. Run `python scripts/transcribe.py public/input.mp4 transcript.json`.
4. Run `python scripts/edit_plan.py transcript.json edit-plan.json`.
5. Review proposed silence cuts manually. Use scripts/bad_takes.py instead to also propose restarts, fillers and retakes. Apply approved cuts with scripts/apply_cuts.py.
6. Build scenes from the transcript, using real metrics only.
7. Render with Remotion and inspect frames and audio.

See TOOLS.md for every tool and RENDERERS.md for HyperFrames.
