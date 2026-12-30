# Tool guide
Run from the repository root. Plans start unapproved: review them, then set approved to true.

| Task | Command |
| --- | --- |
| Find bad takes | `python scripts/bad_takes.py transcript.json edit-plan.json` |
| Track a speaker | `python scripts/track_speaker.py public/clip.mp4 focus.json` then `prepare_short.py ... --focus focus.json` |
| Set the crop by hand | `python scripts/track_speaker.py --manual "0:50,12.5:35" focus.json` |
| Plan camera switches | `python scripts/multicam.py plan.json public/host.mp4 public/guest.mp4 --wide public/wide.mp4` then `prepare_long.py ... --multicam plan.json` |
| Generate sound effects | `python scripts/sound_library.py generate` |
| Three separate edits | `python scripts/creative_plans.py plan clip-props.json out/plans.json --sfx public/sfx/manifest.json` then `creative_plans.py jobs out/plans.json out/jobs` |
| Titles, posts, chapters | `python scripts/multiply_content.py draft transcript.json content-plan.json` then `export` |
| Record results | `python scripts/performance.py add ledger.jsonl --clip clip-001 --variation energy --platform reels --views 1200 --likes 40` then `report` |
| Import creator metrics | `python scripts/reference_import.py metrics export.csv rows.json --creator "Name" --format reel` then `outlier_report.py rows.json` |
| Measure a reference video | `python scripts/reference_import.py style public/reference.mp4 profiles/reference-name.json` |
| Import a template | `python scripts/import_template.py templates/metric-reveal --check` |
| HyperFrames render | `node scripts/hyperframes_adapter.mjs plan.json out/hyperframes/name --render out/video.mp4` |
| Design QA | `python scripts/design_qa.py out/cards --brand brand.config.json` |
| Video QC | `python scripts/qc.py out/short.mp4 out/review --expect 1080x1920` |
| Rebrand | `python scripts/white_label.py --name "Acme Roofing" --accent "#e11d48" --activate` |
| Dashboard | `python scripts/dashboard.py` |

The dashboard listens on this computer only. Projects are saved in projects/, which Git ignores.

## Which tool to use
Two people built parts of this, so a few jobs have two tools. Start with the first one.

| Job | Use | Other option |
| --- | --- | --- |
| Remove mistakes | `retakes.py` review page, then `cleanup.py` | `bad_takes.py` with `apply_cuts.py`, for an agent working without a browser |
| Captioned short, no design work | `cleanup.py` or `vertical.py` (FFmpeg, fast) | |
| Designed short with scenes | `prepare_short.py` with `creative_plans.py` (Remotion) | `Editorial` composition: `npm run editorial` |
| Camera switching, vertical | `director.py`, then `direction.py` for three framing styles | |
| Camera switching, landscape | `multicam.py` with `prepare_long.py` | |
| Sound effects | `sound_library.py` | `library.py sounds` |
| Creator metrics | `reference_import.py` | `research.py` and `compare_metrics.py` for change over time |
| Review and render video projects | `dashboard.py` | `studio.py` for letter decks |

## Newer tools

| Task | Command |
| --- | --- |
| Suggest framing for a clip | `python scripts/content_type.py public/clip.mp4` |
| Rank clips by opening line | `python scripts/hooks.py clips clip-plan.json` |
| Hook ideas | `python scripts/hooks.py formulas` |
| Check clip endings on export | `python scripts/export_clips.py ... --transcript transcript.json` |
| Fix a recording whose volume drops partway | `python scripts/level_speech.py clip.mp4 transcript.json leveled.mp4` (run it before cutting) |
| Everything from one recording | `python scripts/run.py footage.mp4 --speaker "Your name"`, then open `out/runs/<name>/index.html` |
| See the clips and words fast, before the long render | `python scripts/run.py footage.mp4 --preview` makes half-size, lower-quality shorts and cards in `out/runs/<name>/preview/` (one style, no extra shapes, no full video, no copy per platform). The schedule says `"preview": true` and `social_drafts.py` refuses to send it. Run the same command without `--preview` for the final version: it reuses the transcript, cuts, `work/clips.json`, each short's props and the card plan, and keeps the words and dates saved on the preview's review page |
| Graphics floated over a short, from the words | On by default in run.py (`--overlays auto`). `--overlays basic` shows spoken money and percent figures only, `--overlays off` shows none. What was added and why is in `work/short-NN-overlays.json` |
| Each short in other shapes too | `python scripts/run.py footage.mp4 --shapes feed square wide` (4:5, 1:1, 16:9). Feed and square share one more render per short, wide adds another. Each platform is sent the shape that fits it |
| Each short in three styles | `python scripts/run.py footage.mp4 --variations 3` (educational, energy, premium). About three times the render time. One is scheduled; switch or post all three on the review page, or pass `--post-all` |
| Send an approved schedule to HighLevel | `python scripts/social_drafts.py plan out/runs/<name>/schedule.json --send` (add `--schedule` to schedule instead of saving drafts) |
| Post text written per platform | Done by run.py: each post in `schedule.json` has `text` (one text, the fallback) and `texts` (`{platform: {text, title}}`), built by `scripts/captions.py` from the speaker's own sentences plus one brand line. `social_drafts.py` sends a platform its own words when it has some. To write them again for a saved schedule: `python scripts/captions.py out/runs/<name>/schedule.json scratch.json` (writes a copy, never the schedule itself) |
| Quote cards and a carousel from one recording | `python scripts/content_pack.py public/edited.mp4 transcript.json out/pack --speaker "Your name"`, edit `out/pack/plan.json`, then run it again with `--check` |
| Copies for each platform | `python scripts/export_platforms.py out/short.mp4 out/upload` (add `--shape feed square wide --props short-props.json` for other shapes of one short) |
| Save posts as HighLevel drafts | `python scripts/social_drafts.py draft out/content/content.json --account linkedin=ID` (add `--send`) |
| Check this computer is ready | `python scripts/doctor.py` |
| Do it all in a browser page | `python scripts/app.py --open` |
| Build the reusable asset library | `python scripts/assets.py sync library.sources.json`, then `sheet`, `find WORDS`, `approve GROUP`, `export -o assets.json` |
| Learn from results | `python scripts/learn.py import export.csv --platform youtube`, then `report`. `retention retention.csv edited.json` shows the words where viewers left |
| Match B-roll or cards to speech | see [SUPPORT.md](SUPPORT.md) |
| Letter deck and film | `python scripts/deck.py examples/estimate.json out/deck --font FONT.ttf --render` |

For a speaker close to the camera in split view, set `captionPlace` to `seam` in the props. Captions then sit under the graphics instead of over the mouth.

Music plays at `musicVolume` when nobody is talking and drops to `musicDuck` (0.35) of that under speech.

## Tests
`npm test` runs the fast tests. `RUN_E2E=1 python -m unittest discover -s tests` also runs the full workflow and real renders; it needs requirements-media.txt, requirements-director.txt, scikit-image and FFmpeg with flite.
