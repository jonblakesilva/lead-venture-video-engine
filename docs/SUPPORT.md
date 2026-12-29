# Match visuals to speech

Start with an edited 9:16 short.mp4 and its matching timeline.json from scripts/vertical.py. All time values use the edited clock. The examples assume a private folder named out/review. Use fresh output paths for each pass.

## Choose rules or local footage

The default cards cover referral questions, job completion and introductions. To substitute your own rules, pass `--cards examples/visual-cards.json` to plan. A rule supplies tags, a label, a kicker and a drawing type (network, check or connect). Review the words in context. Matching a phrase cannot determine whether the speaker endorses or rejects it.

For local B-roll, put footage inside public/ and supply an array in out/assets.json. Paths are relative to public/. Include source, license, approved and a list of descriptive tags.

```json
[
  {
    "path": "project/inspection.mp4",
    "source": "Replace with provenance",
    "license": "review required",
    "approved": false,
    "tags": ["final inspection", "inspect the roof"]
  }
]
```

Review ownership, releases and attribution obligations yourself. Replace the placeholders and set approved to true only after checking usage rights. The planner omits unapproved entries and the renderer checks the current manifest again. Use only trusted local media. Supported formats are PNG, JPEG, WebP, MP4, MOV and M4V. The renderer fills the frame above the captions (1080×1270, cropped from the center) and uses the first seconds of the selected file. Photos get a slow push in. Trim assets beforehand. A clip shorter than its cue fails. The source soundtrack is preserved. Asset audio is ignored.

## Render and review

```sh
cd out/review
python ../../scripts/support.py plan short.mp4 timeline.json visuals.json
python ../../scripts/support.py preview short.mp4 visuals.json proof.mp4 --review review-visuals.html
```

For B-roll add `--assets ../assets.json` to each command including render. The planner uses exact case-insensitive token sequences across caption boundaries. A pause longer than 520 ms breaks a match. Reviewed assets take precedence over motion cards and longer phrases take precedence over shorter tags. The planner avoids reusing a file or crowding adjacent cues. It leaves unmatched footage alone.

Open review-visuals.html beside proof.mp4. Check the wording, timing, crop, face clearance and logo. When OpenCV 4 is installed, plan moves a card to a spot that clears the face and saves it as `y`; without it, cards use the upper area. Selecting a cue seeks to the lead-in. Adjust its start and end or uncheck Include. The timeline updates but the underlying MP4 remains the previous render. Changed timing exports an unapproved draft. Run preview again using that saved draft, inspect it, then approve the unchanged version. Save approved-visuals.json in the same working directory.

```sh
python ../../scripts/support.py render short.mp4 approved-visuals.json final.mp4
```

Preview renders at 540×960. Final export uses 1080×1920 at 30 fps. The brand defaults to profiles/website.json. Override it with --brand and a local profile. No online stock search, image generation or automatic publishing occurs. The renderer uses FFmpeg and Pillow.

## Turn a Q&A into slides

From the repository root run

```sh
python scripts/story.py out/review/timeline.json out/story
python scripts/deck.py out/story/draft.json out/story/proof --draft-letter --brand profiles/website.json --font /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf
```

The draft uses a question with at least two answer points. It keeps the original order, joins very short responses to nearby answers and favors a longer continuous exchange. It stops on another question or a long gap. Missing punctuation, a truncated sentence or no suitable Q&A may require manual editing. The script never invents missing material. Compare each slide with the start, end and excerpt in sources.json. Check qualifications in the surrounding conversation before approving. Any rewritten marketing copy needs its own editorial review.

## Validation

The local demonstration used original motion cards on private footage. The test suite checks a synthetic B-roll insertion, confirms it disappears on cue, and compares the original and exported AAC packets. Neither private media nor company logo files are bundled.
