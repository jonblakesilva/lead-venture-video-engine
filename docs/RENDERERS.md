# Local studio

Use Node 22.19+ with npm ci, Python 3.11+, Pillow 10–12, FFmpeg and ffprobe. The sample uses DejaVu Sans Bold. Substitute a licensed TTF on other systems. Use fresh output directories. The brand profile is provisional.

```sh
export HYPERFRAMES_BROWSER_PATH=/usr/bin/chromium
python scripts/deck.py examples/estimate.json out/estimate --font /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf --render
python scripts/check_deck.py out/estimate
```

The optional environment variable selects an installed Chromium. Without it HyperFrames may download Chrome. The adapter invokes the pinned local hyperframes 0.10.80 CLI with render, --strict, --workers 2, --fps 24 and -o. Omit --render to work offline with just Python and Pillow. Open review.html directly and select film.mp4 for synchronized playback. Use the slide buttons or scrubber to seek. Copy exports contain only the supplied headline and body text. Review message length, context and audience before posting. Nothing publishes automatically.

The example is original direct-response copy for a contractor. Its hook, problem, rewrite and action model a conversational teaching sequence. Customize tag, headline and body. Pick an effect per slide from EFFECTS in scripts/deck.py. Set seconds to an integer from 1 to 60. Allow reading time for longer slides. Use approved only after checking the copy. The letter style adjusts contrast, fits lines, and rejects overly dense copy. The frame checker samples each scene 250 ms before its end and compares RGB error against the source PNG. Inspect transitions separately.

## Short edits

Run the existing prepare_short workflow. For optional face suggestions install opencv-python-headless 4.12.0.88 and run

```sh
python scripts/assist.py transcript.json --video public/take.mp4 > out/suggestions.json
```

The detector samples about four times per second and smooths the largest face center. It holds the last position when faces disappear. It cannot identify the active speaker. Review and copy focusTrack into Short props or omit it to use focusX. The x values are CSS object-position percentages. Keep times strictly increasing. Omit --video to get just restart and near-duplicate flags. Review suggestions in context. The output sets approved to false. Re-transcribe after approved cuts.

Supply synchronized, equal-length local exports under public. Keep audio on the primary video. The first matching angle selects a muted alternate picture at the same source time. Example Short props fragment

```json
{"angles":[{"video":"side.mp4","start":1,"end":2,"focusX":55,"effect":"expose"}]}
```

Effects include punch, pullback, pan, tilt, rock, rack, mono and expose. For separately directed variants, add edits alongside name and props in variants.py input. Each style (educational, energy, premium) accepts an approved object with custom visuals, layout, angles, focusTrack or focusX. Keep transcript and source unchanged. Set REMOTION_BROWSER_EXECUTABLE to select the batch browser.

## Assets and results

- Run python scripts/library.py sounds out/cues to synthesize three WAV sweeps and a provenance manifest. No recordings or third-party samples are bundled. Repository licensing remains undecided.
- Run python scripts/library.py template out/import --manifest local.json with authorized set to true, source and license strings, and data holding a letter plan. Only known text fields and effects are accepted. Review the resulting unapproved template. The importer never runs template code.
- Use references in place of template with data containing an array of creator, id (both strings), likes, comments, views (nonnegative integers) and comparable (boolean). Use a distinct variant ID for each edit. The report includes interactions divided by views. Take separate snapshots over time.
- For an explicitly authorized HTTPS JSON array in that format, use python scripts/research.py --authorized-feed URL out/research. Only use trusted, free endpoints you have permission to read. The script refuses redirects and feeds over 2 MB. No platform login or scraping. Compare posts of similar age and format. Outliers require six other comparable posts per creator. The HTTP test uses a mock.

## Verification limits

Local tests used authored cards, synthetic color clips and a test tone. Four slide effects rendered in the sample. All 32 CSS animations ran in a Chromium contact sheet. Remotion rendered expose and mono. The other six speaker effects, real faces, real speech, sync drift, audio listening quality, imported client footage and live feeds need further review. The interactive studio supports letter decks. Start scripts/studio.py with a plan and --font. It binds only to 127.0.0.1. Editing invalidates approval. Update the preview before rendering. A fresh output directory holds each revision and the terminal prints its location. Reopen a saved plan.json to resume. The single-user server is busy while rendering. Stop it with Ctrl+C. The standalone review.html remains read-only.

### Vertical renderer follow-up

The separate FFmpeg short workflow in the [README](../README.md#caption-a-short-recording) was checked with two private recordings, including a rotated source. Both were inspected visually and by listening to the rendered audio. This validates local caption rendering and one face-based crop, with manually prepared word timings. It does not establish automatic transcription quality, active-speaker accuracy or performance on multiple simultaneous faces.
