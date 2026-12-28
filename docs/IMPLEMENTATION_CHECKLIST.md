# Implementation checklist
Status: [x] code committed, not necessarily tested; [ ] pending.
- [x] Short and long video compositions
- [x] Transcript and approved cuts
- [x] Clip candidate extraction
- [x] Three variation job generator
- [x] Quote card SVG generator
- [x] Batch rendering, cost ledger, project snapshots
- [x] Asset manifest checks and native image guidance
- [x] Quote PNG export, four sizes and six photo-aware layouts (untested)
- [x] Carousel PNG export and offline outlier scoring (untested)
- [x] Initial audiogram, slow-zoom quote and bar infographic exports (untested)
- [x] Face candidate extraction and background removal (untested)
- [x] Mixed visual carousel layouts (untested)
- [x] Animated word highlights, caption balancing, local short review and subtitle export
- [ ] Advanced kinetic text, active speaker tracking and broader visual design QA
- [x] Authorized HTTPS metrics feed and local reference importer (mock HTTP tested)
- [ ] Validate a live creator feed with permission
- [x] Per-style approved visual edits and performance snapshots
- [x] Historical metrics comparisons by creator and post ID
- [x] Three transcript-driven framing plans with independent review
- [x] Transcript-linked Q&A selection and carousel drafts with source timestamps
- [x] Tag-based local B-roll selection, animated cards and browser cue review
- [ ] Broader narrative formats, automatic face clearance and visual relevance testing
- [x] Local review dashboard and timeline
- [x] Dashboard letter deck editing, approval and render controls
- [x] Isolated microphone voice activity and synchronized camera switching (staged validation)
- [ ] Real multi-speaker session validation and speaker identification from mixed audio
- [x] Optional offline semantic retake suggestions and word-level mistake review
- [x] Reviewed cuts with retimed captions, short audio fades, logo overlay and mobile playback export
- [ ] Evaluate retake precision on a broader labeled set
- [x] HyperFrames adapter and 40 motion presets (32 slide entrances, 8 speaker effects, partial render coverage)
- [x] Original generated cue library and rights-gated letter template import
- [ ] Select distribution license with owner
- [x] Content multiplier structured exports (deck timeline, post, email, chapters)
- [ ] Full integration testing, real renders and README previews
- [ ] White label edition after core release

See [local verification limits](RENDERERS.md#verification-limits). Face tracking and synchronized manual switches are available. See [take review](TAKE_REVIEW.md) for word rules and optional semantic comparison. Kinetic captions and letter contrast checks are implemented. The vertical renderer was tested with two private recordings and manually timed transcripts. Offline transcription was exercised on both clips. Real multi-speaker validation remains open.
