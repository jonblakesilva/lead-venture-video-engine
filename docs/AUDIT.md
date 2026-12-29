# Audit
Findings from the December 2026 audit and what was done.

| Severity | Finding | Status |
| --- | --- | --- |
| Critical | Pinned Remotion 4.0.300 had published remote code execution and file write advisories | Upgraded to 4.0.552; npm audit reports none |
| Critical | CI did not verify Short and Long output | CI type checks, runs unit tests and renders each composition |
| High | Transcription crashed with current PyAV | Audio is decoded with FFmpeg |
| High | Captions used a fixed 320px margin and blocks of four words | Position scales by frame; phrases follow speech and pauses |
| High | Tracked face position was used directly as a CSS crop value, so crops missed the subject | Converted using source and frame shape |
| High | Batch passed props on the command line, which fails on long transcripts | Props go through a file |
| High | Scenes ignored the brand passed in props | Brand flows through every scene |
| High | OpenCV 5 ships without face detector files | Clear error; requirements pin version 4 |
| Medium | 32 scenes shared eight layouts and eight were missing | 40 separate scenes |
| Medium | Cutting footage with no audio failed | Handled |
| Medium | Bold carousel progress bar was invisible on alternate slides | Fixed |
| Medium | Fonts were not bundled | Inter and JetBrains Mono bundled (SIL OFL) |

## Open
- Real footage: one phone recording has gone through the vertical short path. One 3:55 widescreen talk has gone through the review page and long video path. Multicamera, B-roll cards and letter decks have not.
- Background removal was checked on one real still only.
- No repository license selected. Remotion is free for individuals and for-profit companies with up to 3 employees; larger companies need a paid license.
- HyperFrames lint gives structure warnings about nested scenes. Renders are correct; the warnings affect its Studio timeline view.
