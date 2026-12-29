# Implementation checklist
[x] means the code is built and passed an automated test or an inspected render on synthetic footage. None of it has been checked on real client footage yet. Known limits are listed so nobody assumes more than was built.

- [x] Short, Square, Landscape, LongHD and Long4K compositions (Long4K shares the LongHD code; not rendered separately)
- [x] Transcript, silence cuts and approved cuts
- [x] Clip candidate extraction
- [x] Three variation job generator
- [x] Quote card SVG and PNG export
- [x] Batch rendering, cost ledger, project snapshots
- [x] Asset manifest checks and native image guidance
- [x] Carousel, layer design, infographic, audiogram and animated quote exports
- [x] Offline outlier scoring
- [x] Face candidate extraction
- [ ] Background removal: script exists, not tested (needs a model download)
- [x] Kinetic captions (six styles), speaker tracking and design QA. QA checks contrast, blanks, margins and safe zones; it cannot judge taste.
- [x] Authorized creator research and reference importer. Reads exports or an API endpoint you may use. No platform connector or scraper; tested against a local mock API only.
- [x] Independent creative edits and performance tracking. Plans are rule based and results are entered by you.
- [x] Local dashboard and timeline. Review, approve and render; no drag editing.
- [x] Automatic speaker tracking and multicamera. Tracking follows one face. Multicamera needs synced angles with separate microphones, or a diarization file.
- [x] Bad take detection. Finds restarts, retake phrases, fillers, stutters and pauses from words.
- [ ] Bad take detection by meaning. A reworded retake is not caught; the reviewing agent or person has to spot it.
- [x] HyperFrames adapter (pinned) and 40 distinct animations
- [x] Sound library (eight generated effects) and template importer
- [x] Content multiplier structured exports with transcript checks
- [x] Full integration test, renders and README previews on synthetic footage
- [x] White label setup script
- [ ] Separate white label repository and release
- [ ] Test on real recorded footage
- [ ] Choose a repository license (owner decision)
- [ ] Confirm exact brand colors and logo (owner decision)
