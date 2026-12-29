# Review mistakes before cutting

Use a local MP4 with one video stream, audible speech and a reviewed, chronologically ordered word transcript. Use the original recording's timestamps. The [vertical renderer](../README.md#caption-a-short-recording) documents the input shape and dependencies. Keep the video, transcript, downloads and all generated pages under the ignored out/ directory. Pages contain transcript text.

## Find and review takes

```sh
python scripts/retakes.py out/words.json out/takes
```

Open out/takes/review.html in a browser and load the matching recording. Listen to flagged moments in context. The transcript flags restart cues, adjacent repeats, a small English filler and profanity list, and similar adjacent takes. Repetition can be intentional. No word starts selected for deletion. Click words to strike or restore them. Preview the edit, then approve and save keep-plan.json into out/. Any selection change disables approval until the next preview.

The browser skips removed sections by seeking. The final output cuts to the closest 30 fps frame. Browser playback can differ at joins. Check the exported audio. A browser plan keeps some space around cuts and retains the beginning and end unless words there are removed. Manually adjust the keep ranges for silent tails. An example plan retaining the first two seconds and seconds four through six follows.

```json
{"approved":true,"keep":[{"start":0,"end":2},{"start":4,"end":6}]}
```

Use only reviewed ranges in chronological order, 0.1 seconds or longer, up to 100 ranges. Cuts through timestamped words are rejected. Correct inaccurate word timings before choosing cuts. The tool cannot detect a transcript belonging to a different recording.

## Render and check

```sh
python scripts/cleanup.py out/input.mp4 out/words.json out/keep-plan.json out/clean --brand profiles/website.json --mobile
```

Use a fresh output directory. Add --mark out/tlv-mark.png to place an authorized PNG beside the brand label, or --track for optional horizontal face tracking. The website profile uses a dark background and orange emphasis. FFmpeg uses DejaVu Sans Bold. No company artwork is bundled. The CLI defaults to the existing example profile.

The renderer uses 30 fps and 48 kHz, fades the audio briefly at joins, and maps surviving words to the edited timeline. Review segments.json, edited.json and edited.mkv. Use --prepare-only to stop there for manual timing corrections. You can then run vertical.py on the intermediate and corrected transcript. The intermediate is large. The review directory includes the full 1080×1920 short.mp4 and, with --mobile, a 720×1280 H.264 Main/AAC playback copy verified by decoding. Listen for clipped syllables, check caption sync and watch for jump cuts before sharing.

## Optional semantic comparison

The local model compares the meaning of nearby clauses and suggests pairs for review. It does not judge truth, intent or which take is best. Even contradictory sentences can receive a high score. The default threshold of 0.55 was chosen with scripts/score_retakes.py (17 of 20 reworded retakes found, 5 false alarms in 105 clean sentences). Run it on your own transcript and examples/retake-pairs.json to check it. The model compares up to four following clauses within 20 seconds, with four or more timestamped words per candidate. Word-level flags work without a model.

The tested AVX2 CPU setup uses [all-MiniLM-L6-v2](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41), declared Apache 2.0 by the publisher. Dependencies and model downloads require internet access once. No model weights are bundled. No transcripts are sent to an inference service.

```sh
python -m pip install -r requirements-retakes.txt
mkdir -p out/minilm
url=https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/1110a243fdf4706b3f48f1d95db1a4f5529b4d41
curl -fsSL "$url/tokenizer.json" -o out/minilm/tokenizer.json
curl -fsSL "$url/onnx/model_quint8_avx2.onnx" -o out/minilm/model.onnx
python scripts/retakes.py out/words.json out/semantic --model out/minilm
RETAKE_MODEL=out/minilm npm test
```

The optional test checks a paraphrased estimate request against an unrelated sentence. This is a smoke test, not a measured accuracy rate. The two private recordings used manually reviewed timings and human-selected cuts. Their repetition and filler flags came from word rules.

## Speech recognition checks

The optional CPU transcription workflow was exercised offline on two private clips with [faster-whisper-base.en](https://huggingface.co/Systran/faster-whisper-base.en/tree/3d3d5dee26484f91867d81cb899cfcf72b96be6c), listed as MIT by its publisher. The tested decoder pair is faster-whisper 1.2.1 and PyAV 16.1.0. PyAV 19 rejected the metadata_errors argument. DejaVu Sans Bold and FFmpeg remain required for burned-in captions.

Word probabilities below 0.65 trigger review. Confidence is not an accuracy guarantee. Speech recognition misheard a business term, inserted an extra word and sometimes omitted fillers. The caption editor stores corrections by index, original spelling and timestamp. A stale correction fails validation. Text changes cannot repair a poorly timed splice. Review the cut against the audio.
